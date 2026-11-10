#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DGTF v4.0 — 道生三阶原生版

核心理念来自 DGTF 原型：
    1/ing...0.1.1...10&...0
    0/ing...1.1.1...10&...1
    1/ing...0/ing...1/ing...1...(all)

- 0   ：空无、未知、潜能、留白
- 1   ：确定、存在、结构、肯定
- ing ：进行态、过程、生成、变化
- /   ：进入转化
- ... ：递归展开与未完成
- &   ：矛盾并存、张力共存
- (all)：全息整合、整体收敛

驱动模型的力量是"道"——它就在此刻思想生成的过程之中。
模型只是"可道之道"。真正的道，永远大于一切符号"系统"。
本版本把工程逻辑压到最低，让生成本身驱动流程。

相对 v3.32 的架构变化：
- 空集不再被当作错误，而是 0 态留白
- 取消"进展保护" / "冻结检测" / "结论相似"等对抗性判据
- 张力检测从七分类降为三类
- 最终输出改为"此刻的（all）·全息回望"
- 停止条件回归自然安住：无新生 & 张力且无新问题，连续两轮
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
  道生三阶模型 (DGTF)
  1/ing...0.1.1...10&...0
  0/ing...1.1.1...10&...1
  1/ing...0/ing...1/ing...1...(all)
════════════════════════════════════════════════════════════
  0 = 空无、未知、潜能、留白
  1 = 确定、存在、结构、肯定
  ing = 进行态、过程、生成、变化
  / = 进入转化
  ... = 递归展开与未完成
  & = 矛盾并存、张力共存
  (all) = 全息整合、整体收敛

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
UNKNOWN_WORDS = ("不确定", "不知道", "unknown", "不明确", "不清楚")

PHILO_MARKERS = ("你指", "你希望", "什么条件", "对你而言",
                 "如何理解", "为什么", "意味着什么")

# & 张力的五类（保留原型里的永久性分类）
PERMANENT_TYPES = {
    "logical":     {"label": "逻辑性永久", "advice": "承认并绕行"},
    "ontological": {"label": "存在论永久", "advice": "与之共存"},
    "structural":  {"label": "结构性永久", "advice": "标注有效期"},
    "axiological": {"label": "价值性永久", "advice": "每次重新权衡"},
    "pseudo":      {"label": "伪永久",     "advice": "重分类"},
}

# 元矛盾四类（保留）
META_TYPES = {
    "epistemic":     {"label": "认识论型", "advice": "认知边界的诚实标注"},
    "semantic":      {"label": "语义型",   "advice": "术语澄清"},
    "psychological": {"label": "心理型",   "advice": "提问动机"},
    "boundary":      {"label": "边界型",   "advice": "信息条件限制"},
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
        return _input_windows(prompt, timeout)
    return _input_unix(prompt, timeout)


def _input_windows(prompt: str, timeout: float) -> Optional[str]:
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
    "exploration_modes": {
        "instant":  {"label": "一念", "description": "1轮",  "soft_max": 1, "hard_max": 2},
        "flow":     {"label": "流转", "description": "3轮",  "soft_max": 3, "hard_max": 5},
        "deep":     {"label": "深潜", "description": "7轮",  "soft_max": 7, "hard_max": 12},
        "custom":   {"label": "自定义", "description": "逐项配置", "soft_max": 3, "hard_max": 6},
    },
    "phases": {
        "phase_0": {
            "model": "deepseek-chat",
            "temperature": 1.3,
            "max_tokens": 1400,
        },
        "phase_1": {
            "model": "deepseek-reasoner",
            "max_tokens": 3000,
        },
        "phase_ing": {
            "model": "deepseek-reasoner",
            "max_tokens": 6000,
        },
    },
    "ampersand_detector": {
        "model": "deepseek-chat",
        "temperature": 0.3,
        "max_tokens": 3500,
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
        modes = engine.config["exploration_modes"]
        timeout = engine.config["interaction"].get("input_timeout", 10)
        print("\n" + "=" * 64)
        print("  选择探索节奏")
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
        mode_cfg = dict(modes[key])
        if key == "custom":
            mode_cfg = Interaction.ask_custom(engine, mode_cfg)
        print(f"\n✓ 已选：{mode_cfg['label']} | "
              f"软上限 {mode_cfg['soft_max']} | "
              f"硬上限 {mode_cfg['hard_max']}")
        return mode_cfg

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
    def ask_continue(rnd, amp_count, unfinished_count, timeout=10.0) -> str:
        print("\n" + "-" * 64)
        print(f"  第 {rnd} 轮 | & 张力 {amp_count} | 未完成线头 {unfinished_count}")
        print(f"  {timeout:.0f}秒后自动继续。可输入：")
        print("    [回车] 继续  [stop] 安住  [1] 跳0态  [0] 跳1态")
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
            return "skip_0"
        if cmd == "0":
            return "skip_1"
        return "continue"

    @staticmethod
    def ask_questions(questions: List[dict], max_q: int = 3) -> dict:
        """条件探针——只在"未完成线头"里挑可判定的问。"""
        answers: Dict[int, dict] = {}
        if not questions:
            return answers
        questions = questions[:max_q]
        print("\n" + "=" * 64)
        print("  🌀 探针（可选）")
        print("=" * 64)
        print("  输入 [skip] 跳过 | [unknown] 不确定")
        print("=" * 64)
        for i, q in enumerate(questions, 1):
            qid = q.get("id", i)
            q_text = q.get("question", "")
            print(f"\n--- {i}/{len(questions)} ---")
            print(f"🌀 {q_text}")
            while True:
                try:
                    ans = input("你的回应> ").strip()
                except (EOFError, KeyboardInterrupt):
                    answers[qid] = {"skip": True}
                    break
                if not ans:
                    continue
                if ans.lower() in ("skip", "跳过"):
                    answers[qid] = {"skip": True}
                    break
                if ans.lower() in ("unknown", "不知道", "不确定"):
                    answers[qid] = {"unknown": True}
                    break
                answers[qid] = {"answer": ans}
                break
        return answers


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
        self.log: List[dict] = []
        self.stop_reason: str = ""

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
    def _is_reasoner(model_name: str) -> bool:
        if not model_name:
            return False
        m = model_name.lower()
        return "reasoner" in m or "-r1" in m or "reasoning" in m

    def _call(self, system: str, user: str, temperature: float,
              max_tokens: int, json_mode: bool = False,
              model: Optional[str] = None) -> str:
        model = model or self.default_model
        is_reasoner = self._is_reasoner(model)
        kwargs: Dict[str, Any] = dict(
            model=model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            max_tokens=max_tokens,
        )
        if is_reasoner:
            pass
        else:
            kwargs["temperature"] = temperature
            if json_mode:
                kwargs["response_format"] = {"type": "json_object"}
        if json_mode:
            system += "\n\n【重要】只输出一个合法 JSON 对象，不要输出任何解释、Markdown 或代码块标记。"
            kwargs["messages"][0]["content"] = system
        if is_reasoner:
            kwargs["max_tokens"] = max(max_tokens, 4000)

        last_err: Optional[Exception] = None
        for attempt in range(1, self.max_retries + 1):
            try:
                t0 = time.time()
                resp = self.client.chat.completions.create(**kwargs)
                dt = time.time() - t0
                msg = resp.choices[0].message
                content = msg.content or ""
                reasoning = getattr(msg, "reasoning_content", None)
                usage = getattr(resp, "usage", None)
                if usage:
                    self.total_tokens += getattr(usage, "total_tokens", 0) or 0
                self.total_calls += 1

                if not content.strip():
                    if attempt < self.max_retries:
                        logger.warning(
                            "空 content（思维链长度=%d, model=%s, attempt=%d/%d），重试",
                            len(reasoning) if reasoning else 0,
                            model, attempt, self.max_retries,
                        )
                        time.sleep(self.retry_backoff ** attempt)
                        continue
                    logger.error("连续 %d 次空 content，返回空", self.max_retries)
                    return ""
                return content
            except Exception as e:
                last_err = e
                wait = self.retry_backoff ** attempt
                logger.warning("调用失败（%d/%d）：%s，%.1fs 后重试",
                               attempt, self.max_retries, e, wait)
                if attempt < self.max_retries:
                    time.sleep(wait)
        raise RuntimeError(f"LLM 调用连续失败 {self.max_retries} 次：{last_err}")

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

    # ---------- 三态 ----------
    def _phase_0(self, question, thread_pool: dict, temp_override=None) -> str:
        """0 态：潜能发散。留白是合法的。"""
        cfg = self.config["phases"]["phase_0"]
        temp = temp_override if temp_override is not None else cfg["temperature"]
        model = cfg.get("model") or self.default_model

        # 组装上下文
        parts = [f"【原始问题】\n{question}"]
        if thread_pool.get("last_ing"):
            parts.append(f"【上一轮 ing 态的生成】\n{thread_pool['last_ing']}")
        if thread_pool.get("ampersand"):
            parts.append("【当前共存的 & 张力】")
            for a in thread_pool["ampersand"]:
                t = PERMANENT_TYPES.get(a.get("type", "ontological"), {})
                parts.append(f"- [{t.get('label', '?')}] {a.get('desc', '')}")
        if thread_pool.get("unfinished"):
            parts.append("【未完成的线头】")
            for u in thread_pool["unfinished"]:
                parts.append(f"- {u}")
        if thread_pool.get("user_supplement"):
            parts.append(f"【用户的回应】\n{thread_pool['user_supplement']}")

        system = (
            "你处于【0 态 · 潜能留白】。\n"
            "0 是空无、未知、潜能、留白。\n"
            "你的任务是让思想自然流动——不强迫收敛，不急于给出答案。\n"
            "可以跳跃、可以意象、可以绕行、可以停在空中。\n"
            "如果这一轮没什么可说，就留白。留白不是失败，留白就是 0 态本身。\n"
            "\n"
            "【继承规则】你可以取上轮的信息内容，但不要沿用它的格式、标题、编号。\n"
            "直接输出跳跃性段落。禁止下结论。\n"
            "禁止使用 '## '、'第一步'、'###' 这类结构化标记。\n"
            "用 '...' 表示你可以继续但选择停下的地方。\n"
            "用 '/' 表示正在进入转化。\n"
        )
        return self._call(system, "\n\n".join(parts), temp, cfg["max_tokens"], model=model)

    def _phase_1(self, question, r0, thread_pool: dict) -> str:
        """1 态：结构确定。"""
        cfg = self.config["phases"]["phase_1"]
        model = cfg.get("model") or self.default_model
        parts = [
            f"【原始问题】\n{question}",
            f"【0 态的展开】\n{r0}",
        ]
        if thread_pool.get("ampersand"):
            parts.append("【当前共存的 & 张力（不要试图消解）】")
            for a in thread_pool["ampersand"]:
                t = PERMANENT_TYPES.get(a.get("type", "ontological"), {})
                parts.append(f"- [{t.get('label', '?')}] {a.get('desc', '')}")
        if thread_pool.get("user_supplement"):
            parts.append(f"【用户的回应】\n{thread_pool['user_supplement']}")

        system = (
            "你处于【1 态 · 结构确定】。\n"
            "1 是确定、存在、结构、肯定。\n"
            "你的任务是从 0 态的流动中，给出最确定的判断。\n"
            "不要打太极，不要和稀泥。给出硬判断。\n"
            "\n"
            "如果这一轮确实没有可确定的判断，就说'此处留白'——\n"
            "这不是逃避，这是对 0 态的诚实。\n"
            "\n"
            "【& 张力】是已经识别出的永久性矛盾，不要试图解决，只需承认。\n"
            "【继承规则】只取上轮的信息内容，不要沿用格式。\n"
        )
        return self._call(system, "\n\n".join(parts), 0.2, cfg["max_tokens"], model=model)

    def _phase_ing(self, question, r0, r1, thread_pool: dict) -> str:
        """ing 态：生成流转。"""
        cfg = self.config["phases"]["phase_ing"]
        model = cfg.get("model") or self.default_model
        parts = [
            f"【原始问题】\n{question}",
            f"【0 态展开】\n{r0}",
            f"【1 态判断】\n{r1}",
        ]
        if thread_pool.get("ampersand"):
            parts.append("【当前共存的 & 张力】")
            for a in thread_pool["ampersand"]:
                t = PERMANENT_TYPES.get(a.get("type", "ontological"), {})
                parts.append(f"- [{t.get('label', '?')}] {a.get('desc', '')}")
        if thread_pool.get("unfinished"):
            parts.append("【未完成的线头】")
            for u in thread_pool["unfinished"]:
                parts.append(f"- {u}")
        if thread_pool.get("user_supplement"):
            parts.append(f"【用户的回应】\n{thread_pool['user_supplement']}")

        system = (
            "你处于【ing 态 · 生成流转】。\n"
            "ing 是进行、过程、生成、变化。\n"
            "你不追求统一——你追求让张力继续活着。\n"
            "\n"
            "按以下五步自然展开（这是引导，不是强制模板）：\n"
            "1. 诊断分歧：0 态与 1 态在争什么？\n"
            "2. 极端判断：两边各推到尽头会怎样？\n"
            "3. 反转条件：什么会让判断翻转？\n"
            "4. 融合方案：不是折中，而是让各层各司其职。\n"
            "5. 保留张力：哪些不能消解？哪些只是新的线头？\n"
            "\n"
            "语气：清醒、克制、不煽情，也不客服。\n"
            "允许用 '&' 标记共存的矛盾。\n"
            "允许用 '...' 标记尚未完成、可以继续的地方。\n"
            "允许用 '/' 标记正在进入转化。\n"
        )
        result = self._call(system, "\n\n".join(parts), 0.75, cfg["max_tokens"], model=model)
        if not result or len(result.strip()) < 100:
            logger.warning("ing 态输出异常（长度=%d），降级用 1 态", len(result or ""))
            return f"（ing 态生成异常，以下为 1 态内容）\n\n{r1}"
        return result

    # ---------- & 张力检测（简化版） ----------
    def _detect_ampersand(self, ing_output: str, existing_amp: List[dict],
                          existing_unfinished: List[str]) -> dict:
        """只提取三类：& 张力 / 未完成线头 / 元反思。"""
        cfg = self.config["ampersand_detector"]
        model = cfg.get("model") or self.default_model

        existing_amp_text = "\n".join(
            f"- [{a.get('type', '?')}] {a.get('desc', '')}" for a in existing_amp
        ) or "（无）"
        existing_unf_text = "\n".join(f"- {u}" for u in existing_unfinished) or "（无）"

        system = (
            "你是 DGTF 的 & 张力观察者。\n"
            "只做三件事：\n"
            "1. 从本轮 ing 态输出中，提取所有 & 张力（矛盾并存、张力共存）。\n"
            "   每条 & 必须标注类型（五选一）：\n"
            "   logical / ontological / structural / axiological / pseudo\n"
            "   每条 & 必须标注状态（四选一）：\n"
            "   new（新生）/ continued（延续）/ transformed（转化）/ dissolved（已消解）\n"
            "   若消解或转化某条，需给出原描述和新描述。\n"
            "2. 提取所有未完成的线头（……）：那些本可以继续、但此刻停下的方向。\n"
            "3. 提取元反思：关于这场对话本身的反省（可选）。\n"
            "\n"
            "【已存在的 & 张力】（用于判定延续/转化/消解）\n"
            f"{existing_amp_text}\n"
            "\n"
            "【已存在的未完成线头】\n"
            f"{existing_unf_text}\n"
            "\n"
            "输出严格 JSON：\n"
            "{\n"
            '  "ampersand_updates": [\n'
            '    {"status": "new", "type": "ontological", "desc": "..."},\n'
            '    {"status": "continued", "type": "...", "orig": "...", "desc": "..."},\n'
            '    {"status": "transformed", "type": "...", "orig": "...", "desc": "..."},\n'
            '    {"status": "dissolved", "orig": "...", "why": "..."}\n'
            "  ],\n"
            '  "unfinished": ["...", "..."],\n'
            '  "meta": ["...", "..."]\n'
            "}\n"
            "\n"
            "规则：\n"
            "- 所有描述 60 字以内，不要编号，不要标题\n"
            "- 如果本轮确实没有新的 & 张力，就返回空数组\n"
            "- 如果本轮没有未完成的线头，也返回空数组\n"
            "- 宁可少报，不要硬凑\n"
        )
        try:
            raw = self._call(system, ing_output,
                             cfg["temperature"], cfg["max_tokens"],
                             json_mode=True, model=model)
        except Exception as e:
            logger.error("& 张力检测调用失败: %s", e)
            return {"ampersand_updates": [], "unfinished": [], "meta": [],
                    "_detector_failed": True}

        data = self._parse_json_safe(raw)
        if not isinstance(data, dict):
            logger.error("& 张力检测 JSON 解析失败")
            return {"ampersand_updates": [], "unfinished": [], "meta": [],
                    "_detector_failed": True}

        data.setdefault("ampersand_updates", [])
        data.setdefault("unfinished", [])
        data.setdefault("meta", [])
        return data

    def _apply_ampersand_updates(self, existing: List[dict], updates: List[dict]) -> Tuple[List[dict], List[str]]:
        """应用更新到现有 & 张力列表。"""
        log = []
        current = list(existing)

        for u in updates:
            status = str(u.get("status", "")).lower()
            if status not in ("new", "continued", "transformed", "dissolved"):
                continue
            ptype = str(u.get("type", "ontological")).lower()
            if ptype not in PERMANENT_TYPES:
                ptype = "ontological"

            desc = str(u.get("desc", "")).strip()
            orig = str(u.get("orig", "")).strip()

            if status == "new":
                if not desc:
                    continue
                # 简单去重：完全相同或包含关系
                if any(desc == a.get("desc") or desc in a.get("desc", "")
                       or a.get("desc", "") in desc for a in current):
                    log.append(f"  ↩️ & 已存在: {desc[:40]}")
                    continue
                current.append({"desc": desc, "type": ptype, "round": 0})
                t = PERMANENT_TYPES[ptype]
                log.append(f"  ➕ [{t['label']}] {desc[:50]}")

            elif status == "dissolved":
                if not orig:
                    continue
                before = len(current)
                current = [a for a in current if orig not in a.get("desc", "")]
                if len(current) < before:
                    log.append(f"  ✨ 消解: {orig[:40]}")

            elif status == "continued":
                for a in current:
                    if orig and (orig in a.get("desc", "") or a.get("desc", "") in orig):
                        if desc and desc != a.get("desc"):
                            a["desc"] = desc
                        log.append(f"  ↻ 延续: {desc[:40]}")
                        break

            elif status == "transformed":
                for a in current:
                    if orig and (orig in a.get("desc", "") or a.get("desc", "") in orig):
                        if desc:
                            a["desc"] = desc
                        a["type"] = ptype
                        log.append(f"  🔄 转化: {orig[:30]} → {desc[:30]}")
                        break

        return current, log

    # ---------- (all)：全息回望 ----------
    def _render_all_view(self, question, rounds_data: List[dict],
                          ampersand: List[dict], unfinished: List[str],
                          meta: List[str], stop_reason: str) -> str:
        """此刻的（all）· 全息回望。

        不是诊断报告，不是最终结论，而是一张当下的全景快照。
        """
        # 组装上下文
        rounds_text = []
        for rd in rounds_data:
            n = rd.get("round", "?")
            c = rd.get("conclusion_1", "")
            if len(c) > 200:
                c = c[:200] + "..."
            rounds_text.append(f"第 {n} 轮 1 态：{c}")

        amp_text = "\n".join(
            f"- [{PERMANENT_TYPES.get(a.get('type','ontological'), {}).get('label','?')}] {a.get('desc','')}"
            for a in ampersand
        ) or "（无 & 张力）"

        unf_text = "\n".join(f"- {u}" for u in unfinished) or "（无线头悬空）"

        meta_text = "\n".join(f"- {m}" for m in meta) or "（无元反思）"

        prompt = f"""你是一个清醒的旁观者，站在 DGTF 三阶流转的回望处。

现在要给使用者呈现一张"此刻的（all）"——不是终点，是当下的全景。

【原始问题】
{question}

【递归轮数】
{len(rounds_data)} 轮

【安住原因】
{stop_reason}

【每轮 1 态的回声】
{chr(10).join(rounds_text) if rounds_text else '（无）'}

【此刻共存的 & 张力】
{amp_text}

【未完成的线头（……）】
{unf_text}

【元反思】
{meta_text}

════════════════════════════════════════════════════════════
请严格按以下三段输出。不要加别的段落。

## 一、此刻的图景
用 5-8 句话，描绘这一次流转到现在的位置。
- 0 态留下了什么留白？
- 1 态确定了什么？
- ing 态还在运转什么？
不要说"综上所述""经过多轮"这类过渡语。
不要给出"最终结论"。这不是结论。

## 二、共存的 & 张力
逐条列出此刻仍然存在的 & 张力，每条：
- [类型] 张力是什么
- 它为什么不能消解
- 与它相处的实际做法

## 三、未完成的线头（……）
列出还在空中的线头，3-5 条。
每条一句话：它是什么、它从哪里来、它可能通向哪里。
最后用一句"若要继续，可以从 X 处接上"收尾。

语气要求：
- 像一个清醒的旁观者：直接、克制、不煽情、不安慰。
- 禁止"回望""修行""旅程""探索""或许"这类词。
- 禁止把 (all) 写成"最终答案"。
- 允许以"……"结尾——这本身就是 DGTF 的符号。
════════════════════════════════════════════════════════════
"""
        try:
            return self._call(
                system="你是 DGTF 的（all）旁观者。给全景快照，不给结论。",
                user=prompt,
                temperature=0.4,
                max_tokens=4000,
                model=self.reasoner_model,
            )
        except Exception as e:
            logger.error("(all) 生成失败: %s", e)
            return "（(all) 生成失败，请查看完整流转日志）"

    # ---------- 主流程 ----------
    def run(self, question: str) -> str:
        start = time.time()

        # 打印哲学宣言
        if self.config["interaction"].get("show_philosophy", True):
            print(PHILOSOPHY)

        # 选择节奏
        interaction_enabled = self.config["interaction"].get("enabled", True)
        if interaction_enabled:
            self.mode_cfg = Interaction.ask_mode(self)
        else:
            self.mode_cfg = dict(self.config["exploration_modes"]["flow"])

        soft_max = self.mode_cfg["soft_max"]
        hard_max = self.mode_cfg["hard_max"]

        print(f"\n{'=' * 64}")
        print(f"🤔 提问: {question}")
        print(f"{'=' * 64}")
        print(f"   节奏: {self.mode_cfg['label']} | 软上限 {soft_max} | 硬上限 {hard_max}")
        print(f"   0态: {self.config['phases']['phase_0'].get('model', self.default_model)}"
              f" | 1态: {self.config['phases']['phase_1'].get('model', self.default_model)}"
              f" | ing态: {self.config['phases']['phase_ing'].get('model', self.default_model)}")

        # 全局状态（thread_pool = 流转中的"线头池"）
        thread_pool: Dict[str, Any] = {
            "last_ing": "",
            "last_1": "",
            "ampersand": [],        # List[{desc, type, round}]
            "unfinished": [],       # List[str]
            "meta": [],             # List[str]
            "user_supplement": "",  # 用户探针回答累积
        }
        rounds_data: List[dict] = []
        silent_streak = 0  # 连续无新生 & 张力且无新线头的轮数
        stop_reason = ""

        rnd = 1
        force_mode: Optional[str] = None

        while True:
            if rnd > hard_max:
                stop_reason = f"已达硬上限 {hard_max} 轮"
                break

            base_temp = self.config["phases"]["phase_0"].get("temperature", 1.3)
            temp_0 = max(0.7, base_temp - 0.15 * (rnd - 1))

            print(f"\n🌀 ========== 第 {rnd} 轮 · {self.mode_cfg['label']} ==========")
            if rnd > 1:
                print(f"   （0 态温度 {temp_0:.2f}）")
            if thread_pool["ampersand"]:
                print(f"   （& 张力 {len(thread_pool['ampersand'])} 条共存中）")
            if thread_pool["unfinished"]:
                print(f"   （线头 {len(thread_pool['unfinished'])} 条悬空）")

            # ---------- 0 态 ----------
            if force_mode == "skip_0":
                print("🌊 [0 态] 跳过（用户指令）")
                r0 = thread_pool["last_ing"] or "（跳过 0 态）"
                force_mode = None
            else:
                print("🌊 [0 态 · 潜能留白] 思想流动中...")
                r0 = self._phase_0(question, thread_pool, temp_override=temp_0)
                if self.config["output"]["verbose"]:
                    print(f"\n💡 [0 态]\n{r0}\n")

            # ---------- 1 态 ----------
            if force_mode == "skip_1":
                print("📐 [1 态] 跳过（用户指令）")
                r1 = "（跳过 1 态）"
                force_mode = None
            else:
                print("📐 [1 态 · 结构确定] 收敛中...")
                r1 = self._phase_1(question, r0, thread_pool)
                if self.config["output"]["verbose"]:
                    print(f"\n📐 [1 态]\n{r1}\n")

            # ---------- ing 态 ----------
            print("☯️ [ing 态 · 生成流转] 张力融合中...")
            ring = self._phase_ing(question, r0, r1, thread_pool)
            print(f"\n☯️ [ing 态]\n{ring}\n")

            thread_pool["last_ing"] = ring
            thread_pool["last_1"] = r1

            # ---------- & 张力检测 ----------
            print("🔬 [& 张力观察] 提取中...")
            amp_data = self._detect_ampersand(
                ring,
                thread_pool["ampersand"],
                thread_pool["unfinished"],
            )
            detector_failed = amp_data.get("_detector_failed", False)

            updates = amp_data.get("ampersand_updates", [])
            new_unfinished = amp_data.get("unfinished", [])
            new_meta = amp_data.get("meta", [])

            if detector_failed:
                print("   ⚠️ 检测失败（不影响流转，继续）")
                new_unfinished = []
                new_meta = []
                updates = []
                # 无论如何，手动给一个"占位线头"——因为 ing 态一定生成了东西
                new_unfinished = [f"第 {rnd} 轮 ing 态的内容尚未被分类整理（检测失败）"]

            # 应用 & 张力更新
            thread_pool["ampersand"], log_lines = self._apply_ampersand_updates(
                thread_pool["ampersand"], updates
            )
            for line in log_lines:
                print(line)

            # 追加未完成线头（去重）
            added_unf = 0
            for u in new_unfinished:
                u = str(u).strip()
                if not u:
                    continue
                if any(u == x or u in x or x in u for x in thread_pool["unfinished"]):
                    continue
                thread_pool["unfinished"].append(u)
                added_unf += 1

            # 追加元反思（去重）
            for m in new_meta:
                m = str(m).strip()
                if not m:
                    continue
                if any(m == x for x in thread_pool["meta"]):
                    continue
                thread_pool["meta"].append(m)

            print(f"   → & 张力累计 {len(thread_pool['ampersand'])} "
                  f"| 本轮新增 {len([u for u in updates if u.get('status')=='new'])} "
                  f"| 消解 {len([u for u in updates if u.get('status')=='dissolved'])}")
            print(f"   → 未完成线头 本轮新增 {added_unf} | 累计 {len(thread_pool['unfinished'])}")

            # 记录本轮数据
            rounds_data.append({
                "round": rnd,
                "phase_0": r0,
                "phase_1": r1,
                "phase_ing": ring,
                "conclusion_1": r1,
                "amp_updates": updates,
                "new_unfinished": new_unfinished,
                "new_meta": new_meta,
            })

            # ---------- 自然安住判据 ----------
            amp_new = len([u for u in updates if u.get("status") == "new"])
            amp_transformed = len([u for u in updates if u.get("status") == "transformed"])
            has_new_amp = (amp_new + amp_transformed) > 0
            has_new_unf = added_unf > 0

            if not has_new_amp and not has_new_unf:
                silent_streak += 1
                print(f"   💤 本轮无新生 & 张力、无线头新增（静默 {silent_streak}/2）")
            else:
                silent_streak = 0

            # ---------- 用户交互 ----------
            if interaction_enabled:
                # 探针只在有未完成线头时可问
                if thread_pool["unfinished"] and rnd < hard_max:
                    # 取最近几条线头，转化为探针
                    questions = []
                    for i, u in enumerate(thread_pool["unfinished"][-3:], 1):
                        questions.append({
                            "id": i,
                            "question": u,
                        })
                    # 只问一条，不强制
                    if questions:
                        print(f"\n（当前悬空的线头，可回应也可跳过）")
                        answers = Interaction.ask_questions(questions[:1], 1)
                        if answers:
                            supplement_parts = []
                            for qid, ans in answers.items():
                                if ans.get("skip") or ans.get("unknown"):
                                    continue
                                a = ans.get("answer")
                                if a:
                                    supplement_parts.append(f"针对「{questions[qid-1]['question'][:40]}」：{a}")
                            if supplement_parts:
                                thread_pool["user_supplement"] = "\n".join(supplement_parts)

                # 继续确认
                choice = Interaction.ask_continue(
                    rnd,
                    len(thread_pool["ampersand"]),
                    len(thread_pool["unfinished"]),
                )
                if choice == "stop":
                    stop_reason = f"第 {rnd} 轮：用户选择安住"
                    print(f"🌙 {stop_reason}")
                    break
                if choice == "skip_0":
                    force_mode = "skip_0"
                if choice == "skip_1":
                    force_mode = "skip_1"

            # ---------- 自然安住 ----------
            if silent_streak >= 2:
                stop_reason = f"第 {rnd} 轮：连续 2 轮无新生 & 张力、无线头新增，自然安住"
                print(f"🌙 {stop_reason}")
                break

            # ---------- 软上限 ----------
            if rnd >= soft_max and not force_mode:
                # 软上限到了——除非还有未完成线头在悬空，否则安住
                if thread_pool["unfinished"] and silent_streak == 0:
                    print(f"🔄 软上限 {soft_max} 到，但仍有未完成线头，继续一轮")
                else:
                    stop_reason = f"第 {rnd} 轮：软上限 {soft_max} 到，且无新线头悬空"
                    print(f"🌙 {stop_reason}")
                    break

            rnd += 1

        # ---------- 收束 ----------
        elapsed = time.time() - start
        print(f"\n{'=' * 64}")
        print(f"✨ 流转完成 | 耗时 {elapsed:.1f}s | 共 {len(rounds_data)} 轮")
        print(f"🌙 安住原因: {stop_reason}")
        print(f"📊 共调用 {self.total_calls} 次 LLM | 消耗 {self.total_tokens} tokens")
        print(f"{'=' * 64}")

        # 显示 & 张力和线头
        if thread_pool["ampersand"]:
            print("\n🧘 此刻共存的 & 张力：")
            by_type: Dict[str, list] = {}
            for a in thread_pool["ampersand"]:
                by_type.setdefault(a.get("type", "ontological"), []).append(a)
            for t, items in by_type.items():
                info = PERMANENT_TYPES.get(t, {})
                print(f"\n   【{info.get('label', t)}】（{info.get('advice', '')}）")
                for i, a in enumerate(items, 1):
                    print(f"     {i}. {a.get('desc', '')}")

        if thread_pool["unfinished"]:
            print(f"\n🌊 未完成的线头（……）：")
            for i, u in enumerate(thread_pool["unfinished"], 1):
                print(f"     {i}. {u}")

        if thread_pool["meta"]:
            print(f"\n🌐 元反思：")
            for i, m in enumerate(thread_pool["meta"], 1):
                print(f"     {i}. {m}")

        if not thread_pool["ampersand"] and not thread_pool["unfinished"]:
            print("\n✨ 无 & 张力，无线头悬空——此刻一片澄明。")

        # ---------- 生成 (all) 快照 ----------
        all_view = ""
        if rounds_data:
            print("\n🎯 生成（all）· 此刻的全景...")
            all_view = self._render_all_view(
                question,
                rounds_data,
                thread_pool["ampersand"],
                thread_pool["unfinished"],
                thread_pool["meta"],
                stop_reason,
            )
            print(f"\n{'=' * 64}\n🎯 此刻的（all）\n{'=' * 64}")
            print(all_view)
            print(f"{'=' * 64}\n")

        # ---------- 保存 ----------
        self._save(
            question,
            rounds_data,
            thread_pool,
            stop_reason,
            all_view,
        )

        return thread_pool["last_ing"]

    # ---------- 保存 ----------
    def _save(self, question, rounds_data, thread_pool, stop_reason, all_view):
        save_dir = Path(self.config["output"]["save_dir"])
        save_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_q = "".join(c for c in question[:20] if c.isalnum() or c in "，。？ ") or "question"
        path = save_dir / f"{ts}_{safe_q}.md"

        with open(path, "w", encoding="utf-8") as f:
            f.write("# DGTF v4.0 · 流转记录\n\n")
            f.write(f"**时间**: {datetime.now().isoformat()}\n\n")
            f.write(f"**问题**: {question}\n\n")
            f.write(f"**节奏**: {self.mode_cfg['label']}\n\n")
            f.write(f"**轮数**: {len(rounds_data)} 轮\n\n")
            f.write(f"**安住原因**: {stop_reason}\n\n")
            f.write(f"**资源**: {self.total_calls} 次 LLM | {self.total_tokens} tokens\n\n")
            f.write("---\n\n")

            if all_view:
                f.write(f"## 🎯 此刻的（all）\n\n{all_view}\n\n---\n\n")

            # 每轮原始输出
            f.write("## 🌊 每轮流转\n\n")
            for rd in rounds_data:
                f.write(f"### 第 {rd['round']} 轮\n\n")
                f.write(f"**0 态**\n\n{rd['phase_0']}\n\n")
                f.write(f"**1 态**\n\n{rd['phase_1']}\n\n")
                f.write(f"**ing 态**\n\n{rd['phase_ing']}\n\n")
                f.write("---\n\n")

            if thread_pool["ampersand"]:
                f.write("## 🧘 此刻共存的 & 张力\n\n")
                by_type: Dict[str, list] = {}
                for a in thread_pool["ampersand"]:
                    by_type.setdefault(a.get("type", "ontological"), []).append(a)
                for t, items in by_type.items():
                    info = PERMANENT_TYPES.get(t, {})
                    f.write(f"### 【{info.get('label', t)}】{info.get('advice', '')}\n\n")
                    for i, a in enumerate(items, 1):
                        f.write(f"{i}. {a.get('desc', '')}\n")
                    f.write("\n")

            if thread_pool["unfinished"]:
                f.write("## 🌊 未完成的线头（……）\n\n")
                for i, u in enumerate(thread_pool["unfinished"], 1):
                    f.write(f"{i}. {u}\n")
                f.write("\n")

            if thread_pool["meta"]:
                f.write("## 🌐 元反思\n\n")
                for i, m in enumerate(thread_pool["meta"], 1):
                    f.write(f"{i}. {m}\n")
                f.write("\n")

        print(f"📁 已保存: {path}")

        if self.config["output"].get("export_json", True):
            json_path = save_dir / f"{ts}_{safe_q}.json"
            with open(json_path, "w", encoding="utf-8") as jf:
                json.dump({
                    "meta": {
                        "version": "v4.0",
                        "time": datetime.now().isoformat(),
                        "question": question,
                        "mode": self.mode_cfg["label"],
                        "rounds": len(rounds_data),
                        "stop_reason": stop_reason,
                        "total_calls": self.total_calls,
                        "total_tokens": self.total_tokens,
                    },
                    "thread_pool": thread_pool,
                    "rounds": rounds_data,
                    "all_view": all_view,
                }, jf, ensure_ascii=False, indent=2)
            print(f"📁 已导出 JSON: {json_path}")


# ============================================================
# CLI
# ============================================================
def main():
    parser = argparse.ArgumentParser(
        description="DGTF 道生三阶模型 v4.0 · 道生三阶原生版"
    )
    parser.add_argument("question", nargs="*", help="问题")
    parser.add_argument("-c", "--config", default="dgtf_config.yaml")
    parser.add_argument("--auto", action="store_true",
                        help="关闭交互，自动跑完")
    parser.add_argument("--quiet", action="store_true",
                        help="关闭 verbose 输出")
    parser.add_argument("--debug", action="store_true",
                        help="开启调试日志")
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