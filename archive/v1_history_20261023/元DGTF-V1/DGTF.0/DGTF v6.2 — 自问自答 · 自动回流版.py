#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DGTF v6.2 — 自问自答 · 自动回流版

核心思想：
    探针问题（下一层要探明的方向）从池子里的 0 和 1 中自然生发。
    探针本身也是 0 或 1。
    探针回流池子，成为下一层的种子。
    整个过程不依赖外部输入——自问自答，直至 all。

一轮嵌套：
    展开 Expand   → 池子 +新的 0 / 1
    修行 ing      → 0 与 1 对撞
    融合 &        → 一个产物 + & 印记 + 线头（带极性）
    回流 Recycle  → 一切归池
    探针 Probe    → 从池子自动生发下一层方向（探针也是 0/1，回流池子）
    all 判据      → 若未达 all，探针作为下一层种子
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


logger = logging.getLogger("dgtf")


PHILOSOPHY = """
════════════════════════════════════════════════════════════
  道生三阶模型 (DGTF) · v6.2 · 自问自答 · 自动回流
════════════════════════════════════════════════════════════

    1/ing...0.1.1...10&...0
    0/ing...1.1.1...10&...1
    1/ing...0/ing...1/ing...1...(all)

  0 = 虚空/未知/潜能/留白
  1 = 确定/存在/结构/肯定

  0 和 1 可以是一个事件、一个人、一个物品、一个新起点。
  悬空的线头也可以当作 0 或 1。
  探针问题本身也是 0 或 1。

  这是一个自然的过程：
    一切回到系统 → 从池子生发下一问 → 直至 all
    不依赖外部输入，自问自答，自我收敛。

  ing = 修行 · 对撞 · 顿悟
  &   = 阴阳融合 · 生成一个产物
  ... = 递归链接（纵向）
  ..  = 演化关联（横向，回流）
  all = 全息整合 · 一个确定的 1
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
        "enabled": True,          # 仅用于询问"节奏"和"起点"，不介入推理
        "input_timeout": 10,
        "show_philosophy": True,
        "ask_origin": True,
    },
    "modes": {
        "instant":   {"label": "一念", "description": "1层",   "soft_max": 1,  "hard_max": 1},
        "flow":      {"label": "流转", "description": "3层",   "soft_max": 3,  "hard_max": 5},
        "deep":      {"label": "深潜", "description": "7层",   "soft_max": 7,  "hard_max": 12},
        "boundless": {"label": "无涯", "description": "至 all", "soft_max": 99, "hard_max": 999},
        "custom":    {"label": "自定义", "description": "逐项配置", "soft_max": 3, "hard_max": 6},
    },
    "phases": {
        "expand_zero": {"model": "deepseek-chat", "temperature": 1.4, "max_tokens": 2000},
        "expand_one":  {"model": "deepseek-chat", "temperature": 0.9, "max_tokens": 2000},
        "ing":         {"model": "deepseek-reasoner", "max_tokens": 5000},
        "he":          {"model": "deepseek-chat", "temperature": 0.4, "max_tokens": 3500},
        "probe":       {"model": "deepseek-chat", "temperature": 0.6, "max_tokens": 2500},
        "check_all":   {"model": "deepseek-chat", "temperature": 0.2, "max_tokens": 1500},
    },
    "output": {
        "save_dir": "outputs",
        "verbose": True,
        "export_json": True,
    },
}


# ============================================================
# 交互（仅限启动时询问，不介入推理）
# ============================================================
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
        print(f"  {timeout:.0f}秒未输入将自动选择流转")
        print("=" * 64)
        try:
            raw = input_with_timeout("请选择 [1-5，回车=2]> ", timeout=timeout)
        except (EOFError, KeyboardInterrupt):
            raw = None
        if raw is None:
            choice = "2"
        else:
            choice = raw.strip() or "2"
        if choice not in [str(i) for i in range(1, 6)]:
            print("   → 无效输入，使用默认：流转")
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
        print("\n--- 自定义 ---")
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
        print(f"  {timeout:.0f}秒未输入将自动从 0 起")
        print("=" * 64)
        try:
            raw = input_with_timeout("请选择 [1-4，回车=1]> ", timeout=timeout)
        except (EOFError, KeyboardInterrupt):
            raw = None
        if raw is None:
            return "zero"
        c = raw.strip() or "1"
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
        cmd = cmd.strip().lower()
        if cmd in ("stop", "q", "quit", "安住", "停"):
            return "stop"
        return "continue"


# ============================================================
# 引擎
# ============================================================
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

    # ---------- 池子工具 ----------
    @staticmethod
    def _is_dup(new: dict, existing: List[dict]) -> bool:
        nd = new.get("desc", "")
        if not nd:
            return True
        for e in existing:
            ed = e.get("desc", "") if isinstance(e, dict) else str(e)
            if nd == ed or nd in ed or ed in nd:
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
            if not desc:
                continue
            kind = str(item.get("kind", "concept")).lower()
            if kind not in KINDS:
                kind = "concept"
            n = {
                "desc": desc,
                "kind": kind,
                "source": source,
                "layer": layer,
            }
            if self._is_dup(n, pool[target]):
                continue
            pool[target].append(n)
            added += 1
        return added

    # ========================================================
    # 相 1：展开
    # ========================================================
    def _expand_zeros(self, seed_text: str, pool: dict) -> str:
        cfg = self.config["phases"]["expand_zero"]
        model = cfg.get("model") or self.default_model

        parts = [f"【种子】\n{seed_text}"]
        if pool["zeros"]:
            parts.append("【已展开的 0（阴）】")
            for z in pool["zeros"][-25:]:
                k = KINDS.get(z.get("kind", "concept"), "概念")
                parts.append(f"- [{k}] {z.get('desc', '')}")
        if pool["ones"]:
            parts.append("【已展开的 1（阳）】")
            for o in pool["ones"][-25:]:
                k = KINDS.get(o.get("kind", "concept"), "概念")
                parts.append(f"- [{k}] {o.get('desc', '')}")
        if pool["amp"]:
            parts.append("【已融合的 & 印记】")
            for a in pool["amp"][-10:]:
                parts.append(f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}")

        system = (
            "你是【0 · 阴】的展开者。\n"
            "0 = 虚空、未知、潜能、留白、未定型。\n"
            "\n"
            "从种子出发，**尽可能穷尽**当前的 0。\n"
            "不设边界，不设上限，大胆发挥。\n"
            "\n"
            "【重要】0 可以是：\n"
            "  概念 / 事件 / 人 / 物品 / 新起点 / 悬空线头 / 探针问题 / 任何未定之物\n"
            "\n"
            "输出格式：`- [kind] 描述`，每行一条\n"
            "  kind 从：concept/event/person/object/startpoint/question/thread/other\n"
            "  描述 30-60 字\n"
            "\n"
            "可提 5-20 条，与已知 0 重复的跳过，用 '...' 表示可继续但先停。\n"
        )
        return self._call(system, "\n\n".join(parts),
                          cfg["temperature"], cfg["max_tokens"], model=model)

    def _expand_ones(self, seed_text: str, pool: dict) -> str:
        cfg = self.config["phases"]["expand_one"]
        model = cfg.get("model") or self.default_model

        parts = [f"【种子】\n{seed_text}"]
        if pool["zeros"]:
            parts.append("【已展开的 0（阴）】")
            for z in pool["zeros"][-25:]:
                k = KINDS.get(z.get("kind", "concept"), "概念")
                parts.append(f"- [{k}] {z.get('desc', '')}")
        if pool["ones"]:
            parts.append("【已展开的 1（阳）】")
            for o in pool["ones"][-25:]:
                k = KINDS.get(o.get("kind", "concept"), "概念")
                parts.append(f"- [{k}] {o.get('desc', '')}")
        if pool["amp"]:
            parts.append("【已融合的 & 印记】")
            for a in pool["amp"][-10:]:
                parts.append(f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}")

        system = (
            "你是【1 · 阳】的展开者。\n"
            "1 = 确定、存在、结构、肯定、已显形。\n"
            "\n"
            "从种子出发，**尽可能穷尽**当前的 1。\n"
            "不设边界，不设上限，大胆发挥。\n"
            "\n"
            "【重要】1 可以是：\n"
            "  概念 / 事件 / 人 / 物品 / 新起点 / 已确立的线头 / 已定的探针问题 / 任何已成型之物\n"
            "\n"
            "输出格式：`- [kind] 描述`，每行一条\n"
            "  kind 从：concept/event/person/object/startpoint/question/thread/other\n"
            "  描述 30-60 字\n"
            "\n"
            "可提 5-20 条，与已知 1 重复的跳过，用 '...' 表示可继续但先停。\n"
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
            if not desc or len(desc) > 150:
                continue
            if kind not in KINDS:
                kind = "concept"
            items.append({"desc": desc, "kind": kind})
        return items

    # ========================================================
    # 相 2：修行 ing
    # ========================================================
    def _phase_ing(self, seed_text: str, pool: dict) -> str:
        cfg = self.config["phases"]["ing"]
        model = cfg.get("model") or self.default_model

        zeros_text = "\n".join(
            f"- [{KINDS.get(z.get('kind','concept'),'?')}] {z.get('desc','')}"
            for z in pool["zeros"][-40:]
        ) or "（无）"
        ones_text = "\n".join(
            f"- [{KINDS.get(o.get('kind','concept'),'?')}] {o.get('desc','')}"
            for o in pool["ones"][-40:]
        ) or "（无）"

        parts = [
            f"【种子】\n{seed_text}",
            f"【0 · 阴 · 当前池子】\n{zeros_text}",
            f"【1 · 阳 · 当前池子】\n{ones_text}",
        ]
        if pool["amp"]:
            parts.append("【已融合的 & 印记】")
            for a in pool["amp"][-10:]:
                parts.append(f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}")
        if pool["threads"]:
            parts.append("【悬空的线头】")
            for u in pool["threads"][-10:]:
                parts.append(f"- {u.get('desc','') if isinstance(u,dict) else str(u)}")

        system = (
            "你处于【ing · 修行对撞】。\n"
            "ing 是修行进行态——顿悟、开悟发生处。\n"
            "\n"
            "阴（0）与阳（1）都在池子里。\n"
            "它们可能包含概念、事件、人、物品、新起点、线头、探针。\n"
            "让它们**正面对撞**。\n"
            "\n"
            "按五步自然展开：\n"
            "一、让 0 和 1 各把话说完：在哪里交错，在哪里错过。\n"
            "二、各推到极端：纯 0 走向哪里？纯 1 走向哪里？\n"
            "三、找反转点：什么条件下 0 转 1，1 转 0？顿悟处。\n"
            "四、让对撞生成新东西：不是折中，是生成。\n"
            "五、标出撞不动的地方：用 '&' 显式标记。\n"
            "    用 '...' 标记可继续的方向。\n"
            "    用 '/' 标记正在进入的转化。\n"
            "\n"
            "语气：像修行者，不煽情、不客服、不故作高深。\n"
        )
        result = self._call(system, "\n\n".join(parts), 0.7,
                            cfg["max_tokens"], model=model)
        if not result or len(result.strip()) < 100:
            logger.warning("ing 输出异常")
            return f"（ing 未生成，种子停留）\n\n{seed_text}"
        return result

    # ========================================================
    # 相 3：融合 &
    # ========================================================
    def _phase_he(self, seed_text: str, ring: str, pool: dict) -> dict:
        cfg = self.config["phases"]["he"]
        model = cfg.get("model") or self.default_model

        existing_amp = "\n".join(
            f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}"
            for a in pool["amp"][-15:]
        ) or "（无）"

        parts = [
            f"【种子】\n{seed_text}",
            f"【ing · 修行对撞的输出】\n{ring}",
            f"【已存在的 & 印记】\n{existing_amp}",
        ]

        system = (
            "你处于【& · 阴阳结合】。\n"
            "& 是阴阳相合——融合、生成、产物。\n"
            "\n"
            "从 ing 的对撞余烬里，融合出**一个**新产物。\n"
            "它只能是一个：新的 1（阳）或 新的 0（阴）。\n"
            "它可以是一个概念、事件、人、物品、新起点——任何东西。\n"
            "它不能是两者相加，不能是折中，不能是列表。必须是**一个**。\n"
            "\n"
            "【关键】悬空线头也要分极性。\n"
            "  每个线头：\n"
            "    - desc: 描述\n"
            "    - kind: concept/event/person/object/startpoint/question/thread/other\n"
            "    - polarity: '0'（未定型/潜能）/ '1'（已确立）/ 'both'（暂悬）\n"
            "    - why: 为什么是这个极性（40字内）\n"
            "\n"
            "还要：\n"
            "  · 识别 & 印记（每条标类型 logical/ontological/structural/axiological/pseudo）\n"
            "  · 元反思（可选）\n"
            "\n"
            "严格 JSON：\n"
            "{\n"
            '  "type": "0" 或 "1",\n'
            '  "desc": "融合产物，50字内",\n'
            '  "reason": "为什么是 0 或 1，60字内",\n'
            '  "amp": [{"type": "ontological", "desc": "..."}],\n'
            '  "threads": [{"desc": "...", "kind": "concept", "polarity": "0", "why": "..."}],\n'
            '  "meta": ["..."]\n'
            "}\n"
            "\n"
            "规则：type 只能是 '0' 或 '1'；"
            "若未融合出产物，type='0'，desc='未定'；"
            "amp/threads/meta 可为空。\n"
        )
        try:
            raw = self._call(system, "\n\n".join(parts),
                              cfg["temperature"], cfg["max_tokens"],
                              json_mode=True, model=model)
        except Exception as e:
            logger.error("& 调用失败: %s", e)
            return {"type": "0", "desc": "未定", "reason": "& 调用失败",
                    "amp": [], "threads": [], "meta": [], "_failed": True}

        data = self._parse_json_safe(raw)
        if not isinstance(data, dict):
            logger.error("& JSON 解析失败")
            return {"type": "0", "desc": "未定", "reason": "JSON 解析失败",
                    "amp": [], "threads": [], "meta": [], "_failed": True}

        t = str(data.get("type", "0")).strip()
        if t not in ("0", "1"):
            t = "0"
        data["type"] = t
        data.setdefault("desc", "未定")
        data.setdefault("reason", "")
        data.setdefault("amp", [])
        data.setdefault("threads", [])
        data.setdefault("meta", [])
        return data

    # ========================================================
    # 相 4：回流 Recycle
    # ========================================================
    def _recycle(self, pool: dict, product: dict, layer: int) -> dict:
        stats = {
            "fusion_added": 0,
            "amp_added": 0,
            "threads_to_0": 0,
            "threads_to_1": 0,
            "threads_stay": 0,
        }
        # 融合产物回流
        ptype = product.get("type", "0")
        pdesc = str(product.get("desc", "")).strip()
        if pdesc and pdesc != "未定":
            item = {"desc": pdesc, "kind": "startpoint",
                    "source": "fusion", "layer": layer}
            target = "ones" if ptype == "1" else "zeros"
            if not self._is_dup(item, pool[target]):
                pool[target].append(item)
                stats["fusion_added"] = 1

        # & 印记回流（同时作为已确立的 1）
        for a in product.get("amp", []):
            adesc = str(a.get("desc", "")).strip()
            if not adesc:
                continue
            atype = str(a.get("type", "ontological")).lower()
            if atype not in AMP_TYPES:
                atype = "ontological"
            if not any(adesc == x.get("desc", "") for x in pool["amp"]):
                pool["amp"].append({"type": atype, "desc": adesc, "layer": layer})
                stats["amp_added"] += 1
            o_item = {"desc": f"[&印记] {adesc}", "kind": "concept",
                      "source": "amp", "layer": layer}
            if not self._is_dup(o_item, pool["ones"]):
                pool["ones"].append(o_item)

        # 线头按极性回流
        for t in product.get("threads", []):
            if not isinstance(t, dict):
                continue
            tdesc = str(t.get("desc", "")).strip()
            if not tdesc:
                continue
            tkind = str(t.get("kind", "concept")).lower()
            if tkind not in KINDS:
                tkind = "concept"
            tpol = str(t.get("polarity", "both")).lower()
            twhy = str(t.get("why", "")).strip()

            # 是否已在线头池
            if any(tdesc == x.get("desc", "") or tdesc in x.get("desc", "")
                   or x.get("desc", "") in tdesc for x in pool["threads"]):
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

        # 元反思
        for m in product.get("meta", []):
            m = str(m).strip()
            if m and m not in pool["meta"]:
                pool["meta"].append(m)

        return stats

    # ========================================================
    # 相 5：探针 Probe —— 从池子自动生发下一层方向
    # ========================================================
    def _phase_probe(self, seed_text: str, pool: dict, last_product: dict) -> dict:
        """从池子里自然生发出下一层要探明的方向。

        探针本身也是 0 或 1，会回流池子。
        """
        cfg = self.config["phases"]["probe"]
        model = cfg.get("model") or self.default_model

        zeros_text = "\n".join(
            f"- [{KINDS.get(z.get('kind','concept'),'?')}] {z.get('desc','')}"
            for z in pool["zeros"][-30:]
        ) or "（无）"
        ones_text = "\n".join(
            f"- [{KINDS.get(o.get('kind','concept'),'?')}] {o.get('desc','')}"
            for o in pool["ones"][-30:]
        ) or "（无）"
        amp_text = "\n".join(
            f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}"
            for a in pool["amp"][-10:]
        ) or "（无）"
        both_threads = [t for t in pool["threads"] if t.get("polarity") == "both"]
        threads_text = "\n".join(
            f"- {t.get('desc','')}" for t in both_threads[-10:]
        ) or "（无）"

        parts = [
            f"【原问题】\n{seed_text}",
            f"【上一层融合产物】\n类型: {last_product.get('type','?')}\n"
            f"描述: {last_product.get('desc','')}\n"
            f"理由: {last_product.get('reason','')}",
            f"【当前 0 池（阴 · 未定）】\n{zeros_text}",
            f"【当前 1 池（阳 · 已定）】\n{ones_text}",
            f"【当前 & 印记】\n{amp_text}",
            f"【暂未定极性的线头】\n{threads_text}",
        ]

        system = (
            "你是【探针 · 自问】的阶段。\n"
            "\n"
            "现在池子里已经有大量 0 和 1。\n"
            "你的任务：从池子里**自然生发**出下一层要探明的方向。\n"
            "\n"
            "探针是什么？\n"
            "  · 它是从池子里 0 与 1 的缝隙里自然浮出的问题\n"
            "  · 不是外部提问，而是系统自问\n"
            "  · 它本身也是一个 0 或 1\n"
            "      - 若它是未定、开放、等待展开的 → 归为 0\n"
            "      - 若它是已经明确、等待对撞的 → 归为 1\n"
            "\n"
            "生成 1-3 个探针。每个探针给出：\n"
            "  - desc: 探针的问题/方向（40字内）\n"
            "  - kind: question（固定）\n"
            "  - polarity: '0' 或 '1'\n"
            "  - why: 为什么从池子里生发出这个探针（50字内）\n"
            "\n"
            "判据：\n"
            "  · 探针必须从池子里已有内容推出，不能凭空造\n"
            "  · 优先探明 0 与 1 之间的缝隙、& 印记周围、both 线头处\n"
            "  · 若池子里已经非常自洽（无明显缝隙），可以只生成 1 个\n"
            "\n"
            "严格 JSON：\n"
            "{\n"
            '  "probes": [\n'
            '    {"desc": "...", "kind": "question", "polarity": "0", "why": "..."}\n'
            "  ]\n"
            "}\n"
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
            logger.error("探针 JSON 解析失败")
            return {"probes": [], "_failed": True}

        probes = data.get("probes", [])
        if not isinstance(probes, list):
            probes = []

        # 归一化
        normalized = []
        for p in probes:
            if not isinstance(p, dict):
                continue
            desc = str(p.get("desc", "")).strip()
            if not desc:
                continue
            pol = str(p.get("polarity", "0")).lower()
            if pol not in ("0", "1"):
                pol = "0"
            normalized.append({
                "desc": desc,
                "kind": "question",
                "polarity": pol,
                "why": str(p.get("why", "")).strip(),
            })
        return {"probes": normalized}

    # ========================================================
    # 相 6：all 判据
    # ========================================================
    def _check_all(self, seed_text: str, product: dict, pool: dict,
                   prev_products: List[dict]) -> dict:
        cfg = self.config["phases"]["check_all"]
        model = cfg.get("model") or self.default_model

        recent = []
        for p in prev_products[-3:]:
            recent.append(f"- [{p.get('type','?')}] {p.get('desc','')}")
        recent_text = "\n".join(recent) or "（无，这是第一层）"

        both_threads = [t for t in pool["threads"] if t.get("polarity") == "both"]
        both_text = "\n".join(f"- {t.get('desc','')}" for t in both_threads) or "（无）"

        parts = [
            f"【种子】\n{seed_text}",
            f"【本层融合产物】\n类型: {product.get('type','?')}\n"
            f"描述: {product.get('desc','')}\n理由: {product.get('reason','')}",
            f"【最近几层的产物】\n{recent_text}",
            f"【0 池大小】{len(pool['zeros'])}",
            f"【1 池大小】{len(pool['ones'])}",
            f"【& 印记数】{len(pool['amp'])}",
            f"【暂未定极性的线头（both）】\n{both_text}",
        ]

        system = (
            "你是 all 判据的观察者。\n"
            "all = 全息整合、万物归一，最终演化成一个确定的 1。\n"
            "\n"
            "判断：本层融合产物，是否**已经就是 all**？\n"
            "\n"
            "判据（同时满足才算）：\n"
            "1. 它同时容纳了池子里所有重要的 0 和 1\n"
            "2. 它不再需要往下分裂出新的 0 或 1\n"
            "3. 它与最近几层产物已经稳定（不再变化）\n"
            "4. 暂未定极性的线头（both）极少或已都能被它接纳\n"
            "\n"
            "严格 JSON：\n"
            '{"is_all": true/false, "confidence": 0.0-1.0, "why": "100字内"}\n'
            "\n"
            "宁可保守，多数情况应为 false。\n"
        )
        try:
            raw = self._call(system, "\n\n".join(parts),
                              cfg["temperature"], cfg["max_tokens"],
                              json_mode=True, model=model)
        except Exception as e:
            logger.error("all 判据失败: %s", e)
            return {"is_all": False, "confidence": 0.0, "why": "判据调用失败"}

        data = self._parse_json_safe(raw)
        if not isinstance(data, dict):
            return {"is_all": False, "confidence": 0.0, "why": "JSON 解析失败"}

        is_all = bool(data.get("is_all", False))
        conf = float(data.get("confidence", 0.0))
        if conf < 0.75:
            is_all = False
        return {"is_all": is_all, "confidence": conf,
                "why": str(data.get("why", ""))[:200]}

    # ========================================================
    # (all) 全景
    # ========================================================
    def _render_all_view(self, question, layers_data, pool, stop_reason) -> str:
        products_text = []
        for ld in layers_data:
            n = ld["layer"]
            p = ld.get("product", {})
            products_text.append(f"第 {n} 层 · [{p.get('type','?')}] {p.get('desc','')}")

        amp_text = "\n".join(
            f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}"
            for a in pool["amp"][-20:]
        ) or "（无 & 印记）"

        both_threads = [t for t in pool["threads"] if t.get("polarity") == "both"]
        threads_text = "\n".join(
            f"- {t.get('desc','')}" for t in both_threads[-10:]
        ) or "（无线头悬空）"

        prompt = f"""你是 DGTF 的 (all) 旁观者。

请生成一张"此刻的 (all)"——不是终点报告，是当下的全景。

【原始问题】
{question}

【嵌套层数】
{len(layers_data)} 层

【安住原因】
{stop_reason}

【池子现状】
0（阴）共 {len(pool['zeros'])} 条
1（阳）共 {len(pool['ones'])} 条
& 印记共 {len(pool['amp'])} 条

【每层的融合产物】
{chr(10).join(products_text) if products_text else '（无）'}

【此刻的 & 印记】
{amp_text}

【暂未定极性的线头（……）】
{threads_text}

════════════════════════════════════════════════════════════
严格按以下三段输出。不加别的段落。

## 一、全息现状
用 5-8 句话描述此刻的全息。
- 0 与 1 展开了什么？（概念、事件、人、物品、新起点、探针）
- ing 对撞出了什么？
- & 融合出了什么？这一产物距离真正的 all 还有多远？
不说"综上所述"。不给"最终答案"。这不是终点。

## 二、此刻的 & 印记
逐条列出仍存在的 & 印记：
- [类型] 印记是什么
- 为什么不能消解
- 与之相处的实际做法

## 三、暂未定极性的线头（……）
3-5 条。每条一句话：它是什么、从哪里来、可能归为 0 还是 1。
最后以"若要续此缘，可从 X 处接上"收尾。

语气：清醒、克制、不煽情。允许以"……"结尾。
════════════════════════════════════════════════════════════
"""
        try:
            return self._call(
                system="你是 DGTF 的 (all) 旁观者。给全景，不给结论。",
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
        print(f"🤔 提问: {question}")
        print(f"{'=' * 64}")
        print(f"   节奏: {self.mode_cfg['label']} | 软 {soft_max} | 硬 {hard_max} | 起点: {origin}")

        pool: Dict[str, Any] = {
            "zeros": [],
            "ones": [],
            "amp": [],
            "threads": [],
            "meta": [],
        }

        layers_data: List[dict] = []
        prev_products: List[dict] = []
        seed_text = question
        stop_reason = ""

        layer = 1
        while True:
            if layer > hard_max:
                stop_reason = f"已达硬上限 {hard_max} 层"
                break

            print(f"\n🌀 ══════ 第 {layer} 层 · 嵌套 ══════")
            print(f"   种子: {seed_text[:80]}{'...' if len(seed_text) > 80 else ''}")
            print(f"   池: 0有{len(pool['zeros'])} 1有{len(pool['ones'])} "
                  f"| &{len(pool['amp'])} | 线头{len(pool['threads'])}")

            # ========== 展开 ==========
            print(f"\n🌌 [展开] 尽可能穷尽当前的 0 和 1...")
            if origin == "one":
                r1 = self._expand_ones(seed_text, pool)
                print(f"\n☀️ [1 · 阳]\n{r1}\n" if self.config["output"]["verbose"] else "")
                items1 = self._extract_items(r1)
                r0 = self._expand_zeros(seed_text, pool)
                print(f"\n💧 [0 · 阴]\n{r0}\n" if self.config["output"]["verbose"] else "")
                items0 = self._extract_items(r0)
            elif origin == "all":
                all_seed = f"【all 起点】当前问题作为 all 的显现：{seed_text}"
                r0 = self._expand_zeros(all_seed, pool)
                items0 = self._extract_items(r0)
                r1 = self._expand_ones(all_seed, pool)
                items1 = self._extract_items(r1)
                print(f"\n💧 [0 · 阴]\n{r0}\n" if self.config["output"]["verbose"] else "")
                print(f"\n☀️ [1 · 阳]\n{r1}\n" if self.config["output"]["verbose"] else "")
            else:
                r0 = self._expand_zeros(seed_text, pool)
                print(f"\n💧 [0 · 阴]\n{r0}\n" if self.config["output"]["verbose"] else "")
                items0 = self._extract_items(r0)
                r1 = self._expand_ones(seed_text, pool)
                print(f"\n☀️ [1 · 阳]\n{r1}\n" if self.config["output"]["verbose"] else "")
                items1 = self._extract_items(r1)

            az = self._merge_into_pool(pool, items0, "zeros", "expand", layer)
            ao = self._merge_into_pool(pool, items1, "ones", "expand", layer)
            print(f"   ➕ 新展开：0 增 {az} | 1 增 {ao}")
            print(f"   📊 池累计：0有{len(pool['zeros'])} | 1有{len(pool['ones'])}")

            # ========== 修行 ing ==========
            print(f"\n🌀 [ing · 修行对撞] 让 0 与 1 正面对撞...")
            ring = self._phase_ing(seed_text, pool)
            print(f"\n   🔥 [ing·修行]\n{ring}\n")

            # ========== 融合 & ==========
            print(f"🧘 [& · 融合] 融合出「一个」新产物，并给线头分极性...")
            product = self._phase_he(seed_text, ring, pool)
            ptype = product.get("type", "?")
            pdesc = product.get("desc", "")
            preason = product.get("reason", "")
            polarity_label = "1（阳）" if ptype == "1" else "0（阴）" if ptype == "0" else "?"
            print(f"\n   ✨ [融合产物] 类型={polarity_label}")
            print(f"      描述：{pdesc}")
            print(f"      理由：{preason}")

            # ========== 回流 ==========
            print(f"\n♻️  [回流] 产物、& 印记、悬空线头全部归池...")
            stats = self._recycle(pool, product, layer)
            print(f"   → 产物回流：{stats['fusion_added']}")
            print(f"   → & 印记回流：{stats['amp_added']}")
            print(f"   → 线头归 0：{stats['threads_to_0']} | 归 1：{stats['threads_to_1']} | 暂留：{stats['threads_stay']}")
            print(f"   📊 池累计：0有{len(pool['zeros'])} | 1有{len(pool['ones'])} "
                  f"| &{len(pool['amp'])} | 线头{len(pool['threads'])}")

            # ========== all 判据 ==========
            print(f"\n🔍 [all 判据] 判断产物是否已经就是 all...")
            all_check = self._check_all(seed_text, product, pool, prev_products)
            print(f"   → is_all={all_check['is_all']} | confidence={all_check['confidence']:.2f}")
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
            })
            prev_products.append(product)

            # ========== 收敛 ==========
            if all_check["is_all"]:
                stop_reason = f"第 {layer} 层：融合产物确定为 all（confidence={all_check['confidence']:.2f}）"
                print(f"\n🌈 {stop_reason}")
                print(f"🌈 此刻的产物演化成一个 1：{pdesc}")
                break

            # ========== 用户交互（仅 stop / continue） ==========
            if interaction_enabled:
                choice = Interaction.ask_stop_or_continue(
                    layer,
                    len(pool["zeros"]),
                    len(pool["ones"]),
                    len(pool["amp"]),
                    len(pool["threads"]),
                    product,
                )
                if choice == "stop":
                    stop_reason = f"第 {layer} 层：用户选择安住"
                    print(f"\n🌙 {stop_reason}")
                    break

            # ========== 软上限 ==========
            if layer >= soft_max:
                if all_check["confidence"] > 0.5:
                    print(f"\n🔄 软上限 {soft_max} 到，但 all 置信度较高，再走一层")
                else:
                    stop_reason = f"第 {layer} 层：软上限 {soft_max} 到，未达 all"
                    print(f"\n🌙 {stop_reason}")
                    break

            # ========== 探针 Probe（关键：从池子生发下一层） ==========
            print(f"\n🌱 [探针 · 自问] 从池子里自然生发下一层方向...")
            probe_data = self._phase_probe(seed_text, pool, product)
            probes = probe_data.get("probes", [])
            if not probes:
                print("   ⚠️ 探针生成失败")
                # 兜底：用上一层产物作为种子
                seed_text = f"【上一层产物】\n类型: {ptype}\n描述: {pdesc}\n理由: {preason}"
                print(f"   → 兜底：用产物作为下一层种子")
            else:
                print(f"   🌱 生发 {len(probes)} 个探针：")
                for i, pr in enumerate(probes, 1):
                    pol_label = "0（阴）" if pr["polarity"] == "0" else "1（阳）"
                    print(f"      [{i}] [{pol_label}] {pr['desc']}")
                    print(f"          为何：{pr['why'][:60]}")

                # 探针回流池子
                probe_zeros = [p for p in probes if p["polarity"] == "0"]
                probe_ones = [p for p in probes if p["polarity"] == "1"]
                pz = self._merge_into_pool(pool, probe_zeros, "zeros", "probe", layer)
                po = self._merge_into_pool(pool, probe_ones, "ones", "probe", layer)
                print(f"   ♻️ 探针回流：0 增 {pz} | 1 增 {po}")

                # 用第一个探针作为下一层种子
                first_probe = probes[0]
                seed_text = (f"【上一层融合产物】\n[{ptype}] {pdesc}\n\n"
                             f"【自问探针 · {first_probe['polarity']}】\n{first_probe['desc']}\n\n"
                             f"【为何此探针】\n{first_probe['why']}")

            # 记录探针
            layers_data[-1]["probes"] = probes

            # ========== 嵌套 ==========
            print(f"\n   .. 万物回流 → 产物 + & 印记 + 线头 + 探针 已入池")
            print(f"   ... 递归链接 → 进入第 {layer + 1} 层")
            layer += 1

        # ========== 收束 ==========
        elapsed = time.time() - start
        print(f"\n{'=' * 64}")
        print(f"✨ 嵌套完成 | 耗时 {elapsed:.1f}s | 共 {len(layers_data)} 层")
        print(f"🌙 安住原因: {stop_reason}")
        print(f"📊 {self.total_calls} 次 LLM | {self.total_tokens} tokens")
        print(f"{'=' * 64}")

        if prev_products:
            print("\n🔗 融合产物链：")
            for i, p in enumerate(prev_products, 1):
                print(f"   第 {i} 层 → [{p.get('type','?')}] {p.get('desc','')}")

        print(f"\n📦 此刻池子：")
        print(f"   0（阴）{len(pool['zeros'])} 条 | 1（阳）{len(pool['ones'])} 条")

        if pool["ones"]:
            print(f"\n   【1（阳）· 已确立】")
            for i, o in enumerate(pool["ones"][-15:], 1):
                k = KINDS.get(o.get("kind", "concept"), "?")
                src = o.get("source", "")
                print(f"     {i}. [{k}/{src}] {o.get('desc', '')}")
            if len(pool["ones"]) > 15:
                print(f"     ... 还有 {len(pool['ones']) - 15} 条")

        if pool["zeros"]:
            print(f"\n   【0（阴）· 潜藏】")
            for i, z in enumerate(pool["zeros"][-15:], 1):
                k = KINDS.get(z.get("kind", "concept"), "?")
                src = z.get("source", "")
                print(f"     {i}. [{k}/{src}] {z.get('desc', '')}")
            if len(pool["zeros"]) > 15:
                print(f"     ... 还有 {len(pool['zeros']) - 15} 条")

        if pool["amp"]:
            print(f"\n🧘 & 印记：")
            for i, a in enumerate(pool["amp"], 1):
                print(f"     {i}. [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}")

        both_threads = [t for t in pool["threads"] if t.get("polarity") == "both"]
        if both_threads:
            print(f"\n🌊 暂未定极性的线头（……）：")
            for i, t in enumerate(both_threads, 1):
                print(f"     {i}. {t.get('desc', '')}")

        # (all) 全景
        all_view = ""
        if layers_data:
            print("\n🎯 生成 (all) · 此刻的全景...")
            all_view = self._render_all_view(question, layers_data, pool, stop_reason)
            print(f"\n{'=' * 64}\n🎯 此刻的 (all)\n{'=' * 64}")
            print(all_view)
            print(f"{'=' * 64}\n")

        self._save(question, layers_data, pool, stop_reason, all_view)
        return prev_products[-1].get("desc", "") if prev_products else ""

    def _save(self, question, layers_data, pool, stop_reason, all_view):
        save_dir = Path(self.config["output"]["save_dir"])
        save_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_q = "".join(c for c in question[:20]
                         if c.isalnum() or c in "，。？ ") or "question"
        path = save_dir / f"{ts}_{safe_q}.md"

        with open(path, "w", encoding="utf-8") as f:
            f.write("# DGTF v6.2 · 自问自答 · 自动回流记录\n\n")
            f.write(f"**时间**: {datetime.now().isoformat()}\n\n")
            f.write(f"**问题**: {question}\n\n")
            f.write(f"**节奏**: {self.mode_cfg['label']}\n\n")
            f.write(f"**层数**: {len(layers_data)} 层\n\n")
            f.write(f"**安住原因**: {stop_reason}\n\n")
            f.write(f"**资源**: {self.total_calls} 次 LLM | {self.total_tokens} tokens\n\n")
            f.write(f"**池子终态**: 0有{len(pool['zeros'])} 1有{len(pool['ones'])} "
                    f"&{len(pool['amp'])} 线头{len(pool['threads'])}\n\n")
            f.write("---\n\n")

            if all_view:
                f.write(f"## 🎯 此刻的 (all)\n\n{all_view}\n\n---\n\n")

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
                f.write(f"- 理由：{p.get('reason','')}\n\n")
                rs = ld.get("recycle_stats", {})
                f.write(f"**【回流】**\n\n")
                f.write(f"- 产物回流：{rs.get('fusion_added',0)}\n")
                f.write(f"- & 印记回流：{rs.get('amp_added',0)}\n")
                f.write(f"- 线头归0：{rs.get('threads_to_0',0)} 归1：{rs.get('threads_to_1',0)} 暂留：{rs.get('threads_stay',0)}\n\n")
                probes = ld.get("probes", [])
                if probes:
                    f.write(f"**【探针 · 自问】**\n\n")
                    for i, pr in enumerate(probes, 1):
                        f.write(f"{i}. [{pr.get('polarity','?')}] {pr.get('desc','')}\n")
                        f.write(f"   为何：{pr.get('why','')}\n")
                    f.write("\n")
                ac = ld["all_check"]
                f.write(f"**【all 判据】**\n\n")
                f.write(f"- is_all：{ac['is_all']}\n")
                f.write(f"- confidence：{ac['confidence']}\n")
                f.write(f"- why：{ac['why']}\n\n")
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
                        "version": "v6.2",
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
                    "all_view": all_view,
                }, jf, ensure_ascii=False, indent=2)
            print(f"📁 已导出 JSON: {json_path}")


def main():
    parser = argparse.ArgumentParser(
        description="DGTF 道生三阶模型 v6.2 · 自问自答·自动回流"
    )
    parser.add_argument("question", nargs="*", help="问题")
    parser.add_argument("-c", "--config", default="dgtf_config.yaml")
    parser.add_argument("--auto", action="store_true", help="全程自动")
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