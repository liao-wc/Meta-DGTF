# -*- coding: utf-8 -*-
"""Meta-DGTF-道生三阶模型 · 本地推理服务（HTTP 127.0.0.1:8772）。

定位
----
engine / app 通过本服务调用本地 Qwen2.5-1.5B-Instruct + 4 个 stage LoRA 适配器：
  stage ∈ {self_check, self_check_min, dual_judge, route}（有适配器）
  其他 stage（清洗后非空）一律回退 base model —— V2.2.13 起
  引擎经 extra_body 显式传 stage，未登记 stage 不是错误
本服务只做「本地草稿 / QC 建议」，不做真实 API 调用，不外联。

接口契约（与 Lead 约定）
------------------------
GET  /health
  200 {"ok":true,"status":"ready|loading|error","model":...,
       "adapters":{"self_check":bool,...},"gpu_mem_mb":int,
       "queue_depth":int,"uptime_sec":float,"warmup_ms":float|null}
  永远秒回（模型在后台线程加载，不阻塞 health）。

POST /generate
  body {
    "stage": "self_check|self_check_min|dual_judge|route",
    "text": "..."  或  "messages":[{"role","content"},...],   # 二选一
    "entry": "0|1|both|all",        # 可选，self_check/dual_judge 用，默认 "1"
    "variant": "full|min",          # 可选，self_check 用，默认 full
    "max_new_tokens": int,          # 可选，按 stage 默认
    "temperature": float,           # 0=贪心
    "timeout": float                # 秒，默认 60，最大 120
  }
  200 {"ok":true,"stage":...,"text":生成的原文,"json":解析后的 JSON|null,
       "ms":float,"adapter":...,"confidence":float|null,
       "gpu_mem_mb":int,"cached":bool,"queue_ms":float}
  503 {"ok":false,"error":{"code":"TIMEOUT|UNAVAILABLE|BAD_REQUEST|INTERNAL",
                           "message":...}}
  400 参数错误（同样结构化）。

GPU 独占：所有生成走单 worker 串行队列；请求在队列里按 timeout 截止。

生成策略（针对本机 1660 Ti 的实测优化）
--------------------------------------
SM75 无 tensor core，cuBLAS 12.6 的 fp16 HGEMM 仅 0.54 TFLOPS，而 fp32 GEMM
有 2.47 TFLOPS。因此：
  · prefill 阶段用 fp32 GEMM（`_set_fp32(True)`，输出仍 fp16）→ 469 tok/s
  · decode  阶段用纯 fp16（M=1 是带宽瓶颈，fp32-cast 反而只有 2.5 tok/s）
    → 10.4 tok/s
手写 prefill + KV-cache 逐 token 解码，中途切换模式，比 HuggingFace
`generate()` 直接跑（fp16 prefill 167 tok/s）快 2-3 倍。

用法：
  python dgtf_local_llm/service.py --port 8772
  （推荐）powershell -File scripts/local_model/start_local_llm.ps1
"""
from __future__ import annotations

import argparse
import functools
import hashlib
import json
import os
import queue
import re
import sys
import threading
import time
import traceback
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "local_model"))
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

import torch  # noqa: E402
import torch.nn as nn  # noqa: E402
import torch.nn.functional as F  # noqa: E402
from peft import PeftModel  # noqa: E402
from transformers import AutoModelForCausalLM, AutoTokenizer, StaticCache  # noqa: E402

import build_dgtf_stage_dataset as bds  # noqa: E402

# 底座：Qwen2.5-0.5B-Instruct。
# ★ 为什么不是 1.5B：GTX 1660 Ti 持续训练会降频（1845→1530MHz），1.5B 在
#   6GB 卡上 sustained fwd+bwd 只有 ~56 tok/s，时间盒内跑不出可用适配器；
#   0.5B 底座在同等时间下能多训 3-4 倍数据，且**推理快 2-3 倍**
#   （self_check_min 单次 ~1-2s，1.5B 是 ~6s）。1.5B 版本适配器路径保留在
#   llm_sft/adapter_dgtf_*_15b_v1（实验性，未纳入默认服务）。
DEFAULT_MODEL = ROOT / "local_model" / "models" / "Qwen2.5-0.5B-Instruct"
# stage -> 适配器目录（self_check 与 self_check_min 共用同一个混训适配器）
# 每个 stage 的适配器候选（按优先级）：重训版 _v2 优先，第一轮 _v1 兜底
ADAPTER_CANDIDATES = {
    # ★ [Round 123] v9b（0.5B base 纠错后，min 230×2，lr6e-5，seed7）：
    #   val_loss 0.1989（优于 v6 0.2221 与 v8b 0.9895）；30 条 held-out 质量与 v8b 完全持平，
    #   p50 4774ms / p95 5690ms（比 v8b 5858/6340 更快）⇒ 默认 v9b，v8b 兜底。
    # ★ [Round 79] v8b（mixed 配方，168 样本×2 epochs）30 条 held-out 与 v6 质量持平
    #   （字段 0.589、escape 0.800、suspF1 -0.012 噪声内），p50/p95 更快（5858/6340 vs 6271/7474）
    #   ⇒ 默认 v8b，v6 兜底（val_loss 0.9895 较高，保留回退）。
    # ★ [Round 38] v6（230×2 epochs/lr8e-5）30 条 held-out：字段 0.589 vs 0.378、
    #   escape 0.800 vs 0.200、all3 0.033 vs 0.0、p50 6.27 vs 6.73s（suspF1 -0.012 噪声内）
    #   ⇒ 默认 v6，v5 兜底。
    # ★ [Round 21] v5（240 样本/len1900/fp32）在 30 条 held-out 上质量全面 ≥ v2：
    #   JSON 1.000 vs 0.967、字段 0.378 vs 0.367、suspF1 0.165 vs 0.161、
    #   ing 0.933 vs 0.900、escape 持平 0.200；p50 6.73s vs 6.02s（可接受）。
    #   默认 v5，v2 兜底；DGTF_LOCAL_ADAPTER 可覆盖。
    # ★ [Round 127] self_check 槽位回 v8b：v9b 的 local A/B（出生人口 0.9525、光速 0.9417）
    #   两题均低于 v8b（此前 0.99 / 0.9509）；v9b 保留在 self_check_min 槽位（其 held-out 验证位）。
    "self_check": ["llm_sft/adapter_dgtf_selfcheck_05b_v8b",
                   "llm_sft/adapter_dgtf_selfcheck_05b_v9b",
                   "llm_sft/adapter_dgtf_selfcheck_05b_v6",
                   "llm_sft/adapter_dgtf_selfcheck_05b_v5",
                   "llm_sft/adapter_dgtf_selfcheck_05b_v2",
                   "llm_sft/adapter_dgtf_selfcheck_05b_v1"],
    "self_check_min": ["llm_sft/adapter_dgtf_selfcheck_05b_v9b",
                       "llm_sft/adapter_dgtf_selfcheck_05b_v8b",
                       "llm_sft/adapter_dgtf_selfcheck_05b_v6",
                       "llm_sft/adapter_dgtf_selfcheck_05b_v5",
                       "llm_sft/adapter_dgtf_selfcheck_05b_v2",
                       "llm_sft/adapter_dgtf_selfcheck_05b_v1"],
    # ★ [Round 135] judge_v3（400 样本，val 1.365 vs v2 1.484）：held-out 12 条
    #   json 0.833/0.750、pos_acc 0.475/0.279、macro_f1 0.273/0.127、p95 35.3s/58.7s
    #   ⇒ 默认 v3，v2/v1 兜底。
    "dual_judge": ["llm_sft/adapter_dgtf_judge_05b_v3",
                   "llm_sft/adapter_dgtf_judge_05b_v2",
                   "llm_sft/adapter_dgtf_judge_05b_v1"],
    "route": ["llm_sft/adapter_qwen05b_v1"],
}
# 兼容旧引用（文档/评测只读展示用）；实际加载走 resolve_adapter()
ADAPTER_DIRS = {k: v[0] for k, v in ADAPTER_CANDIDATES.items()}


def _env_adapter_overrides() -> list[str]:
    """DGTF_LOCAL_ADAPTER：逗号分隔的适配器相对路径，优先级最高（默认空=不改行为）。

    用途：A/B 实验或灰度切换适配器（例如 v5）时无需改代码；
    默认仍走 ADAPTER_CANDIDATES（v2 优先），保证线上行为不变。
    """
    raw = str(os.environ.get("DGTF_LOCAL_ADAPTER") or "").strip()
    return [x.strip() for x in raw.split(",") if x.strip()]


def _adapter_base_name(p: Path) -> str:
    """读 adapter_config.json 里的底座名（末段），读不到返回空串。"""
    try:
        _c = json.loads((p / "adapter_config.json").read_text(
            encoding="utf-8", errors="replace"))
    except Exception:  # noqa: BLE001
        return ""
    _b = str(_c.get("base_model_name_or_path") or "").strip()
    if not _b:
        return ""
    return Path(_b.replace("\\", "/")).name


def resolve_adapter(stage: str, root: Path | None = None,
                    base_name: str = ""):
    """返回 (rel_path, abs_path)；不存在返回 (None, None)。

    ★ 2026-11-25：加 base_name 校验。候选表里混着不同底座的 adapter
      （`_05b_` 与 `_15b_`），只按「目录存在」选会硬挂错底座 —— LoRA 的
      hidden 尺寸不同，加载必抛 size mismatch。传了 base_name 就跳过不匹配的，
      继续找下一个候选；不传则维持旧行为（不校验）。
    """
    base = root or ROOT
    _want = str(base_name or "").strip().lower()
    for rel in _env_adapter_overrides() + list(ADAPTER_CANDIDATES.get(stage, [])):
        p = base / rel
        if not (p / "adapter_config.json").exists():
            continue
        if _want:
            _got = _adapter_base_name(p).strip().lower()
            if _got and _got != _want:
                continue          # 底座不符 ⇒ 换下一个候选，不硬挂
        return rel, p
    return None, None
#: [Round 140] dual_judge 忙时最大排队等待（秒）；超时后 503 让引擎回退。
DUAL_JUDGE_BUSY_WAIT_S = 25.0
#: ★ 唯一定义处迁到 `dgtf_local_llm/gates.py`（纯函数模块，零 torch 可测）。
#:   这里只做转出 —— `openai_shim.py` 也从那里取，避免「同一张表两处维护」，
#:   否则适配层压的长度和服务实际用的长度会各改各的。
from dgtf_local_llm.gates import (  # noqa: E402
    DEFAULT_MAX_NEW, DEFAULT_MAX_NEW_FALLBACK as _FALLBACK_MAX_NEW,
    sanitize_stage, LORA_STAGES, graph_cache_key,
    graph_fallback_reason as _gfr,
    json_done, json_first_token_ids)
# ★ [V2.2.13] 唯一定义处迁到 gates.LORA_STAGES（判据可零 torch 引用）。
STAGES = LORA_STAGES
#: ★ [V2.2.16] JSON 约束解码总开关（默认开；A/B 可 DGTF_JSON_CONSTRAIN=0 关闭）。
_JSON_CONSTRAIN_ON = (os.environ.get("DGTF_JSON_CONSTRAIN", "1")
                      .strip().lower() not in ("0", "off", "false", "no"))
ROUTE_SYSTEM = (
    "你是元DGTF的调度规划器。阅读用户问题，输出严格 JSON："
    '{"route": ["0","1","both","all"] 的子集, '
    '"rounds": {"0":int,"1":int,"both":int,"all":int}, '
    '"why": "不超过20字的理由"}。route 只放需要的层；rounds 给每层圈数（1-8）；'
    "不要输出 JSON 以外内容。"
)



def salvage_stage_json(stage: str, text: str):
    """模型输出被截断/带杂音时，抢救出 stage 关键字段（尽力而为，不假装完整）。

    典型失败模式（实测）：self_check_min 输出
    {"suspicious_candidates":[10,11,12,... 一路喷到 token 上限，缺右括号。
    这里用正则把三个决策字段抠出来，保证调用方拿到**结构化**结果，
    同时返回 salvaged=True 让调用方知道这是抢救值。
    """
    if not text:
        return None
    if stage in ("self_check", "self_check_min"):
        m = re.search(r'"suspicious_candidates"\s*:\s*\[([^\]]*)', text)
        ing = re.search(r'"ing_rephrased"\s*:\s*(true|false)', text)
        esc = re.search(r'"unsaid_is_escape"\s*:\s*(true|false)', text)
        if not (m or ing or esc):
            return None
        cands = []
        if m:
            for x in re.findall(r"\d+", m.group(1))[:50]:
                try:
                    cands.append(int(x))
                except ValueError:
                    pass
        return {"suspicious_candidates": sorted(set(cands)),
                "ing_rephrased": bool(ing and ing.group(1) == "true"),
                "unsaid_is_escape": bool(esc and esc.group(1) == "true")}
    if stage == "dual_judge":
        js = []
        for m in re.finditer(
                r'"idx"\s*:\s*(\d+)[^{}]*?"position"\s*:\s*"?(0|1|both)', text):
            js.append({"idx": int(m.group(1)),
                       "position": m.group(2), "why_position": ""})
        if js:
            return {"judgments": js}
    return None
def jdump(obj) -> bytes:
    return json.dumps(obj, ensure_ascii=False).encode("utf-8")


def try_parse_json(text: str):
    """从生成文本里抠出第一个 JSON 对象（模型偶尔带解释/代码块）。"""
    if not text:
        return None
    t = text.strip()
    if t.startswith("```"):
        t = t.strip("`")
        if t.lower().startswith("json"):
            t = t[4:]
    for cand in (t, t[t.find("{"): t.rfind("}") + 1] if "{" in t and "}" in t
                 else ""):
        if not cand:
            continue
        try:
            return json.loads(cand)
        except Exception:
            continue
    return None


# ============================================================
# 模型 + 生成
# ============================================================
class LocalEngine:
    def __init__(self, args, autostart: bool = True):
        self.args = args
        self.model_path = str(args.model)
        #: 加载精度：默认 fp32（零行为差）；大模型装不下时才降精度。
        _dt = str(getattr(args, "dtype", "fp32") or "fp32").lower()
        self.dtype_name = _dt
        self.torch_dtype = {"fp32": torch.float32,
                            "fp16": torch.float16,
                            "bf16": torch.bfloat16}.get(_dt, torch.float32)
        self.tpl = None
        self.tok = None
        self.model = None
        self.patches: list = []
        self.adapter_names: dict[str, str] = {}
        self.adapter_paths: dict[str, str] = {}
        self.state = "loading"
        self.error = ""
        self.warmup_ms = None
        self.load_sec = None
        self.started_at = time.time()
        self.q: queue.Queue = queue.Queue()
        self.queue_depth = 0
        self.cache: OrderedDict = OrderedDict()
        self.cache_max = 200
        self._lock = threading.Lock()
        # ★ [Round 25] 可观测性统计（App/引擎动态调度用；线程安全）
        self._stats_lock = threading.Lock()
        self.stats = {"requests_total": 0, "by_stage": {}, "errors": 0,
                      "total_ms": 0.0, "max_ms": 0.0, "busy_now": False,
                  "dual_judge_fastfail": 0,
                  "dual_judge_waited": 0,
                  "batch_coalesced": 0,
                  "graph_generations": 0,
                  "graph_sampled_generations": 0,
                  "graph_rep_pen_generations": 0,
                  "batch_graph_generations": 0,
                  "graph_capture_keys": [],
                  "json_forced_generations": 0,
                  # ★ [2026-11-03] JSON 合法率 / 置信度分布（本地自省标定用）
                  "json_by_stage": {},
                      "last_ms": 0.0, "last_stage": "", "last_adapter": ""}
        # ★ [Round 65] 延迟分位数滑动窗口（最近 50 次真实生成耗时）
        import collections as _collections
        self._lat_window = _collections.deque(maxlen=50)
        self._graph_ctx: dict = {}
        if autostart:
            threading.Thread(target=self._load, daemon=True).start()
            threading.Thread(target=self._worker, daemon=True).start()

    # ---------- fp32 GEMM patch（prefill 用） ----------
    def _patch(self) -> None:
        def _fwd(self, x, *args, **kwargs):
            w = self.weight
            b = self.bias
            with torch.amp.autocast("cuda", enabled=False):
                y = F.linear(x.float(), w.float(),
                             b.float() if b is not None else None)
            return y.to(w.dtype)

        seen = set()
        for name, m in self.model.named_modules():
            if not isinstance(m, nn.Linear) or name.endswith("lm_head"):
                continue
            if id(m) in seen:  # named_modules 可能重复给出同一 module
                continue
            seen.add(id(m))
            self.patches.append((m, m.forward, functools.partial(_fwd, m)))

    def _set_fp32(self, on: bool) -> None:
        for m, orig, fast in self.patches:
            m.forward = fast if on else orig

    def _adapter_ctx(self, stage: str):
        """该 stage 的适配器上下文：LoRA stage 切过去，base stage **明确禁用**。

        ★ [V2.2.15] 此前 base stage 从不 set_adapter，PeftModel 会沿用上一次
          激活的适配器 ⇒ 底座输出被别的 LoRA 污染（实测 re_anchor 在
          self_check 适配器激活时多吐 "anchorText" 之类幻觉键）。base stage
          必须显式 disable_adapter 才是真底座。
        """
        import contextlib as _cl
        if self.adapter_names and stage in self.adapter_names:
            self.model.set_adapter(self.adapter_names[stage])
            return _cl.nullcontext()
        if hasattr(self.model, "disable_adapter"):
            return self.model.disable_adapter()
        return _cl.nullcontext()

    def _graph_key(self, stage: str) -> str:
        """graph 复用 key（**唯一定义在 gates.graph_cache_key**，此处只传当前适配器表）。"""
        return graph_cache_key(stage, tuple(self.adapter_names or ()))

    def _json_lead_mask(self):
        """json_mode 首 token 约束的 vocab bool mask（惰性构建，失败返回 None）。

        ★ 只允许「解码后以 { 开头」的 token；集合来自 tokenizer 词表扫描，
          不同 tokenizer 的 ' {' / '\n{' 变体都能覆盖（纯函数判）。
          构建失败/集合为空 ⇒ None ⇒ **不加约束**（宁可退化为原行为，
          也不能让约束把生成卡死）。
        """
        cached = getattr(self, "_json_lead_mask_cache", "__unset__")
        if cached != "__unset__":
            return cached
        mask = None
        try:
            import torch as _t
            vocab = dict(self.tok.get_vocab() or {})
            ids = json_first_token_ids((i, s) for s, i in vocab.items())
            n = int(getattr(self.model.config, "vocab_size", 0) or 0)
            if ids and n > 0:
                mask = _t.zeros((n,), dtype=_t.bool, device="cuda")
                for i in ids:
                    if 0 <= int(i) < n:
                        mask[int(i)] = True
                if int(mask.sum().item()) <= 0:
                    mask = None
            if mask is not None and int(mask.sum().item()) > 0:
                print("[json] 首 token 约束集合 %d 个 token"
                      % int(mask.sum().item()), flush=True)
        except Exception as _e:  # noqa: BLE001
            print("[json] 首 token 约束不可用（退化为不约束）：", _e, flush=True)
            mask = None
        self._json_lead_mask_cache = mask
        return mask

    # ---------- 加载 ----------
    def _load(self) -> None:
        t0 = time.time()
        try:
            self.tpl = bds.load_engine_templates()
            self.tok = AutoTokenizer.from_pretrained(
                self.model_path, trust_remote_code=True,
                local_files_only=True)
            if self.tok.pad_token is None:
                self.tok.pad_token = self.tok.eos_token
            # ★ [V2.2.15] fp16 → fp32：本机 1660 Ti(TU116) 无 tensor core，
            #   fp16 的 Linear 命中 cutlass wmma_tensorop 仿真核（实测
            #   0.5ms/次），fp32 走 gemv（0.05ms/次）。实测单 token graph
            #   replay 59ms→28ms（2.1x）；底座 1.9GB，6GB 卡可容。
            base = AutoModelForCausalLM.from_pretrained(
                self.model_path, dtype=self.torch_dtype, trust_remote_code=True,
                local_files_only=True, attn_implementation="sdpa")
            base.to("cuda")
            base.eval()
            base.config.use_cache = True
            # 先挂第一个可用适配器，其余 load_adapter
            resolved = {}
            _base_name = Path(self.model_path).name
            for stage in STAGES:
                rel, p = resolve_adapter(stage, base_name=_base_name)
                if p is not None:
                    resolved[stage] = (rel, p)
            self.adapter_paths = {st: r for st, (r, _) in resolved.items()}
            first = None
            for stage, (rel, p) in resolved.items():
                first = (stage, p)
                break
            if first is not None:
                # ★ 2026-11-25：首个 adapter 也要能失败降级。
                #   原来这里没有 try/except —— 换基座模型（如 0.5B → 1.5B）时
                #   0.5B 训的 LoRA 尺寸不匹配就必然抛异常，把整个服务打成 error。
                #   正确行为：跳过该 adapter，以无 adapter 继续服务（通用能力仍在），
                #   把失败明细记进 self.adapter_errors，由 /health 如实报出。
                self.adapter_errors = {}
                try:
                    self.model = PeftModel.from_pretrained(
                        base, str(first[1]), adapter_name=first[0])
                    self.adapter_names[first[0]] = first[0]
                except Exception as e:  # noqa: BLE001
                    _msg = "%s: %s" % (type(e).__name__, str(e)[:200])
                    self.adapter_errors[first[0]] = _msg
                    print("[load] 首个 adapter %s 加载失败，降级为无 adapter 运行：%s"
                          % (first[0], _msg), flush=True)
                    self.model = base
                by_path = {str(first[1]): first[0]}
                for stage, (rel, p) in resolved.items():
                    if stage in self.adapter_names:
                        continue
                    key = str(p)
                    try:
                        if key in by_path and by_path[key] in self.adapter_names:
                            self.adapter_names[stage] = by_path[key]
                            continue
                        self.model.load_adapter(key, adapter_name=stage)
                        self.adapter_names[stage] = stage
                        by_path[key] = stage
                    except Exception as e:
                        self.adapter_errors[stage] = "%s: %s" % (
                            type(e).__name__, str(e)[:200])
                        print("[load] adapter %s 失败（已跳过）：%s" % (stage, e),
                              flush=True)
            else:
                self.model = base
            self.model.eval()
            self._patch()
            self._set_fp32(True)
            self.load_sec = round(time.time() - t0, 1)
            # warmup：短 prefill + 4 token decode
            tw = time.time()
            ids = self.tok("【锚点】\n预热", return_tensors="pt")
            self.generate("route", ids["input_ids"], max_new_tokens=4,
                          temperature=0.0, deadline=time.time() + 120,
                          do_warmup=True)
            self.warmup_ms = round((time.time() - tw) * 1000, 1)
            self.state = "ready"
            print(f"[load] ready in {self.load_sec}s warmup={self.warmup_ms}ms "
                  f"adapters={list(self.adapter_names)}", flush=True)
        except Exception as e:
            self.state = "error"
            self.error = f"{type(e).__name__}: {e}"
            traceback.print_exc()
            print(f"[load] FAILED: {self.error}", flush=True)

    def stat_begin(self, stage: str) -> None:
        with self._stats_lock:
            self.stats["busy_now"] = True
            self.stats["last_stage"] = str(stage or "")

    def stat_end(self, stage: str, t0: float, adapter: str = "",
                 ok: bool = True) -> None:
        import time as _time
        ms = (_time.perf_counter() - t0) * 1000.0
        with self._stats_lock:
            self.stats["requests_total"] += 1
            self.stats["by_stage"][str(stage or "")] = int(
                self.stats["by_stage"].get(str(stage or ""), 0)) + 1
            if not ok:
                self.stats["errors"] += 1
            self.stats["total_ms"] = float(self.stats["total_ms"]) + ms
            self.stats["max_ms"] = max(float(self.stats["max_ms"]), ms)
            self.stats["last_ms"] = ms
            self.stats["last_adapter"] = str(adapter or "")
            self.stats["busy_now"] = False
            self._lat_window.append(ms)

    # ---------- 生成（prefill fp32 GEMM + decode fp16） ----------
    @torch.inference_mode()
    def generate(self, stage: str, input_ids, max_new_tokens: int,
                 temperature: float, deadline: float,
                 do_warmup: bool = False, use_adapter: bool = True,
                 rep_pen: float = 0.0, json_mode: bool = False) -> dict:
        """串行生成（慢路径；temp>0 的请求都走这里）。

        ★ [V2.2.14] `rep_pen`：重复惩罚（HF 口径，>1 生效，0/1 = 关）。
          实测 0.5B 底座在结构化 JSON 输出任务上确定性复读（同一短语 ×N
          直到撞 max_new 截断 ⇒ JSON 必然非法）。只影响本慢路径；
          temp=0 的 CUDA graph 快路径不适用（graph 捕获的是固定算子）。
        """
        ids = input_ids.to("cuda")
        L = ids.shape[1]
        attn = torch.ones((1, L), dtype=torch.long, device="cuda")
        import contextlib as _cl
        _actx = self._adapter_ctx(stage) if use_adapter else _cl.nullcontext()
        self._set_fp32(True)
        with _actx:
            outs = self.model(input_ids=ids, attention_mask=attn,
                              use_cache=True)
        past = outs.past_key_values
        logits = outs.logits[:, -1, :].float()
        self._set_fp32(False)
        generated: list[int] = []
        logprobs: list[float] = []
        eos = self.tok.eos_token_id
        _pen_on = bool(rep_pen and rep_pen > 1.0)
        _lead_mask = self._json_lead_mask() if json_mode else None
        try:
            for step in range(max_new_tokens):
                if time.time() > deadline:
                    raise TimeoutError("生成超时")
                if _lead_mask is not None and not generated:
                    logits = logits.masked_fill(~_lead_mask.unsqueeze(0),
                                                float("-inf"))
                if _pen_on and generated:
                    # HF repetition_penalty 口径：已生成 token 的分数，
                    # 正数除以惩罚、负数乘以惩罚（保序、不越界）。
                    _seen = torch.tensor(sorted(set(generated)),
                                         dtype=torch.long, device=logits.device)
                    _sc = logits[0, _seen].clone()
                    _sc = torch.where(_sc > 0, _sc / rep_pen,
                                      _sc * rep_pen)
                    logits[0, _seen] = _sc
                if temperature and temperature > 0:
                    probs = torch.softmax(logits / temperature, dim=-1)
                    nxt = torch.multinomial(probs, 1)
                else:
                    nxt = logits.argmax(-1, keepdim=True)
                lp = torch.log_softmax(logits, dim=-1)[0, int(nxt[0, 0])]
                logprobs.append(float(lp))
                generated.append(int(nxt[0, 0]))
                if eos is not None and int(nxt[0, 0]) == eos:
                    break
                if json_mode:
                    try:
                        _jt = self.tok.decode(generated,
                                             skip_special_tokens=True)
                    except Exception:  # noqa: BLE001
                        _jt = ""
                    if json_done(_jt):
                        break
                if step + 1 >= max_new_tokens:
                    break
                attn = torch.cat(
                    [attn, torch.ones((1, 1), dtype=torch.long,
                                      device="cuda")], dim=1)
                # 适配器上下文管理器是一次性的：decode 每一步重建，
                # 否则第二次 __enter__ 会报 _GeneratorContextManager 无 args。
                with self._adapter_ctx(stage):
                    o = self.model(input_ids=nxt, attention_mask=attn,
                                   past_key_values=past, use_cache=True)
                past = o.past_key_values
                logits = o.logits[:, -1, :].float()
        finally:
            self._set_fp32(True)
        text = self.tok.decode(generated, skip_special_tokens=True)
        conf = None
        if logprobs:
            conf = round(float(torch.tensor(logprobs).mean().exp()), 4)
        del past, outs, logits, attn, ids
        return {"text": text, "confidence": conf,
                "gen_tokens": len(generated),
                "prompt_tokens": int(L)}

    # ---------- 批量生成（同一请求内多 prompt 并行 decode） ----------
    @torch.inference_mode()
    def generate_batch(self, stage: str, input_ids_list, max_new_tokens: int,
                       temperature: float, deadline: float,
                       use_adapter: bool = True) -> list:
        """[Round 145] 批量贪心/采样解码：B 条 prompt 一次前向 + 并行 decode。

        训练/服务仍用同一模型与适配器；返回与 `generate` 同构的 list[dict]。
        """
        B = len(input_ids_list)
        if B == 0:
            return []
        pad_id = self.tok.pad_token_id
        if pad_id is None:
            pad_id = self.tok.eos_token_id or 0
        lens = [int(x.shape[0]) for x in input_ids_list]
        maxL = max(lens)
        dev = "cuda"
        ids = torch.full((B, maxL), int(pad_id), dtype=torch.long)
        attn = torch.zeros((B, maxL), dtype=torch.long)
        for i, x in enumerate(input_ids_list):
            L = lens[i]
            ids[i, maxL - L:] = x
            attn[i, maxL - L:] = 1
        ids = ids.to(dev)
        attn = attn.to(dev)
        if use_adapter and self.adapter_names and stage in self.adapter_names:
            self.model.set_adapter(self.adapter_names[stage])
        self._set_fp32(True)
        outs = self.model(input_ids=ids, attention_mask=attn, use_cache=True)
        past = outs.past_key_values
        logits = outs.logits[:, -1, :].float()
        self._set_fp32(False)
        eos = self.tok.eos_token_id
        generated = [[] for _ in range(B)]
        logprobs = [[] for _ in range(B)]
        done = [False] * B
        try:
            for step in range(max_new_tokens):
                if time.time() > deadline:
                    break
                if temperature and temperature > 0:
                    probs = torch.softmax(logits / temperature, dim=-1)
                    nxt = torch.multinomial(probs, 1)
                else:
                    nxt = logits.argmax(-1, keepdim=True)
                nxt_list = [int(nxt[i, 0]) for i in range(B)]
                for i in range(B):
                    if done[i]:
                        continue
                    tok = nxt_list[i]
                    lp = torch.log_softmax(logits, dim=-1)[i, tok]
                    logprobs[i].append(float(lp))
                    generated[i].append(tok)
                    if eos is not None and tok == eos:
                        done[i] = True
                if all(done) or step + 1 >= max_new_tokens:
                    break
                step_ids = torch.tensor(
                    [[nxt_list[i] if not done[i] else int(pad_id)] for i in range(B)],
                    dtype=torch.long, device=dev)
                attn = torch.cat(
                    [attn, torch.ones((B, 1), dtype=torch.long, device=dev)],
                    dim=1)
                o = self.model(input_ids=step_ids, attention_mask=attn,
                               past_key_values=past, use_cache=True)
                past = o.past_key_values
                logits = o.logits[:, -1, :].float()
        finally:
            self._set_fp32(True)
        results = []
        for i in range(B):
            text = self.tok.decode(generated[i], skip_special_tokens=True)
            conf = None
            if logprobs[i]:
                conf = round(float(torch.tensor(logprobs[i]).mean().exp()), 4)
            results.append({"text": text, "confidence": conf,
                            "gen_tokens": len(generated[i]),
                            "prompt_tokens": int(lens[i])})
        del past, outs, logits, attn, ids
        return results

    # ---------- prompt 拼装 ----------
    def _stage_system(self, stage: str, entry: str, variant: str) -> str:
        phase = self.tpl["phases"][entry]
        if stage in ("self_check", "self_check_min"):
            v = "min" if stage == "self_check_min" else variant
            return bds.self_check_system(phase, v)
        if stage == "dual_judge":
            return bds.dual_judge_system(phase, self.tpl["no_fill"])
        return ROUTE_SYSTEM

    def _self_check_user(self, view: dict, variant: str) -> str:
        """按引擎 _self_check user 模板拼装（截断上限与数据集构建一致）。"""
        a = bds
        cands = [c for c in (view.get("candidates") or [])
                 if isinstance(c, dict)]
        amps = [c for c in (view.get("amps") or []) if isinstance(c, dict)]
        cand_lines = "\n".join(
            f"{i + 1}. [{c.get('attribute', '0')}×{c.get('position', '0')}] "
            f"{a._clip(a._norm_desc(c.get('desc')), a.SC_CAND_DESC_CAP)}"
            for i, c in enumerate(cands[:a.SC_CAND_MAX]))
        amp_lines = "\n".join(
            f"{i + 1}. [{c.get('type', '?')}] "
            f"{a._clip(a._norm_desc(c.get('desc')), a.SC_AMP_DESC_CAP)}"
            for i, c in enumerate(amps[:a.SC_AMP_MAX]))
        flags = [str(f) for f in (view.get("quality_flags") or [])][
            :a.SC_FLAGS_MAX]
        user = (
            f"【锚点】\n{a._clip(view.get('anchor') or '', a.SC_ANCHOR_CAP)}\n\n"
            f"【候选】\n{cand_lines or '（无）'}\n\n"
            f"【& 印记】\n{amp_lines or '（无）'}\n\n"
            f"【ing 输出】\n"
            f"{a._clip(view.get('collision') or '', a.SC_COLLISION_CAP)}\n\n"
            f"【view】\n"
            f"{a._clip(view.get('manifest') or '（未生）', a.SC_MANIFEST_CAP)}\n\n"
            f"【代码已发现的质量线索】\n{', '.join(flags) or '（无）'}\n")
        if any("too_many_amp_candidates" in f for f in flags):
            user += ("\n\n【★ 深究请求】本轮 amp 候选占比偏高。请专门判断：\n"
                     "  这是结构性一致（& 候选从不同角度指向同一结构），\n"
                     "  还是判断塌缩（属性与位置机械全反）？\n"
                     "  把结论写进 amp_ratio_verdict（≤40字）。\n")
        counted, where = a._count_unsaid(view)
        lim = int(self.tpl["unsaid_limit"])
        if counted:
            user += (f"\n\n【★ 代码统计】本圈产物里出现「{a._UNSAID_MARK}」"
                     f"{counted} 处，分布在：{where or '（未定位）'}。\n"
                     f"  你自己数的 unsaid_count 应与此接近；差太多请说明。\n")
            if lim > 0:
                user += (f"  超过 {lim} 处 → 这一圈的探针没真的往里推，"
                         f"unsaid_is_escape 填 true。\n")
        return user

    def _dual_judge_user(self, req: dict, entry: str) -> str:
        a = bds
        anchor = str(req.get("anchor") or req.get("text") or "")
        question = str(req.get("question") or "")
        if entry in ("0", "1"):
            ctx = (f"{a._clip(anchor, a.DJ_ANCHOR_CAP)}\n\n【原始问题】\n"
                   f"{a._clip(question, a.DJ_QUESTION_CAP)}")
        else:
            ctx = f"【问题（透传）】\n{a._clip(anchor, a.DJ_ANCHOR_CAP)}"
        dec = a._decidability_block(req.get("decidability") or {})
        raw = req.get("candidates") or []
        lines = []
        for i, c in enumerate(raw[:32]):
            if isinstance(c, str):
                lines.append(f"{i + 1}. [concept] {a._clip(c, a.DJ_DESC_CAP)}")
            else:
                lines.append(
                    f"{i + 1}. [{c.get('kind') or 'concept'}] "
                    f"{a._clip(a._norm_desc(c.get('desc')), a.DJ_DESC_CAP)}")
        return (f"【处境】\n{ctx}\n{dec}\n\n【候选列表】\n"
                + "\n".join(lines))

    def build_messages(self, req: dict) -> list[dict]:
        stage = req["stage"]
        entry = str(req.get("entry") or "1")
        if entry not in bds._ENTRIES:
            entry = "1"
        # ★ stage=self_check 默认走 min schema（3 个决策字段），保证 engine
        #   60s 超时内返回；要 11 字段全量请显式传 variant="full"。
        variant = str(req.get("variant") or
                      ("min" if stage == "self_check" else "full"))
        # ★ [V2.2.13] 未知 stage（base model 通路）：**不注入** stage system
        #   模板。模板是给 LoRA 适配器准备的（适配器只认训练过的口吻）；
        #   base model 该拿引擎自己的 prompt 才是「题对文」。此前未知 stage
        #   会顶一个 ROUTE_SYSTEM（调度器口吻）再拼引擎全文 —— 语义混杂。
        if stage not in STAGES:
            if req.get("messages"):
                return [m for m in req["messages"] if isinstance(m, dict)]
            return [{"role": "user",
                     "content": str(req.get("text") or "")}]
        if req.get("messages"):
            msgs = [m for m in req["messages"] if isinstance(m, dict)]
            # ★ 默认由服务提供 stage system prompt（本地适配器只认自己训练过的
            #   模板）；调用方传进来的 user/assistant 内容保留。若确实要原样
            #   透传（含自己的 system），传 "preserve_system": true。
            if req.get("preserve_system"):
                out = list(msgs)
                if not out or out[0].get("role") != "system":
                    out = [{"role": "system",
                            "content": self._stage_system(stage, entry,
                                                          variant)}] + out
                return out
            keep = [m for m in msgs if m.get("role") != "system"]
            return [{"role": "system",
                     "content": self._stage_system(stage, entry, variant)}] \
                + keep
        text = str(req.get("text") or "")
        sysm = self._stage_system(stage, entry, variant)
        if stage in ("self_check", "self_check_min"):
            obj = None
            if text.strip().startswith("{"):
                obj = try_parse_json(text)
            if isinstance(obj, dict) and ("anchor" in obj
                                          or "candidates" in obj):
                user = self._self_check_user(obj, variant)
            else:
                user = text
        elif stage == "dual_judge":
            obj = try_parse_json(text) if text.strip().startswith("{") else None
            user = (self._dual_judge_user({**obj, "text": text}, entry)
                    if isinstance(obj, dict) and
                    ("candidates" in obj or "anchor" in obj) else text)
        else:
            user = text
        return [{"role": "system", "content": sysm},
                {"role": "user", "content": user}]

    # ---------- 单卡串行队列 ----------
    def submit(self, req: dict, timeout: float) -> dict:
        job = {"req": req, "ev": threading.Event(), "result": None,
               "err": None, "done_at": None, "queued_at": time.time()}
        with self._lock:
            self.queue_depth += 1
        self.q.put(job)
        got = job["ev"].wait(timeout)
        if not got:
            raise TimeoutError("排队/生成超时")
        if job["err"]:
            raise job["err"]
        res = job["result"] or {}
        res["queue_ms"] = round((job["dequeued_at"] - job["queued_at"]) * 1000, 1)
        return res

    def submit_batch(self, reqs: list, timeout: float) -> list:
        """[Round 145] 一次调用处理多请求：同一 worker + 批量 decode。"""
        job = {"requests": list(reqs), "batch": True, "ev": threading.Event(),
               "result": None, "err": None, "done_at": None, "queued_at": time.time()}
        with self._lock:
            self.queue_depth += 1
        self.q.put(job)
        got = job["ev"].wait(timeout)
        if not got:
            raise TimeoutError("批量排队/生成超时")
        if job["err"]:
            raise job["err"]
        return job["result"] or {"ok": True, "batch": True, "results": []}

    def _note_json_quality(self, stage: str, parsed, confidence) -> None:
        """记录每个 stage 的 JSON 合法率 / 置信度均值 / 分桶（线程安全）。"""
        import time as _t
        _key = str(stage or "?")
        try:
            _c = None if confidence is None else float(confidence)
        except (TypeError, ValueError):
            _c = None
        with self._stats_lock:
            _d = self.stats.setdefault("json_by_stage", {}).setdefault(
                _key, {"ok": 0, "bad": 0, "conf_sum": 0.0, "conf_n": 0,
                       "hist": [0, 0, 0, 0, 0], "last_ts": 0.0})
            if parsed is not None:
                _d["ok"] += 1
            else:
                _d["bad"] += 1
            if _c is not None:
                _c = max(0.0, min(1.0, _c))
                _d["conf_sum"] += _c
                _d["conf_n"] += 1
                _i = (0 if _c < 0.3 else 1 if _c < 0.5 else 2 if _c < 0.6
                      else 3 if _c < 0.8 else 4)
                _d["hist"][_i] += 1
            _d["last_ts"] = _t.time()

    def _worker(self) -> None:
        while True:
            job = self.q.get()
            with self._lock:
                self.queue_depth = max(0, self.queue_depth - 1)
            job["dequeued_at"] = time.time()
            # ★ [Round 148d] 回退到请求级合批：连续批处理（重预填）实测单条 51s、
            #   并发 108s，远差于合批 12.2s；真正的 KV 级 continuous batching 不在本轮范围。
            jobs = [job]
            held = []
            try:
                _stage = None
                if not job.get("batch"):
                    _stage = str(job["req"].get("stage") or "")
                if _stage in ("dual_judge",):
                    import queue as _queue
                    while len(jobs) < 4:
                        try:
                            _wait = 0.25 if len(jobs) == 1 else 0.05
                            nxt = self.q.get(timeout=_wait)
                        except _queue.Empty:
                            break
                        with self._lock:
                            self.queue_depth = max(0, self.queue_depth - 1)
                        nxt["dequeued_at"] = time.time()
                        if (not nxt.get("batch")
                                and str(nxt["req"].get("stage") or "") == _stage):
                            jobs.append(nxt)
                        else:
                            held.append(nxt)
                            break
                if len(jobs) > 1:
                    try:
                        with self._lock:
                            self.stats["batch_coalesced"] = int(
                                self.stats.get("batch_coalesced", 0)) + len(jobs)
                    except Exception:  # noqa: BLE001
                        pass
                    _res = self._handle_batch([j["req"] for j in jobs])
                    _outs = _res.get("results") or []
                    for idx, j in enumerate(jobs):
                        if idx < len(_outs) and isinstance(_outs[idx], dict):
                            j["result"] = _outs[idx]
                            j["result"]["coalesced"] = True
                        else:
                            j["result"] = {"ok": False,
                                           "error": {"code": "INTERNAL",
                                                     "message": "合批结果缺失"}}
                else:
                    if job.get("batch"):
                        job["result"] = self._handle_batch(job["requests"])
                    else:
                        job["result"] = self._handle(job["req"])
            except Exception as e:
                job["err"] = e
            finally:
                for j in jobs:
                    try:
                        j["ev"].set()
                    except Exception:  # noqa: BLE001
                        pass
            for h in held:
                try:
                    if h.get("batch"):
                        h["result"] = self._handle_batch(h["requests"])
                    else:
                        h["result"] = self._handle(h["req"])
                except Exception as e:  # noqa: BLE001
                    h["err"] = e
                finally:
                    try:
                        h["ev"].set()
                    except Exception:  # noqa: BLE001
                        pass
            # ★ 队列空了才做碎片回收（有任务排队时回收只会拖慢吞吐）
            if self.queue_depth <= 0:
                self._maybe_empty_cache()

    # ---------- [Round 150] CUDA graph 解码（单序列，StaticCache） ----------
    _GRAPH_TOTAL = 3072  # [Round 160] 单序列 graph cache 扩到 3072，覆盖 2048 截断 prompt+max_new
    _GRAPH_TOTAL_BATCH = 3072  # [Round 160] 批量 graph 同步扩到 3072，避免长 prompt fallback

    def _graph_capture(self, stage: str) -> dict:
        """为指定 stage 捕获一个 decode 步的 CUDA graph（惰性，每 stage 一次）。

        ★ [V2.2.15] graph 只捕获「一步前向 + logits 落静态 buffer」，采样
          （贪心 / 温度 / 重复惩罚）全部搬到 graph 外面：
            · 旧版把 argmax + log_softmax 捕获进 graph ⇒ 只有 temp==0 能走
              graph；而引擎绝大多数调用 temp 0.2~0.9 ⇒ 全落慢路径
              （实测单次 20~37s，是本地链墙钟的大头）；
            · 新版 temp>0 也走 graph，log_softmax 也从 graph 里挪走
              （confidence 才需要，放外面按需算）。
        """
        import torch as _t
        _gkey = self._graph_key(stage)
        ctx = self._graph_ctx.get(_gkey)
        if ctx is not None:
            return ctx
        # ★ [V2.2.15] 捕获前必须关掉 fp32 patch：patch 会把每个 Linear 的
        #   权重每 step 转一次 fp32（0.5B 权重 ≈1GB 搬运/token，实测
        #   ~85ms/token）。graph 捕获的是算子图，捕获时的 patch 状态会被
        #   固化进 replay ⇒ 必须在 fp16 状态下捕获。
        self._set_fp32(False)
        cache = StaticCache(self.model.config, max_cache_len=self._GRAPH_TOTAL)
        in_tok = _t.zeros((1, 1), dtype=_t.long, device="cuda")
        mask = _t.zeros((1, self._GRAPH_TOTAL), dtype=_t.long, device="cuda")
        pos = _t.zeros((1, 1), dtype=_t.long, device="cuda")
        cp = _t.zeros((1,), dtype=_t.long, device="cuda")
        vocab = int(getattr(self.model.config, "vocab_size", 0) or 0)
        if vocab <= 0:
            raise RuntimeError("model.config.vocab_size 不可用，graph 无法捕获")
        out_logits = _t.zeros((1, vocab), dtype=_t.float32, device="cuda")

        def step():
            o = self.model(input_ids=in_tok, attention_mask=mask,
                           position_ids=pos, past_key_values=cache,
                           cache_position=cp, use_cache=True)
            # 只做「拷到静态 buffer」：cast fp16→fp32 与采样都在 graph 外。
            out_logits.copy_(o.logits[:, -1, :])

        # ★ 在目标适配器上下文里捕获：LoRA stage 捕获该适配器的算子图；
        #   base stage 在 disable_adapter 下捕获，replay 永远是底座。
        with _t.inference_mode(), self._adapter_ctx(stage):
            mask[0, :1] = 1
            for _ in range(3):
                step()
            g = _t.cuda.CUDAGraph()
            with _t.cuda.graph(g):
                step()
            try:
                cache.reset()
            except Exception:  # noqa: BLE001
                for lay in cache.layers:
                    if getattr(lay, "keys", None) is not None:
                        lay.keys.zero_(); lay.values.zero_()
        ctx = {"cache": cache, "in_tok": in_tok, "mask": mask, "pos": pos,
               "cp": cp, "out_logits": out_logits, "graph": g,
               "stage": stage}
        self._graph_ctx[_gkey] = ctx
        try:
            with self._stats_lock:
                _keylist = self.stats.get("graph_capture_keys")
                if not isinstance(_keylist, list):
                    _keylist = []
                if _gkey not in _keylist:
                    _keylist.append(_gkey)
                self.stats["graph_capture_keys"] = _keylist
        except Exception:  # noqa: BLE001
            pass
        return ctx

    def generate_graph(self, stage: str, input_ids, max_new_tokens: int,
                       deadline: float, temperature: float = 0.0,
                       rep_pen: float = 0.0,
                       json_mode: bool = False) -> dict:
        """单序列（B=1）CUDA graph 解码；返回与 generate 同构 dict。

        ★ [V2.2.15] temp>0 与重复惩罚都走 graph 快路径（采样在 graph 外）：
          · temp==0 ⇒ argmax（与旧版逐 token 一致）；
          · temp>0  ⇒ softmax(scores/temp) + multinomial（语义同慢路径）；
          · rep_pen>1 ⇒ HF 口径（正分除、负分乘；只罚已生成 token）；
          · confidence 仍按「所选 token 的 logprob 均值取 exp」，口径不变。
          · [V2.2.16] json_mode：首 token 只允许 { 开头；JSON 一闭合即停。
        返回 dict 增加 graph / sampled / temp 三个留痕字段。
        """
        import torch as _t
        ids = input_ids.to("cuda")
        L = int(ids.shape[1])
        total = self._GRAPH_TOTAL
        if L + max_new_tokens + 2 > total:
            raise RuntimeError("prompt+max_new 超出 graph cache")
        ctx = self._graph_capture(stage)
        cache = ctx["cache"]
        in_tok, mask, pos, cp = ctx["in_tok"], ctx["mask"], ctx["pos"], ctx["cp"]
        out_logits, g = ctx["out_logits"], ctx["graph"]
        temp = float(temperature or 0.0)
        _pen_on = bool(rep_pen and rep_pen > 1.0)
        _lead_mask = self._json_lead_mask() if json_mode else None
        _vocab = int(out_logits.shape[-1])
        eos = self.tok.eos_token_id
        try:
            with _t.inference_mode():
                # prefill 走 fp32 patch（该卡 fp32 GEMM 更快）；decode 走
                # fp16（graph 捕获的就是 fp16 算子图）。
                self._set_fp32(True)
                cache.reset()
                mask.zero_()
                with self._adapter_ctx(stage):
                    o = self.model(input_ids=ids,
                                   attention_mask=_t.ones(
                                       (1, L), dtype=_t.long, device="cuda"),
                                   past_key_values=cache,
                                   cache_position=_t.arange(L, device="cuda"),
                                   use_cache=True)
                cur_logits = o.logits[:, -1, :].float()
                self._set_fp32(False)
                mask[0, :L] = 1
                # 采样状态全放 GPU：逐 token 只同步一次（取 token id 判 EOS）。
                pen_vec = _t.ones(_vocab, dtype=_t.float32, device="cuda")
                gen = _t.empty((max_new_tokens,), dtype=_t.long, device="cuda")
                lps = _t.empty((max_new_tokens,), dtype=_t.float32,
                               device="cuda")
                n = 0
                while n < max_new_tokens:
                    if time.time() > deadline:
                        raise TimeoutError("graph 生成超时")
                    scores = cur_logits[0]
                    if _lead_mask is not None and n == 0:
                        scores = scores.masked_fill(~_lead_mask,
                                                    float("-inf"))
                    if _pen_on and n > 0:
                        scores = _t.where(scores > 0, scores / pen_vec,
                                          scores * pen_vec)
                    if temp > 0:
                        nxt = _t.multinomial(
                            _t.softmax(scores / temp, dim=-1), 1)
                    else:
                        nxt = scores.argmax(-1).reshape(1)
                    cur = int(nxt[0])
                    gen[n] = cur
                    lps[n] = _t.log_softmax(scores, dim=-1)[cur]
                    n += 1
                    if eos is not None and cur == eos:
                        break
                    if json_mode:
                        try:
                            _jt = self.tok.decode(gen[:n].tolist(),
                                                 skip_special_tokens=True)
                        except Exception:  # noqa: BLE001
                            _jt = ""
                        if json_done(_jt):
                            break
                    if n >= max_new_tokens:
                        break
                    if _pen_on:
                        # O(1)：已生成 token 的分数下一步按同一 rep_pen 罚
                        pen_vec[cur] = float(rep_pen)
                    in_tok.fill_(cur)
                    pos.fill_(L + n - 1)
                    cp.fill_(L + n - 1)
                    if L + n - 1 < total:
                        mask[0, L + n - 1] = 1
                    g.replay()
                    cur_logits = out_logits
        except TimeoutError:
            self._set_fp32(True)
            raise
        except Exception:
            self._set_fp32(True)
            raise
        text = self.tok.decode(gen[:n].tolist(), skip_special_tokens=True)
        conf = (round(float(_t.exp(lps[:n].mean())), 4) if n > 0 else None)
        self._set_fp32(True)
        try:
            with self._stats_lock:
                self.stats["graph_generations"] = int(
                    self.stats.get("graph_generations", 0)) + 1
                if temp > 0:
                    self.stats["graph_sampled_generations"] = int(
                        self.stats.get("graph_sampled_generations", 0)) + 1
                if _pen_on:
                    self.stats["graph_rep_pen_generations"] = int(
                        self.stats.get("graph_rep_pen_generations", 0)) + 1
                if json_mode:
                    self.stats["json_forced_generations"] = int(
                        self.stats.get("json_forced_generations", 0)) + 1
        except Exception:  # noqa: BLE001
            pass
        return {"text": text, "confidence": conf,
                "gen_tokens": int(n), "prompt_tokens": L,
                "graph": True, "sampled": bool(temp > 0),
                "graph_key": self._graph_key(stage),
                "json_mode": bool(json_mode),
                "temp": round(temp, 3)}

    def _handle(self, req: dict) -> dict:
        t0 = time.time()
        stage = req["stage"]
        timeout = float(req.get("timeout") or 60)
        max_new = int(req.get("max_new_tokens") or DEFAULT_MAX_NEW.get(stage, _FALLBACK_MAX_NEW))
        max_new = max(1, min(1024, max_new))
        temp = req.get("temperature", 0.0)
        try:
            temp = float(temp)
        except (TypeError, ValueError):
            temp = 0.0
        # ★ [V2.2.14] 可选重复惩罚（默认 0 = 关；>1 生效）。
        rep_pen = req.get("repetition_penalty", 0.0)
        try:
            rep_pen = float(rep_pen)
        except (TypeError, ValueError):
            rep_pen = 0.0
        rep_pen = max(0.0, min(2.0, rep_pen))
        # ★ [V2.2.16] 约束解码总开关：默认开；DGTF_JSON_CONSTRAIN=0 可关
        #   （A/B 隔离用；关掉时行为退回 V2.2.15）。
        json_mode = (bool(req.get("json_mode"))
                     and _JSON_CONSTRAIN_ON)
        # ---------- LRU 缓存（重复请求 0 GPU 开销） ----------
        try:
            key = hashlib.md5(json.dumps(
                {k: req.get(k) for k in (
                    "stage", "entry", "variant", "max_new_tokens",
                    "temperature", "repetition_penalty", "json_mode",
                    "text", "messages")},
                sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
        except Exception:  # noqa: BLE001
            key = None
        if key and key in self.cache:
            self.cache.move_to_end(key)
            res = dict(self.cache[key])
            res["cached"] = True
            res["ms"] = round((time.time() - t0) * 1000, 1)
            res["gpu_mem_mb"] = self.gpu_mem_mb()
            return res
        msgs = self.build_messages(req)
        prompt = self.tok.apply_chat_template(msgs, tokenize=False,
                                             add_generation_prompt=True)
        ids = self.tok(prompt, return_tensors="pt",
                       truncation=True, max_length=2048)["input_ids"]
        deadline = time.time() + timeout
        out = None
        # ★ [V2.2.15] graph 快路径不再限 temp==0：采样在 graph 外做，
        #   temp>0 与 rep_pen 都支持（这是本地链墙钟的大头）。
        if int(ids.shape[0]) == 1:
            try:
                # ★ [Round 60] graph cache 上限 3072：prompt 截到 2048 时
                #   prompt+max_new+2 可能 =3074（如 max_new=1024），旧版直接
                #   RuntimeError 再回慢路径 ⇒ 慢路径超时 503。
                #   这里把 graph 的 max_new 收到 cache 内（最多少 2 token），
                #   慢路径仍保留原 max_new，避免整请求失败。
                _gmax = min(int(max_new), max(1, int(self._GRAPH_TOTAL)
                                              - int(ids.shape[1]) - 2))
                out = self.generate_graph(stage, ids, _gmax, deadline,
                                          temperature=temp, rep_pen=rep_pen,
                                          json_mode=json_mode)
            except TimeoutError:
                # graph 内超时=真超时：再走一遍慢路径只会白付一次 prefill。
                raise
            except Exception as _ge:  # noqa: BLE001
                print("[graph] fallback:", type(_ge).__name__, _ge, flush=True)
                import traceback as _tb_dbg
                print(_tb_dbg.format_exc(), flush=True)
                # [方向 B] 回退原因读数（纯观测，不改控制流）
                try:
                    _reason = _gfr(stage, int(ids.shape[1]), int(max_new),
                                   self._GRAPH_TOTAL, error=True)
                    self.stats["graph_fallbacks"] = int(
                        self.stats.get("graph_fallbacks", 0)) + 1
                    _by = dict(self.stats.get("graph_fallback_by_reason") or {})
                    _by[_reason] = int(_by.get(_reason, 0)) + 1
                    self.stats["graph_fallback_by_reason"] = _by
                except Exception:
                    pass
                out = None
        if out is None:
            out = self.generate(stage, ids, max_new, temp, deadline,
                                rep_pen=rep_pen, json_mode=json_mode)
        text = out["text"]
        parsed = try_parse_json(text)
        salvaged = False
        if parsed is None:
            parsed = salvage_stage_json(stage, text)
            salvaged = parsed is not None
        self._note_json_quality(stage, parsed, out.get("confidence"))
        res = {"ok": True, "stage": stage, "salvaged": salvaged,
               "text": text, "json": parsed,
               "ms": round((time.time() - t0) * 1000, 1),
               "rep_pen": round(rep_pen, 3),
               "graph": bool(out.get("graph")),
               "sampled": bool(out.get("sampled")),
               "graph_key": out.get("graph_key"),
               "json_mode": bool(json_mode),
               "adapter": self.adapter_paths.get(stage),
               "confidence": out["confidence"],
               "gen_tokens": out["gen_tokens"],
               "prompt_tokens": out["prompt_tokens"],
               "gpu_mem_mb": self.gpu_mem_mb(),
               "cached": False}
        if key:
            self.cache[key] = dict(res)
            while len(self.cache) > self.cache_max:
                self.cache.popitem(last=False)
        return res

    # ---------- [Round 159] 批量 CUDA graph（B 路） ----------
    def _graph_capture_batch(self, stage: str, B: int) -> dict:
        import torch as _t
        key = (stage, B)
        ctx = self._graph_ctx.get(key)
        if ctx is not None:
            return ctx
        total = self._GRAPH_TOTAL_BATCH
        cache = StaticCache(self.model.config, max_cache_len=total)
        in_tok = _t.zeros((B, 1), dtype=_t.long, device="cuda")
        mask = _t.zeros((B, total), dtype=_t.long, device="cuda")
        pos = _t.zeros((B, 1), dtype=_t.long, device="cuda")
        cp = _t.zeros((B,), dtype=_t.long, device="cuda")
        out_tok = _t.zeros((B, 1), dtype=_t.long, device="cuda")
        out_lp = _t.zeros((B,), dtype=_t.float32, device="cuda")
        if self.adapter_names and stage in self.adapter_names:
            self.model.set_adapter(self.adapter_names[stage])

        def step():
            o = self.model(input_ids=in_tok, attention_mask=mask,
                           position_ids=pos, past_key_values=cache,
                           cache_position=cp, use_cache=True)
            lg = o.logits[:, -1, :].float()
            out_tok.copy_(lg.argmax(-1, keepdim=True))
            out_lp.copy_(_t.log_softmax(lg, dim=-1).gather(1, out_tok).squeeze(1))

        with _t.inference_mode():
            mask[:, :1] = 1
            for _ in range(3):
                step()
            g = _t.cuda.CUDAGraph()
            with _t.cuda.graph(g):
                step()
            try:
                cache.reset()
            except Exception:  # noqa: BLE001
                for lay in cache.layers:
                    if getattr(lay, "keys", None) is not None:
                        lay.keys.zero_(); lay.values.zero_()
        ctx = {"cache": cache, "in_tok": in_tok, "mask": mask, "pos": pos,
               "cp": cp, "out_tok": out_tok, "out_lp": out_lp, "graph": g,
               "stage": stage, "B": B}
        self._graph_ctx[key] = ctx
        return ctx

    def generate_batch_graph(self, stage: str, ids_list: list,
                             max_new_tokens: int, deadline: float) -> list:
        import torch as _t
        B = len(ids_list)
        if B < 2 or B > 4:
            raise RuntimeError("batch graph 只支持 2..4")
        total = self._GRAPH_TOTAL_BATCH
        Lmax = max(int(x.shape[0]) for x in ids_list)
        if Lmax + max_new_tokens + 2 > total:
            raise RuntimeError("prompt+max_new 超出 graph cache")
        ctx = self._graph_capture_batch(stage, B)
        cache = ctx["cache"]
        in_tok, mask, pos, cp = ctx["in_tok"], ctx["mask"], ctx["pos"], ctx["cp"]
        out_tok, out_lp, g = ctx["out_tok"], ctx["out_lp"], ctx["graph"]
        if self.adapter_names and stage in self.adapter_names:
            self.model.set_adapter(self.adapter_names[stage])
        pad_id = self.tok.pad_token_id
        if pad_id is None:
            pad_id = self.tok.eos_token_id or 0
        with _t.inference_mode():
            cache.reset()
            mask.zero_()
            ids = _t.full((B, Lmax), int(pad_id), dtype=_t.long)
            real = [int(x.shape[0]) for x in ids_list]
            for i, x in enumerate(ids_list):
                ids[i, Lmax - real[i]:] = x
                mask[i, Lmax - real[i]:] = 1
            ids = ids.to("cuda")
            o = self.model(input_ids=ids, attention_mask=mask,
                           past_key_values=cache,
                           cache_position=_t.arange(Lmax, device="cuda"),
                           use_cache=True)
            logits = o.logits[:, -1, :].float()
            cur = [int(logits[i].argmax()) for i in range(B)]
            lp = [float(_t.log_softmax(logits, dim=-1)[i, cur[i]]) for i in range(B)]
            gens = [[] for _ in range(B)]
            lps = [[] for _ in range(B)]
            eos = self.tok.eos_token_id
            for step in range(max_new_tokens):
                if time.time() > deadline:
                    raise TimeoutError("graph 批量生成超时")
                all_done = True
                for i in range(B):
                    if eos is not None and cur[i] == eos:
                        continue
                    if len(gens[i]) >= max_new_tokens:
                        continue
                    all_done = False
                    break
                for i in range(B):
                    if eos is not None and cur[i] == eos:
                        continue
                    gens[i].append(cur[i]); lps[i].append(lp[i])
                if all_done:
                    break
                # 下一 token 位置
                pos.fill_(Lmax + step)
                cp.fill_(Lmax + step)
                for i in range(B):
                    if len(gens[i]) < max_new_tokens and (eos is None or cur[i] != eos):
                        in_tok[i, 0] = cur[i]
                    else:
                        in_tok[i, 0] = int(eos if eos is not None else pad_id)
                # mask 统一推进（done 序列不影响，后续用 eos 填充）
                if Lmax + step < total:
                    mask[:, Lmax + step] = 1
                g.replay()
                for i in range(B):
                    if len(gens[i]) < max_new_tokens and (eos is None or cur[i] != eos):
                        cur[i] = int(out_tok[i, 0]); lp[i] = float(out_lp[i])
            results = []
            for i in range(B):
                text = self.tok.decode(gens[i], skip_special_tokens=True)
                conf = None
                if lps[i]:
                    conf = round(float(_t.tensor(lps[i]).mean().exp()), 4)
                results.append({"text": text, "confidence": conf,
                                "gen_tokens": len(gens[i]),
                                "prompt_tokens": real[i]})
        try:
            with self._stats_lock:
                self.stats["batch_graph_generations"] = int(
                    self.stats.get("batch_graph_generations", 0)) + 1
        except Exception:  # noqa: BLE001
            pass
        return results

    def _batch_cache_key(self, req: dict):
        try:
            return hashlib.md5(json.dumps(
                {k: req.get(k) for k in (
                    "stage", "entry", "variant", "max_new_tokens",
                    "temperature", "text", "messages")},
                sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
        except Exception:  # noqa: BLE001
            return None

    def _parse_local_result(self, stage: str, out: dict, t0: float) -> dict:
        text = out.get("text") or ""
        parsed = try_parse_json(text)
        salvaged = False
        if parsed is None:
            parsed = salvage_stage_json(stage, text)
            salvaged = parsed is not None
        return {"ok": True, "stage": stage, "salvaged": salvaged,
                "text": text, "json": parsed,
                "ms": round((time.time() - t0) * 1000, 1),
                "adapter": self.adapter_paths.get(stage),
                "confidence": out.get("confidence"),
                "gen_tokens": out.get("gen_tokens"),
                "prompt_tokens": out.get("prompt_tokens"),
                "cached": False}

    def _handle_stream(self, jobs: list, drain_fn) -> None:
        """[Round 148] 连续批处理：slice 重预填 + slice 间接纳新请求。

        jobs: [submit job dict]；drain_fn() → 新的 eligible jobs（同 stage）。
        """
        import time as _ts
        t0 = _ts.time()
        max_slice = 32
        entries = []  # {job, ids, gen, done, max_new, logprobs, key, req}
        held = []

        def _new_entry(job):
            req = job.get("req") or {}
            try:
                msgs = self.build_messages(req)
                prompt = self.tok.apply_chat_template(
                    msgs, tokenize=False, add_generation_prompt=True)
                ids = self.tok(prompt, return_tensors="pt", truncation=True,
                               max_length=2048)["input_ids"][0]
            except Exception:  # noqa: BLE001
                job["err"] = RuntimeError("prompt 构建失败")
                job["ev"].set()
                return None
            mx = int(req.get("max_new_tokens") or DEFAULT_MAX_NEW.get(req["stage"], _FALLBACK_MAX_NEW))
            return {"job": job, "ids": ids, "gen": [], "done": False,
                    "max_new": max(1, min(1024, mx)),
                    "logprobs": [], "key": self._batch_cache_key(req),
                    "req": req, "out": None}

        for j in jobs:
            e = _new_entry(j)
            if e:
                entries.append(e)
        if not entries:
            return
        stage = str(entries[0]["req"].get("stage"))
        if self.adapter_names and stage in self.adapter_names:
            self.model.set_adapter(self.adapter_names[stage])
        _max_total = max(e["max_new"] for e in entries)
        _tmax = max(float((e["req"].get("timeout") or 60)) for e in entries)
        deadline = t0 + _tmax
        pad_id = self.tok.pad_token_id
        if pad_id is None:
            pad_id = self.tok.eos_token_id or 0
        eos = self.tok.eos_token_id
        try:
            while True:
                active = [e for e in entries if not e["done"]]
                if not active:
                    break
                if _ts.time() > deadline:
                    break
                # —— slice 内：用完整序列重预填 + 最多 max_slice 步 decode ——
                seqs = [torch.cat([e["ids"], torch.tensor(e["gen"],
                                                          dtype=torch.long)]) if e["gen"]
                        else e["ids"] for e in active]
                maxL = max(int(x.shape[0]) for x in seqs)
                B = len(seqs)
                ids = torch.full((B, maxL), int(pad_id), dtype=torch.long)
                attn = torch.zeros((B, maxL), dtype=torch.long)
                for i, x in enumerate(seqs):
                    L = int(x.shape[0])
                    ids[i, maxL - L:] = x
                    attn[i, maxL - L:] = 1
                ids = ids.to("cuda"); attn = attn.to("cuda")
                self._set_fp32(True)
                o = self.model(input_ids=ids, attention_mask=attn, use_cache=True)
                past = o.past_key_values
                logits = o.logits[:, -1, :].float()
                self._set_fp32(False)
                done_mask = [False] * B
                try:
                    for _step in range(max_slice):
                        if _ts.time() > deadline:
                            break
                        if all(done_mask):
                            break
                        nxt = logits.argmax(-1, keepdim=True)
                        for i in range(B):
                            if done_mask[i]:
                                continue
                            tok = int(nxt[i, 0])
                            lp = torch.log_softmax(logits, dim=-1)[i, tok]
                            e = active[i]
                            e["gen"].append(tok); e["logprobs"].append(float(lp))
                            if (eos is not None and tok == eos) or len(e["gen"]) >= e["max_new"]:
                                e["done"] = True; done_mask[i] = True
                        if all(done_mask):
                            break
                        attn = torch.cat([attn, torch.ones((B, 1), dtype=torch.long,
                                                           device="cuda")], dim=1)
                        o = self.model(input_ids=nxt, attention_mask=attn,
                                       past_key_values=past, use_cache=True)
                        past = o.past_key_values
                        logits = o.logits[:, -1, :].float()
                finally:
                    self._set_fp32(True)
                # 回包已完成条目
                for e in list(active):
                    if not e["done"]:
                        continue
                    text = self.tok.decode(e["gen"], skip_special_tokens=True)
                    conf = None
                    if e["logprobs"]:
                        conf = round(float(torch.tensor(e["logprobs"]).mean().exp()), 4)
                    out = {"text": text, "confidence": conf,
                           "gen_tokens": len(e["gen"]),
                           "prompt_tokens": int(e["ids"].shape[0])}
                    res = self._parse_local_result(stage, out, t0)
                    if e["key"]:
                        self.cache[e["key"]] = dict(res)
                    e["job"]["result"] = res
                    try:
                        e["job"]["ev"].set()
                    except Exception:  # noqa: BLE001
                        pass
                    entries.remove(e)
                # —— slice 间接纳新请求 ——
                try:
                    new_jobs = drain_fn()
                except Exception:  # noqa: BLE001
                    new_jobs = []
                for j in new_jobs:
                    e = _new_entry(j)
                    if e:
                        entries.append(e)
                if not entries:
                    break
            # 超时未完成：回包失败
            for e in entries:
                if e["job"]["result"] is None:
                    e["job"]["result"] = {"ok": False, "error": {
                        "code": "TIMEOUT", "message": "连续批处理超时"}}
                    try:
                        e["job"]["ev"].set()
                    except Exception:  # noqa: BLE001
                        pass
        except Exception as exc:  # noqa: BLE001
            for e in entries:
                try:
                    e["job"]["err"] = exc
                    e["job"]["ev"].set()
                except Exception:  # noqa: BLE001
                    pass
        for h in held:
            try:
                h["result"] = self._handle(h["req"])
            except Exception as e:  # noqa: BLE001
                h["err"] = e
            try:
                h["ev"].set()
            except Exception:  # noqa: BLE001
                pass

    def _handle_batch(self, reqs: list) -> dict:
        """[Round 145] 批量：缓存命中直接复用；未命中合并为一次 generate_batch。"""
        t0 = time.time()
        outs: list = [None] * len(reqs)
        pending = []  # (idx, key, ids, max_new, temp)
        max_timeout = 60.0
        max_new_all = 1
        for i, req in enumerate(reqs):
            if not isinstance(req, dict):
                outs[i] = {"ok": False, "error": {"code": "BAD_REQUEST",
                                                   "message": "请求必须是 JSON 对象"}}
                continue
            # ★ [V2.2.13] 同 /generate：未知 stage 走 base model，不再按
            #   STAGES 白名单拒绝（清洗后为空才算非法）。
            _s_stage = sanitize_stage(req.get("stage"))
            if not _s_stage:
                outs[i] = {"ok": False, "error": {"code": "BAD_REQUEST",
                                                   "message": "stage 非法"}}
                continue
            req["stage"] = _s_stage
            timeout = float(req.get("timeout") or 60)
            max_timeout = max(max_timeout, timeout)
            max_new = int(req.get("max_new_tokens")
                          or DEFAULT_MAX_NEW.get(req["stage"], _FALLBACK_MAX_NEW))
            max_new = max(1, min(1024, max_new))
            max_new_all = max(max_new_all, max_new)
            temp = float(req.get("temperature") or 0.0)
            key = self._batch_cache_key(req)
            if key and key in self.cache:
                self.cache.move_to_end(key)
                res = dict(self.cache[key])
                res["cached"] = True
                res["ms"] = round((time.time() - t0) * 1000, 1)
                outs[i] = res
                continue
            msgs = self.build_messages(req)
            prompt = self.tok.apply_chat_template(
                msgs, tokenize=False, add_generation_prompt=True)
            ids = self.tok(prompt, return_tensors="pt", truncation=True,
                           max_length=2048)["input_ids"][0]
            pending.append((i, key, ids, req["stage"], temp))
        if pending:
            stage = str(pending[0][3])
            if any(str(x[3]) != stage for x in pending):
                # 不同 stage 的批不支持（避免适配器串台）；逐条串行
                results = []
                for (i, key, ids, st, temp) in pending:
                    out = self.generate(st, ids.unsqueeze(0), max_new_all,
                                        temp, time.time() + max_timeout)
                    results.append((i, key, out, st))
            else:
                out_list = None
                if (2 <= len(pending) <= 4
                        and all(abs(float(x[4])) < 1e-9 for x in pending)):
                    try:
                        out_list = self.generate_batch_graph(
                            stage, [x[2] for x in pending], max_new_all,
                            time.time() + max_timeout)
                    except Exception as _bge:  # noqa: BLE001
                        print("[batch-graph] fallback:", type(_bge).__name__,
                              _bge, flush=True)
                        out_list = None
                if out_list is None:
                    out_list = self.generate_batch(
                        stage, [x[2] for x in pending], max_new_all,
                        float(pending[0][4]), time.time() + max_timeout)
                results = [(pending[j][0], pending[j][1], out_list[j],
                            stage) for j in range(len(pending))]
            for i, key, out, st in results:
                res = self._parse_local_result(st, out, t0)
                outs[i] = res
                if key:
                    self.cache[key] = dict(res)
                    while len(self.cache) > self.cache_max:
                        self.cache.popitem(last=False)
        return {"ok": True, "batch": True, "results": outs,
                "ms": round((time.time() - t0) * 1000, 1)}

    def gpu_mem_mb(self) -> int:
        try:
            return int(torch.cuda.memory_allocated() / 1024 / 1024)
        except Exception:
            return -1

    def _maybe_empty_cache(self) -> None:
        """显存碎片回收：仅在**不忙**且**碎片率高**时释放缓存分配器的空块。

        ★ 为什么需要（实测 2026-10-28）：服务连续跑 7 小时后
          `memory_reserved` 涨到 5818MB（冷启基线 1075MB），推理慢约 10 倍，
          连带把 `test_judge_fastfail` 从 15.5s 拖到 307s 并**判红（假红）**；
          重启服务后显存回到 1561MB、判据立刻恢复 15.5s PASS。
          ⇒ 这不是「跑得慢一点」，是**会让门禁随机假红**的缺陷。

        ★ 为什么不在每个请求后调用：`empty_cache()` 会把缓存块还给驱动，
          下次分配要重新申请，有真实开销。只在碎片超过阈值时回收。

        ★ 为什么只在队列空时调用：有任务排队时回收只会拖慢吞吐，
          而且高负载期间本来就没有「安全空窗」可回收。
        """
        try:
            if not torch.cuda.is_available():
                return
            allocated = int(torch.cuda.memory_allocated())
            reserved = int(torch.cuda.memory_reserved())
            # 碎片判定走 gates.py 的唯一实现（纯函数，可脱 torch 离线测）
            from dgtf_local_llm.gates import should_reclaim as _sr
            if not _sr(allocated, reserved):
                return
            before = reserved // (1024 * 1024)
            torch.cuda.empty_cache()
            after = int(torch.cuda.memory_reserved()) // (1024 * 1024)
            # ★ 本模块没有 logger（全服务用 print+flush）——写 logger.info
            #   会抛 NameError 并被下面的 except 吞掉，结果是「回收发生了但
            #   记账丢了」，静默失明。判据 E2 就是这么抓到的。
            print("[mem] 碎片回收 %dMB → %dMB（allocated=%dMB）"
                  % (before, after, allocated // (1024 * 1024)), flush=True)
            with self._lock:
                self.stats["mem_reclaims"] = int(
                    self.stats.get("mem_reclaims", 0)) + 1
                self.stats["mem_last_reclaim_mb"] = int(before - after)
        except Exception:  # noqa: BLE001
            # 回收失败不影响服务（下次还有机会）
            pass

    def health(self) -> dict:
        return {"ok": self.state == "ready", "status": self.state,
                "model": self.model_path,
                "adapter": (list(self.adapter_names)
                            if self.adapter_names else []),
                "adapters": {s: (s in self.adapter_names) for s in STAGES},
                "adapter_paths": self.adapter_paths,
                "gpu_mem_mb": self.gpu_mem_mb(),
                "queue_depth": self.queue_depth,
                "uptime_sec": round(time.time() - self.started_at, 1),
                "load_sec": self.load_sec,
                "warmup_ms": self.warmup_ms,
                "error": self.error or None}


# ============================================================
# HTTP
# ============================================================
class Handler(BaseHTTPRequestHandler):
    engine: LocalEngine = None  # type: ignore
    server_version = "dgtf-local-llm/1.0"

    def log_message(self, fmt, *args):  # 安静一点
        print(f"[http] {self.address_string()} {fmt % args}", flush=True)

    def _send(self, code: int, body: dict) -> None:
        data = jdump(body)
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path.split("?")[0] == "/metrics":
            h = self.engine.health()
            st = dict(getattr(self.engine, "stats", {}) or {})
            n = max(1, int(st.get("requests_total") or 0))
            _lat = sorted(getattr(self.engine, "_lat_window", []) or [])
            def _pct(q: float) -> float:
                if not _lat:
                    return 0.0
                _i = min(len(_lat) - 1, int(round((len(_lat) - 1) * q)))
                return round(_lat[_i], 1)
            payload = {
                "ok": True,
                "state": h.get("status") or h.get("state") or "ready",
                "model": h.get("model"),
                "adapter_paths": h.get("adapter_paths"),
                "stats": st,
                "avg_ms": round(float(st.get("total_ms") or 0) / n, 1),
                "latency": {"n": len(_lat), "p50": _pct(0.50),
                            "p95": _pct(0.95),
                            "mean": round(sum(_lat) / len(_lat), 1)
                            if _lat else 0.0},
            }
            self._send(200, payload)
            return
        if self.path.split("?")[0] in ("/health", "/healthz"):
            self._send(200, self.engine.health())
        elif self.path.split("?")[0] == "/":
            self._send(200, {"ok": True, "service": "dgtf_local_llm",
                             "endpoints": ["/health", "/generate",
                                           "/generate_batch", "/metrics"]})
        else:
            self._send(404, {"ok": False, "error": {"code": "NOT_FOUND",
                                                    "message": self.path}})

    def do_POST(self):
        _path = self.path.split("?")[0]
        if _path not in ("/generate", "/generate_batch"):
            self._send(404, {"ok": False, "error": {"code": "NOT_FOUND",
                                                    "message": self.path}})
            return
        try:
            n = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(n) if n else b"{}"
            req = json.loads(raw.decode("utf-8"))
        except Exception as e:
            self._send(400, {"ok": False, "error": {
                "code": "BAD_REQUEST", "message": f"JSON 解析失败: {e}"}})
            return
        if _path == "/generate_batch":
            reqs = req.get("requests") if isinstance(req, dict) else None
            if not isinstance(reqs, list) or not reqs:
                self._send(400, {"ok": False, "error": {
                    "code": "BAD_REQUEST", "message": "requests 必须是非空数组"}})
                return
            if self.engine.state != "ready":
                self._send(503, {"ok": False, "error": {
                    "code": "UNAVAILABLE", "message": "模型不可用"}})
                return
            import time as _tb
            _tb0 = _tb.perf_counter()
            _timeout = float(req.get("timeout") or 90)
            _timeout = max(1.0, min(180.0, _timeout))
            try:
                self.engine.stat_begin("batch")
            except Exception:  # noqa: BLE001
                pass
            try:
                res = self.engine.submit_batch(reqs, _timeout + 5.0)
                self._send(200, res)
            except TimeoutError:
                self._send(503, {"ok": False, "error": {
                    "code": "TIMEOUT", "message": "批量生成超时"}})
            except Exception as e:  # noqa: BLE001
                self._send(503, {"ok": False, "error": {
                    "code": "INTERNAL", "message": f"{type(e).__name__}: {e}"}})
            finally:
                try:
                    self.engine.stat_end("batch", _tb0, adapter="", ok=True)
                except Exception:  # noqa: BLE001
                    pass
            return
        # ★ [V2.2.13] stage 白名单放开：引擎经 extra_body 发来的 stage 远多于
        #   LoRA 四件套（decompose_* / probe_* / expand_pair* …）。未知 stage
        #   不是错误 —— resolve_adapter 查不到适配器就回退 base model（本就是
        #   设计意图）。这里只拦「清洗后为空」的非法值。
        #   此前按 STAGES 白名单 400 ⇒ 引擎全部调用 503 重试风暴、
        #   产物走零 LLM 兜底、llm_by_stage 为空。
        if not isinstance(req, dict):
            self._send(400, {"ok": False, "error": {
                "code": "BAD_REQUEST", "message": "请求必须是 JSON 对象"}})
            return
        _stage_s = sanitize_stage(req.get("stage"))
        if not _stage_s:
            self._send(400, {"ok": False, "error": {
                "code": "BAD_REQUEST",
                "message": f"stage 非法（清洗后为空）: {req.get('stage')!r}"}})
            return
        req["stage"] = _stage_s
        if not (req.get("text") or req.get("messages")):
            self._send(400, {"ok": False, "error": {
                "code": "BAD_REQUEST", "message": "需要 text 或 messages"}})
            return
        if self.engine.state == "loading":
            self._send(503, {"ok": False, "error": {
                "code": "UNAVAILABLE", "message": "模型仍在加载，请稍后重试"}})
            return
        if self.engine.state != "ready":
            self._send(503, {"ok": False, "error": {
                "code": "UNAVAILABLE",
                "message": self.engine.error or "模型不可用"}})
            return
        timeout = float(req.get("timeout") or 60)
        timeout = max(1.0, min(120.0, timeout))
        import time as _time
        _t0 = _time.perf_counter()
        _stage = str(req.get("stage") or "")
        # ★ [Round 147c] dual_judge：直接入队（worker 会合批/串行），
        #   仅当队列深度 > 8 时快速 503，避免无限堆积。
        if _stage == "dual_judge":
            try:
                _qd = int(getattr(self.engine, "queue_depth", 0) or 0)
            except Exception:  # noqa: BLE001
                _qd = 0
            if _qd > 8:
                try:
                    with self.engine._stats_lock:
                        self.engine.stats["dual_judge_fastfail"] = int(
                            self.engine.stats.get("dual_judge_fastfail", 0)) + 1
                except Exception:  # noqa: BLE001
                    pass
                self._send(503, {"ok": False, "error": {
                    "code": "BUSY",
                    "message": "dual_judge 队列过深（>8）：回退 llm"}})
                return
        _adapter = ""
        _ok = False
        self.engine.stat_begin(_stage)
        try:
            res = self.engine.submit(req, timeout + 2.0)
            _adapter = str((res or {}).get("adapter") or "")
            _ok = True
            self._send(200, res)
        except TimeoutError:
            # ★ 超时必须能**区分「排队等死」与「生成太慢」**：两者下一步动作
            #   完全相反（前者要限并发/扩容，后者要压 max_new/走 graph）。
            #   实测出现过「客户端等 15.9s、服务端只报 4.0s 生成」⇒ 12s 在排队，
            #   而旧版 503 只说"生成超过 timeout"，会误导人去压生成长度。
            try:
                _qd = int(getattr(self.engine, "queue_depth", 0) or 0)
            except Exception:  # noqa: BLE001
                _qd = -1
            self._send(503, {"ok": False, "error": {
                "code": "TIMEOUT",
                "message": f"生成超过 timeout={timeout}s",
                "queue_depth": _qd,
                "hint": ("队列非空 ⇒ 时间在排队，不是生成慢" if _qd > 0
                         else "队列为空 ⇒ 时间在生成（压 max_new 或走 graph）")}})
        except Exception as e:
            import traceback as _tb_http
            print(_tb_http.format_exc(), flush=True)
            self._send(503, {"ok": False, "error": {
                "code": "INTERNAL", "message": f"{type(e).__name__}: {e}"}})
        finally:
            try:
                self.engine.stat_end(_stage, _t0, adapter=_adapter, ok=_ok)
            except Exception:
                pass


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8772)
    ap.add_argument("--model", default=str(DEFAULT_MODEL))
    # ★ 2026-11-25：默认 fp32（保持 V2.2.15 的实测最优：本卡无 tensor core，
    #   fp16 走仿真核反而慢 2.1x）。1.5B 按 fp32 要 6.0GB 权重装不下，
    #   需要显式 --dtype fp16 才能实测。
    ap.add_argument("--dtype", default="fp32",
                    choices=["fp32", "fp16", "bf16"],
                    help="加载精度；fp32 为本卡实测最优，仅大模型需要降精度")
    args = ap.parse_args()
    # ★ 先在**加载模型之前**确认端口能占住。
    #   实测踩过：一台机器上留着「起来了但没抢到端口 / 模型没加载起来」的
    #   service.py 僵尸进程（内存只有 4MB、不持有 8772），它既不能服务、
    #   也不退出，把「服务到底起来了没有」变成悬案。把端口检查提到最前面，
    #   冲突就是当场一句话说清 + exit 2，而不是留一个半死不活的进程。
    try:
        import socket as _sock
        _probe = _sock.socket(_sock.AF_INET, _sock.SOCK_STREAM)
        # TIME_WAIT 是上一个服务正常退出的残留，不是「已有实例」；
        # 允许 reuse，否则重启会被 10048 卡住。
        _probe.setsockopt(_sock.SOL_SOCKET, _sock.SO_REUSEADDR, 1)
        try:
            _probe.bind((args.host, int(args.port)))
        finally:
            _probe.close()
    except OSError as _e:
        print(f"[serve] 端口 {args.host}:{args.port} 已被占用（{_e}）："
              f"已有实例在服务，或上一份没退干净 —— 本进程不启动。", flush=True)
        return 2
    eng = LocalEngine(args)
    Handler.engine = eng
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    srv.daemon_threads = True
    print(f"[serve] pid={os.getpid()} http://{args.host}:{args.port}  "
          f"model={args.model}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("[serve] bye", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
