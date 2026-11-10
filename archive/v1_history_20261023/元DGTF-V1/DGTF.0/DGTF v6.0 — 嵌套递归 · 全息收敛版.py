#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DGTF v6.0 — 嵌套递归 · 全息收敛版

════════════════════════════════════════════════════════════
三阶原型：
    1/ing...0.1.1...10&...0
    0/ing...1.1.1...10&...1
    1/ing...0/ing...1/ing...1...(all)

核心机制（用户原型）：
  · 所有的 0 和 1 尽可能想到，不设边界，大胆发挥
  · 无论从 1 开始还是从 0 开始
  · 通过 ... 链接递归，通过 .. 关联演化
  · 过程中 ing 都存在 0 与 1 的出现
  · 最终通过 & 把 0 与 1 进行融合，生出一个 1 或者 0
  · 如此反复嵌套循环
  · 最终目的是走向 all 全息
  · all 也就演化成一个 1
  · 如果这个 1 还没达到真正的 all，就继续在三阶系统里循环
  · 直至真正的 all，从而确定为 1

一轮嵌套（Layer）：
    ┌──────────────────────────────────┐
    │ 展开 Expand                       │
    │   从种子出发，穷尽当前所有 0 和 1   │
    │                                   │
    │ ...递归链接 ─────┐                 │
    │                  ▼                 │
    │ 修行 ing                          │
    │   让 0 和 1 正面对撞、顿悟         │
    │                                   │
    │ & 融合                            │
    │   从对撞中融合出「一个」新 0/1      │
    │                                   │
    │ all 判据                          │
    │   这个产物是否就是 all？           │
    │                                   │
    │ ..演化关联                        │
    │   不是 all → 产物作为下一层种子    │
    │   是 all   → 收敛，确定为 1        │
    └──────────────────────────────────┘
════════════════════════════════════════════════════════════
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


# ============================================================
# 哲学宣言
# ============================================================
PHILOSOPHY = """
════════════════════════════════════════════════════════════
  道生三阶模型 (DGTF) · v6.0 · 嵌套递归 · 全息收敛
════════════════════════════════════════════════════════════

    1/ing...0.1.1...10&...0
    0/ing...1.1.1...10&...1
    1/ing...0/ing...1/ing...1...(all)

  0 = 阴  空无、未知、潜能、留白
  1 = 阳  确定、存在、结构、肯定
  ing     修行 · 对撞 · 顿悟
  &       阴阳结合 · 融合生成
  ...     递归链接（纵向：进入下一层）
  ..      演化关联（横向：扩充种子池）
  (all)   全息整合 · 整体收敛

  方法：
    0 和 1 尽可能展开，不设边界，大胆发挥。
    让它们经过 ing 对撞。
    通过 & 融合出「一个」新产物——1 个新 0 或新 1。
    若这个 1 未达 all，将它作为种子，嵌套进下一层。
    反复嵌套，直至收敛为一个「确定的 1」。

  这是一个自然过程。驱动它的是道。
  模型只是可道之道。真正的道，永远大于一切符号系统。
  它不在别处，就在此刻思想生成的过程之中。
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


# ============================================================
# 常量
# ============================================================
AMP_TYPES = {
    "logical":     "逻辑性",
    "ontological": "存在论",
    "structural":  "结构性",
    "axiological": "价值性",
    "pseudo":      "伪合",
}


# ============================================================
# API Key
# ============================================================
def resolve_api_key(cfg: dict) -> str:
    env = (os.getenv("DGTF_API_KEY") or os.getenv("OPENAI_API_KEY") or "").strip()
    if env:
        return env
    cfg_key = (cfg.get("key") or "").strip()
    if cfg_key and cfg_key not in {"", "sk-xxx", "your-key", "REPLACE_ME"}:
        logger.warning("配置里含明文 API Key，请改用环境变量 DGTF_API_KEY。")
        return cfg_key
    raise RuntimeError("未找到 API 密钥。请设置 DGTF_API_KEY 或 OPENAI_API_KEY。")


# ============================================================
# 倒计时输入
# ============================================================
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


# ============================================================
# 默认配置
# ============================================================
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
        "instant": {"label": "一念", "description": "1层", "soft_max": 1, "hard_max": 1},
        "flow":    {"label": "流转", "description": "3层", "soft_max": 3, "hard_max": 5},
        "deep":    {"label": "深潜", "description": "7层", "soft_max": 7, "hard_max": 12},
        "boundless": {"label": "无涯", "description": "不设上限", "soft_max": 99, "hard_max": 999},
        "custom":  {"label": "自定义", "description": "逐项配置", "soft_max": 3, "hard_max": 6},
    },
    "phases": {
        "expand_zero": {"model": "deepseek-chat", "temperature": 1.4, "max_tokens": 1400},
        "expand_one":  {"model": "deepseek-chat", "temperature": 0.9, "max_tokens": 1400},
        "ing":         {"model": "deepseek-reasoner", "max_tokens": 5000},
        "he":          {"model": "deepseek-chat", "temperature": 0.4, "max_tokens": 2500},
        "check_all":   {"model": "deepseek-chat", "temperature": 0.2, "max_tokens": 1500},
    },
    "output": {
        "save_dir": "outputs",
        "verbose": True,
        "export_json": True,
    },
}


# ============================================================
# 交互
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
        """选择起点：从 0 起、从 1 起、从 all 起。"""
        timeout = 10
        print("\n" + "=" * 64)
        print("  选择起点")
        print("=" * 64)
        print("  [1] 从 0 起（阴 · 潜能有边）")
        print("  [2] 从 1 起（阳 · 结构有边）")
        print("  [3] 从 all 起（全息 · 一切已在）")
        print("  [4] 随机（由此刻决定）")
        print("=" * 64)
        print(f"  {timeout:.0f}秒未输入将自动选择从 0 起")
        print("=" * 64)
        try:
            raw = input_with_timeout("请选择 [1-4，回车=1]> ", timeout=timeout)
        except (EOFError, KeyboardInterrupt):
            raw = None
        if raw is None:
            return "zero"
        choice = raw.strip() or "1"
        if choice == "2":
            return "one"
        if choice == "3":
            return "all"
        if choice == "4":
            import random
            return random.choice(["zero", "one"])
        return "zero"

    @staticmethod
    def ask_continue(layer, amp_count, thread_count, timeout=10.0) -> str:
        print("\n" + "-" * 64)
        print(f"  第 {layer} 层完成 | & 融合 {amp_count} 次 | 线头 {thread_count} 条")
        print(f"  {timeout:.0f}秒后 .. 演化关联，嵌套下一层。可输入：")
        print("    [回车] 继续  [stop] 安住  [view] 看全景")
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

    @staticmethod
    def ask_thread(threads: List[str]) -> List[str]:
        if not threads:
            return []
        print("\n" + "=" * 64)
        print("  🌊 悬空的线头（……）")
        print("=" * 64)
        print("  可回应，可直接回车跳过")
        print("=" * 64)
        supplements = []
        for i, th in enumerate(threads[:1], 1):
            print(f"\n[{i}] {th}")
            try:
                ans = input("你的回应> ").strip()
            except (EOFError, KeyboardInterrupt):
                continue
            if not ans or ans.lower() in ("skip", "跳过"):
                continue
            supplements.append(f"针对「{th[:40]}」：{ans}")
        return supplements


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
                        logger.warning("空 content，重试 %d/%d",
                                       attempt, self.max_retries)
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
    # 相 1：展开 Expand
    # ========================================================
    def _expand_zeros(self, seed_text: str, pool: dict) -> str:
        """从种子出发，尽可能穷尽当前的 0（阴）。不设边界。"""
        cfg = self.config["phases"]["expand_zero"]
        model = cfg.get("model") or self.default_model

        parts = [f"【种子】\n{seed_text}"]
        if pool["zeros"]:
            parts.append("【已展开的 0（阴）】")
            for z in pool["zeros"][-20:]:
                parts.append(f"- {z}")
        if pool["ones"]:
            parts.append("【已展开的 1（阳）】")
            for o in pool["ones"][-20:]:
                parts.append(f"- {o}")
        if pool["amp"]:
            parts.append("【已融合的 & 产物】")
            for a in pool["amp"][-10:]:
                parts.append(f"- [{a.get('type','?')}] {a.get('desc','')}")
        if pool["threads"]:
            parts.append("【悬空的线头】")
            for u in pool["threads"][-10:]:
                parts.append(f"- {u}")
        if pool["user_supplement"]:
            parts.append(f"【用户的回应】\n{pool['user_supplement']}")

        system = (
            "你是【0 · 阴】的展开者。\n"
            "0 是空无、未知、潜能、留白、未分化。\n"
            "\n"
            "你的任务：从种子出发，**尽可能穷尽**当前的 0 是什么。\n"
            "不设边界，不设上限，大胆发挥。\n"
            "把一切可能的空、潜、未定型之物，都展开出来。\n"
            "\n"
            "【规则】\n"
            "- 输出是一串 0 的候选，每条 30-60 字\n"
            "- 每条以 `- ` 开头，一行一条\n"
            "- 不要编号、不要标题、不要总结\n"
            "- 可以提 5 条，也可以提 20 条，取决于视野\n"
            "- 如果某条 0 与已知 0 重复，跳过\n"
            "- 可以显式标出 '...' 表示这里还可以继续，但先停住\n"
        )
        return self._call(system, "\n\n".join(parts),
                          cfg["temperature"], cfg["max_tokens"], model=model)

    def _expand_ones(self, seed_text: str, pool: dict) -> str:
        """从种子出发，尽可能穷尽当前的 1（阳）。"""
        cfg = self.config["phases"]["expand_one"]
        model = cfg.get("model") or self.default_model

        parts = [f"【种子】\n{seed_text}"]
        if pool["zeros"]:
            parts.append("【已展开的 0（阴）】")
            for z in pool["zeros"][-20:]:
                parts.append(f"- {z}")
        if pool["ones"]:
            parts.append("【已展开的 1（阳）】")
            for o in pool["ones"][-20:]:
                parts.append(f"- {o}")
        if pool["amp"]:
            parts.append("【已融合的 & 产物】")
            for a in pool["amp"][-10:]:
                parts.append(f"- [{a.get('type','?')}] {a.get('desc','')}")
        if pool["user_supplement"]:
            parts.append(f"【用户的回应】\n{pool['user_supplement']}")

        system = (
            "你是【1 · 阳】的展开者。\n"
            "1 是确定、存在、结构、肯定、已显形。\n"
            "\n"
            "你的任务：从种子出发，**尽可能穷尽**当前的 1 是什么。\n"
            "不设边界，不设上限，大胆发挥。\n"
            "把一切可能的确定、结构、已成型之物，都展开出来。\n"
            "\n"
            "【规则】\n"
            "- 输出是一串 1 的候选，每条 30-60 字\n"
            "- 每条以 `- ` 开头，一行一条\n"
            "- 不要编号、不要标题、不要总结\n"
            "- 可以提 5 条，也可以提 20 条\n"
            "- 与已知 1 重复的跳过\n"
            "- 可以显式标出 '...' 表示这里还可以继续，但先停住\n"
        )
        return self._call(system, "\n\n".join(parts),
                          cfg["temperature"], cfg["max_tokens"], model=model)

    @staticmethod
    def _extract_bullets(text: str) -> List[str]:
        """从 '-' 开头的行里提取条目。"""
        if not text:
            return []
        items = []
        for line in text.splitlines():
            line = line.strip()
            m = re.match(r"^[-•·]\s*(.+)$", line)
            if m:
                item = m.group(1).strip()
                # 去掉末尾的句号/分号
                item = re.sub(r"[。；;]+$", "", item).strip()
                if item and len(item) < 120:
                    items.append(item)
        return items

    def _merge_pool(self, pool: dict, new_zeros: List[str], new_ones: List[str]) -> Tuple[int, int]:
        """把新展开的 0/1 合入池子，返回（新增 0 数，新增 1 数）。"""
        added_z = 0
        for z in new_zeros:
            if not z:
                continue
            if any(z == x or z in x or x in z for x in pool["zeros"]):
                continue
            pool["zeros"].append(z)
            added_z += 1
        added_o = 0
        for o in new_ones:
            if not o:
                continue
            if any(o == x or o in x or x in o for x in pool["ones"]):
                continue
            pool["ones"].append(o)
            added_o += 1
        return added_z, added_o

    # ========================================================
    # 相 2：修行 ing
    # ========================================================
    def _phase_ing(self, seed_text: str, pool: dict) -> str:
        """ing：让 0 和 1 正面对撞，生成顿悟。"""
        cfg = self.config["phases"]["ing"]
        model = cfg.get("model") or self.default_model

        zeros_text = "\n".join(f"- {z}" for z in pool["zeros"][-30:]) or "（无）"
        ones_text = "\n".join(f"- {o}" for o in pool["ones"][-30:]) or "（无）"

        parts = [
            f"【种子】\n{seed_text}",
            f"【0 · 阴 · 当前展开】\n{zeros_text}",
            f"【1 · 阳 · 当前展开】\n{ones_text}",
        ]
        if pool["amp"]:
            parts.append("【已融合的 & 产物】")
            for a in pool["amp"][-10:]:
                parts.append(f"- [{a.get('type','?')}] {a.get('desc','')}")
        if pool["threads"]:
            parts.append("【悬空的线头（……）】")
            for u in pool["threads"][-10:]:
                parts.append(f"- {u}")
        if pool["user_supplement"]:
            parts.append(f"【用户的回应】\n{pool['user_supplement']}")

        system = (
            "你处于【ing · 修行对撞】。\n"
            "ing 是修行的进行态——顿悟、开悟发生的地方。\n"
            "\n"
            "阴（0）与阳（1）都摊在你面前。\n"
            "你的任务不是调和，而是让它们**正面对撞**。\n"
            "\n"
            "请按以下五步自然展开：\n"
            "\n"
            "一、让 0 和 1 各自把话说完。\n"
            "   0 看见了什么？1 看见了什么？\n"
            "   它们在哪里交错，在哪里错过？\n"
            "\n"
            "二、把两边各推到极端。\n"
            "   纯 0 会走向哪里？纯 1 会走向哪里？\n"
            "   不留余地，推到尽头。\n"
            "\n"
            "三、找反转点。\n"
            "   什么条件下 0 转为 1，1 转为 0？\n"
            "   这里往往就是顿悟的位置。\n"
            "\n"
            "四、让对撞生成新东西。\n"
            "   不是折中，是生成——\n"
            "   一种原本既不在 0 里、也不在 1 里的新存在。\n"
            "   如果这一轮没有生成新东西，就老实说'此处未生'。\n"
            "\n"
            "五、标出撞不动的地方。\n"
            "   哪些 0-1 对撞在这一轮撞不开？\n"
            "   用 '&' 显式标记。\n"
            "   用 '...' 标记尚未完成、可以继续的方向。\n"
            "   用 '/' 标记正在进入的转化。\n"
            "\n"
            "语气：像修行者，不煽情、不客服、不故作高深。\n"
        )
        result = self._call(system, "\n\n".join(parts), 0.7,
                            cfg["max_tokens"], model=model)
        if not result or len(result.strip()) < 100:
            logger.warning("ing 输出异常，返回降级")
            return f"（ing 未生成，种子停留）\n\n{seed_text}"
        return result

    # ========================================================
    # 相 3：融合 &
    # ========================================================
    def _phase_he(self, seed_text: str, ring: str, pool: dict) -> dict:
        """& 融合：从对撞中融合出「一个」新 0 或新 1。

        返回：
            {
              "type": "0"|"1",         # 融合产物的极性
              "desc": "...",           # 产物描述
              "reason": "...",         # 为什么是这个极性
              "amp": [...],            # 沉淀的 & 印记
              "threads": [...],        # 悬空线头
              "meta": [...]            # 元反思
            }
        """
        cfg = self.config["phases"]["he"]
        model = cfg.get("model") or self.default_model

        existing_amp = "\n".join(
            f"- [{a.get('type','?')}] {a.get('desc','')}" for a in pool["amp"][-15:]
        ) or "（无）"

        existing_threads = "\n".join(
            f"- {u}" for u in pool["threads"][-15:]
        ) or "（无）"

        parts = [
            f"【种子】\n{seed_text}",
            f"【ing · 修行对撞的输出】\n{ring}",
            f"【已存在的 & 印记】\n{existing_amp}",
            f"【已存在的线头】\n{existing_threads}",
        ]

        system = (
            "你处于【& · 阴阳结合】。\n"
            "& 是阴阳相合——融合、生成、产物。\n"
            "\n"
            "上一阶段 ing 刚刚完成对撞。\n"
            "你的任务：从对撞的余烬里，融合出**一个**新产物。\n"
            "\n"
            "这个产物只能是一个：\n"
            "  · 要么是一个新的 1（阳）——它意味着对撞收敛出确定、结构、肯定\n"
            "  · 要么是一个新的 0（阴）——它意味着对撞揭示出新的潜能、留白、未知\n"
            "\n"
            "它不能是两者相加，不能是折中，不能是列表。\n"
            "它必须是**一个**东西。\n"
            "\n"
            "另外要做的：\n"
            "  · 识别 & 印记：从 ing 输出里提炼不可消解的阴阳结合\n"
            "    每条标类型：logical / ontological / structural / axiological / pseudo\n"
            "  · 提取悬空线头：ing 里暗示了但没走完的方向\n"
            "  · 元反思（可选）\n"
            "\n"
            "输出严格 JSON：\n"
            "{\n"
            '  "type": "0" 或 "1",\n'
            '  "desc": "融合产物的描述，50字以内",\n'
            '  "reason": "为什么它是 0 或 1，60字以内",\n'
            '  "amp": [\n'
            '    {"type": "ontological", "desc": "..."},\n'
            '    ...\n'
            "  ],\n"
            '  "threads": ["...", "..."],\n'
            '  "meta": ["..."]\n'
            "}\n"
            "\n"
            "规则：\n"
            "- type 只能是 '0' 或 '1'\n"
            "- desc 必须是**一个**清晰的东西，不是一堆\n"
            "- 若这一轮确实未能融合出产物，type 取 '0'，desc 写'未定'，reason 说明为何未定\n"
            "- amp/threads/meta 允许为空数组\n"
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

        # 校验 type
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
    # 相 4：all 判据
    # ========================================================
    def _check_all(self, seed_text: str, product: dict, pool: dict,
                   prev_products: List[dict]) -> dict:
        """判断这个融合产物是否就是 all。"""
        cfg = self.config["phases"]["check_all"]
        model = cfg.get("model") or self.default_model

        # 最近几轮的产物
        recent = []
        for p in prev_products[-3:]:
            recent.append(f"- [{p.get('type','?')}] {p.get('desc','')}")
        recent_text = "\n".join(recent) or "（无，这是第一层）"

        parts = [
            f"【种子】\n{seed_text}",
            f"【本层融合产物】\n类型: {product.get('type','?')}\n描述: {product.get('desc','')}\n理由: {product.get('reason','')}",
            f"【最近几层的产物】\n{recent_text}",
            f"【当前的 0 池大小】{len(pool['zeros'])}",
            f"【当前的 1 池大小】{len(pool['ones'])}",
            f"【当前的 & 印记数】{len(pool['amp'])}",
            f"【当前的悬空线头数】{len(pool['threads'])}",
        ]

        system = (
            "你是 all 判据的观察者。\n"
            "\n"
            "all 是 DGTF 的终态——全息整合、整体收敛。\n"
            "all 会演化成一个 1——一个确定的、不再分裂的产物。\n"
            "\n"
            "你要判断：本层的融合产物，是否**已经就是 all**？\n"
            "\n"
            "判据（几条同时满足才算 all）：\n"
            "1. 它同时容纳了当前所有重要的 0 和 1\n"
            "2. 它不再需要往下分裂出新的 0 或 1\n"
            "3. 它与最近几层的产物已经稳定（不再变化）\n"
            "4. 悬空的线头已经极少或已都能被它接纳\n"
            "\n"
            "严格 JSON 输出：\n"
            "{\n"
            '  "is_all": true 或 false,\n'
            '  "confidence": 0.0 到 1.0,\n'
            '  "why": "理由，100字以内"\n'
            "}\n"
            "\n"
            "宁可保守，不要轻判。多数情况下应该是 false。\n"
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
        # 双重保险：置信度低于 0.75 视为否
        if conf < 0.75:
            is_all = False
        return {
            "is_all": is_all,
            "confidence": conf,
            "why": str(data.get("why", ""))[:200],
        }

    # ========================================================
    # all 全景
    # ========================================================
    def _render_all_view(self, question, layers_data, pool, stop_reason) -> str:
        products_text = []
        for ld in layers_data:
            n = ld["layer"]
            p = ld.get("product", {})
            products_text.append(
                f"第 {n} 层 · [{p.get('type','?')}] {p.get('desc','')}"
            )

        amp_text = "\n".join(
            f"- [{AMP_TYPES.get(a.get('type','ontological'),'?')}] {a.get('desc','')}"
            for a in pool["amp"][-20:]
        ) or "（无 & 印记）"

        threads_text = "\n".join(
            f"- {u}" for u in pool["threads"][-15:]
        ) or "（无线头悬空）"

        prompt = f"""你是 DGTF 的 (all) 旁观者。

请生成一张"此刻的 (all)"——这不是终点报告，是当下的全景。

【原始问题】
{question}

【嵌套层数】
{len(layers_data)} 层

【安住原因】
{stop_reason}

【每层的融合产物】
{chr(10).join(products_text) if products_text else '（无）'}

【此刻的 & 印记】
{amp_text}

【悬空的线头】
{threads_text}

════════════════════════════════════════════════════════════
严格按以下三段输出。不加别的段落。

## 一、全息现状
用 5-8 句话描述此刻的全息。
- 0 与 1 展开了什么？
- ing 对撞出了什么？
- & 融合出了什么？这一产物距离真正的 all 还有多远？
不说"综上所述"。不给"最终答案"。这不是终点。

## 二、此刻的 & 印记
逐条列出仍存在的 & 印记：
- [类型] 印记是什么
- 为什么不能消解
- 与之相处的实际做法

## 三、悬空的线头（……）
3-5 条。每条一句话：它是什么、从哪里来、通向哪里。
最后以"若要续此缘，可从 X 处接上"收尾。

语气：
- 清醒、克制、不煽情。
- 禁止用"回望""修行""旅程""探索""或许"。
- 允许以"……"结尾。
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
    # 主流程：嵌套递归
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

        # 起点选择
        if interaction_enabled and self.config["interaction"].get("ask_origin", True):
            origin = Interaction.ask_origin()
        else:
            origin = "zero"

        print(f"\n{'=' * 64}")
        print(f"🤔 提问: {question}")
        print(f"{'=' * 64}")
        print(f"   节奏: {self.mode_cfg['label']} | 软 {soft_max} | 硬 {hard_max}")
        print(f"   起点: {origin}")
        print(f"   0/1 展开: {self.config['phases']['expand_zero'].get('model', self.default_model)}"
              f" | ing: {self.config['phases']['ing'].get('model', self.default_model)}"
              f" | &: {self.config['phases']['he'].get('model', self.default_model)}")

        # 池子
        pool: Dict[str, Any] = {
            "zeros": [],
            "ones": [],
            "amp": [],
            "threads": [],
            "meta": [],
            "user_supplement": "",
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
            print(f"   池: 0 有 {len(pool['zeros'])} | 1 有 {len(pool['ones'])} "
                  f"| & 融合 {len(pool['amp'])} | 线头 {len(pool['threads'])}")

            # ========== 展开 Expand ==========
            print(f"\n🌌 [展开] 尽可能穷尽当前的 0 和 1...")
            if origin == "one":
                # 先 1 后 0
                r_ones_raw = self._expand_ones(seed_text, pool)
                print(f"\n☀️ [1 · 阳]\n{r_ones_raw}\n" if self.config["output"]["verbose"] else "")
                new_ones = self._extract_bullets(r_ones_raw)

                r_zeros_raw = self._expand_zeros(seed_text, pool)
                print(f"\n💧 [0 · 阴]\n{r_zeros_raw}\n" if self.config["output"]["verbose"] else "")
                new_zeros = self._extract_bullets(r_zeros_raw)

            elif origin == "all":
                # 直接注入 all 作为种子，再展开
                all_seed = f"【all 起点】当前问题作为 all 的显现：{seed_text}"
                r_zeros_raw = self._expand_zeros(all_seed, pool)
                new_zeros = self._extract_bullets(r_zeros_raw)
                r_ones_raw = self._expand_ones(all_seed, pool)
                new_ones = self._extract_bullets(r_ones_raw)

            else:  # zero
                r_zeros_raw = self._expand_zeros(seed_text, pool)
                print(f"\n💧 [0 · 阴]\n{r_zeros_raw}\n" if self.config["output"]["verbose"] else "")
                new_zeros = self._extract_bullets(r_zeros_raw)

                r_ones_raw = self._expand_ones(seed_text, pool)
                print(f"\n☀️ [1 · 阳]\n{r_ones_raw}\n" if self.config["output"]["verbose"] else "")
                new_ones = self._extract_bullets(r_ones_raw)

            added_z, added_o = self._merge_pool(pool, new_zeros, new_ones)
            print(f"   ➕ 新展开：0 增 {added_z} | 1 增 {added_o}")
            print(f"   📊 池累计：0 有 {len(pool['zeros'])} | 1 有 {len(pool['ones'])}")

            # ========== 修行 ing ==========
            print(f"\n🌀 [ing · 修行对撞] 让 0 与 1 正面对撞...")
            ring = self._phase_ing(seed_text, pool)
            print(f"\n   🔥 [ing·修行]\n{ring}\n")

            # ========== 融合 & ==========
            print(f"🧘 [& · 融合] 从对撞中融合出「一个」新产物...")
            product = self._phase_he(seed_text, ring, pool)
            ptype = product.get("type", "?")
            pdesc = product.get("desc", "")
            preason = product.get("reason", "")
            polarity_label = "1（阳）" if ptype == "1" else "0（阴）" if ptype == "0" else "?"
            print(f"\n   ✨ [融合产物] 类型={polarity_label}")
            print(f"      描述：{pdesc}")
            print(f"      理由：{preason}\n")

            # 应用 & 印记
            for a in product.get("amp", []):
                a_type = str(a.get("type", "ontological")).lower()
                a_desc = str(a.get("desc", "")).strip()
                if not a_desc:
                    continue
                if any(a_desc == x.get("desc") for x in pool["amp"]):
                    continue
                pool["amp"].append({
                    "type": a_type if a_type in AMP_TYPES else "ontological",
                    "desc": a_desc,
                    "layer": layer,
                })
                print(f"       ➕ & 印记 [{AMP_TYPES.get(a_type,'?')}] {a_desc[:50]}")

            # 应用线头
            added_th = 0
            for t in product.get("threads", []):
                t = str(t).strip()
                if not t:
                    continue
                if any(t == x or t in x or x in t for x in pool["threads"]):
                    continue
                pool["threads"].append(t)
                added_th += 1
            if added_th:
                print(f"       ➕ 悬空线头 新增 {added_th}")

            # 应用元反思
            for m in product.get("meta", []):
                m = str(m).strip()
                if m and m not in pool["meta"]:
                    pool["meta"].append(m)

            # ========== all 判据 ==========
            print(f"\n🔍 [all 判据] 判断产物是否已经就是 all...")
            all_check = self._check_all(seed_text, product, pool, prev_products)
            print(f"   → is_all={all_check['is_all']} | "
                  f"confidence={all_check['confidence']:.2f}")
            print(f"   → {all_check['why']}")

            # 记录本层
            layers_data.append({
                "layer": layer,
                "seed": seed_text,
                "expand_zeros_raw": r_zeros_raw if origin != "one" else r_zeros_raw,
                "expand_ones_raw": r_ones_raw if origin != "one" else r_ones_raw,
                "ing": ring,
                "product": product,
                "all_check": all_check,
            })
            prev_products.append(product)

            # ========== 收敛判断 ==========
            if all_check["is_all"]:
                stop_reason = (f"第 {layer} 层：融合产物确定为 all "
                               f"（confidence={all_check['confidence']:.2f}）")
                print(f"\n🌈 {stop_reason}")
                print(f"🌈 此刻的产物演化成一个 1：{pdesc}")
                break

            # ========== 用户交互 ==========
            if interaction_enabled:
                if pool["threads"] and layer < hard_max:
                    recent = pool["threads"][-2:]
                    supplements = Interaction.ask_thread(recent)
                    if supplements:
                        pool["user_supplement"] = "\n".join(supplements)

                choice = Interaction.ask_continue(layer, len(pool["amp"]),
                                                  len(pool["threads"]))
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

            # ========== 嵌套：产物作为下一层种子 ==========
            seed_text = f"【上一层的融合产物】\n类型: {ptype}\n描述: {pdesc}\n理由: {preason}"
            print(f"\n   .. 演化关联 → 产物作为第 {layer + 1} 层种子")
            print(f"   ... 递归链接 → 进入第 {layer + 1} 层")
            layer += 1

        # ========== 收束 ==========
        elapsed = time.time() - start
        print(f"\n{'=' * 64}")
        print(f"✨ 嵌套完成 | 耗时 {elapsed:.1f}s | 共 {len(layers_data)} 层")
        print(f"🌙 安住原因: {stop_reason}")
        print(f"📊 {self.total_calls} 次 LLM | {self.total_tokens} tokens")
        print(f"{'=' * 64}")

        # 显示最终产物链
        if prev_products:
            print("\n🔗 融合产物链：")
            for i, p in enumerate(prev_products, 1):
                t = p.get("type", "?")
                d = p.get("desc", "")
                print(f"   第 {i} 层 → [{t}] {d}")

        # 显示 & 印记
        if pool["amp"]:
            print("\n🧘 此刻共存的 & 印记：")
            by_type: Dict[str, list] = {}
            for a in pool["amp"]:
                by_type.setdefault(a.get("type", "ontological"), []).append(a)
            for t, items in by_type.items():
                print(f"\n   【{AMP_TYPES.get(t, t)}】")
                for i, a in enumerate(items, 1):
                    print(f"     {i}. {a.get('desc', '')}")

        # 显示悬空线头
        if pool["threads"]:
            print(f"\n🌊 悬空的线头（……）：")
            for i, u in enumerate(pool["threads"], 1):
                print(f"     {i}. {u}")

        if pool["meta"]:
            print(f"\n🌐 元反思：")
            for i, m in enumerate(pool["meta"], 1):
                print(f"     {i}. {m}")

        # 全息全景
        all_view = ""
        if layers_data:
            print("\n🎯 生成 (all) · 此刻的全景...")
            all_view = self._render_all_view(question, layers_data, pool, stop_reason)
            print(f"\n{'=' * 64}\n🎯 此刻的 (all)\n{'=' * 64}")
            print(all_view)
            print(f"{'=' * 64}\n")

        self._save(question, layers_data, pool, stop_reason, all_view)
        return prev_products[-1].get("desc", "") if prev_products else ""

    # ---------- 保存 ----------
    def _save(self, question, layers_data, pool, stop_reason, all_view):
        save_dir = Path(self.config["output"]["save_dir"])
        save_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_q = "".join(c for c in question[:20]
                         if c.isalnum() or c in "，。？ ") or "question"
        path = save_dir / f"{ts}_{safe_q}.md"

        with open(path, "w", encoding="utf-8") as f:
            f.write("# DGTF v6.0 · 嵌套递归流转记录\n\n")
            f.write(f"**时间**: {datetime.now().isoformat()}\n\n")
            f.write(f"**问题**: {question}\n\n")
            f.write(f"**节奏**: {self.mode_cfg['label']}\n\n")
            f.write(f"**层数**: {len(layers_data)} 层\n\n")
            f.write(f"**安住原因**: {stop_reason}\n\n")
            f.write(f"**资源**: {self.total_calls} 次 LLM | {self.total_tokens} tokens\n\n")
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
                ac = ld["all_check"]
                f.write(f"**【all 判据】**\n\n")
                f.write(f"- is_all：{ac['is_all']}\n")
                f.write(f"- confidence：{ac['confidence']}\n")
                f.write(f"- why：{ac['why']}\n\n")
                f.write("---\n\n")

            if pool["amp"]:
                f.write("## 🧘 & 印记\n\n")
                for i, a in enumerate(pool["amp"], 1):
                    f.write(f"{i}. [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}\n")
                f.write("\n")

            if pool["threads"]:
                f.write("## 🌊 悬空线头（……）\n\n")
                for i, u in enumerate(pool["threads"], 1):
                    f.write(f"{i}. {u}\n")
                f.write("\n")

            if pool["meta"]:
                f.write("## 🌐 元反思\n\n")
                for i, m in enumerate(pool["meta"], 1):
                    f.write(f"{i}. {m}\n")
                f.write("\n")

        print(f"📁 已保存: {path}")

        if self.config["output"].get("export_json", True):
            json_path = save_dir / f"{ts}_{safe_q}.json"
            with open(json_path, "w", encoding="utf-8") as jf:
                json.dump({
                    "meta": {
                        "version": "v6.0",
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


# ============================================================
# CLI
# ============================================================
def main():
    parser = argparse.ArgumentParser(
        description="DGTF 道生三阶模型 v6.0 · 嵌套递归·全息收敛"
    )
    parser.add_argument("question", nargs="*", help="问题")
    parser.add_argument("-c", "--config", default="dgtf_config.yaml")
    parser.add_argument("--auto", action="store_true", help="关闭交互")
    parser.add_argument("--quiet", action="store_true", help="关闭 verbose")
    parser.add_argument("--debug", action="store_true", help="调试日志")
    parser.add_argument("--origin", default="zero",
                        choices=["zero", "one", "all"],
                        help="起点：从 0 起 / 从 1 起 / 从 all 起")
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