#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DGTF v6.4 — 螺旋回归 · 归宗于问版

核心改动（相对 v6.3）：
    原始问题作为锚点，贯穿所有阶段。
    每一层不是"产物迭代"，而是"原始问题 + 产物"的螺旋。
    每一层都问：这一层的探索，对原始问题意味着什么？
    探针从池子生发，但必须指向原始问题。
    all 判据检查：产物是否已经能作为对原始问题的回答。

三阶原型：
    1/ing...0.1.1...10&...0
    0/ing...1.1.1...10&...1
    1/ing...0/ing...1/ing...1...(all)

螺旋：
        原始问题（锚点）
           ↑↓
        0 ←→ ing ←→ 1 ←→ &
           ↓
        回到原始问题
           ↓
        若未答 → 再螺旋一圈（产物入池）
        若已答 → all 收敛为一个确定的 1
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import openai

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False

try:
    import jieba
    HAS_JIEBA = True
except ImportError:
    HAS_JIEBA = False


logger = logging.getLogger("dgtf")


PHILOSOPHY = """
════════════════════════════════════════════════════════════
  道生三阶模型 (DGTF) · v6.4 · 螺旋回归 · 归宗于问
════════════════════════════════════════════════════════════

    1/ing...0.1.1...10&...0
    0/ing...1.1.1...10&...1
    1/ing...0/ing...1/ing...1...(all)

  0 = 虚空/未知/潜能/留白
  1 = 确定/存在/结构/肯定

  螺旋，不是直线。
    每一层都回到原始问题，
    每一层的探索都是为了回答它。

  种子、探针、产物、& 印记、all —— 都归宗于问。
  真正的 all 是：一个确定的 1，
  它能回应你最初问出的那个问题。

  这是一个自然的过程。
  从问出发，经过层层展开，回到问本身。
  但回来的，已经不是出发的那个问，
  而是一个确定的 1。
════════════════════════════════════════════════════════════
"""


def setup_logging(verbose: bool = False):
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    for n in ("httpx", "httpx2", "httpcore", "openai", "urllib3"):
        logging.getLogger(n).setLevel(logging.WARNING)


KINDS = {
    "concept":    "概念",
    "event":      "事件",
    "person":     "人",
    "object":     "物品",
    "startpoint": "新起点",
    "question":   "探针问题",
    "thread":     "悬空线头",
    "meta":       "元反思",
    "other":      "其他",
}

AMP_TYPES = {
    "logical":     "逻辑性",
    "ontological": "存在论",
    "structural":  "结构性",
    "axiological": "价值性",
    "pseudo":      "伪合",
}

_STOPWORDS = set(
    "的了是在和与或及之于以及为此则就也都还但而所以因为如果那么这那这些那些一种一个"
    "进行已经可以通过我们你们他们它们什么怎么如何为何哪些这个那个哪个"
)


def _tokenize(text: str) -> List[str]:
    if not text:
        return []
    text = re.sub(r"[^\u4e00-\u9fa5a-zA-Z0-9]", "", str(text))
    if not text:
        return []
    if HAS_JIEBA:
        return [t for t in jieba.cut(text) if len(t) >= 2 and t not in _STOPWORDS]
    return [text[i:i+2] for i in range(len(text) - 1)]


def _kw(text: str, top_n: int = 8) -> set:
    toks = _tokenize(text)
    if not toks:
        return set()
    from collections import Counter
    return {k for k, _ in Counter(toks).most_common(top_n * 2)}


def _similar(a: str, b: str, threshold: float = 0.75) -> bool:
    ka, kb = _kw(a), _kw(b)
    if not ka or not kb:
        return a.strip() == b.strip()
    return len(ka & kb) / max(len(ka), len(kb)) >= threshold


def resolve_api_key(cfg: dict) -> str:
    env = (os.getenv("DGTF_API_KEY") or os.getenv("OPENAI_API_KEY") or "").strip()
    if env:
        return env
    k = (cfg.get("key") or "").strip()
    if k and k not in {"", "sk-xxx", "your-key", "REPLACE_ME"}:
        logger.warning("配置含明文 API Key，请改用 DGTF_API_KEY。")
        return k
    raise RuntimeError("未找到 API 密钥。")


def input_with_timeout(prompt: str = "", timeout: float = 10.0) -> Optional[str]:
    try:
        import msvcrt
    except ImportError:
        try:
            return input(prompt)
        except (EOFError, KeyboardInterrupt):
            return None
    chars: List[str] = []
    start = time.time()
    last = None

    def redraw(rem):
        sys.stdout.write(f"\r{prompt}[{rem:>2d}s] {''.join(chars)}" + " " * 50)
        sys.stdout.flush()

    while True:
        rem = timeout - (time.time() - start)
        if rem <= 0:
            sys.stdout.write(f"\r{prompt}[超时，自动继续]" + " " * 40 + "\n")
            sys.stdout.flush()
            return None
        ri = int(rem) + 1
        if ri != last:
            redraw(ri)
            last = ri
        if msvcrt.kbhit():
            ch = msvcrt.getwch()
            if ch == "\x03":
                raise KeyboardInterrupt
            if ch == "\r":
                sys.stdout.write("\n")
                sys.stdout.flush()
                return "".join(chars)
            if ch == "\x08":
                if chars:
                    chars.pop()
                    redraw(ri)
            elif ch in ("\x00", "\xe0"):
                msvcrt.getwch()
            else:
                chars.append(ch)
                sys.stdout.write(ch)
                sys.stdout.flush()
        time.sleep(0.05)


DEFAULT_CONFIG = {
    "api": {
        "key": "",
        "base_url": os.getenv("DGTF_BASE_URL", "https://api.deepseek.com/v1"),
        "default_model": os.getenv("DGTF_MODEL", "deepseek-chat"),
        "reasoner_model": os.getenv("DGTF_REASONER_MODEL", "deepseek-reasoner"),
        "timeout": 180,
        "max_retries": 3,
        "retry_backoff": 1.8,
    },
    "interaction": {
        "enabled": True,
        "input_timeout": 10,
        "show_philosophy": True,
        "ask_origin": True,
    },
    "modes": {
        "instant":   {"label": "一念", "description": "1层",   "soft_max": 1,  "hard_max": 1},
        "flow":      {"label": "流转", "description": "3层",   "soft_max": 3,  "hard_max": 5},
        "deep":      {"label": "深潜", "description": "7层",   "soft_max": 7,  "hard_max": 10},
        "boundless": {"label": "无涯", "description": "至 all 或 12 层", "soft_max": 12, "hard_max": 12},
        "custom":    {"label": "自定义", "description": "逐项配置", "soft_max": 3, "hard_max": 6},
    },
    "pool": {
        "retrieve_top_k": 15,
        "compress_threshold": 0.75,
        "compress_every_n": 1,
        "growth_epsilon": 5,
        "saturation_streak": 2,
    },
    "phases": {
        "expand_zero": {"model": "deepseek-chat", "temperature": 1.3, "max_tokens": 1800},
        "expand_one":  {"model": "deepseek-chat", "temperature": 0.9, "max_tokens": 1800},
        "ing":         {"model": "deepseek-reasoner", "max_tokens": 5000},
        "ing_retry":   {"model": "deepseek-reasoner", "max_tokens": 4000},
        "he":          {"model": "deepseek-chat", "temperature": 0.4, "max_tokens": 3500},
        "probe":       {"model": "deepseek-chat", "temperature": 0.6, "max_tokens": 2500},
        "check_all":   {"model": "deepseek-chat", "temperature": 0.2, "max_tokens": 2000},
    },
    "output": {
        "save_dir": "outputs",
        "verbose": True,
        "export_json": True,
    },
}


class Interaction:
    @staticmethod
    def ask_mode(engine) -> dict:
        modes = engine.config["modes"]
        timeout = engine.config["interaction"].get("input_timeout", 10)
        print("\n" + "=" * 64)
        print("  选择节奏")
        print("=" * 64)
        order = ["instant", "flow", "deep", "boundless", "custom"]
        for i, k in enumerate(order, 1):
            m = modes[k]
            marker = " ← 默认" if k == "flow" else ""
            print(f"  [{i}] {m['label']}：{m['description']}{marker}")
        print("=" * 64)
        try:
            raw = input_with_timeout("请选择 [1-5，回车=2]> ", timeout=timeout)
        except (EOFError, KeyboardInterrupt):
            raw = None
        choice = (raw.strip() if raw else "2") or "2"
        if choice not in [str(i) for i in range(1, 6)]:
            choice = "2"
        k = order[int(choice) - 1]
        cfg = dict(modes[k])
        if k == "custom":
            cfg = Interaction.ask_custom(engine, cfg)
        print(f"\n✓ 已选：{cfg['label']} | 软 {cfg['soft_max']} | 硬 {cfg['hard_max']}")
        return cfg

    @staticmethod
    def ask_custom(engine, base: dict) -> dict:
        cfg = dict(base)
        try:
            v = input(f"软上限 [默认 {cfg['soft_max']}]> ").strip()
            if v:
                cfg["soft_max"] = max(1, int(v))
        except (ValueError, EOFError):
            pass
        try:
            v = input(f"硬上限 [默认 {cfg['hard_max']}]> ").strip()
            if v:
                cfg["hard_max"] = max(cfg["soft_max"], int(v))
        except (ValueError, EOFError):
            pass
        return cfg

    @staticmethod
    def ask_origin() -> str:
        timeout = 10
        print("\n" + "=" * 64)
        print("  选择起点")
        print("=" * 64)
        print("  [1] 从 0 起（阴 · 潜能）")
        print("  [2] 从 1 起（阳 · 结构）")
        print("  [3] 从 all 起（全息 · 一切已在）")
        print("  [4] 随机")
        print("=" * 64)
        try:
            raw = input_with_timeout("请选择 [1-4，回车=1]> ", timeout=timeout)
        except (EOFError, KeyboardInterrupt):
            raw = None
        c = (raw.strip() if raw else "1") or "1"
        if c == "2":
            return "one"
        if c == "3":
            return "all"
        if c == "4":
            import random
            return random.choice(["zero", "one"])
        return "zero"

    @staticmethod
    def ask_stop_or_continue(layer, pool_z, pool_o, amp_count, thread_count,
                              last_product, timeout=10.0) -> str:
        print("\n" + "-" * 64)
        print(f"  第 {layer} 层 | 池: 0有{pool_z} 1有{pool_o} | &{amp_count} | 线头{thread_count}")
        print(f"  上一层产物：[{last_product.get('type','?')}] {last_product.get('desc','')[:50]}")
        print(f"  {timeout:.0f}秒后 .. 自动探针，进入下一层。可输入：")
        print(f"    [回车] 继续  [stop] 安住")
        print("-" * 64)
        try:
            cmd = input_with_timeout("> ", timeout=timeout)
        except (EOFError, KeyboardInterrupt):
            return "continue"
        if cmd is None:
            return "continue"
        if cmd.strip().lower() in ("stop", "q", "quit", "安住", "停"):
            return "stop"
        return "continue"


class DGTFEngine:
    def __init__(self, config_path: str = "dgtf_config.yaml"):
        self.config = self._load_config(config_path)
        api_cfg = self.config["api"]
        try:
            key = resolve_api_key(api_cfg)
        except RuntimeError as e:
            print(f"❌ {e}")
            sys.exit(1)
        self.client = openai.OpenAI(
            api_key=key,
            base_url=api_cfg["base_url"],
            timeout=api_cfg.get("timeout", 180),
        )
        self.default_model = api_cfg.get("default_model", "deepseek-chat")
        self.reasoner_model = api_cfg.get("reasoner_model", "deepseek-reasoner")
        self.max_retries = int(api_cfg.get("max_retries", 3))
        self.retry_backoff = float(api_cfg.get("retry_backoff", 1.8))
        self.mode_cfg: Optional[dict] = None
        self.total_tokens = 0
        self.total_calls = 0

    def _load_config(self, path: str) -> dict:
        merged = json.loads(json.dumps(DEFAULT_CONFIG))
        if not HAS_YAML:
            return merged
        p = Path(path)
        if not p.exists():
            return merged
        with open(p, "r", encoding="utf-8") as f:
            user_cfg = yaml.safe_load(f) or {}
        for sec, val in user_cfg.items():
            if isinstance(val, dict) and sec in merged:
                merged[sec].update(val)
            else:
                merged[sec] = val
        return merged

    @staticmethod
    def _is_reasoner(name: str) -> bool:
        if not name:
            return False
        m = name.lower()
        return "reasoner" in m or "-r1" in m or "reasoning" in m

    def _call(self, system: str, user: str, temperature: float,
              max_tokens: int, json_mode: bool = False,
              model: Optional[str] = None) -> str:
        model = model or self.default_model
        is_r = self._is_reasoner(model)
        kwargs: Dict[str, Any] = dict(
            model=model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            max_tokens=max_tokens,
        )
        if is_r:
            pass
        else:
            kwargs["temperature"] = temperature
            if json_mode:
                kwargs["response_format"] = {"type": "json_object"}
        if json_mode:
            system += "\n\n【重要】只输出一个合法 JSON 对象，不要任何其他文字。"
            kwargs["messages"][0]["content"] = system
        if is_r:
            kwargs["max_tokens"] = max(max_tokens, 4000)

        last_err: Optional[Exception] = None
        for attempt in range(1, self.max_retries + 1):
            try:
                resp = self.client.chat.completions.create(**kwargs)
                msg = resp.choices[0].message
                content = msg.content or ""
                usage = getattr(resp, "usage", None)
                if usage:
                    self.total_tokens += getattr(usage, "total_tokens", 0) or 0
                self.total_calls += 1
                if not content.strip():
                    if attempt < self.max_retries:
                        logger.warning("空 content，重试 %d/%d", attempt, self.max_retries)
                        time.sleep(self.retry_backoff ** attempt)
                        continue
                    logger.error("连续 %d 次空 content", self.max_retries)
                    return ""
                return content
            except Exception as e:
                last_err = e
                wait = self.retry_backoff ** attempt
                logger.warning("调用失败（%d/%d）：%s", attempt, self.max_retries, e)
                if attempt < self.max_retries:
                    time.sleep(wait)
        raise RuntimeError(f"LLM 连续失败 {self.max_retries} 次：{last_err}")

    @staticmethod
    def _parse_json_safe(raw: str) -> Optional[dict]:
        if not raw:
            return None
        raw = raw.strip()
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            pass
        s = raw.find("{")
        e = raw.rfind("}")
        if s != -1 and e != -1 and e > s:
            chunk = raw[s:e + 1]
            try:
                return json.loads(chunk)
            except json.JSONDecodeError:
                pass
            try:
                fixed = re.sub(r",\s*([}\]])", r"\1", chunk)
                return json.loads(fixed)
            except Exception:
                return None
        return None

    # ========================================================
    # 池子检索与压缩（同 v6.3）
    # ========================================================
    def _retrieve_relevant(self, pool: dict, seed_text: str, k: int) -> Dict[str, list]:
        seed_kw = _kw(seed_text, top_n=12)
        if not seed_kw:
            return {
                "zeros": pool["zeros"][-k:],
                "ones": pool["ones"][-k:],
                "amp": pool["amp"][-k:],
                "threads": pool["threads"][-k:],
            }

        def score(item):
            desc = item.get("desc", "") if isinstance(item, dict) else str(item)
            ikw = _kw(desc, top_n=8)
            if not ikw:
                return 0.0
            return len(ikw & seed_kw) / max(len(ikw), 1)

        def topk(items, k):
            if len(items) <= k:
                return items
            scored = [(score(x), i, x) for i, x in enumerate(items)]
            scored.sort(key=lambda t: (-t[0], -t[1]))
            return [x for _, _, x in scored[:k]]

        return {
            "zeros": topk(pool["zeros"], k),
            "ones": topk(pool["ones"], k),
            "amp": topk(pool["amp"], k),
            "threads": topk(pool["threads"], k),
        }

    def _compress_pool(self, pool: dict) -> Dict[str, int]:
        threshold = self.config["pool"].get("compress_threshold", 0.75)
        stats = {}

        def compress(items: List[dict], name: str) -> Tuple[List[dict], int]:
            if len(items) <= 1:
                return items, 0
            kept: List[dict] = []
            merged = 0
            for item in items:
                desc = item.get("desc", "") if isinstance(item, dict) else str(item)
                dup = False
                for existing in kept:
                    edesc = existing.get("desc", "") if isinstance(existing, dict) else str(existing)
                    if _similar(desc, edesc, threshold):
                        dup = True
                        break
                if dup:
                    merged += 1
                else:
                    kept.append(item)
            stats[name] = merged
            return kept, merged

        pool["zeros"], _ = compress(pool["zeros"], "zeros")
        pool["ones"], _ = compress(pool["ones"], "ones")
        pool["threads"], _ = compress(pool["threads"], "threads")
        pool["amp"], _ = compress(pool["amp"], "amp")
        return stats

    def _pool_health(self, pool: dict) -> dict:
        return {
            "zeros": len(pool["zeros"]),
            "ones": len(pool["ones"]),
            "amp": len(pool["amp"]),
            "threads": len(pool["threads"]),
            "total": len(pool["zeros"]) + len(pool["ones"]),
        }

    @staticmethod
    def _is_dup(new: dict, existing: List[dict]) -> bool:
        nd = new.get("desc", "")
        if not nd:
            return True
        for e in existing:
            ed = e.get("desc", "") if isinstance(e, dict) else str(e)
            if nd == ed or nd in ed or ed in nd:
                return True
            if _similar(nd, ed, 0.75):
                return True
        return False

    def _merge_into_pool(self, pool: dict, items: List[dict],
                          target: str, source: str, layer: int) -> int:
        added = 0
        for item in items:
            if isinstance(item, str):
                item = {"desc": item, "kind": "concept"}
            if not isinstance(item, dict):
                continue
            desc = str(item.get("desc", "")).strip()
            if not desc or len(desc) > 200:
                continue
            if desc.count("?") > 2 or desc.count("...") > 1:
                continue
            kind = str(item.get("kind", "concept")).lower()
            if kind not in KINDS:
                kind = "concept"
            n = {"desc": desc, "kind": kind, "source": source, "layer": layer}
            if self._is_dup(n, pool[target]):
                continue
            pool[target].append(n)
            added += 1
        return added

    # ========================================================
    # ★ 相 1：展开（带原始问题锚点）
    # ========================================================
    def _expand_zeros(self, original_question: str, seed_text: str,
                       relevant: dict) -> str:
        cfg = self.config["phases"]["expand_zero"]
        model = cfg.get("model") or self.default_model

        parts = [
            f"【原始问题（锚点）】\n{original_question}",
            f"【本层种子】\n{seed_text}",
        ]
        if relevant["zeros"]:
            parts.append("【相关的 0（阴）】")
            for z in relevant["zeros"]:
                k = KINDS.get(z.get("kind", "concept"), "概念")
                parts.append(f"- [{k}] {z.get('desc', '')}")
        if relevant["ones"]:
            parts.append("【相关的 1（阳）】")
            for o in relevant["ones"]:
                k = KINDS.get(o.get("kind", "concept"), "概念")
                parts.append(f"- [{k}] {o.get('desc', '')}")
        if relevant["amp"]:
            parts.append("【相关的 & 印记】")
            for a in relevant["amp"][:8]:
                parts.append(f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}")

        system = (
            "你是【0 · 阴】的展开者。\n"
            "0 = 虚空、未知、潜能、留白、未定型。\n"
            "\n"
            "【螺旋原则】\n"
            "你正在为回答【原始问题】而展开。\n"
            "本层种子是通向原始问题的一个中间站点。\n"
            "所有展开的 0，最终都必须能回到原始问题——\n"
            "它们或是原始问题的某个未定侧面，\n"
            "或是通向原始问题回答的一段路径。\n"
            "\n"
            "从种子出发，展开当前的 0。\n"
            "不设边界，但要求每个 0 都清晰可读、有具体内容。\n"
            "\n"
            "【重要】0 可以是：\n"
            "  概念 / 事件 / 人 / 物品 / 新起点 / 悬空线头 / 探针问题 / 任何未定之物\n"
            "\n"
            "输出格式：`- [kind] 描述`，每行一条\n"
            "  kind 从：concept/event/person/object/startpoint/question/thread/other\n"
            "  描述 20-80 字，必须语义完整\n"
            "\n"
            "【质量规则】\n"
            "- 提 5-10 条\n"
            "- 每条都要和【原始问题】有可追溯的关联\n"
            "- 与已知 0 重复的跳过\n"
            "- 禁止乱码、无意义符号\n"
        )
        return self._call(system, "\n\n".join(parts),
                          cfg["temperature"], cfg["max_tokens"], model=model)

    def _expand_ones(self, original_question: str, seed_text: str,
                      relevant: dict) -> str:
        cfg = self.config["phases"]["expand_one"]
        model = cfg.get("model") or self.default_model

        parts = [
            f"【原始问题（锚点）】\n{original_question}",
            f"【本层种子】\n{seed_text}",
        ]
        if relevant["zeros"]:
            parts.append("【相关的 0（阴）】")
            for z in relevant["zeros"]:
                k = KINDS.get(z.get("kind", "concept"), "概念")
                parts.append(f"- [{k}] {z.get('desc', '')}")
        if relevant["ones"]:
            parts.append("【相关的 1（阳）】")
            for o in relevant["ones"]:
                k = KINDS.get(o.get("kind", "concept"), "概念")
                parts.append(f"- [{k}] {o.get('desc', '')}")
        if relevant["amp"]:
            parts.append("【相关的 & 印记】")
            for a in relevant["amp"][:8]:
                parts.append(f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}")

        system = (
            "你是【1 · 阳】的展开者。\n"
            "1 = 确定、存在、结构、肯定、已显形。\n"
            "\n"
            "【螺旋原则】\n"
            "你正在为回答【原始问题】而展开。\n"
            "所有展开的 1，最终都必须能回到原始问题——\n"
            "它们或是原始问题的某个已确定的侧面，\n"
            "或是通向原始问题回答的一段路径。\n"
            "\n"
            "从种子出发，展开当前的 1。\n"
            "不设边界，但要求每个 1 都清晰可读、有具体内容。\n"
            "\n"
            "输出格式：`- [kind] 描述`，每行一条\n"
            "  kind 从：concept/event/person/object/startpoint/question/thread/other\n"
            "  描述 20-80 字，必须语义完整\n"
            "\n"
            "【质量规则】\n"
            "- 提 5-10 条\n"
            "- 每条都要和【原始问题】有可追溯的关联\n"
            "- 与已知 1 重复的跳过\n"
            "- 禁止乱码、无意义符号\n"
        )
        return self._call(system, "\n\n".join(parts),
                          cfg["temperature"], cfg["max_tokens"], model=model)

    @staticmethod
    def _extract_items(text: str) -> List[dict]:
        if not text:
            return []
        items = []
        for line in text.splitlines():
            line = line.strip()
            m = re.match(r"^[-•·]\s*(?:\[(\w+)\]\s*)?(.+)$", line)
            if not m:
                continue
            kind = (m.group(1) or "concept").lower()
            desc = m.group(2).strip()
            desc = re.sub(r"[。；;]+$", "", desc).strip()
            if not desc or len(desc) < 5 or len(desc) > 200:
                continue
            if desc.count("?") > 2 or desc.count("...") > 1:
                continue
            if kind not in KINDS:
                kind = "concept"
            items.append({"desc": desc, "kind": kind})
        return items

    # ========================================================
    # ★ 相 2：修行 ing（第五步必须回到原始问题）
    # ========================================================
    def _phase_ing(self, original_question: str, seed_text: str,
                    relevant: dict, full_pool: dict,
                    short: bool = False) -> str:
        cfg = self.config["phases"]["ing"]
        model = cfg.get("model") or self.default_model

        z_list = relevant["zeros"] if not short else full_pool["zeros"][-8:]
        o_list = relevant["ones"] if not short else full_pool["ones"][-8:]

        zeros_text = "\n".join(
            f"- [{KINDS.get(z.get('kind','concept'),'?')}] {z.get('desc','')}"
            for z in z_list
        ) or "（无）"
        ones_text = "\n".join(
            f"- [{KINDS.get(o.get('kind','concept'),'?')}] {o.get('desc','')}"
            for o in o_list
        ) or "（无）"

        parts = [
            f"【原始问题（锚点）】\n{original_question}",
            f"【本层种子】\n{seed_text}",
            f"【0 · 阴 · 相关片段】\n{zeros_text}",
            f"【1 · 阳 · 相关片段】\n{ones_text}",
        ]
        if relevant["amp"] and not short:
            amp_text = "\n".join(
                f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}"
                for a in relevant["amp"][:8]
            )
            parts.append(f"【& 印记】\n{amp_text}")

        system = (
            "你处于【ing · 修行对撞】。\n"
            "ing 是修行进行态——顿悟发生处。\n"
            "\n"
            "【螺旋原则】\n"
            "你正在为回答【原始问题】而对撞。\n"
            "所有对撞的产物，最终都必须能回到原始问题。\n"
            "\n"
            "按六步展开：\n"
            "一、让 0 和 1 各把话说完：在哪里交错，在哪里错过。\n"
            "二、各推到极端：纯 0 走向哪里？纯 1 走向哪里？\n"
            "三、找反转点：什么条件下 0 转 1，1 转 0？\n"
            "四、让对撞生成新东西：不是折中，是生成。\n"
            "五、标出撞不动的地方：用 '&' 显式标记。\n"
            "    用 '...' 标记可继续的方向。用 '/' 标记正在进入的转化。\n"
            "六、回到原始问题：\n"
            "    这一步的对撞，对【原始问题】意味着什么？\n"
            "    答：它推进了原始问题的哪一部分？\n"
            "    或者：它揭示出原始问题的哪一层还未被打开？\n"
            "    这一句必须与原始问题直接相关。\n"
            "\n"
            "【重要】必须输出完整的六步，不要中途停止。\n"
            "语气：像修行者，不煽情、不客服、不故作高深。\n"
        )
        return self._call(system, "\n\n".join(parts), 0.7,
                          cfg["max_tokens"], model=model)

    # ========================================================
    # ★ 相 3：融合 &（产物必须指向原始问题）
    # ========================================================
    def _phase_he(self, original_question: str, seed_text: str,
                   ring: str, relevant: dict) -> dict:
        cfg = self.config["phases"]["he"]
        model = cfg.get("model") or self.default_model

        existing_amp = "\n".join(
            f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}"
            for a in relevant["amp"][:10]
        ) or "（无）"

        parts = [
            f"【原始问题（锚点）】\n{original_question}",
            f"【本层种子】\n{seed_text}",
            f"【ing · 修行对撞的输出】\n{ring}",
            f"【已存在的 & 印记】\n{existing_amp}",
        ]

        system = (
            "你处于【& · 阴阳结合】。\n"
            "\n"
            "【螺旋原则】\n"
            "你正在为回答【原始问题】而融合。\n"
            "融合出的产物必须能回到原始问题——\n"
            "它必须是通向原始问题回答的一块砖。\n"
            "\n"
            "从 ing 的对撞余烬里，融合出**一个**新产物。\n"
            "它只能是一个：新的 1（阳）或新的 0（阴）。\n"
            "它必须明确它是对【原始问题】的什么侧面的回答。\n"
            "\n"
            "严格 JSON：\n"
            "{\n"
            '  "type": "0" 或 "1",\n'
            '  "desc": "融合产物，50字内，完整",\n'
            '  "reason": "为什么是 0 或 1，60字内",\n'
            '  "link_to_question": "此产物如何指向原始问题？40字内",\n'
            '  "amp": [{"type": "ontological", "desc": "..."}],\n'
            '  "threads": [{"desc": "...", "kind": "concept", "polarity": "0", "why": "..."}],\n'
            '  "meta": ["..."]\n'
            "}\n"
            "\n"
            "【重要】\n"
            "- type 只能是 '0' 或 '1'\n"
            "- link_to_question 必须写出此产物与原始问题的关系\n"
            "- 若本层确实未融合出东西：type='0'，desc='未定'，link_to_question 说明为何未定\n"
            "- 不要输出乱码或碎片\n"
        )
        try:
            raw = self._call(system, "\n\n".join(parts),
                              cfg["temperature"], cfg["max_tokens"],
                              json_mode=True, model=model)
        except Exception as e:
            logger.error("& 调用失败: %s", e)
            return {"type": "0", "desc": "未定", "reason": "& 调用失败",
                    "link_to_question": "",
                    "amp": [], "threads": [], "meta": [], "_failed": True}

        data = self._parse_json_safe(raw)
        if not isinstance(data, dict):
            return {"type": "0", "desc": "未定", "reason": "JSON 解析失败",
                    "link_to_question": "",
                    "amp": [], "threads": [], "meta": [], "_failed": True}

        t = str(data.get("type", "0")).strip()
        if t not in ("0", "1"):
            t = "0"
        data["type"] = t
        data.setdefault("desc", "未定")
        data.setdefault("reason", "")
        data.setdefault("link_to_question", "")
        data.setdefault("amp", [])
        data.setdefault("threads", [])
        data.setdefault("meta", [])
        return data

    # ========================================================
    # 相 4：回流（带 link_to_question）
    # ========================================================
    def _recycle(self, pool: dict, product: dict, layer: int) -> dict:
        stats = {"fusion_added": 0, "amp_added": 0,
                 "threads_to_0": 0, "threads_to_1": 0, "threads_stay": 0}

        ptype = product.get("type", "0")
        pdesc = str(product.get("desc", "")).strip()
        link = str(product.get("link_to_question", "")).strip()
        if pdesc and pdesc != "未定" and len(pdesc) >= 5:
            # 把 link_to_question 编码进产物描述，供下一层使用
            full_desc = pdesc
            if link:
                full_desc = f"{pdesc}【归问：{link}】"
            item = {"desc": full_desc, "kind": "startpoint",
                    "source": "fusion", "layer": layer,
                    "link": link}
            target = "ones" if ptype == "1" else "zeros"
            if not self._is_dup(item, pool[target]):
                pool[target].append(item)
                stats["fusion_added"] = 1

        for a in product.get("amp", []):
            adesc = str(a.get("desc", "")).strip()
            if not adesc or len(adesc) < 5:
                continue
            atype = str(a.get("type", "ontological")).lower()
            if atype not in AMP_TYPES:
                atype = "ontological"
            if any(_similar(adesc, x.get("desc", ""), 0.8) for x in pool["amp"]):
                continue
            pool["amp"].append({"type": atype, "desc": adesc, "layer": layer})
            stats["amp_added"] += 1
            o_item = {"desc": adesc, "kind": "concept",
                      "source": "amp", "layer": layer}
            if not self._is_dup(o_item, pool["ones"]):
                pool["ones"].append(o_item)

        for t in product.get("threads", []):
            if not isinstance(t, dict):
                continue
            tdesc = str(t.get("desc", "")).strip()
            if not tdesc or len(tdesc) < 5:
                continue
            tkind = str(t.get("kind", "concept")).lower()
            if tkind not in KINDS:
                tkind = "concept"
            tpol = str(t.get("polarity", "both")).lower()
            twhy = str(t.get("why", "")).strip()

            if any(_similar(tdesc, x.get("desc", ""), 0.8) for x in pool["threads"]):
                continue

            item = {"desc": tdesc, "kind": tkind, "polarity": tpol,
                    "why": twhy, "layer": layer}

            if tpol == "0":
                z_item = {"desc": tdesc, "kind": tkind,
                          "source": "thread", "layer": layer}
                if not self._is_dup(z_item, pool["zeros"]):
                    pool["zeros"].append(z_item)
                    stats["threads_to_0"] += 1
                pool["threads"].append(item)
            elif tpol == "1":
                o_item = {"desc": tdesc, "kind": tkind,
                          "source": "thread", "layer": layer}
                if not self._is_dup(o_item, pool["ones"]):
                    pool["ones"].append(o_item)
                    stats["threads_to_1"] += 1
                pool["threads"].append(item)
            else:
                pool["threads"].append(item)
                stats["threads_stay"] += 1

        for m in product.get("meta", []):
            m = str(m).strip()
            if m and m not in pool["meta"]:
                pool["meta"].append(m)

        return stats

    # ========================================================
    # ★ 相 5：探针（必须指向原始问题）
    # ========================================================
    def _phase_probe(self, original_question: str, seed_text: str,
                      relevant: dict, last_product: dict) -> dict:
        cfg = self.config["phases"]["probe"]
        model = cfg.get("model") or self.default_model

        zeros_text = "\n".join(
            f"- [{KINDS.get(z.get('kind','concept'),'?')}] {z.get('desc','')}"
            for z in relevant["zeros"][:10]
        ) or "（无）"
        ones_text = "\n".join(
            f"- [{KINDS.get(o.get('kind','concept'),'?')}] {o.get('desc','')}"
            for o in relevant["ones"][:10]
        ) or "（无）"
        amp_text = "\n".join(
            f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}"
            for a in relevant["amp"][:6]
        ) or "（无）"
        both_threads = [t for t in relevant["threads"] if t.get("polarity") == "both"]
        threads_text = "\n".join(
            f"- {t.get('desc','')}" for t in both_threads[:6]
        ) or "（无）"

        parts = [
            f"【原始问题（锚点 · 必须回归）】\n{original_question}",
            f"【本层种子】\n{seed_text}",
            f"【上一层融合产物】\n类型: {last_product.get('type','?')}\n"
            f"描述: {last_product.get('desc','')}\n"
            f"归问: {last_product.get('link_to_question','')}",
            f"【相关 0 池】\n{zeros_text}",
            f"【相关 1 池】\n{ones_text}",
            f"【相关 & 印记】\n{amp_text}",
            f"【暂未定极性的线头】\n{threads_text}",
        ]

        system = (
            "你是【探针 · 自问】阶段。\n"
            "\n"
            "【螺旋原则 · 最重要】\n"
            "你正在为回答【原始问题】而生发探针。\n"
            "探针从池子生发，但**必须指向原始问题**。\n"
            "如果某个探针不能回到原始问题，就不要提。\n"
            "\n"
            "【核心要求】\n"
            "1. 探针必须推进，不能重复上一层已经讨论过的内容\n"
            "2. 探针必须能把探索带回原始问题\n"
            "3. 探针是最能推进原始问题回答的那个方向\n"
            "\n"
            "生成 1-3 个探针。每个给出：\n"
            "  - desc: 探针的问题（40字内，完整句子）\n"
            "  - kind: question（固定）\n"
            "  - polarity: '0' 或 '1'\n"
            "  - why: 为何从池子生发此探针（40字内）\n"
            "  - link: 此探针如何指向原始问题？（40字内，必填）\n"
            "\n"
            "严格 JSON：\n"
            '{"probes": [{"desc": "...", "kind": "question", '
            '"polarity": "0", "why": "...", "link": "..."}]}\n'
        )
        try:
            raw = self._call(system, "\n\n".join(parts),
                              cfg["temperature"], cfg["max_tokens"],
                              json_mode=True, model=model)
        except Exception as e:
            logger.error("探针调用失败: %s", e)
            return {"probes": [], "_failed": True}

        data = self._parse_json_safe(raw)
        if not isinstance(data, dict):
            return {"probes": [], "_failed": True}

        probes = data.get("probes", [])
        if not isinstance(probes, list):
            probes = []

        normalized = []
        for p in probes:
            if not isinstance(p, dict):
                continue
            desc = str(p.get("desc", "")).strip()
            if not desc or len(desc) < 5 or len(desc) > 120:
                continue
            pol = str(p.get("polarity", "0")).lower()
            if pol not in ("0", "1"):
                pol = "0"
            link = str(p.get("link", "")).strip()
            normalized.append({
                "desc": desc,
                "kind": "question",
                "polarity": pol,
                "why": str(p.get("why", "")).strip(),
                "link": link,
            })
        return {"probes": normalized}

    # ========================================================
    # ★ 相 6：all 判据（核心：产物是否回答了原始问题）
    # ========================================================
    def _quantitative_all_check(self, pool: dict, growth_history: List[dict],
                                  product_chain: List[dict]) -> Tuple[bool, str]:
        eps = self.config["pool"].get("growth_epsilon", 5)

        if len(growth_history) >= 2:
            last_growth = growth_history[-1].get("total", 0)
            if last_growth > eps:
                return False, f"池子仍在增长（+{last_growth}），未饱和"
        else:
            return False, "尚在早期层，未观察饱和"

        if len(product_chain) >= 3:
            recent_types = [p.get("type") for p in product_chain[-3:]]
            if len(set(recent_types)) > 1:
                return False, f"产物类型仍在 0/1 间摆动（{recent_types}）"

        both = [t for t in pool["threads"] if t.get("polarity") == "both"]
        if len(both) > 5:
            return False, f"暂未定极性线头仍多（{len(both)}）"

        if len(pool["amp"]) < 3:
            return False, f"& 印记太少（{len(pool['amp'])}），未成形"

        return True, "量化条件通过"

    def _check_all(self, original_question: str, seed_text: str,
                    product: dict, pool: dict, prev_products: List[dict],
                    growth_history: List[dict]) -> dict:
        passed, why_q = self._quantitative_all_check(pool, growth_history, prev_products)
        if not passed:
            return {"is_all": False, "confidence": 0.0,
                    "why": f"量化前置未通过：{why_q}",
                    "answer_quality": 0.0}

        cfg = self.config["phases"]["check_all"]
        model = cfg.get("model") or self.default_model

        recent = []
        for p in prev_products[-3:]:
            link = p.get("link_to_question", "")
            recent.append(f"- [{p.get('type','?')}] {p.get('desc','')}【归问：{link}】")
        recent_text = "\n".join(recent)

        parts = [
            f"【原始问题（必须回答）】\n{original_question}",
            f"【本层融合产物】\n类型: {product.get('type','?')}\n"
            f"描述: {product.get('desc','')}\n"
            f"理由: {product.get('reason','')}\n"
            f"归问: {product.get('link_to_question','')}",
            f"【最近几层产物（带归问链接）】\n{recent_text}",
            f"【0 池】{len(pool['zeros'])} | 【1 池】{len(pool['ones'])}",
            f"【& 印记】{len(pool['amp'])} 条",
            f"量化条件：{why_q}",
        ]

        system = (
            "你是 all 判据的观察者。\n"
            "\n"
            "【核心】\n"
            "all 就是：一个确定的 1，它**能作为对原始问题的回答**。\n"
            "不是任何封闭的产物，是能回应原始问题的那个产物。\n"
            "\n"
            "问自己：\n"
            "1. 本层产物（以及最近几层产物的链条）是否已经构成对原始问题的回答？\n"
            "2. 若是，它是一个 1（确定的、可接受的回答）吗？\n"
            "3. 若不是，还差什么？\n"
            "\n"
            "严格 JSON：\n"
            "{\n"
            '  "is_all": true/false,\n'
            '  "confidence": 0.0-1.0,\n'
            '  "answer_quality": 0.0-1.0（产物作为原始问题回答的质量）,\n'
            '  "why": "80字内"\n'
            "}\n"
            "\n"
            "若 confidence < 0.75 或 answer_quality < 0.7 视为 false。\n"
        )
        try:
            raw = self._call(system, "\n\n".join(parts),
                              cfg["temperature"], cfg["max_tokens"],
                              json_mode=True, model=model)
        except Exception as e:
            logger.error("all 判据失败: %s", e)
            return {"is_all": False, "confidence": 0.0,
                    "why": "判据调用失败", "answer_quality": 0.0}

        data = self._parse_json_safe(raw)
        if not isinstance(data, dict):
            return {"is_all": False, "confidence": 0.0,
                    "why": "JSON 解析失败", "answer_quality": 0.0}

        is_all = bool(data.get("is_all", False))
        conf = float(data.get("confidence", 0.0))
        aq = float(data.get("answer_quality", 0.0))
        if conf < 0.75 or aq < 0.7:
            is_all = False
        return {
            "is_all": is_all,
            "confidence": conf,
            "answer_quality": aq,
            "why": str(data.get("why", ""))[:200],
        }

    # ========================================================
    # ★ (all) 全景（直接回答原始问题）
    # ========================================================
    def _render_all_view(self, question, layers_data, pool, stop_reason) -> str:
        products_text = []
        for ld in layers_data:
            n = ld["layer"]
            p = ld.get("product", {})
            link = p.get("link_to_question", "")
            products_text.append(
                f"第 {n} 层 · [{p.get('type','?')}] {p.get('desc','')}"
                + (f"【归问：{link}】" if link else "")
            )

        amp_text = "\n".join(
            f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}"
            for a in pool["amp"][-15:]
        ) or "（无 & 印记）"

        both_threads = [t for t in pool["threads"] if t.get("polarity") == "both"]
        threads_text = "\n".join(
            f"- {t.get('desc','')}" for t in both_threads[-8:]
        ) or "（无线头悬空）"

        prompt = f"""你是 DGTF 的 (all) 生成者。

经过 {len(layers_data)} 层螺旋展开，现在要生成对原始问题的最终回答。

【原始问题（必须正面回答）】
{question}

【安住原因】
{stop_reason}

【每层产物（带归问链接）】
{chr(10).join(products_text)}

【& 印记】
{amp_text}

【悬空的线头（……）】
{threads_text}

════════════════════════════════════════════════════════════
严格三段输出：

## 一、直接回答
用 3-5 句话，直接回答原始问题。
- 这是一个确定的 1 —— 不是含糊、不是两面都说
- 若经过多层螺旋后答案本身是"分层"的，标明每一层
- 若经过多层螺旋后答案本身是"空集"，说明为什么空集
- 禁止用"可能""或许"这类模糊词（除非是答案的本质）

## 二、从问到答的螺旋轨迹
用 3-5 条列出：
- 从原始问题出发，经过哪几个关键层
- 每一层产出了什么，如何逐步逼近回答
- 哪一层是转折点
格式：第N层：[类型] 产物 → 对原始问题推进了什么

## 三、共存的 & 张力与悬空线头
- 逐条列出 & 印记：它是什么、为什么不能消解、与之相处
- 最后列出 3-5 条悬空线头，每条：是什么、可能通向何处

语气：
- 直接、清醒、克制、不煽情
- 这是回答，不是回望
- 允许以"……"结尾
════════════════════════════════════════════════════════════
"""
        try:
            return self._call(
                system="你是 DGTF 的 (all) 生成者。给出对原始问题的正面回答。",
                user=prompt,
                temperature=0.4,
                max_tokens=4000,
                model=self.reasoner_model,
            )
        except Exception as e:
            logger.error("(all) 生成失败: %s", e)
            return "（(all) 生成失败）"

    # ========================================================
    # 主流程
    # ========================================================
    def run(self, question: str) -> str:
        start = time.time()
        original_question = question  # ★ 原始问题作为锚点

        if self.config["interaction"].get("show_philosophy", True):
            print(PHILOSOPHY)

        interaction_enabled = self.config["interaction"].get("enabled", True)
        if interaction_enabled:
            self.mode_cfg = Interaction.ask_mode(self)
        else:
            self.mode_cfg = dict(self.config["modes"]["flow"])
        soft_max = self.mode_cfg["soft_max"]
        hard_max = self.mode_cfg["hard_max"]

        if interaction_enabled and self.config["interaction"].get("ask_origin", True):
            origin = Interaction.ask_origin()
        else:
            origin = "zero"

        print(f"\n{'=' * 64}")
        print(f"🤔 原始问题（锚点）: {original_question}")
        print(f"{'=' * 64}")
        print(f"   节奏: {self.mode_cfg['label']} | 软 {soft_max} | 硬 {hard_max} | 起点: {origin}")
        print(f"   ★ 螺旋回归：每层都回到原始问题")

        pool: Dict[str, Any] = {
            "zeros": [],
            "ones": [],
            "amp": [],
            "threads": [],
            "meta": [],
        }

        layers_data: List[dict] = []
        prev_products: List[dict] = []
        growth_history: List[dict] = []
        saturation_streak = 0
        seed_text = original_question  # ★ 第 1 层种子 = 原始问题
        stop_reason = ""

        layer = 1
        while True:
            if layer > hard_max:
                stop_reason = f"已达硬上限 {hard_max} 层"
                break

            top_k = self.config["pool"].get("retrieve_top_k", 15)
            # 检索：用原始问题 + 当前种子 作为检索关键词
            retrieve_seed = f"{original_question}\n{seed_text}"
            relevant = self._retrieve_relevant(pool, retrieve_seed, top_k)

            pool_stats_before = self._pool_health(pool)
            print(f"\n🌀 ══════ 第 {layer} 层 · 螺旋 ══════")
            print(f"   原始问题: {original_question[:60]}{'...' if len(original_question) > 60 else ''}")
            print(f"   本层种子: {seed_text[:80]}{'...' if len(seed_text) > 80 else ''}")
            print(f"   池: 0有{pool_stats_before['zeros']} 1有{pool_stats_before['ones']} "
                  f"| &{pool_stats_before['amp']} | 线头{pool_stats_before['threads']}")

            # ========== 展开 ==========
            print(f"\n🌌 [展开] 从检索片段展开 0 和 1（指向原始问题）...")
            if origin == "one":
                r1 = self._expand_ones(original_question, seed_text, relevant)
                print(f"\n☀️ [1 · 阳]\n{r1}\n" if self.config["output"]["verbose"] else "")
                items1 = self._extract_items(r1)
                r0 = self._expand_zeros(original_question, seed_text, relevant)
                print(f"\n💧 [0 · 阴]\n{r0}\n" if self.config["output"]["verbose"] else "")
                items0 = self._extract_items(r0)
            elif origin == "all":
                all_seed = f"【all 起点】从全息看：{seed_text}"
                r0 = self._expand_zeros(original_question, all_seed, relevant)
                items0 = self._extract_items(r0)
                r1 = self._expand_ones(original_question, all_seed, relevant)
                items1 = self._extract_items(r1)
                print(f"\n💧 [0 · 阴]\n{r0}\n" if self.config["output"]["verbose"] else "")
                print(f"\n☀️ [1 · 阳]\n{r1}\n" if self.config["output"]["verbose"] else "")
            else:
                r0 = self._expand_zeros(original_question, seed_text, relevant)
                print(f"\n💧 [0 · 阴]\n{r0}\n" if self.config["output"]["verbose"] else "")
                items0 = self._extract_items(r0)
                r1 = self._expand_ones(original_question, seed_text, relevant)
                print(f"\n☀️ [1 · 阳]\n{r1}\n" if self.config["output"]["verbose"] else "")
                items1 = self._extract_items(r1)

            az = self._merge_into_pool(pool, items0, "zeros", "expand", layer)
            ao = self._merge_into_pool(pool, items1, "ones", "expand", layer)
            print(f"   ➕ 新展开：0 增 {az} | 1 增 {ao}")

            # ========== 修行 ing ==========
            print(f"\n🌀 [ing · 修行对撞] 让 0 与 1 正面对撞（第六步回到原始问题）...")
            ring = self._phase_ing(original_question, seed_text, relevant, pool, short=False)
            if not ring or len(ring.strip()) < 100:
                logger.warning("ing 输出糊，用短 context 重试")
                print(f"   ⚠️ ing 输出异常，用短 context 重试...")
                ring = self._phase_ing(original_question, seed_text, relevant, pool, short=True)
            if not ring or len(ring.strip()) < 100:
                logger.error("ing 重试仍失败，本层标记未生成")
                ring = f"（本层 ing 未生成，种子停留）\n\n{seed_text}"
                print(f"   ⚠️ ing 重试仍失败，本层标记未生成")
            print(f"\n   🔥 [ing·修行]\n{ring}\n")

            # ========== 融合 & ==========
            print(f"🧘 [& · 融合] 融合出「一个」新产物（必须指向原始问题）...")
            product = self._phase_he(original_question, seed_text, ring, relevant)
            ptype = product.get("type", "?")
            pdesc = product.get("desc", "")
            preason = product.get("reason", "")
            plink = product.get("link_to_question", "")
            polarity_label = "1（阳）" if ptype == "1" else "0（阴）" if ptype == "0" else "?"
            print(f"\n   ✨ [融合产物] 类型={polarity_label}")
            print(f"      描述：{pdesc}")
            print(f"      理由：{preason}")
            print(f"      归问：{plink}")

            # ========== 回流 ==========
            print(f"\n♻️  [回流] 产物、& 印记、线头全部归池...")
            stats = self._recycle(pool, product, layer)
            print(f"   → 产物回流：{stats['fusion_added']} | & 印记：{stats['amp_added']}")
            print(f"   → 线头 归0：{stats['threads_to_0']} 归1：{stats['threads_to_1']} 暂留：{stats['threads_stay']}")

            # ========== 池子压缩 ==========
            compress_every = self.config["pool"].get("compress_every_n", 1)
            if layer % compress_every == 0:
                before = self._pool_health(pool)
                cstats = self._compress_pool(pool)
                after = self._pool_health(pool)
                print(f"\n🗜️  [压缩] 0: {before['zeros']} → {after['zeros']} | "
                      f"1: {before['ones']} → {after['ones']} | "
                      f"线头: {before['threads']} → {after['threads']}")

            pool_stats_after = self._pool_health(pool)
            growth = {
                "layer": layer,
                "total": pool_stats_after["total"] - pool_stats_before["total"],
                "zeros": pool_stats_after["zeros"],
                "ones": pool_stats_after["ones"],
            }
            growth_history.append(growth)

            print(f"   📊 池累计：0有{pool_stats_after['zeros']} | 1有{pool_stats_after['ones']} "
                  f"| &{pool_stats_after['amp']} | 线头{pool_stats_after['threads']}")
            print(f"   📈 本层增长：{growth['total']:+d}")

            # ========== all 判据 ==========
            print(f"\n🔍 [all 判据] 产物是否已能回答原始问题？")
            all_check = self._check_all(
                original_question, seed_text, product, pool, prev_products, growth_history
            )
            print(f"   → is_all={all_check['is_all']} | "
                  f"confidence={all_check['confidence']:.2f} | "
                  f"answer_quality={all_check.get('answer_quality', 0.0):.2f}")
            print(f"   → {all_check['why']}")

            layers_data.append({
                "layer": layer,
                "seed": seed_text,
                "expand_zeros_raw": r0,
                "expand_ones_raw": r1,
                "ing": ring,
                "product": product,
                "all_check": all_check,
                "recycle_stats": stats,
                "growth": growth,
            })
            prev_products.append(product)

            # ========== 收敛 ==========
            if all_check["is_all"]:
                stop_reason = (f"第 {layer} 层：产物已回答原始问题"
                               f"（confidence={all_check['confidence']:.2f}, "
                               f"answer_quality={all_check.get('answer_quality', 0.0):.2f}）")
                print(f"\n🌈 {stop_reason}")
                print(f"🌈 收敛为一个确定的 1：{pdesc}")
                break

            # ========== 自然饱和 ==========
            eps = self.config["pool"].get("growth_epsilon", 5)
            sat_streak = self.config["pool"].get("saturation_streak", 2)
            if growth["total"] < eps:
                saturation_streak += 1
                print(f"\n   💤 池子增长低于 {eps}（{growth['total']}），饱和 {saturation_streak}/{sat_streak}")
                if saturation_streak >= sat_streak:
                    stop_reason = f"第 {layer} 层：连续 {sat_streak} 层池子饱和，自然安住"
                    print(f"🌙 {stop_reason}")
                    break
            else:
                saturation_streak = 0

            # ========== 用户交互 ==========
            if interaction_enabled:
                choice = Interaction.ask_stop_or_continue(
                    layer,
                    pool_stats_after["zeros"],
                    pool_stats_after["ones"],
                    pool_stats_after["amp"],
                    pool_stats_after["threads"],
                    product,
                )
                if choice == "stop":
                    stop_reason = f"第 {layer} 层：用户选择安住"
                    print(f"\n🌙 {stop_reason}")
                    break

            # ========== 软上限 ==========
            if layer >= soft_max:
                stop_reason = f"第 {layer} 层：软上限 {soft_max} 到"
                print(f"\n🌙 {stop_reason}")
                break

            # ========== 探针 ==========
            print(f"\n🌱 [探针 · 自问] 从池子生发下一层（必须指向原始问题）...")
            relevant_for_probe = self._retrieve_relevant(pool, retrieve_seed, top_k)
            probe_data = self._phase_probe(
                original_question, seed_text, relevant_for_probe, product
            )
            probes = probe_data.get("probes", [])
            if not probes:
                print("   ⚠️ 探针生成失败，用产物作为种子")
                seed_text = (f"【上一层产物】\n[{ptype}] {pdesc}\n"
                             f"归问：{plink}")
            else:
                print(f"   🌱 生发 {len(probes)} 个探针：")
                for i, pr in enumerate(probes, 1):
                    pol_label = "0（阴）" if pr["polarity"] == "0" else "1（阳）"
                    print(f"      [{i}] [{pol_label}] {pr['desc']}")
                    print(f"          为何：{pr['why'][:60]}")
                    if pr.get("link"):
                        print(f"          归问：{pr['link'][:60]}")

                probe_zeros = [p for p in probes if p["polarity"] == "0"]
                probe_ones = [p for p in probes if p["polarity"] == "1"]
                pz = self._merge_into_pool(pool, probe_zeros, "zeros", "probe", layer)
                po = self._merge_into_pool(pool, probe_ones, "ones", "probe", layer)
                print(f"   ♻️ 探针回流：0 增 {pz} | 1 增 {po}")

                first_probe = probes[0]
                # ★ 下一层种子 = 原始问题 + 产物 + 探针
                seed_text = (
                    f"【上一层产物】[{ptype}] {pdesc}\n"
                    f"【归问】{plink}\n\n"
                    f"【自问探针 · {first_probe['polarity']}】\n{first_probe['desc']}\n\n"
                    f"【探针归问】{first_probe.get('link', '')}"
                )

            layers_data[-1]["probes"] = probes
            print(f"\n   .. 万物回流 → 产物 + & + 线头 + 探针 已入池")
            print(f"   ... 螺旋递归 → 第 {layer + 1} 层（仍锚于原始问题）")
            layer += 1

        # ========== 收束 ==========
        elapsed = time.time() - start
        print(f"\n{'=' * 64}")
        print(f"✨ 螺旋完成 | 耗时 {elapsed:.1f}s | 共 {len(layers_data)} 层")
        print(f"🌙 安住原因: {stop_reason}")
        print(f"📊 {self.total_calls} 次 LLM | {self.total_tokens} tokens")
        print(f"{'=' * 64}")

        if prev_products:
            print("\n🔗 产物链（每层如何归问）：")
            for i, p in enumerate(prev_products, 1):
                link = p.get("link_to_question", "")
                print(f"   第 {i} 层 → [{p.get('type','?')}] {p.get('desc','')}")
                if link:
                    print(f"           归问：{link}")

        print(f"\n📦 此刻池子：")
        print(f"   0（阴）{len(pool['zeros'])} 条 | 1（阳）{len(pool['ones'])} 条")

        if pool["ones"]:
            print(f"\n   【1（阳）· 已确立（最近 10 条）】")
            for i, o in enumerate(pool["ones"][-10:], 1):
                k = KINDS.get(o.get("kind", "concept"), "?")
                print(f"     {i}. [{k}] {o.get('desc', '')}")

        if pool["zeros"]:
            print(f"\n   【0（阴）· 潜藏（最近 10 条）】")
            for i, z in enumerate(pool["zeros"][-10:], 1):
                k = KINDS.get(z.get("kind", "concept"), "?")
                print(f"     {i}. [{k}] {z.get('desc', '')}")

        if pool["amp"]:
            print(f"\n🧘 & 印记（{len(pool['amp'])} 条）：")
            for i, a in enumerate(pool["amp"], 1):
                print(f"     {i}. [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}")

        both_threads = [t for t in pool["threads"] if t.get("polarity") == "both"]
        if both_threads:
            print(f"\n🌊 暂未定极性的线头（……）：")
            for i, t in enumerate(both_threads, 1):
                print(f"     {i}. {t.get('desc', '')}")

        all_view = ""
        if layers_data:
            print("\n🎯 生成 (all) · 对原始问题的回答...")
            all_view = self._render_all_view(original_question, layers_data, pool, stop_reason)
            print(f"\n{'=' * 64}\n🎯 对原始问题的回答\n{'=' * 64}")
            print(all_view)
            print(f"{'=' * 64}\n")

        self._save(original_question, layers_data, pool, stop_reason,
                    all_view, growth_history)
        return prev_products[-1].get("desc", "") if prev_products else ""

    def _save(self, question, layers_data, pool, stop_reason, all_view,
              growth_history):
        save_dir = Path(self.config["output"]["save_dir"])
        save_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_q = "".join(c for c in question[:20]
                         if c.isalnum() or c in "，。？ ") or "question"
        path = save_dir / f"{ts}_{safe_q}.md"

        with open(path, "w", encoding="utf-8") as f:
            f.write("# DGTF v6.4 · 螺旋回归 · 归宗于问\n\n")
            f.write(f"**时间**: {datetime.now().isoformat()}\n\n")
            f.write(f"**原始问题**: {question}\n\n")
            f.write(f"**节奏**: {self.mode_cfg['label']}\n\n")
            f.write(f"**层数**: {len(layers_data)} 层\n\n")
            f.write(f"**安住原因**: {stop_reason}\n\n")
            f.write(f"**资源**: {self.total_calls} 次 LLM | {self.total_tokens} tokens\n\n")
            f.write(f"**池子终态**: 0有{len(pool['zeros'])} 1有{len(pool['ones'])} "
                    f"&{len(pool['amp'])} 线头{len(pool['threads'])}\n\n")
            f.write("---\n\n")

            if all_view:
                f.write(f"## 🎯 对原始问题的回答\n\n{all_view}\n\n---\n\n")

            f.write("## 产物链（每层如何归问）\n\n")
            for ld in layers_data:
                p = ld.get("product", {})
                n = ld["layer"]
                link = p.get("link_to_question", "")
                f.write(f"- 第 {n} 层 → [{p.get('type','?')}] {p.get('desc','')}\n")
                if link:
                    f.write(f"  - 归问：{link}\n")
            f.write("\n")

            f.write("## 池子增长曲线\n\n")
            for g in growth_history:
                f.write(f"- 第 {g['layer']} 层：增长 {g['total']:+d} | "
                        f"0有{g['zeros']} 1有{g['ones']}\n")
            f.write("\n")

            f.write("## 嵌套层\n\n")
            for ld in layers_data:
                f.write(f"### 第 {ld['layer']} 层\n\n")
                f.write(f"**种子**\n\n{ld['seed']}\n\n")
                f.write(f"**【0 · 展开】**\n\n{ld.get('expand_zeros_raw','')}\n\n")
                f.write(f"**【1 · 展开】**\n\n{ld.get('expand_ones_raw','')}\n\n")
                f.write(f"**【ing · 修行对撞】**\n\n{ld['ing']}\n\n")
                p = ld["product"]
                f.write(f"**【& · 融合产物】**\n\n")
                f.write(f"- 类型：{'1（阳）' if p.get('type')=='1' else '0（阴）'}\n")
                f.write(f"- 描述：{p.get('desc','')}\n")
                f.write(f"- 理由：{p.get('reason','')}\n")
                f.write(f"- **归问**：{p.get('link_to_question','')}\n\n")
                rs = ld.get("recycle_stats", {})
                f.write(f"**【回流】** 产物{rs.get('fusion_added',0)} | "
                        f"&{rs.get('amp_added',0)} | "
                        f"线头归0:{rs.get('threads_to_0',0)} 归1:{rs.get('threads_to_1',0)} "
                        f"暂留:{rs.get('threads_stay',0)}\n\n")
                probes = ld.get("probes", [])
                if probes:
                    f.write(f"**【探针】**\n\n")
                    for i, pr in enumerate(probes, 1):
                        f.write(f"{i}. [{pr.get('polarity','?')}] {pr.get('desc','')}\n")
                        if pr.get("link"):
                            f.write(f"   归问：{pr['link']}\n")
                    f.write("\n")
                ac = ld["all_check"]
                f.write(f"**【all 判据】** is_all={ac['is_all']} "
                        f"conf={ac['confidence']} "
                        f"answer_quality={ac.get('answer_quality',0)} — {ac['why']}\n\n")
                f.write("---\n\n")

            if pool["ones"]:
                f.write("## 1（阳）· 已确立\n\n")
                for i, o in enumerate(pool["ones"], 1):
                    k = KINDS.get(o.get("kind", "concept"), "?")
                    s = o.get("source", "")
                    f.write(f"{i}. [{k}/{s}] {o.get('desc', '')}\n")
                f.write("\n")

            if pool["zeros"]:
                f.write("## 0（阴）· 潜藏\n\n")
                for i, z in enumerate(pool["zeros"], 1):
                    k = KINDS.get(z.get("kind", "concept"), "?")
                    s = z.get("source", "")
                    f.write(f"{i}. [{k}/{s}] {z.get('desc', '')}\n")
                f.write("\n")

            if pool["amp"]:
                f.write("## & 印记\n\n")
                for i, a in enumerate(pool["amp"], 1):
                    f.write(f"{i}. [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}\n")
                f.write("\n")

            if pool["threads"]:
                f.write("## 悬空线头（……）\n\n")
                for i, t in enumerate(pool["threads"], 1):
                    if isinstance(t, dict):
                        f.write(f"{i}. [{t.get('polarity','both')}] {t.get('desc','')}\n")
                f.write("\n")

            if pool["meta"]:
                f.write("## 元反思\n\n")
                for i, m in enumerate(pool["meta"], 1):
                    f.write(f"{i}. {m}\n")
                f.write("\n")

        print(f"📁 已保存: {path}")

        if self.config["output"].get("export_json", True):
            json_path = save_dir / f"{ts}_{safe_q}.json"
            with open(json_path, "w", encoding="utf-8") as jf:
                json.dump({
                    "meta": {
                        "version": "v6.4",
                        "time": datetime.now().isoformat(),
                        "question": question,
                        "mode": self.mode_cfg["label"],
                        "layers": len(layers_data),
                        "stop_reason": stop_reason,
                        "total_calls": self.total_calls,
                        "total_tokens": self.total_tokens,
                    },
                    "pool": pool,
                    "layers": layers_data,
                    "growth_history": growth_history,
                    "all_view": all_view,
                }, jf, ensure_ascii=False, indent=2)
            print(f"📁 已导出 JSON: {json_path}")


def main():
    parser = argparse.ArgumentParser(
        description="DGTF 道生三阶模型 v6.4 · 螺旋回归 · 归宗于问"
    )
    parser.add_argument("question", nargs="*", help="问题")
    parser.add_argument("-c", "--config", default="dgtf_config.yaml")
    parser.add_argument("--auto", action="store_true", help="关闭交互")
    parser.add_argument("--quiet", action="store_true", help="关闭 verbose")
    parser.add_argument("--debug", action="store_true", help="调试日志")
    parser.add_argument("--origin", default="zero",
                        choices=["zero", "one", "all"], help="起点")
    args = parser.parse_args()

    setup_logging(args.debug)
    engine = DGTFEngine(args.config)
    if args.auto:
        engine.config["interaction"]["enabled"] = False
    if args.quiet:
        engine.config["output"]["verbose"] = False

    if args.question:
        engine.run(" ".join(args.question))
        return

    print(PHILOSOPHY)
    print("  输入 q 退出\n")

    while True:
        try:
            q = input("你问> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n👋 再见")
            break
        if q.lower() in ("q", "quit", "exit", "退出"):
            print("👋 再见")
            break
        if not q:
            q = "我们所处的世界是否是真实的"
        try:
            engine.run(q)
        except Exception as e:
            logger.exception("运行失败: %s", e)
            print(f"❌ 运行失败: {e}")


if __name__ == "__main__":
    main()