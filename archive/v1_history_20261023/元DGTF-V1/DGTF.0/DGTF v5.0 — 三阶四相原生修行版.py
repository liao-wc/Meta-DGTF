#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DGTF v5.0 — 三阶四相原生版

三阶原型：
    1/ing...0.1.1...10&...0
    0/ing...1.1.1...10&...1
    1/ing...0/ing...1/ing...1...(all)

符号：
    0    = 阴（空无、未知、潜能、留白）
    1    = 阳（确定、存在、结构、肯定）
    ing  = 修行（阴阳对撞、顿悟、开悟的进行态）
    &    = 阴阳结合（对立统一、张力共存的印记）
    /    = 转化
    ...  = 递归链接（通向下一轮）
    ..   = 演化关联（横向积累）
    (all)= 全息整合、整体收敛

四相闭环：
    第 N 轮：
    ┌───────────────────────┐
    │ [0·阴]   潜能留白     │
    │ [1·阳]   结构确定     │
    │ [ing]    修行对撞     │  ← 阴阳相冲，顿悟生成
    │ [&]      阴阳结合     │  ← 不可消解的对立统一
    └───────────┬───────────┘
                │ ... 递归链接
                ↓
              第 N+1 轮

    .. 演化关联：横向积累到"线头池"，供后续轮次调用
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import os
import re
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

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


# ============================================================
# 哲学宣言
# ============================================================
PHILOSOPHY = """
════════════════════════════════════════════════════════════
  道生三阶模型 (DGTF) · v5.0
  1/ing...0.1.1...10&...0
  0/ing...1.1.1...10&...1
  1/ing...0/ing...1/ing...1...(all)
════════════════════════════════════════════════════════════
  0    阴   ——  空无、未知、潜能、留白
  1    阳   ——  确定、存在、结构、肯定
  ing  修行 ——  阴阳对撞，顿悟、开悟的进行态
  &    结合 ——  阴阳相合，对立统一的印记
  /    转化 ——  进入下一步
  ...  递归 ——  通向下一轮
  ..   演化 ——  横向积累到线头池
  (all) 整体 ——  全息整合

  三阶闭环：
      起 —— 从阳入阴（1 → ing → 0）
      承 —— 从阴出阳（0 → ing → 1）
      合 —— 阴阳互根（0 ↔ ing ↔ 1 ↔ ing ↔ ... → all）

  驱动模型的力量，且视为所谓的"道"。
  模型本身只是"可道之道"。
  真正的道，永远大于一切符号"系统"。
  它不在别处，就在此刻思想生成的过程之中。

  ——请勿把本模型僵化为新的教条。
════════════════════════════════════════════════════════════
"""


def setup_logging(verbose: bool = False):
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    for noisy in ("httpx", "httpx2", "httpcore", "openai", "urllib3"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


# ============================================================
# 常量
# ============================================================
PHILO_MARKERS = ("你指", "你希望", "什么条件", "对你而言",
                 "如何理解", "为什么", "意味着什么")

# & 的张力的五类（阴阳结合的形态）
AMP_TYPES = {
    "logical":     {"label": "逻辑性", "advice": "承认并绕行"},
    "ontological": {"label": "存在论", "advice": "与之共存"},
    "structural":  {"label": "结构性", "advice": "标注有效期"},
    "axiological": {"label": "价值性", "advice": "每次重新权衡"},
    "pseudo":      {"label": "伪合",   "advice": "重分类"},
}


# ============================================================
# API Key
# ============================================================
def resolve_api_key(cfg: dict) -> str:
    env_key = (os.getenv("DGTF_API_KEY") or os.getenv("OPENAI_API_KEY") or "").strip()
    if env_key:
        return env_key
    cfg_key = (cfg.get("key") or "").strip()
    placeholders = {"", "sk-xxx", "your-key", "env:DGTF_API_KEY", "REPLACE_ME"}
    if cfg_key and cfg_key not in placeholders:
        logger.warning("配置文件检测到明文 API Key。强烈建议改用环境变量 DGTF_API_KEY。")
        return cfg_key
    raise RuntimeError("未找到 API 密钥。请设置环境变量 DGTF_API_KEY 或 OPENAI_API_KEY。")


# ============================================================
# 倒计时输入
# ============================================================
def input_with_timeout(prompt: str = "", timeout: float = 10.0) -> Optional[str]:
    if sys.platform == "win32":
        return _input_win(prompt, timeout)
    return _input_unix(prompt, timeout)


def _input_win(prompt: str, timeout: float) -> Optional[str]:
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

    def redraw(rem: int):
        line = f"\r{prompt}[{rem:>2d}s] {''.join(chars)}"
        line = line + " " * max(0, 100 - len(line))
        sys.stdout.write(line)
        sys.stdout.flush()

    while True:
        remaining = timeout - (time.time() - start)
        if remaining <= 0:
            sys.stdout.write(f"\r{prompt}[超时，自动继续]" + " " * 60 + "\n")
            sys.stdout.flush()
            return None
        ri = int(remaining) + 1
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


def _input_unix(prompt: str, timeout: float) -> Optional[str]:
    try:
        import select
        import termios
        import tty
    except ImportError:
        try:
            return input(prompt)
        except (EOFError, KeyboardInterrupt):
            return None
    chars: List[str] = []
    start = time.time()
    last = None
    fd = sys.stdin.fileno()
    try:
        old = termios.tcgetattr(fd)
        tty.setraw(fd)
    except Exception:
        try:
            ready, _, _ = select.select([sys.stdin], [], [], timeout)
            if ready:
                return sys.stdin.readline().rstrip("\n")
            print(f"  （{timeout:.0f}秒未输入，自动继续）")
            return None
        except Exception:
            return None

    def redraw(rem: int):
        line = f"\r{prompt}[{rem:>2d}s] {''.join(chars)}"
        line = line + " " * max(0, 100 - len(line))
        sys.stdout.write(line)
        sys.stdout.flush()

    try:
        while True:
            remaining = timeout - (time.time() - start)
            if remaining <= 0:
                sys.stdout.write(f"\r{prompt}[超时，自动继续]" + " " * 60 + "\n")
                sys.stdout.flush()
                return None
            ri = int(remaining) + 1
            if ri != last:
                redraw(ri)
                last = ri
            ready, _, _ = select.select([sys.stdin], [], [], 0.05)
            if ready:
                ch = sys.stdin.read(1)
                if ch == "\x03":
                    raise KeyboardInterrupt
                if ch in ("\n", "\r"):
                    sys.stdout.write("\n")
                    sys.stdout.flush()
                    return "".join(chars)
                if ch in ("\x7f", "\x08"):
                    if chars:
                        chars.pop()
                        redraw(ri)
                elif ch == "\x04":
                    sys.stdout.write("\n")
                    sys.stdout.flush()
                    return None
                else:
                    chars.append(ch)
                    sys.stdout.write(ch)
                    sys.stdout.flush()
    finally:
        try:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)
        except Exception:
            pass


# ============================================================
# 默认配置
# ============================================================
DEFAULT_CONFIG: Dict[str, Any] = {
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
    },
    "modes": {
        "instant": {"label": "一念", "description": "1轮",  "soft_max": 1, "hard_max": 1},
        "flow":    {"label": "流转", "description": "3轮",  "soft_max": 3, "hard_max": 5},
        "deep":    {"label": "深潜", "description": "7轮",  "soft_max": 7, "hard_max": 12},
        "custom":  {"label": "自定义", "description": "逐项配置", "soft_max": 3, "hard_max": 6},
    },
    # 四相：阴 / 阳 / 修行 / 结合
    "phases": {
        "yin": {
            "label": "0 · 阴",
            "model": "deepseek-chat",
            "temperature": 1.3,
            "max_tokens": 1400,
        },
        "yang": {
            "label": "1 · 阳",
            "model": "deepseek-reasoner",
            "max_tokens": 2500,
        },
        "ing": {
            "label": "ing · 修行对撞",
            "model": "deepseek-reasoner",
            "max_tokens": 5000,
        },
        "he": {
            "label": "& · 阴阳结合",
            "model": "deepseek-chat",
            "temperature": 0.4,
            "max_tokens": 2500,
        },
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
        order = ["instant", "flow", "deep", "custom"]
        for i, key in enumerate(order, 1):
            m = modes[key]
            marker = " ← 默认" if key == "flow" else ""
            print(f"  [{i}] {m['label']}：{m['description']}{marker}")
        print("=" * 64)
        print(f"  {timeout:.0f}秒未输入将自动选择流转")
        print("=" * 64)
        try:
            raw = input_with_timeout("请选择 [1-4，回车=2]> ", timeout=timeout)
        except (EOFError, KeyboardInterrupt):
            raw = None
        if raw is None:
            choice = "2"
            print("   → 超时，自动选择：流转")
        else:
            choice = raw.strip() or "2"
        if choice not in ("1", "2", "3", "4"):
            print("   → 无效输入，使用默认：流转")
            choice = "2"
        key = order[int(choice) - 1]
        cfg = dict(modes[key])
        if key == "custom":
            cfg = Interaction.ask_custom(engine, cfg)
        print(f"\n✓ 已选：{cfg['label']} | "
              f"软上限 {cfg['soft_max']} | "
              f"硬上限 {cfg['hard_max']}")
        return cfg

    @staticmethod
    def ask_custom(engine, base: dict) -> dict:
        cfg = dict(base)
        print("\n--- 自定义节奏 ---")
        try:
            v = input(f"软上限轮数 [默认 {cfg['soft_max']}]> ").strip()
            if v:
                cfg["soft_max"] = max(1, int(v))
        except (ValueError, EOFError):
            pass
        try:
            v = input(f"硬上限轮数 [默认 {cfg['hard_max']}]> ").strip()
            if v:
                cfg["hard_max"] = max(cfg["soft_max"], int(v))
        except (ValueError, EOFError):
            pass
        return cfg

    @staticmethod
    def ask_continue(rnd, amp_count, unf_count, timeout=10.0) -> str:
        print("\n" + "-" * 64)
        print(f"  第 {rnd} 轮闭环完成 | & 结合 {amp_count} 条 | 线头 {unf_count} 条")
        print(f"  {timeout:.0f}秒后 ... 递归到下一轮。可输入：")
        print("    [回车] 继续  [stop] 安住  [1] 跳阴  [0] 跳阳")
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
        if cmd == "1":
            return "skip_yin"
        if cmd == "0":
            return "skip_yang"
        return "continue"

    @staticmethod
    def ask_thread(threads: List[str], max_q: int = 1) -> List[str]:
        """让用户对悬空的线头做回应——这是 .. 演化关联的用户侧接口。"""
        if not threads:
            return []
        threads = threads[:max_q]
        print("\n" + "=" * 64)
        print("  🌊 悬空的线头（……）")
        print("=" * 64)
        print("  可以回应，也可以直接回车跳过")
        print("=" * 64)
        supplements = []
        for i, th in enumerate(threads, 1):
            print(f"\n[{i}] {th}")
            try:
                ans = input("你的回应> ").strip()
            except (EOFError, KeyboardInterrupt):
                continue
            if not ans:
                continue
            if ans.lower() in ("skip", "跳过"):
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
        for section, val in user_cfg.items():
            if isinstance(val, dict) and section in merged:
                merged[section].update(val)
            else:
                merged[section] = val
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
            system += "\n\n【重要】只输出一个合法 JSON 对象，不要输出任何其他文字。"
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
                        logger.warning("空 content，attempt=%d/%d，重试",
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
    # 四相
    # ========================================================

    # ---------- 【0 · 阴】 ----------
    def _phase_yin(self, question, pool: dict, temp_override=None) -> str:
        cfg = self.config["phases"]["yin"]
        temp = temp_override if temp_override is not None else cfg["temperature"]
        model = cfg.get("model") or self.default_model

        parts = [f"【原始问题】\n{question}"]
        if pool["last_ing"]:
            parts.append(f"【上一轮 ing · 修行后的余音】\n{pool['last_ing']}")
        if pool["amp"]:
            parts.append("【此刻阴阳结合的 & 印记】")
            for a in pool["amp"]:
                t = AMP_TYPES.get(a.get("type", "ontological"), {})
                parts.append(f"- [{t.get('label','?')}] {a.get('desc','')}")
        if pool["threads"]:
            parts.append("【悬空的线头】")
            for u in pool["threads"]:
                parts.append(f"- {u}")
        if pool["user_supplement"]:
            parts.append(f"【用户的回应】\n{pool['user_supplement']}")

        system = (
            "你处于【0 · 阴】。\n"
            "0 是空无、未知、潜能、留白。\n"
            "阴者，静也，柔也，藏也。\n"
            "\n"
            "你的任务是让思想回到未分化的状态——\n"
            "不急于成型，不急于给出答案。\n"
            "可以让意象自然浮动，可以让方向擦肩而过，可以停在空中。\n"
            "\n"
            "若这一轮没什么可说，就留白。\n"
            "留白不是失败，留白就是阴本身。\n"
            "\n"
            "【规则】\n"
            "- 不要下结论，不要用 '## '、'第一步'、'###' 这类结构标记\n"
            "- 直接输出跳跃性段落\n"
            "- 可以用 '...' 表示这里可以继续但选择停下\n"
            "- 可以用 '/' 表示正在进入转化\n"
            "- 若引用上轮信息，只取内容，不要沿用格式\n"
        )
        return self._call(system, "\n\n".join(parts), temp,
                          cfg["max_tokens"], model=model)

    # ---------- 【1 · 阳】 ----------
    def _phase_yang(self, question, r_yin: str, pool: dict) -> str:
        cfg = self.config["phases"]["yang"]
        model = cfg.get("model") or self.default_model

        parts = [
            f"【原始问题】\n{question}",
            f"【阴之所藏（0 态）】\n{r_yin}",
        ]
        if pool["amp"]:
            parts.append("【此刻阴阳结合的 & 印记（不要试图消解）】")
            for a in pool["amp"]:
                t = AMP_TYPES.get(a.get("type", "ontological"), {})
                parts.append(f"- [{t.get('label','?')}] {a.get('desc','')}")
        if pool["user_supplement"]:
            parts.append(f"【用户的回应】\n{pool['user_supplement']}")

        system = (
            "你处于【1 · 阳】。\n"
            "1 是确定、存在、结构、肯定。\n"
            "阳者，动也，刚也，显也。\n"
            "\n"
            "你的任务是从阴的流动中，给出最确定的判断。\n"
            "不要打太极，不要和稀泥。给出硬判断。\n"
            "\n"
            "若此刻确实无法确定，就说'此处留白'——\n"
            "这不是逃避，是对阴的诚实。\n"
            "\n"
            "【规则】\n"
            "- 【& 印记】是阴阳结合后的永久性矛盾，不要试图解决，只需承认\n"
            "- 只取上轮的信息内容，不要沿用格式\n"
        )
        return self._call(system, "\n\n".join(parts), 0.2,
                          cfg["max_tokens"], model=model)

    # ---------- 【ing · 修行对撞】 ----------
    def _phase_ing(self, question, r_yin: str, r_yang: str, pool: dict) -> str:
        """ing 是修行——让阴和阳正面对撞，是顿悟生成的过程。"""
        cfg = self.config["phases"]["ing"]
        model = cfg.get("model") or self.default_model

        parts = [
            f"【原始问题】\n{question}",
            f"【阴 · 0 态】\n{r_yin}",
            f"【阳 · 1 态】\n{r_yang}",
        ]
        if pool["amp"]:
            parts.append("【此刻的 & 印记】")
            for a in pool["amp"]:
                t = AMP_TYPES.get(a.get("type", "ontological"), {})
                parts.append(f"- [{t.get('label','?')}] {a.get('desc','')}")
        if pool["threads"]:
            parts.append("【悬空的线头】")
            for u in pool["threads"]:
                parts.append(f"- {u}")
        if pool["user_supplement"]:
            parts.append(f"【用户的回应】\n{pool['user_supplement']}")

        system = (
            "你处于【ing · 修行对撞】。\n"
            "ing 是修行的进行态——顿悟、开悟的过程。\n"
            "\n"
            "阴（0）是潜能与留白，阳（1）是确定与结构。\n"
            "你的任务不是调和它们，而是让它们正面对撞。\n"
            "撞出来的火花，叫顿悟。\n"
            "撞不动的地方，叫结合——留给下一步的 & 态去沉淀。\n"
            "\n"
            "按以下五步自然展开（这是引导，不是死模板）：\n"
            "\n"
            "一、让阴和阳各自把话说完\n"
            "   阴看见了什么，阳看见了什么，两者在哪里交错、在哪里错过。\n"
            "\n"
            "二、把两边各推到极端\n"
            "   纯阴会走向哪里，纯阳会走向哪里。不要保留余地。\n"
            "\n"
            "三、找到反转点\n"
            "   什么条件下，阴转为阳、阳转为阴。\n"
            "   这里往往就是顿悟发生的地方。\n"
            "\n"
            "四、让对撞的产物成形\n"
            "   不是折中，是生成——一种原本不在阴或阳里的新东西。\n"
            "   如果没有新东西产生，就老实说'此处未生'。\n"
            "\n"
            "五、标出撞不动的地方\n"
            "   哪些矛盾在这一轮撞不开，需要留给 & 去沉淀。\n"
            "   用 '&' 显式标记这些地方。\n"
            "   用 '...' 标记尚未完成、可以继续的方向。\n"
            "   用 '/' 标记正在进入的转化。\n"
            "\n"
            "语气：像一个修行者，不煽情、不客服，也不故作高深。\n"
        )
        result = self._call(system, "\n\n".join(parts), 0.7,
                            cfg["max_tokens"], model=model)
        if not result or len(result.strip()) < 100:
            logger.warning("ing 态输出异常（长度=%d），降级用阳的内容", len(result or ""))
            return f"（ing 态异常，以下为阳的内容）\n\n{r_yang}"
        return result

    # ---------- 【& · 阴阳结合】 ----------
    def _phase_he(self, question, ring_output: str, pool: dict) -> dict:
        """& 是阴阳结合的沉淀——从 ing 里提取出不可消解的对立统一。

        这是独立的一段生成，不是"检测器"——它本身就是一种修行成果的记录。
        """
        cfg = self.config["phases"]["he"]
        model = cfg.get("model") or self.default_model

        existing_amp = "\n".join(
            f"- [{a.get('type','?')}] {a.get('desc','')}" for a in pool["amp"]
        ) or "（无）"
        existing_threads = "\n".join(f"- {u}" for u in pool["threads"]) or "（无）"

        system = (
            "你处于【& · 阴阳结合】。\n"
            "& 是阴阳结合——对立统一，张力共存。\n"
            "\n"
            "上一阶段的 ing（修行）刚刚完成对撞。\n"
            "你的任务是从 ing 的输出里，沉淀出那些'撞不开'的东西。\n"
            "这些不是失败，是修行的印记。\n"
            "\n"
            "要做三件事：\n"
            "\n"
            "一、识别 & 印记\n"
            "   从 ing 的输出里，找出所有阴阳结合、对立统一、张力共存之处。\n"
            "   每一条必须标注类型（五选一）：\n"
            "       logical      逻辑性（形式上不可同时为真）\n"
            "       ontological  存在论（关于存在本身的对立）\n"
            "       structural   结构性（结构上拉扯）\n"
            "       axiological  价值性（价值上不可兼得）\n"
            "       pseudo       伪合（看似矛盾实为语境错位）\n"
            "   每条还要标注状态（四选一）：\n"
            "       new          新生（这一轮首次出现）\n"
            "       continued    延续（旧的，仍然在）\n"
            "       transformed  转化（旧的，形态变了）\n"
            "       dissolved    消解（旧的，不再成立）\n"
            "\n"
            "二、提取悬空的线头\n"
            "   那些 ing 里暗示了、但没走完的方向。\n"
            "   这些线头会被带到下一轮，成为 .. 演化关联。\n"
            "\n"
            "三、元反思（可选）\n"
            "   关于这场对话本身的反省。\n"
            "\n"
            "【已存在的 & 印记】（用于判定延续/转化/消解）\n"
            f"{existing_amp}\n"
            "\n"
            "【已存在的线头】\n"
            f"{existing_threads}\n"
            "\n"
            "输出严格 JSON：\n"
            "{\n"
            '  "amp": [\n'
            '    {"status": "new", "type": "ontological", "desc": "..."},\n'
            '    {"status": "continued", "type": "...", "orig": "...", "desc": "..."},\n'
            '    {"status": "transformed", "type": "...", "orig": "...", "desc": "..."},\n'
            '    {"status": "dissolved", "orig": "...", "why": "..."}\n'
            "  ],\n"
            '  "threads": ["...", "..."],\n'
            '  "meta": ["...", "..."]\n'
            "}\n"
            "\n"
            "规则：\n"
            "- 所有描述 60 字以内，不要编号，不要标题\n"
            "- 宁可少报，不要硬凑\n"
            "- 若本轮确实没有新 &，返回空数组\n"
        )
        try:
            raw = self._call(system, ring_output,
                              cfg["temperature"], cfg["max_tokens"],
                              json_mode=True, model=model)
        except Exception as e:
            logger.error("& 态调用失败: %s", e)
            return {"amp": [], "threads": [], "meta": [], "_failed": True}

        data = self._parse_json_safe(raw)
        if not isinstance(data, dict):
            logger.error("& 态 JSON 解析失败")
            return {"amp": [], "threads": [], "meta": [], "_failed": True}

        data.setdefault("amp", [])
        data.setdefault("threads", [])
        data.setdefault("meta", [])
        return data

    # ---------- 应用 & 更新 ----------
    def _apply_he(self, pool: dict, he_data: dict) -> Tuple[List[dict], List[str]]:
        """把 & 态的输出应用到线头池。"""
        log = []
        amp_list = list(pool["amp"])

        for u in he_data.get("amp", []):
            status = str(u.get("status", "")).lower()
            if status not in ("new", "continued", "transformed", "dissolved"):
                continue
            atype = str(u.get("type", "ontological")).lower()
            if atype not in AMP_TYPES:
                atype = "ontological"
            desc = str(u.get("desc", "")).strip()
            orig = str(u.get("orig", "")).strip()

            if status == "new":
                if not desc:
                    continue
                if any(desc == a["desc"] or desc in a["desc"] or a["desc"] in desc
                       for a in amp_list):
                    log.append(f"  ↩️ & 已存在: {desc[:40]}")
                    continue
                amp_list.append({"desc": desc, "type": atype, "round": pool["_rnd"]})
                t = AMP_TYPES[atype]
                log.append(f"  ➕ [{t['label']}] {desc[:50]}")

            elif status == "dissolved":
                if not orig:
                    continue
                before = len(amp_list)
                amp_list = [a for a in amp_list if orig not in a["desc"]]
                if len(amp_list) < before:
                    log.append(f"  ✨ 消解: {orig[:40]}")

            elif status == "continued":
                for a in amp_list:
                    if orig and (orig in a["desc"] or a["desc"] in orig):
                        if desc and desc != a["desc"]:
                            a["desc"] = desc
                        log.append(f"  ↻ 延续: {desc[:40]}")
                        break

            elif status == "transformed":
                for a in amp_list:
                    if orig and (orig in a["desc"] or a["desc"] in orig):
                        if desc:
                            a["desc"] = desc
                        a["type"] = atype
                        log.append(f"  🔄 转化: {orig[:30]} → {desc[:30]}")
                        break

        return amp_list, log

    # ========================================================
    # (all) 全景快照
    # ========================================================
    def _render_all(self, question, rounds_data, pool, stop_reason) -> str:
        rounds_text = []
        for rd in rounds_data:
            n = rd["round"]
            yang = rd.get("yang", "")
            if len(yang) > 200:
                yang = yang[:200] + "..."
            rounds_text.append(f"第 {n} 轮 · 1态（阳）：{yang}")

        amp_text = "\n".join(
            f"- [{AMP_TYPES.get(a.get('type','ontological'), {}).get('label','?')}] {a.get('desc','')}"
            for a in pool["amp"]
        ) or "（无 & 印记）"

        unf_text = "\n".join(f"- {u}" for u in pool["threads"]) or "（无线头悬空）"

        meta_text = "\n".join(f"- {m}" for m in pool["meta"]) or "（无元反思）"

        prompt = f"""你是 DGTF 三阶流转的回望者。

请生成一张"此刻的（all）"——不是终点，是当下的全景。

【原始问题】
{question}

【递归轮数】
{len(rounds_data)} 轮

【安住原因】
{stop_reason}

【每轮阳（1态）的回声】
{chr(10).join(rounds_text) if rounds_text else '（无）'}

【此刻的 & 印记（阴阳结合）】
{amp_text}

【悬空的线头（……）】
{unf_text}

【元反思】
{meta_text}

════════════════════════════════════════════════════════════
严格按以下三段输出。不要加别的段落。

## 一、三阶闭环现状
用 5-8 句话描述这一次流转的三阶现状：
- 起：从阳入阴时留下了什么（1 → ing → 0）
- 承：从阴出阳时确定了什么（0 → ing → 1）
- 合：阴阳互根处还在运转什么（0 ↔ ing ↔ 1 ↔ ing）
不说"综上所述""经过多轮"。不给"最终答案"。这不是终点。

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

        print(f"\n{'=' * 64}")
        print(f"🤔 提问: {question}")
        print(f"{'=' * 64}")
        print(f"   节奏: {self.mode_cfg['label']} | 软上限 {soft_max} | 硬上限 {hard_max}")
        print(f"   阴/阳: {self.config['phases']['yin'].get('model', self.default_model)}"
              f" / {self.config['phases']['yang'].get('model', self.default_model)}"
              f" | ing: {self.config['phases']['ing'].get('model', self.default_model)}"
              f" | &: {self.config['phases']['he'].get('model', self.default_model)}")

        # 线头池（演化关联的载体）
        pool: Dict[str, Any] = {
            "last_ing": "",
            "last_yang": "",
            "amp": [],          # List[{desc, type, round}]
            "threads": [],      # List[str] 悬空的线头（……）
            "meta": [],         # List[str] 元反思
            "user_supplement": "",
            "_rnd": 1,
        }

        rounds_data: List[dict] = []
        silent_streak = 0
        stop_reason = ""

        rnd = 1
        force_mode: Optional[str] = None

        while True:
            if rnd > hard_max:
                stop_reason = f"已达硬上限 {hard_max} 轮"
                break

            pool["_rnd"] = rnd
            base_temp = self.config["phases"]["yin"].get("temperature", 1.3)
            temp_yin = max(0.7, base_temp - 0.15 * (rnd - 1))

            # ---------- 第 N 轮闭环头部 ----------
            print(f"\n🌀 ══════ 第 {rnd} 轮 · 三阶闭环 ══════")
            print(f"   ┌─ 起：1 → ing → 0（从阳入阴）")
            print(f"   ├─ 承：0 → ing → 1（从阴出阳）")
            print(f"   └─ 合：0 ↔ ing ↔ 1 ↔ ing ↔ ...（阴阳互根）")
            if pool["amp"]:
                print(f"   [& 印记] {len(pool['amp'])} 条共存中")
            if pool["threads"]:
                print(f"   [线头] {len(pool['threads'])} 条悬空")

            # ========== 【0 · 阴】 ==========
            print(f"\n☯️  [0 · 阴] 潜能留白...")
            if force_mode == "skip_yin":
                print("   （跳过）")
                r_yin = pool["last_ing"] or "（跳过 0 态）"
                force_mode = None
            else:
                r_yin = self._phase_yin(question, pool, temp_override=temp_yin)
                if self.config["output"]["verbose"]:
                    print(f"\n   💧 [阴]\n{r_yin}\n")

            # ========== 【1 · 阳】 ==========
            print(f"☀️  [1 · 阳] 结构确定...")
            if force_mode == "skip_yang":
                print("   （跳过）")
                r_yang = "（跳过 1 态）"
                force_mode = None
            else:
                r_yang = self._phase_yang(question, r_yin, pool)
                if self.config["output"]["verbose"]:
                    print(f"\n   ⚡ [阳]\n{r_yang}\n")

            # ========== 【ing · 修行对撞】 ==========
            print(f"🌀 [ing · 修行对撞] 阴阳相冲，顿悟生成...")
            ring = self._phase_ing(question, r_yin, r_yang, pool)
            print(f"\n   🔥 [ing·修行]\n{ring}\n")

            pool["last_ing"] = ring
            pool["last_yang"] = r_yang

            # ========== 【& · 阴阳结合】 ==========
            print(f"🧘 [& · 阴阳结合] 沉淀不可消解的对立统一...")
            he_data = self._phase_he(question, ring, pool)
            he_failed = he_data.get("_failed", False)

            if he_failed:
                print("   ⚠️ & 态失败（不影响流转，下一轮继续）")
                amp_updates = []
                new_threads = [f"第 {rnd} 轮 ing 的内容尚未沉淀到 & 态"]
                new_meta = []
            else:
                amp_updates = he_data.get("amp", [])
                new_threads = he_data.get("threads", [])
                new_meta = he_data.get("meta", [])

            # 应用 & 更新
            pool["amp"], log_lines = self._apply_he(pool, he_data)
            for line in log_lines:
                print(line)

            # 追加线头（去重）
            added_threads = 0
            for t in new_threads:
                t = str(t).strip()
                if not t:
                    continue
                if any(t == x or t in x or x in t for x in pool["threads"]):
                    continue
                pool["threads"].append(t)
                added_threads += 1

            # 追加元反思
            for m in new_meta:
                m = str(m).strip()
                if not m:
                    continue
                if any(m == x for x in pool["meta"]):
                    continue
                pool["meta"].append(m)

            amp_new = len([u for u in amp_updates if u.get("status") == "new"])
            amp_transformed = len([u for u in amp_updates if u.get("status") == "transformed"])
            print(f"\n   📊 本轮：& 新生 {amp_new} | & 转化 {amp_transformed} "
                  f"| 线头新增 {added_threads}")
            print(f"   📊 累计：& 印记 {len(pool['amp'])} 条 | 悬空线头 {len(pool['threads'])} 条")

            # ========== 记录 ==========
            rounds_data.append({
                "round": rnd,
                "yin": r_yin,
                "yang": r_yang,
                "ing": ring,
                "he": he_data,
            })

            # ========== 静默计数（自然安住判据） ==========
            has_new_amp = (amp_new + amp_transformed) > 0
            has_new_thread = added_threads > 0
            if not has_new_amp and not has_new_thread:
                silent_streak += 1
                print(f"\n   💤 本轮无新生 &、无线头新增（静默 {silent_streak}/2）")
            else:
                silent_streak = 0

            # ========== 闭环尾部：... 递归链接 ==========
            print(f"\n   ══════ 第 {rnd} 轮闭环完成 ══════")

            # 用户交互
            if interaction_enabled:
                # 悬空的线头——用户可回应（.. 演化关联的用户侧接口）
                if pool["threads"] and rnd < hard_max:
                    recent_threads = pool["threads"][-2:]
                    supplements = Interaction.ask_thread(recent_threads, max_q=1)
                    if supplements:
                        pool["user_supplement"] = "\n".join(supplements)

                choice = Interaction.ask_continue(
                    rnd,
                    len(pool["amp"]),
                    len(pool["threads"]),
                )
                if choice == "stop":
                    stop_reason = f"第 {rnd} 轮：用户选择安住"
                    print(f"🌙 {stop_reason}")
                    break
                if choice == "skip_yin":
                    force_mode = "skip_yin"
                if choice == "skip_yang":
                    force_mode = "skip_yang"

            # 自然安住
            if silent_streak >= 2:
                stop_reason = f"第 {rnd} 轮：连续 2 轮无新生 &、无线头新增，自然安住"
                print(f"🌙 {stop_reason}")
                break

            # 软上限
            if rnd >= soft_max and not force_mode:
                if pool["threads"] and silent_streak == 0:
                    print(f"🔄 软上限 {soft_max} 到，仍有线头悬空，继续一轮")
                else:
                    stop_reason = f"第 {rnd} 轮：软上限 {soft_max} 到，无线头悬空"
                    print(f"🌙 {stop_reason}")
                    break

            # ... 递归链接
            print(f"\n   ... 递归链接 → 第 {rnd + 1} 轮")
            rnd += 1

        # ========== 收束 ==========
        elapsed = time.time() - start
        print(f"\n{'=' * 64}")
        print(f"✨ 流转完成 | 耗时 {elapsed:.1f}s | 共 {len(rounds_data)} 轮")
        print(f"🌙 安住原因: {stop_reason}")
        print(f"📊 {self.total_calls} 次 LLM | {self.total_tokens} tokens")
        print(f"{'=' * 64}")

        if pool["amp"]:
            print("\n🧘 此刻共存的 & 印记（阴阳结合）：")
            by_type: Dict[str, list] = {}
            for a in pool["amp"]:
                by_type.setdefault(a.get("type", "ontological"), []).append(a)
            for t, items in by_type.items():
                info = AMP_TYPES.get(t, {})
                print(f"\n   【{info.get('label', t)}】（{info.get('advice', '')}）")
                for i, a in enumerate(items, 1):
                    print(f"     {i}. {a.get('desc', '')}")

        if pool["threads"]:
            print(f"\n🌊 悬空的线头（……）：")
            for i, u in enumerate(pool["threads"], 1):
                print(f"     {i}. {u}")

        if pool["meta"]:
            print(f"\n🌐 元反思：")
            for i, m in enumerate(pool["meta"], 1):
                print(f"     {i}. {m}")

        if not pool["amp"] and not pool["threads"]:
            print("\n✨ 无 & 印记，无线头悬空——此刻一片澄明。")

        # (all) 快照
        all_view = ""
        if rounds_data:
            print("\n🎯 生成 (all) · 此刻的全景...")
            all_view = self._render_all(question, rounds_data, pool, stop_reason)
            print(f"\n{'=' * 64}\n🎯 此刻的 (all)\n{'=' * 64}")
            print(all_view)
            print(f"{'=' * 64}\n")

        self._save(question, rounds_data, pool, stop_reason, all_view)
        return pool["last_ing"]

    # ---------- 保存 ----------
    def _save(self, question, rounds_data, pool, stop_reason, all_view):
        save_dir = Path(self.config["output"]["save_dir"])
        save_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_q = "".join(c for c in question[:20] if c.isalnum() or c in "，。？ ") or "question"
        path = save_dir / f"{ts}_{safe_q}.md"

        with open(path, "w", encoding="utf-8") as f:
            f.write("# DGTF v5.0 · 三阶四相流转记录\n\n")
            f.write(f"**时间**: {datetime.now().isoformat()}\n\n")
            f.write(f"**问题**: {question}\n\n")
            f.write(f"**节奏**: {self.mode_cfg['label']}\n\n")
            f.write(f"**轮数**: {len(rounds_data)} 轮\n\n")
            f.write(f"**安住原因**: {stop_reason}\n\n")
            f.write(f"**资源**: {self.total_calls} 次 LLM | {self.total_tokens} tokens\n\n")
            f.write("---\n\n")

            if all_view:
                f.write(f"## 🎯 此刻的 (all)\n\n{all_view}\n\n---\n\n")

            f.write("## 四相流转\n\n")
            for rd in rounds_data:
                f.write(f"### 第 {rd['round']} 轮\n\n")
                f.write(f"**【0 · 阴】**\n\n{rd['yin']}\n\n")
                f.write(f"**【1 · 阳】**\n\n{rd['yang']}\n\n")
                f.write(f"**【ing · 修行对撞】**\n\n{rd['ing']}\n\n")
                f.write("**【& · 阴阳结合】**\n\n")
                he = rd.get("he", {})
                for u in he.get("amp", []):
                    status = u.get("status", "")
                    t = u.get("type", "")
                    d = u.get("desc", "")
                    f.write(f"- [{status}][{t}] {d}\n")
                f.write("\n---\n\n")

            if pool["amp"]:
                f.write("## 🧘 此刻共存的 & 印记\n\n")
                by_type: Dict[str, list] = {}
                for a in pool["amp"]:
                    by_type.setdefault(a.get("type", "ontological"), []).append(a)
                for t, items in by_type.items():
                    info = AMP_TYPES.get(t, {})
                    f.write(f"### 【{info.get('label', t)}】{info.get('advice', '')}\n\n")
                    for i, a in enumerate(items, 1):
                        f.write(f"{i}. {a.get('desc', '')}\n")
                    f.write("\n")

            if pool["threads"]:
                f.write("## 🌊 悬空的线头（……）\n\n")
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
                        "version": "v5.0",
                        "time": datetime.now().isoformat(),
                        "question": question,
                        "mode": self.mode_cfg["label"],
                        "rounds": len(rounds_data),
                        "stop_reason": stop_reason,
                        "total_calls": self.total_calls,
                        "total_tokens": self.total_tokens,
                    },
                    "pool": pool,
                    "rounds": rounds_data,
                    "all_view": all_view,
                }, jf, ensure_ascii=False, indent=2)
            print(f"📁 已导出 JSON: {json_path}")


# ============================================================
# CLI
# ============================================================
def main():
    parser = argparse.ArgumentParser(
        description="DGTF 道生三阶模型 v5.0 · 三阶四相原生版"
    )
    parser.add_argument("question", nargs="*", help="问题")
    parser.add_argument("-c", "--config", default="dgtf_config.yaml")
    parser.add_argument("--auto", action="store_true", help="关闭交互")
    parser.add_argument("--quiet", action="store_true", help="关闭 verbose")
    parser.add_argument("--debug", action="store_true", help="调试日志")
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