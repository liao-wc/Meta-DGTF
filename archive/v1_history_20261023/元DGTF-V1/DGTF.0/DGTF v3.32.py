#!/usr/bin/env python3
"""
DGTF v3.32 — 全判据进展保护版

相对 v3.28 的改动（仅 4 处）：
1. _detect_tensions：JSON 解析失败时用更大 max_tokens 重试一次
2. tension_detector.max_tokens 默认 2500 → 4500
3. 主循环：检测失败时跳过所有停止判据，继续下一轮
4. 版本号更新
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


# ============================================================
# 日志
# ============================================================
logger = logging.getLogger("dgtf")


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
NEGATIVE_WORDS = ("不愿意", "不想要", "拒绝", "不考虑", "不做", "不想", "不能", "不行", "排除", "不接")
UNKNOWN_WORDS = ("不确定", "不知道", "unknown", "不明确", "不清楚", "暂时不知道")

EMPTY_SET_PATTERNS = (
    "为空集", "是空集", "合法路径为空集", "不存在合法路径",
    "确定为零", "确定没有", "确定不存在", "无解",
    "路径为空", "合法路径确认关闭",
)

HIGH_SIGNAL_PHRASES = (
    "不可判定", "无法判定", "判定条件不足",
    "空集", "不存在合法路径", "确定为零", "无解",
)

BAD_QUESTION_PATTERNS = (
    "你觉得", "你认为", "你最近", "你的财务状况",
    "查一下", "搜索一下", "去看一下", "你所在城市",
    "你有哪些", "你是否了解", "你能否查",
)

PHILO_MARKERS = (
    "你指", "你希望", "什么条件", "对你而言",
    "如何理解", "为什么", "意味着什么",
)

PERMANENT_TYPES = {
    "logical": {"label": "逻辑性永久", "dir": "walls", "advice": "承认并绕行"},
    "ontological": {"label": "存在论永久", "dir": "coexists", "advice": "与之共存"},
    "structural": {"label": "结构性永久", "dir": "structural", "advice": "标注有效期"},
    "axiological": {"label": "价值性永久", "dir": "decision_points", "advice": "每次重新权衡"},
    "pseudo": {"label": "伪永久", "dir": "reclassified", "advice": "重分类"},
}

META_TYPES = {
    "epistemic": {"label": "认识论型", "advice": "认知边界的诚实标注"},
    "semantic": {"label": "语义型", "advice": "术语澄清"},
    "psychological": {"label": "心理型", "advice": "提问动机"},
    "boundary": {"label": "边界型", "advice": "信息条件限制"},
}

SOURCE_LABELS = {
    "resolvable": "追问缺失",
    "conditional": "条件确认",
    "info_gap": "验证动作",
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
        return _input_with_countdown_windows(prompt, timeout)
    return _input_with_countdown_unix(prompt, timeout)


def _input_with_countdown_windows(prompt: str, timeout: float) -> Optional[str]:
    try:
        import msvcrt
    except ImportError:
        try:
            return input(prompt)
        except (EOFError, KeyboardInterrupt):
            return None
    chars: List[str] = []
    start = time.time()
    last_remaining = None

    def redraw(remaining_int: int):
        line = f"\r{prompt}[{remaining_int:>2d}s] {''.join(chars)}"
        line = line + " " * max(0, 100 - len(line))
        sys.stdout.write(line)
        sys.stdout.flush()

    while True:
        elapsed = time.time() - start
        remaining = timeout - elapsed
        if remaining <= 0:
            sys.stdout.write(f"\r{prompt}[超时，自动继续]" + " " * 60 + "\n")
            sys.stdout.flush()
            return None
        remaining_int = int(remaining) + 1
        if remaining_int != last_remaining:
            redraw(remaining_int)
            last_remaining = remaining_int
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
                    redraw(remaining_int)
            elif ch in ("\x00", "\xe0"):
                msvcrt.getwch()
            else:
                chars.append(ch)
                sys.stdout.write(ch)
                sys.stdout.flush()
        time.sleep(0.05)


def _input_with_countdown_unix(prompt: str, timeout: float) -> Optional[str]:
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
    last_remaining = None
    fd = sys.stdin.fileno()
    try:
        old_settings = termios.tcgetattr(fd)
        tty.setraw(fd)
    except Exception:
        try:
            ready, _, _ = select.select([sys.stdin], [], [], timeout)
            if ready:
                return sys.stdin.readline().rstrip("\n")
            print(f"  （{timeout:.0f}秒未输入，自动继续）")
            return None
        except Exception:
            try:
                return input()
            except (EOFError, KeyboardInterrupt):
                return None

    def redraw(remaining_int: int):
        line = f"\r{prompt}[{remaining_int:>2d}s] {''.join(chars)}"
        line = line + " " * max(0, 100 - len(line))
        sys.stdout.write(line)
        sys.stdout.flush()

    try:
        while True:
            elapsed = time.time() - start
            remaining = timeout - elapsed
            if remaining <= 0:
                sys.stdout.write(f"\r{prompt}[超时，自动继续]" + " " * 60 + "\n")
                sys.stdout.flush()
                return None
            remaining_int = int(remaining) + 1
            if remaining_int != last_remaining:
                redraw(remaining_int)
                last_remaining = remaining_int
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
                        redraw(remaining_int)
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
            termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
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
    "context": {"enabled": False, "dir": "context", "top_k": 3, "max_chars_per_doc": 3000},
    "web_search": {"enabled": False, "provider": "", "api_key": "", "max_results": 5},
    "interaction": {
        "enabled": True, "ask_mode_on_start": True,
        "ask_continue_each_round": True, "ask_questions_when_stuck": True,
        "ask_continue_when_converged": True,
        "max_questions_per_round": 3,
        "max_philosophical_per_round": 1,
        "dedup_questions": True, "question_dedup_threshold": 0.6,
        "unknown_streak_threshold": 2,
        "allow_symbolic_commands": True,
        "max_total_questions": 5,
        "question_priority_order": ["resolvable", "conditional", "info_gap"],
        "input_timeout": 10,
        "auto_assumptions": False,
        "no_progress_stop": True,
    },
    "exploration_modes": {
        "direct": {"label": "直达", "description": "1轮",
                   "soft_max_rounds": 1, "hard_max_rounds": 1,
                   "forbidden_topics": ["不得质疑问题本身是否成立",
                                        "不得讨论提问者的真实动机"],
                   "meta_tension_as": "pseudo"},
        "balanced": {"label": "平衡", "description": "3轮",
                     "soft_max_rounds": 3, "hard_max_rounds": 6,
                     "forbidden_topics": ["不得质疑问题本身是否成立"],
                     "meta_tension_as": "pseudo"},
        "deep": {"label": "深潜", "description": "7轮",
                 "soft_max_rounds": 7, "hard_max_rounds": 15,
                 "forbidden_topics": [], "meta_tension_as": "ontological"},
        "custom": {"label": "自定义", "description": "逐项配置",
                   "soft_max_rounds": 3, "hard_max_rounds": 10,
                   "forbidden_topics": [], "meta_tension_as": "pseudo"},
    },
    "permanent_types": dict(PERMANENT_TYPES),
    "meta_types": dict(META_TYPES),
    "phases": {
        "phase_0": {
            "model": "deepseek-chat", "temperature": 1.3, "max_tokens": 1200,
            "system": (
                "你处于【0态·潜能发散】。自由联想、疯狂假设、围绕具体挑战展开多路推演。禁止下结论。\n"
                "【继承规则】只取上轮假设的信息，严禁沿用其格式、标题、编号。直接输出跳跃性段落。\n"
                "【本轮核心任务】\n"
                "上一轮留下了若干【未解决问题与挑战】和【下一轮模拟方向】。"
                "本轮你要**围绕这些挑战做多路推演**，而不是重复原问题。"
                "每个挑战至少给出两种走向，不能只给一种。\n"
                "【边界】：{forbidden_topics}\n"
                "【用户拒绝】：{user_constraints}\n"
                "【信息缺口】：{user_info_gaps}\n"
                "【用户补充】：{user_supplement}\n"
                "【& 张力】：{ampersand_tensions}\n"
                "【元矛盾】：{meta_boundaries}\n"
                "【本轮需模拟的挑战】：\n{simulation_targets}\n"
                "【上轮假设】：{assumptions}"
            ),
        },
        "evidence": {
            "model": "deepseek-chat", "temperature": 0.5, "max_tokens": 1000,
            "system": (
                "你处于【证据态】。罗列已知事实。禁止编造数字。\n"
                "【继承规则】只取上轮假设的信息，严禁沿用其格式。\n"
                "【本轮额外任务】针对【本轮需模拟的挑战】，标注哪些事实支持它、哪些反驳它。\n"
                "【用户拒绝】：{user_constraints}\n"
                "【本轮需模拟的挑战】：\n{simulation_targets}\n"
                "【上轮假设】：{assumptions}"
            ),
        },
        "phase_1": {
            "model": "deepseek-reasoner", "temperature": 0.2, "max_tokens": 3000,
            "system": (
                "你处于【1态·结构收敛】。基于【证据态】给出最确定结论。\n"
                "【继承规则】只取上轮假设的信息，严禁沿用其格式。\n"
                "【本轮核心任务】针对【本轮需模拟的挑战】，给出**每个挑战的最可能走向**，"
                "并说明该走向成立的前提。若某个挑战在现有约束下无解，明说'该挑战下无可行路径'。\n"
                "【用户拒绝】：{user_constraints}\n"
                "【信息缺口】：{user_info_gaps}\n"
                "【用户补充】：{user_supplement}\n"
                "【& 张力】（不要试图解决）：{ampersand_tensions}\n"
                "【元矛盾】（框架条件）：{meta_boundaries}\n"
                "【本轮需模拟的挑战】：\n{simulation_targets}\n"
                "【上轮假设】：{assumptions}"
            ),
        },
        "phase_ing": {
            "model": "deepseek-reasoner", "temperature": 0.75, "max_tokens": 6000,
            "system": (
                "你处于【ing态·张力融合】。五步输出，第五步分九段。\n"
                "【继承规则】只取上轮假设的信息，严禁沿用其格式。\n"
                "【本轮核心任务】对每个【本轮需模拟的挑战】：\n"
                "1. 诊断该挑战下的分歧\n"
                "2. 给出极端判断（假设走向A / 走向B）\n"
                "3. 指出反转条件\n"
                "4. 给出融合方案\n"
                "5. 保留该挑战下无法消解的张力\n"
                "在此基础上完成五步总输出。\n"
                "【用户拒绝】：{user_constraints}\n"
                "【信息缺口】：{user_info_gaps}\n"
                "【用户补充】：{user_supplement}\n"
                "【& 张力】：{ampersand_tensions}\n"
                "【元矛盾】（照面并更新状态）：{meta_boundaries}\n"
                "【本轮需模拟的挑战】：\n{simulation_targets}\n"
                "【上轮假设】：{assumptions}"
            ),
        },
    },
    "tension_detector": {
        "enabled": True, "model": "deepseek-chat",
        "temperature": 0.3,
        # ★ 修复：从 2500 提高到 4500
        "max_tokens": 4500,
        "system": ("你是张力检测器。七分类+永久性五分类+元矛盾四分类。"
                   "元矛盾处理：{meta_tension_handling}。"
                   "已问过的问题：{asked_questions}。"
                   "resolvable / conditional / info_gap 三类都可提取问题。"
                   "所有列表元素必须有'描述'字段。"
                   "所有元矛盾归入 meta_boundaries，并输出 meta_updates。"
                   "同时提取 actions_mentioned。"
                   "去重规则：同一概念的更细致描述归为同一id，状态标continued。"
                   '输出JSON：{"resolved":[],"conditional":[],"action_choice":[],'
                   '"info_gap":[],"user_constraint":[],"resolvable":[],"permanent":[],'
                   '"meta_boundaries":[],"meta_updates":[],"ampersand_updates":[],'
                   '"pending_questions":[],"conditional_questions":[],"actions_mentioned":[]}')
    },
    "recursion": {
        "enabled": True, "soft_max_rounds": 3, "hard_max_rounds": 6,
        "extend_if": {"has_resolvable": True, "new_actions_min": 3},
        "early_stop_if": {"no_new_actions": True, "no_resolvable": True, "high_similarity": True},
        "similarity_threshold": 0.5, "new_action_check": True,
        "empty_set_early_stop": True,
        "conclusion_similarity_threshold": 0.35,
        "info_gap_triggers_recursion": False,
        "ampersand_dedup_threshold": 0.5,
        "meta_dedup_threshold": 0.5,
        "action_dedup_threshold": 0.6,
        "frozen_streak_threshold": 2,
        "max_simulation_targets": 5,
    },
    "output": {"save_dir": "outputs", "verbose": True, "save_tension_log": True,
               "save_ampersand_timeline": True, "save_meta_timeline": True,
               "save_round_conclusion": True,
               "save_final_conclusion": True,
               "save_assumptions": True, "export_json": True},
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
        print("  选择探索模式")
        print("=" * 64)
        order = ["direct", "balanced", "deep", "custom"]
        for i, key in enumerate(order, 1):
            m = modes[key]
            marker = " ← 默认" if key == "balanced" else ""
            print(f"  [{i}] {m['label']}：{m['description']}{marker}")
        print("=" * 64)
        print(f"  {timeout:.0f}秒未输入将自动选择平衡模式")
        print("=" * 64)
        try:
            raw = input_with_timeout("请选择 [1-4，回车=2]> ", timeout=timeout)
        except (EOFError, KeyboardInterrupt):
            raw = None
        if raw is None:
            choice = "2"
            print("   → 超时，自动选择：平衡模式")
        else:
            choice = raw.strip() or "2"
        if choice not in ("1", "2", "3", "4"):
            print("   → 无效输入，使用默认：平衡模式")
            choice = "2"
        key = order[int(choice) - 1]
        mode_cfg = dict(modes[key])
        if key == "custom":
            mode_cfg = Interaction.ask_custom(engine, mode_cfg)
        print(f"\n✓ 已选：{mode_cfg['label']} | "
              f"软上限 {mode_cfg['soft_max_rounds']} | "
              f"硬上限 {mode_cfg['hard_max_rounds']}")
        return mode_cfg

    @staticmethod
    def ask_custom(engine, base_cfg: dict) -> dict:
        cfg = dict(base_cfg)
        print("\n--- 自定义配置 ---")
        try:
            v = input(f"软上限轮数 [默认 {cfg['soft_max_rounds']}]> ").strip()
            if v:
                cfg["soft_max_rounds"] = max(1, int(v))
        except (ValueError, EOFError):
            pass
        try:
            v = input(f"硬上限轮数 [默认 {cfg['hard_max_rounds']}]> ").strip()
            if v:
                cfg["hard_max_rounds"] = max(cfg["soft_max_rounds"], int(v))
        except (ValueError, EOFError):
            pass
        print("\n选择禁区（逗号分隔）：")
        print("  [1] 不得质疑问题本身是否成立")
        print("  [2] 不得讨论提问者的真实动机")
        print("  [3] 不得将问题诊断为某种症状")
        print("  [0] 无禁区")
        try:
            v = input("请选择 [默认 1,2]> ").strip() or "1,2"
        except (EOFError, KeyboardInterrupt):
            v = "1,2"
        topics = {"1": "不得质疑问题本身是否成立",
                  "2": "不得讨论提问者的真实动机",
                  "3": "不得将问题诊断为某种症状"}
        if v == "0":
            cfg["forbidden_topics"] = []
        else:
            cfg["forbidden_topics"] = [topics[k] for k in v.split(",") if k.strip() in topics]
        print("\n元矛盾处理：")
        print("  [1] 归伪永久（不深挖）")
        print("  [2] 归存在论永久（可深挖）")
        try:
            v = input("请选择 [默认 1]> ").strip() or "1"
        except (EOFError, KeyboardInterrupt):
            v = "1"
        cfg["meta_tension_as"] = "ontological" if v == "2" else "pseudo"
        return cfg

    @staticmethod
    def ask_continue_auto(rnd, resolvable, new_actions, timeout=10.0) -> str:
        print("\n" + "-" * 64)
        print(f"  第 {rnd} 轮结束 | 未解决 {resolvable} | 新增动作 {new_actions}")
        print(f"  {timeout:.0f}秒后自动进入下一轮。可输入：")
        print("    [回车] 立即继续  [stop] 停止  [1] 跳过0态  [0] 跳过1态")
        print("-" * 64)
        try:
            cmd = input_with_timeout("指令> ", timeout=timeout)
        except (EOFError, KeyboardInterrupt):
            return "continue"
        if cmd is None:
            return "continue"
        cmd = cmd.strip().lower()
        if cmd in ("stop", "q", "quit", "停止"):
            return "stop"
        if cmd == "1":
            return "force_1"
        if cmd == "0":
            return "force_0"
        return "continue"

    @staticmethod
    def ask_converged_continue(rnd, new_actions_count) -> str:
        print("\n" + "=" * 64)
        print(f"  🧘 第 {rnd} 轮：逻辑已收敛（无未解决矛盾）")
        print(f"  但本轮产生了 {new_actions_count} 个新动作短语")
        print("=" * 64)
        print("  [回车]  继续下一轮递归")
        print("  [stop]  接受收敛，输出当前结果")
        print("-" * 64)
        while True:
            try:
                cmd = input("指令> ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                return "continue"
            if cmd == "":
                return "continue"
            if cmd in ("stop", "q", "quit", "停止"):
                return "stop"
            print("无效指令")

    @staticmethod
    def ask_questions(questions: list, max_q: int = 3) -> dict:
        answers: Dict[Any, dict] = {}
        if not questions:
            return answers
        questions = questions[:max_q]
        print("\n" + "=" * 64)
        print("  📋 条件探针")
        print("=" * 64)
        print(f"  共 {len(questions)} 个问题（上限{max_q}个）")
        print("  输入 [skip] 跳过 | [unknown] 不确定")
        print("=" * 64)
        for i, q in enumerate(questions, 1):
            if isinstance(q, dict):
                qid = q.get("id", i)
                q_text = q.get("question") or q.get("问题") or q.get("描述") or str(q)
                q_why = q.get("why") or q.get("为什么") or ""
                options = q.get("options") or q.get("选项") or []
                qtype = q.get("question_type", "factual")
                source = q.get("source", "resolvable")
            else:
                qid = i
                q_text = str(q)
                q_why = ""
                options = []
                qtype = "factual"
                source = "resolvable"
            type_label = "哲学性" if qtype == "philosophical" else "事实性"
            source_label = SOURCE_LABELS.get(source, source)
            print(f"\n--- 问题 {i}/{len(questions)} [{type_label}·{source_label}] ---")
            print(f"❓ {q_text}")
            if q_why:
                print(f"   （为什么问：{q_why}）")
            if options and isinstance(options, list):
                for j, opt in enumerate(options, 1):
                    print(f"   [{j}] {opt}")
            elif qtype == "philosophical":
                print("   （开放性问题，请自由回答）")
            elif source == "conditional":
                print("   （可自由回答或输入 skip/unknown）")
            while True:
                try:
                    ans = input("你的回答> ").strip()
                except (EOFError, KeyboardInterrupt):
                    answers[qid] = {"skip": True}
                    print("   → 已跳过")
                    break
                if not ans:
                    continue
                if ans.lower() in ("skip", "跳过"):
                    answers[qid] = {"skip": True}
                    print("   → 已跳过")
                    break
                if ans.lower() in ("unknown", "不知道", "不确定"):
                    answers[qid] = {"unknown": True}
                    print("   → 已记录为不确定")
                    break
                if options and ans.isdigit() and 1 <= int(ans) <= len(options):
                    answers[qid] = {"answer": options[int(ans) - 1]}
                    print(f"   → 已选择：{options[int(ans) - 1]}")
                    break
                answers[qid] = {"answer": ans}
                print(f"   → 已记录：{ans}")
                break
        return answers


# ============================================================
# 上下文
# ============================================================
class ContextStore:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.docs: List[dict] = []
        self._idf: Dict[str, float] = {}
        self._avg_len = 0.0
        if cfg.get("enabled"):
            self._load()
            self._build_index()

    def _load(self):
        d = Path(self.cfg["dir"])
        if not d.exists():
            return
        for p in d.glob("**/*"):
            if p.suffix.lower() in (".txt", ".md"):
                try:
                    text = p.read_text(encoding="utf-8")
                    self.docs.append({"path": str(p),
                                      "text": text[: self.cfg["max_chars_per_doc"]]})
                except Exception as e:
                    logger.warning("读取失败 %s: %s", p, e)
        print(f"📚 已加载 {len(self.docs)} 篇上下文文档")

    def _tokenize(self, text: str) -> List[str]:
        return list(_tokenize(text))

    def _build_index(self):
        if not self.docs:
            return
        df: Dict[str, int] = {}
        total_len = 0
        for d in self.docs:
            tokens = self._tokenize(d["text"])
            d["_tokens"] = tokens
            d["_len"] = len(tokens)
            total_len += d["_len"]
            for tok in set(tokens):
                df[tok] = df.get(tok, 0) + 1
        n = len(self.docs)
        self._avg_len = total_len / max(n, 1)
        self._idf = {t: math.log((n - c + 0.5) / (c + 0.5) + 1.0) for t, c in df.items()}

    def retrieve(self, question: str) -> str:
        if not self.docs:
            return ""
        q_tokens = self._tokenize(question)
        if not q_tokens:
            return ""
        k1, b = 1.5, 0.75
        scored: List[Tuple[float, dict]] = []
        for d in self.docs:
            tf: Counter = Counter(d.get("_tokens", []))
            dl = d.get("_len", 0) or 1
            score = 0.0
            for tok in q_tokens:
                if tok not in tf:
                    continue
                idf = self._idf.get(tok, 0.0)
                freq = tf[tok]
                score += idf * (freq * (k1 + 1)) / (freq + k1 * (1 - b + b * dl / self._avg_len))
            scored.append((score, d))
        scored.sort(reverse=True, key=lambda x: x[0])
        top = [d for s, d in scored[: self.cfg["top_k"]] if s > 0]
        if not top:
            return ""
        return "\n\n---\n\n".join(f"【来自 {d['path']}】\n{d['text']}" for d in top)


# ============================================================
# 分词
# ============================================================
_STOPWORDS = set(
    "的了是在和与或及之于以及为此则就也都还但而所以因为如果那么这那这些那些一种一个"
    "进行已经可以通过我们你们他们它们什么怎么如何为何哪些这个那个哪个"
)


def _tokenize(text: str) -> Iterable[str]:
    if not text:
        return
    text = re.sub(r"[^\u4e00-\u9fa5a-zA-Z0-9]", "", str(text))
    if not text:
        return
    if HAS_JIEBA:
        for tok in jieba.cut(text):
            tok = tok.strip()
            if len(tok) >= 2 and tok not in _STOPWORDS:
                yield tok
    else:
        for n in (2, 3, 4):
            for i in range(len(text) - n + 1):
                frag = text[i:i + n]
                if any(c in _STOPWORDS for c in frag):
                    continue
                yield frag


def extract_keywords(text: str, top_n: int = 8) -> Set[str]:
    if not text:
        return set()
    toks = list(_tokenize(text))
    if not toks:
        return set()
    return {k for k, _ in Counter(toks).most_common(top_n * 3)}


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
        self.model = self.default_model
        self.max_retries = int(api_cfg.get("max_retries", 3))
        self.retry_backoff = float(api_cfg.get("retry_backoff", 1.8))
        self.context_store = ContextStore(self.config.get("context", {}))
        self.log: List[dict] = []
        self.mode_cfg: Optional[dict] = None
        self.stop_reason: str = ""
        self.total_tokens = 0
        self.total_calls = 0

    def _load_config(self, path: str) -> dict:
        merged = json.loads(json.dumps(DEFAULT_CONFIG))
        if not HAS_YAML:
            logger.warning("未安装 pyyaml，跳过配置文件：%s", path)
            return merged
        p = Path(path)
        if not p.exists():
            logger.warning("配置文件不存在：%s（当前目录：%s）", p.resolve(), Path.cwd())
            return merged
        with open(p, "r", encoding="utf-8") as f:
            user_cfg = yaml.safe_load(f) or {}
        logger.info("已加载配置文件：%s", p.resolve())
        for section, val in user_cfg.items():
            if isinstance(val, dict) and section in merged:
                merged[section].update(val)
                logger.info("覆盖 section: %s", section)
            else:
                merged[section] = val
                logger.info("新增 section: %s", section)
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
        empty_streak = 0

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
                    empty_streak += 1
                    if reasoning:
                        logger.warning(
                            "LLM 返回空 content 但有思维链（思维链长度=%d, model=%s, "
                            "attempt=%d/%d, dt=%.2fs）",
                            len(reasoning), model, attempt, self.max_retries, dt
                        )
                    else:
                        logger.warning(
                            "LLM 返回空 content 且无思维链（model=%s, attempt=%d/%d, dt=%.2fs）",
                            model, attempt, self.max_retries, dt
                        )
                    if attempt < self.max_retries:
                        wait = self.retry_backoff ** attempt
                        time.sleep(wait)
                        continue
                    else:
                        logger.error(
                            "已达重试上限，仍返回空 content（连续 %d 次），返回空字符串",
                            empty_streak
                        )
                        return ""

                if reasoning:
                    logger.debug("Reasoner 思维链 | model=%s | 长度=%d | 耗时=%.2fs",
                                 model, len(reasoning), dt)
                tokens = getattr(usage, "total_tokens", "?") if usage else "?"
                logger.debug(
                    "LLM ok | attempt=%d | model=%s | dt=%.2fs | json=%s | len=%d | tokens=%s",
                    attempt, model, dt, json_mode, len(content), tokens
                )
                return content

            except Exception as e:
                last_err = e
                wait = self.retry_backoff ** attempt
                logger.warning("LLM 调用失败（第 %d/%d 次）：%s，%.1fs 后重试",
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
        start = raw.find("{")
        end = raw.rfind("}")
        if start != -1 and end != -1 and end > start:
            chunk = raw[start:end + 1]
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

    def _fill_template(self, template: str, user_supplement: str = "",
                       user_constraints: str = "", user_info_gaps: str = "",
                       asked_questions: str = "", ampersand_tensions: str = "",
                       meta_boundaries: str = "", assumptions: str = "",
                       simulation_targets: str = "") -> str:
        forbidden = self.mode_cfg.get("forbidden_topics", []) if self.mode_cfg else []
        ftext = "\n".join(f"  - {t}" for t in forbidden) if forbidden else "  （无）"
        replacements = {
            "{forbidden_topics}": ftext,
            "{user_supplement}": user_supplement or "  （无）",
            "{user_constraints}": user_constraints or "  （无）",
            "{user_info_gaps}": user_info_gaps or "  （无）",
            "{asked_questions}": asked_questions or "  （无）",
            "{ampersand_tensions}": ampersand_tensions or "  （无）",
            "{meta_boundaries}": meta_boundaries or "  （无）",
            "{assumptions}": assumptions or "  （无）",
            "{simulation_targets}": simulation_targets or "  （无，本轮为初始发散）",
        }
        for k, v in replacements.items():
            template = template.replace(k, v)
        return template

    def _build_tension_system(self, asked_questions: str = "") -> str:
        cfg = self.config["tension_detector"]
        mode = self.mode_cfg.get("meta_tension_as", "pseudo") if self.mode_cfg else "pseudo"
        if mode == "pseudo":
            handling = "心理型元矛盾若触犯禁区则过滤，否则归 meta_boundaries；其他元矛盾一律归 meta_boundaries"
        elif mode == "ontological":
            handling = "所有元矛盾归 meta_boundaries"
        else:
            handling = f"元矛盾按 {mode} 处理"
        return (cfg["system"]
                .replace("{meta_tension_handling}", handling)
                .replace("{asked_questions}", asked_questions or "  （无）"))

    def _phase_0(self, question, prior_conclusion="", user_supplement="",
                 user_constraints="", user_info_gaps="", ampersand_text="",
                 meta_text="", assumptions="", simulation_targets="",
                 temp_override=None) -> str:
        cfg = self.config["phases"]["phase_0"]
        temp = temp_override if temp_override is not None else cfg["temperature"]
        model = cfg.get("model") or self.default_model
        parts = [f"【原始问题】\n{question}"]
        if simulation_targets:
            parts.append(f"【本轮需模拟的挑战】\n{simulation_targets}\n\n"
                         f"请围绕这些挑战做多路推演，每个挑战至少给两种走向。")
        if user_supplement:
            parts.append(f"【用户补充信息】\n{user_supplement}")
        if user_constraints:
            parts.append(f"【用户已明确拒绝的方向】\n{user_constraints}")
        if user_info_gaps:
            parts.append(f"【用户的信息缺口】\n{user_info_gaps}")
        if ampersand_text:
            parts.append(f"【当前 & 张力】\n{ampersand_text}")
        if meta_text:
            parts.append(f"【对话的元矛盾】\n{meta_text}")
        if assumptions:
            parts.append(f"【上轮假设内容】（仅取信息，不取结构）\n{assumptions}")
        if prior_conclusion:
            parts.append(f"【上轮结论供参考】\n{prior_conclusion}")
        sys_prompt = self._fill_template(
            cfg["system"], user_supplement, user_constraints, user_info_gaps,
            ampersand_tensions=ampersand_text, meta_boundaries=meta_text,
            assumptions=assumptions, simulation_targets=simulation_targets)
        return self._call(sys_prompt, "\n\n".join(parts), temp, cfg["max_tokens"],
                          model=model)

    def _phase_evidence(self, question, r0, context_text="", user_constraints="",
                        assumptions="", simulation_targets="") -> str:
        cfg = self.config["phases"]["evidence"]
        model = cfg.get("model") or self.default_model
        parts = [f"【原始问题】\n{question}", f"【0态发散内容供参考】\n{r0}"]
        if simulation_targets:
            parts.append(f"【本轮需模拟的挑战】\n{simulation_targets}")
        if context_text:
            parts.append(f"【外部事实库片段】\n{context_text}")
        if assumptions:
            parts.append(f"【上轮假设内容】（仅取信息，不取结构）\n{assumptions}")
        sys_prompt = self._fill_template(cfg["system"], "", user_constraints,
                                         assumptions=assumptions,
                                         simulation_targets=simulation_targets)
        return self._call(sys_prompt, "\n\n".join(parts), cfg["temperature"],
                          cfg["max_tokens"], model=model)

    def _phase_1(self, question, evidence, prior_conclusion="",
                 user_supplement="", user_constraints="", user_info_gaps="",
                 ampersand_text="", meta_text="", assumptions="",
                 simulation_targets="") -> str:
        cfg = self.config["phases"]["phase_1"]
        model = cfg.get("model") or self.default_model
        parts = [f"【原始问题】\n{question}", f"【证据态提供的事实】\n{evidence}"]
        if simulation_targets:
            parts.append(f"【本轮需模拟的挑战】\n{simulation_targets}\n\n"
                         f"请针对每个挑战给出最可能走向及其成立前提。")
        if user_supplement:
            parts.append(f"【用户补充信息】\n{user_supplement}")
        if user_constraints:
            parts.append(f"【用户已明确拒绝的方向】\n{user_constraints}")
        if user_info_gaps:
            parts.append(f"【用户的信息缺口】\n{user_info_gaps}")
        if ampersand_text:
            parts.append(f"【当前 & 张力】\n{ampersand_text}\n注意：不要在1态里试图解决它们。")
        if meta_text:
            parts.append(f"【对话的元矛盾】\n{meta_text}\n注意：这些是框架条件。")
        if assumptions:
            parts.append(f"【上轮假设内容】（仅取信息，不取结构）\n{assumptions}")
        if prior_conclusion:
            parts.append(f"【上轮结论】\n{prior_conclusion}")
        sys_prompt = self._fill_template(
            cfg["system"], user_supplement, user_constraints, user_info_gaps,
            ampersand_tensions=ampersand_text, meta_boundaries=meta_text,
            assumptions=assumptions, simulation_targets=simulation_targets)
        return self._call(sys_prompt, "\n\n".join(parts), cfg.get("temperature", 0.2),
                          cfg["max_tokens"], model=model)

    def _phase_ing(self, question, r0, evidence, r1,
                   user_supplement="", user_constraints="", user_info_gaps="",
                   ampersand_text="", meta_text="", assumptions="",
                   simulation_targets="") -> str:
        cfg = self.config["phases"]["phase_ing"]
        model = cfg.get("model") or self.default_model
        parts = [
            f"【原始问题】\n{question}",
            f"【0态发散版】\n{r0}",
            f"【证据态】\n{evidence}",
            f"【1态收敛版】\n{r1}",
        ]
        if simulation_targets:
            parts.append(f"【本轮需模拟的挑战】\n{simulation_targets}\n\n"
                         f"请对每个挑战完成诊断、极端判断、反转条件、融合方案、保留张力。")
        if user_supplement:
            parts.append(f"【用户补充信息】\n{user_supplement}")
        if user_constraints:
            parts.append(f"【用户已明确拒绝的方向】\n{user_constraints}")
        if user_info_gaps:
            parts.append(f"【用户的信息缺口】\n{user_info_gaps}")
        if ampersand_text:
            parts.append(f"【当前 & 张力】\n{ampersand_text}\n\n第五步要对每个 & 张力说明它在本轮的状态。")
        if meta_text:
            parts.append(f"【对话的元矛盾】\n{meta_text}\n\n第五步要对每个元矛盾说明它在本轮的状态。")
        if assumptions:
            parts.append(f"【上轮假设内容】（仅取信息，不取结构）\n{assumptions}")
        parts.append("请开始你的五步调解。")
        sys_prompt = self._fill_template(
            cfg["system"], user_supplement, user_constraints, user_info_gaps,
            ampersand_tensions=ampersand_text, meta_boundaries=meta_text,
            assumptions=assumptions, simulation_targets=simulation_targets)
        result = self._call(sys_prompt, "\n\n".join(parts), cfg.get("temperature", 0.75),
                            cfg["max_tokens"], model=model)

        if not result or len(result.strip()) < 100:
            logger.error(
                "ing态输出异常（长度=%d），降级使用 1 态内容",
                len(result or "")
            )
            print(f"   ⚠️ ing态输出异常（长度={len(result or '')}），降级使用 1 态内容")
            return (
                "（ing态生成异常，以下为 1 态内容作为降级输入）\n\n"
                f"{r1}"
            )
        return result

    # ---------- 归一化 ----------
    @staticmethod
    def _normalize_tension_list(raw_list, default_type=None) -> List[dict]:
        if not isinstance(raw_list, list):
            return []
        normalized = []
        for i, item in enumerate(raw_list, start=1):
            if isinstance(item, dict):
                item.setdefault("id", i)
                desc = item.get("描述")
                if not desc:
                    for k in ("description", "desc", "tension", "矛盾", "claim",
                              "condition", "content", "boundary", "gap",
                              "info_gap", "statement", "issue"):
                        if item.get(k):
                            desc = item[k]
                            break
                item["描述"] = desc or ""
                if not item["描述"] or not str(item["描述"]).strip():
                    continue
                for src, dst in (
                    ("condition", "条件"),
                    ("conclusion", "满足条件后的路径"),
                    ("解决路径", "为什么没有方向"),
                    ("为什么", "为什么是约束"),
                    ("gap", "信息缺口"),
                    ("action", "最小验证动作"),
                ):
                    if dst not in item and src in item:
                        item[dst] = item[src]
                if default_type == "permanent":
                    raw_ptype = str(item.get("permanent_type") or item.get("type") or "").lower()
                    if "." in raw_ptype:
                        raw_ptype = raw_ptype.split(".")[-1]
                    if raw_ptype not in PERMANENT_TYPES:
                        raw_ptype = "ontological"
                    item["permanent_type"] = raw_ptype
                    item.setdefault("为什么永久", item.get("reason", ""))
                if not isinstance(item["描述"], str):
                    item["描述"] = str(item["描述"])
                normalized.append(item)
            else:
                s = str(item).strip()
                if not s:
                    continue
                normalized.append({
                    "id": i, "描述": s, "如何消解的": "", "条件": "",
                    "满足条件后的路径": "", "用户需要决定什么": "",
                    "信息缺口": "", "最小验证动作": "", "为什么是约束": "",
                    "为什么没有方向": "", "为什么永久": "",
                    "permanent_type": "ontological" if default_type == "permanent" else "",
                })
        return normalized

    @staticmethod
    def _normalize_meta_list(raw_list) -> List[dict]:
        if not isinstance(raw_list, list):
            return []
        normalized = []
        for i, item in enumerate(raw_list, start=1):
            if isinstance(item, dict):
                item.setdefault("id", i)
                desc = item.get("描述")
                if not desc:
                    for k in ("description", "desc", "content", "矛盾", "claim",
                              "boundary", "issue", "statement"):
                        if item.get(k):
                            desc = item[k]
                            break
                item["描述"] = desc or ""
                if not item["描述"] or not str(item["描述"]).strip():
                    continue
                mtype = str(item.get("meta_type") or item.get("type") or "").lower()
                if "." in mtype:
                    mtype = mtype.split(".")[-1]
                if mtype not in META_TYPES:
                    mtype = "epistemic"
                item["meta_type"] = mtype
                item.setdefault("为什么是元矛盾",
                                item.get("为什么是边界") or item.get("reason")
                                or item.get("为什么") or "")
                if not isinstance(item["描述"], str):
                    item["描述"] = str(item["描述"])
                normalized.append(item)
            else:
                s = str(item).strip()
                if not s:
                    continue
                normalized.append({"id": i, "描述": s, "meta_type": "epistemic",
                                   "为什么是元矛盾": ""})
        return normalized

    @staticmethod
    def _normalize_questions(raw_list) -> List[dict]:
        if not isinstance(raw_list, list):
            return []
        normalized = []
        for i, item in enumerate(raw_list, start=1):
            if isinstance(item, dict):
                item.setdefault("id", i)
                if "question" not in item:
                    item["question"] = (item.get("问题") or item.get("描述")
                                        or item.get("矛盾") or str(item))
                if "why" not in item:
                    item["why"] = item.get("为什么") or item.get("原因") or ""
                if "options" not in item:
                    item["options"] = item.get("选项") or []
                if not isinstance(item["options"], list):
                    item["options"] = []
                item.setdefault("related_tension_id", None)
                qtype = str(item.get("question_type", "")).lower()
                if qtype not in ("factual", "philosophical"):
                    text = item.get("question", "")
                    qtype = "philosophical" if any(m in text for m in PHILO_MARKERS) else "factual"
                item["question_type"] = qtype
                source = str(item.get("source", "")).lower()
                if source not in ("resolvable", "info_gap", "conditional"):
                    source = "resolvable"
                item["source"] = source
                normalized.append(item)
            else:
                normalized.append({"id": i, "question": str(item), "why": "",
                                   "options": [], "related_tension_id": None,
                                   "question_type": "factual", "source": "resolvable"})
        return normalized

    @staticmethod
    def _normalize_ampersand_updates(raw_list) -> List[dict]:
        if not isinstance(raw_list, list):
            return []
        valid = ("continued", "transformed", "dissolved", "new")
        out = []
        for i, item in enumerate(raw_list, start=1):
            if not isinstance(item, dict):
                continue
            item.setdefault("id", i)
            status = str(item.get("状态", item.get("status", ""))).lower()
            item["状态"] = status if status in valid else "continued"
            ptype = str(item.get("类型", item.get("type", ""))).lower()
            if "." in ptype:
                ptype = ptype.split(".")[-1]
            item["类型"] = ptype if ptype in PERMANENT_TYPES else "ontological"
            item.setdefault("原描述", item.get("description") or item.get("desc") or "")
            item.setdefault("新描述", item.get("new_description") or item["原描述"])
            out.append(item)
        return out

    @staticmethod
    def _normalize_meta_updates(raw_list) -> List[dict]:
        if not isinstance(raw_list, list):
            return []
        valid = ("continued", "transformed", "dissolved", "new")
        out = []
        for i, item in enumerate(raw_list, start=1):
            if not isinstance(item, dict):
                continue
            item.setdefault("id", i)
            status = str(item.get("状态", item.get("status", ""))).lower()
            item["状态"] = status if status in valid else "continued"
            mtype = str(item.get("类型", item.get("type", ""))).lower()
            if "." in mtype:
                mtype = mtype.split(".")[-1]
            item["类型"] = mtype if mtype in META_TYPES else "epistemic"
            item.setdefault("原描述", item.get("description") or item.get("boundary")
                            or item.get("desc") or "")
            item.setdefault("新描述", item.get("new_description")
                            or item.get("boundary") or item["原描述"])
            out.append(item)
        return out

    @staticmethod
    def _normalize_actions(raw_list) -> List[str]:
        if not isinstance(raw_list, list):
            return []
        seen, clean = set(), []
        for a in raw_list:
            if not isinstance(a, str):
                continue
            a = a.strip()
            if not a or len(a) > 20 or a in seen:
                continue
            seen.add(a)
            clean.append(a)
        return clean[:15]

    # ---------- 相似度 ----------
    def _tensions_overlap_v2(self, prev_list, curr_list, threshold=0.5) -> bool:
        """判定 curr_list 是否与 prev_list 高度重复。

        v3.32 修复：要求至少 3 条 curr 且 75% 以上重复才判定重复。
        之前 1 条重复就触发，导致核心未解决问题误停。
        """
        if not prev_list or not curr_list:
            return False
        if len(curr_list) < 3:
            return False
        prev_kw: Set[str] = set()
        for p in prev_list:
            prev_kw |= extract_keywords(p.get("描述", ""))
        matches = 0
        for c in curr_list:
            c_kw = extract_keywords(c.get("描述", ""))
            if not c_kw:
                continue
            if len(c_kw & prev_kw) / len(c_kw) >= threshold:
                matches += 1
        return matches >= max(3, int(len(curr_list) * 0.75))

    @staticmethod
    def _extract_actions_regex(text: str) -> Set[str]:
        if not text:
            return set()
        verbs = r"(卖|买|找|去|打|借|问|挂|注册|联系|申请|拨|发|写|填|查|跑|做|捡|送|退|换|开口|打听|摸|翻|拍)"
        return set(re.findall(rf"{verbs}[\u4e00-\u9fa5a-zA-Z0-9]{{2,8}}", text))

    @staticmethod
    def _filter_user_constraints(constraints) -> List:
        if not constraints:
            return []
        filtered = []
        for c in constraints:
            desc = str(c.get("描述", "")) if isinstance(c, dict) else str(c)
            if not desc:
                continue
            if any(w in desc for w in UNKNOWN_WORDS):
                continue
            if any(w in desc for w in NEGATIVE_WORDS):
                filtered.append(c)
        return filtered

    @staticmethod
    def _is_empty_set_conclusion(text: str) -> bool:
        return bool(text) and any(p in text for p in EMPTY_SET_PATTERNS)

    def _conclusions_similar(self, prev_text, curr_text, threshold=0.35) -> bool:
        if not prev_text or not curr_text:
            return False
        for phrase in HIGH_SIGNAL_PHRASES:
            if phrase in prev_text and phrase in curr_text:
                return True
        prev_kw = extract_keywords(prev_text, top_n=15)
        curr_kw = extract_keywords(curr_text, top_n=15)
        if not prev_kw or not curr_kw:
            return False
        return len(prev_kw & curr_kw) / len(curr_kw) >= threshold

    def _filter_duplicate_questions(self, questions, asked_keywords, threshold=0.6) -> list:
        if not questions or not asked_keywords:
            return questions
        filtered = []
        for q in questions:
            q_text = q.get("question", "") if isinstance(q, dict) else str(q)
            q_kw = extract_keywords(q_text, top_n=8)
            if not q_kw:
                filtered.append(q)
                continue
            is_dup = any(
                hist_kw and len(q_kw & hist_kw) / max(len(q_kw), 1) >= threshold
                for hist_kw in asked_keywords
            )
            if not is_dup:
                filtered.append(q)
        return filtered

    def _filter_questions_by_quality(self, questions: list) -> list:
        if not questions:
            return []
        factual_kept, philo_kept, info_gap_kept, conditional_kept = [], [], [], []
        for q in questions:
            if not isinstance(q, dict):
                continue
            text = q.get("question", "")
            opts = q.get("options", [])
            tid = q.get("related_tension_id")
            qtype = q.get("question_type", "factual").lower()
            source = q.get("source", "resolvable").lower()

            if any(p in text for p in BAD_QUESTION_PATTERNS):
                print(f"   ⚠️ 丢弃（开放式/需查资料）[{source}/{qtype}]: {text[:40]}")
                continue

            if source == "info_gap":
                if not isinstance(opts, list) or len(opts) < 2:
                    print(f"   ⚠️ 丢弃（info_gap无预设选项）: {text[:40]}")
                    continue
                info_gap_kept.append(q)
                continue

            if source == "conditional":
                if not text:
                    print(f"   ⚠️ 丢弃（conditional无问题内容）: {text[:40]}")
                    continue
                if not isinstance(opts, list):
                    q["options"] = []
                conditional_kept.append(q)
                continue

            if source == "resolvable" and tid is None:
                q["related_tension_id"] = 0
                tid = 0

            if qtype == "philosophical":
                philo_kept.append(q)
            else:
                if not isinstance(opts, list) or len(opts) < 2:
                    print(f"   ⚠️ 丢弃（无预设选项）[factual]: {text[:40]}")
                    continue
                if any(w in text for w in ("及", "和", "或者", "以及")):
                    print(f"   ⚠️ 丢弃（多变量）[factual]: {text[:40]}")
                    continue
                factual_kept.append(q)

        max_philo = self.config["interaction"].get("max_philosophical_per_round", 1)
        if len(philo_kept) > max_philo:
            print(f"   ℹ️ 哲学性问题 {len(philo_kept)} 个，只保留前 {max_philo} 个")
            philo_kept = philo_kept[:max_philo]
        if len(conditional_kept) > 2:
            print(f"   ℹ️ conditional 问题 {len(conditional_kept)} 个，只保留前 2 个")
            conditional_kept = conditional_kept[:2]
        combined = factual_kept + philo_kept + conditional_kept + info_gap_kept
        if combined:
            print(f"   🎯 质量过滤通过：factual {len(factual_kept)} + philo {len(philo_kept)} + "
                  f"conditional {len(conditional_kept)} + info_gap {len(info_gap_kept)} "
                  f"= {len(combined)}")
        return combined

    def _build_asked_questions_summary(self, asked_keywords) -> str:
        if not asked_keywords:
            return ""
        lines = []
        for i, kw_set in enumerate(asked_keywords, 1):
            if kw_set:
                lines.append(f"  - 第{i}轮已问过（关键词）：{'、'.join(list(kw_set)[:5])}")
        return "\n".join(lines)

    def _build_info_gaps_text(self, info_gaps) -> str:
        if not info_gaps:
            return ""
        lines = []
        for g in info_gaps:
            if isinstance(g, dict):
                desc = g.get("描述", "")
                gap = g.get("信息缺口", "")
                action = g.get("最小验证动作", "")
                if not desc:
                    continue
                if not isinstance(desc, str):
                    desc = str(desc)
                line = f"- {desc}"
                if gap:
                    line += f"（缺口：{gap}）"
                if action:
                    line += f"（建议验证动作：{action}）"
                lines.append(line)
            else:
                lines.append(f"- {g}")
        return "\n".join(lines)

    def _build_ampersand_text(self, ampersand_list) -> str:
        if not ampersand_list:
            return ""
        lines = []
        for a in ampersand_list:
            ptype = a.get("permanent_type", "ontological")
            type_info = PERMANENT_TYPES.get(ptype, PERMANENT_TYPES["ontological"])
            desc = a.get("描述", "")
            if not isinstance(desc, str):
                desc = str(desc)
            why = a.get("为什么永久", "")
            line = f"- [{type_info['label']}] {desc}"
            if why:
                line += f"\n  为什么永久：{why}"
            line += f"\n  处理建议：{type_info['advice']}"
            lines.append(line)
        return "\n".join(lines)

    def _build_meta_text(self, meta_list) -> str:
        if not meta_list:
            return ""
        lines = []
        for m in meta_list:
            mtype = m.get("meta_type", "epistemic")
            type_info = META_TYPES.get(mtype, META_TYPES["epistemic"])
            desc = m.get("描述", "")
            if not isinstance(desc, str):
                desc = str(desc)
            why = m.get("为什么是元矛盾", "")
            line = f"- [{type_info['label']}] {desc}"
            if why:
                line += f"\n  为什么是元矛盾：{why}"
            lines.append(line)
        return "\n".join(lines)

    def _generate_round_conclusion(self, rnd, question, r1, ring, tension,
                                    ampersand_tensions, meta_boundaries,
                                    simulation_targets_prev="") -> dict:
        max_targets = self.config["recursion"].get("max_simulation_targets", 5)

        def fmt(items, key="描述"):
            out = []
            for t in items:
                if isinstance(t, dict):
                    d = t.get(key, "")
                    if d and str(d).strip():
                        out.append(f"- {str(d)[:120]}")
            return "\n".join(out) if out else "（无）"

        prompt = f"""你是 DGTF 框架的轮次收敛者。请对第 {rnd} 轮的推理结果做出结构化收敛。

【原始问题】
{question}

【本轮 1态收敛判断】
{r1[:2000]}

【本轮 ing态张力融合（节选）】
{ring[:3000]}

【本轮张力分类】
- 已消解：\n{fmt(tension.get('resolved', []))}
- 条件性：\n{fmt(tension.get('conditional', []))}
- 行动选择：\n{fmt(tension.get('action_choice', []))}
- 信息缺口：\n{fmt(tension.get('info_gap', []))}
- 用户约束：\n{fmt(tension.get('user_constraint', []))}
- 未解决：\n{fmt(tension.get('resolvable', []))}
- 永久性 & 张力（累计）：\n{fmt(ampersand_tensions)}
- 元矛盾（累计）：\n{fmt(meta_boundaries)}

【上一轮设定的模拟方向】（如有，请先回应）
{simulation_targets_prev if simulation_targets_prev else '（本轮为第一轮，无上轮模拟方向）'}

═══════════════════════════════════════
请严格按以下 JSON 结构输出（不要输出其他任何内容）：

{{
  "结论": "本轮得出的最确定判断，150字以内，直给不铺垫",
  "对上轮模拟的回应": [
    "针对上轮模拟方向1，本轮的推演结果是……",
    "针对上轮模拟方向2，本轮的推演结果是……"
  ],
  "未解决问题与挑战": [
    {{
      "挑战": "具体未解决的问题或挑战，30字以内",
      "类型": "resolvable / conditional / info_gap / permanent / meta / user_constraint 之一",
      "为何未解决": "为什么这一轮没有解决它，30字以内"
    }}
  ],
  "下一轮模拟方向": [
    "如果假设A成立，会发生什么？——需要下一轮推演",
    "如果假设B成立，会发生什么？——需要下一轮推演"
  ]
}}

要求：
1. "对上轮模拟的回应"：如果本轮是第一轮，返回空数组。
2. "未解决问题与挑战"：最多 {max_targets} 条，只保留真正影响最终结论的挑战。
3. "下一轮模拟方向"：必须是**具体的假设场景**，不是泛泛的问题。
4. "下一轮模拟方向"最多 {max_targets} 条。
5. 禁止出现"继续保持思考""需要更多信息"这类空话。
6. 输出必须是合法 JSON，不要加任何解释文字。
"""
        try:
            raw = self._call(
                system="你是 DGTF 的轮次收敛者，输出严格 JSON。",
                user=prompt, temperature=0.3, max_tokens=2500,
                json_mode=True, model=self.default_model,
            )
            data = self._parse_json_safe(raw)
            if not isinstance(data, dict):
                raise ValueError("JSON 解析失败")
            data.setdefault("结论", r1[:200] if r1 else "（本轮无明确结论）")
            data.setdefault("未解决问题与挑战", [])
            data.setdefault("下一轮模拟方向", [])
            data.setdefault("对上轮模拟的回应", [])
            data["未解决问题与挑战"] = data["未解决问题与挑战"][:max_targets]
            data["下一轮模拟方向"] = data["下一轮模拟方向"][:max_targets]
            return data
        except Exception as e:
            logger.error("轮次结论生成失败: %s", e)
            fallback_challenges = []
            for t in tension.get("resolvable", [])[:max_targets]:
                if isinstance(t, dict):
                    fallback_challenges.append({
                        "挑战": str(t.get("描述", ""))[:30],
                        "类型": "resolvable",
                        "为何未解决": "沿用上一轮判断",
                    })
            return {
                "结论": r1[:300] if r1 else "（本轮无明确结论）",
                "未解决问题与挑战": fallback_challenges,
                "下一轮模拟方向": [],
                "对上轮模拟的回应": [],
            }

    def _build_simulation_targets_text(self, round_conclusion: dict) -> str:
        if not round_conclusion:
            return ""
        parts = []

        challenges = round_conclusion.get("未解决问题与挑战", [])
        if challenges:
            lines = []
            for i, c in enumerate(challenges, 1):
                if isinstance(c, dict):
                    ch = c.get("挑战", "")
                    ct = c.get("类型", "")
                    why = c.get("为何未解决", "")
                    line = f"{i}. [{ct}] {ch}"
                    if why:
                        line += f"（为何未解决：{why}）"
                    lines.append(line)
                else:
                    lines.append(f"{i}. {c}")
            parts.append("【上一轮未解决问题与挑战】\n" + "\n".join(lines))

        directions = round_conclusion.get("下一轮模拟方向", [])
        if directions:
            lines = []
            for i, d in enumerate(directions, 1):
                lines.append(f"{i}. {d}")
            parts.append("【本轮需模拟的方向】\n" + "\n".join(lines))

        responses = round_conclusion.get("对上轮模拟的回应", [])
        if responses:
            parts.append("【上轮模拟的回溯】\n" + "\n".join(
                f"- {r}" for r in responses))

        return "\n\n".join(parts) if parts else ""

    def _generate_assumptions(self, rnd, tension, question) -> str:
        items = []
        for t in tension.get("conditional", []):
            items.append(("条件性", str(t.get("描述", "")), t.get("条件", ""), "假设条件的默认取值"))
        for t in tension.get("action_choice", []):
            items.append(("行动选择", str(t.get("描述", "")), "", "假设用户最可能的行动倾向"))
        for g in tension.get("info_gap", []):
            desc = g.get("描述", "") if isinstance(g, dict) else str(g)
            items.append(("信息缺口", str(desc), "", "假设最合理的信息取值"))
        for t in tension.get("resolvable", []):
            items.append(("未解决", str(t.get("描述", "")), "", "假设一个暂时的解决方向"))
        for t in tension.get("permanent", []):
            ptype = t.get("permanent_type", "ontological")
            items.append((f"永久[{ptype}]", str(t.get("描述", "")), "", "不可假设，标注共存方向"))
        for m in tension.get("meta_boundaries", []):
            mtype = m.get("meta_type", "epistemic")
            items.append((f"元矛盾[{mtype}]", str(m.get("描述", "")), "", "假设其演化方向"))
        for u in tension.get("meta_updates", []):
            items.append(("元更新",
                          f"{u.get('原描述','')} → {u.get('新描述','')}（{u.get('状态','continued')}）",
                          "", "确认或修正"))
        for u in tension.get("ampersand_updates", []):
            items.append(("&更新",
                          f"{u.get('原描述','')} → {u.get('新描述','')}（{u.get('状态','continued')}）",
                          "", "确认或修正"))
        for c in tension.get("user_constraint", []):
            desc = c.get("描述", "") if isinstance(c, dict) else str(c)
            items.append(("用户约束", str(desc), "", "不可假设，标注排除影响"))
        for q in tension.get("pending_questions", []):
            qtext = q.get("question", "") if isinstance(q, dict) else str(q)
            qtype = q.get("question_type", "factual") if isinstance(q, dict) else "factual"
            items.append(("待问", f"[{qtype}] {qtext}", "", "假设用户最可能的回答"))

        if not items:
            return ""

        items_text = "\n".join(
            f"{i + 1}. 【{t}】{content}"
            + (f"（条件：{cond}）" if cond else "")
            + f"\n   提示：{hint}"
            for i, (t, content, cond, hint) in enumerate(items)
        )
        prompt = f"""你是 DGTF 框架的"假设生成器"。用户针对以下问题递归思考：

【原始问题】
{question}

【当前是第 {rnd} 轮结束，即将进入下一轮】
本轮识别出以下 {len(items)} 个待处理项。请为每一项生成**合理的默认假设与补充**。

待处理项：
{items_text}

【重要输出规则】
1. 禁止提及"第X轮"、"下一轮"、"本轮"等时间词。
2. 禁止使用任何编号、标题、分层结构。
3. 直接给出假设内容。

输出格式（每行一条，无编号）：
- 关于XXX：假设……。注意……
- 关于YYY：假设……。注意……

其他规则：
4. 永久性张力和元矛盾**不要假设其消解**。
5. 用户约束**不能假设为可变**。
6. 假设要保守、合理、符合问题语境。
7. 每行不超过 60 字。

最后附一段【假设汇总】，用一段话说明：若以上所有假设都成立，递归的走向会是什么？
"""
        try:
            raw_assumptions = self._call(
                system="你是一个严谨的假设生成器，只输出规则要求的极简内容。",
                user=prompt, temperature=0.4, max_tokens=2000,
                model=self.default_model,
            )
        except Exception as e:
            logger.error("假设生成失败: %s", e)
            return ""
        return self._compress_assumptions(raw_assumptions, question)

    def _compress_assumptions(self, raw_assumptions, question) -> str:
        prompt = f"""请把下面这段假设文本压缩成**极简列表**。

【原始问题】
{question}

【假设原文】
{raw_assumptions}

【压缩规则】
1. 只保留每条假设的**核心内容**（30 字以内）
2. 去掉所有标题、编号、"###"、"**"、"【】"等格式标记
3. 禁止提及"第X轮"、"下一轮"等时间词
4. 每条一行，以"- "开头，不要编号
5. 不要加"假设生成"、"逐项"等元描述
6. 最后保留"假设汇总"（如原文有的话），但也要压成 1-2 句

【输出格式】
- 核心假设1
- 核心假设2
...
- 假设汇总：……

严格按此格式输出，不要有任何多余文字。
"""
        try:
            return self._call(
                system="你是文本压缩器，只输出规则要求的极简列表。",
                user=prompt, temperature=0.2, max_tokens=800,
                model=self.default_model,
            )
        except Exception as e:
            logger.error("假设压缩失败，使用原始假设: %s", e)
            return raw_assumptions

    def _generate_final_conclusion(self, question, tension_history,
                                    round_conclusions, log,
                                    ampersand_tensions, meta_boundaries,
                                    stop_reason) -> str:
        rounds_summary = []
        for i, rc in enumerate(round_conclusions, 1):
            if not rc:
                continue
            lines = [f"### 第 {i} 轮"]
            lines.append(f"**结论**：{rc.get('结论', '（无）')}")
            resp = rc.get("对上轮模拟的回应", [])
            if resp:
                lines.append("**对上轮模拟的回应**：")
                for r in resp:
                    lines.append(f"- {r}")
            chs = rc.get("未解决问题与挑战", [])
            if chs:
                lines.append("**未解决问题与挑战**：")
                for c in chs:
                    if isinstance(c, dict):
                        lines.append(f"- [{c.get('类型', '?')}] {c.get('挑战', '')}")
                    else:
                        lines.append(f"- {c}")
            dirs = rc.get("下一轮模拟方向", [])
            if dirs:
                lines.append("**下一轮模拟方向**：")
                for d in dirs:
                    lines.append(f"- {d}")
            rounds_summary.append("\n".join(lines))

        amp_lines = []
        for a in ampersand_tensions:
            desc = a.get("描述", "")
            if not isinstance(desc, str):
                desc = str(desc)
            ptype = a.get("permanent_type", "ontological")
            type_label = PERMANENT_TYPES.get(ptype, {}).get("label", ptype)
            advice = PERMANENT_TYPES.get(ptype, {}).get("advice", "")
            amp_lines.append(f"- [{type_label}·{advice}] {desc}")

        meta_lines = []
        for m in meta_boundaries:
            desc = m.get("描述", "")
            if not isinstance(desc, str):
                desc = str(desc)
            mtype = m.get("meta_type", "epistemic")
            type_label = META_TYPES.get(mtype, {}).get("label", mtype)
            meta_lines.append(f"- [{type_label}] {desc}")

        prompt = f"""你是 DGTF 框架的终态收敛者。经过 {len(round_conclusions)} 轮递归模拟推演，现在需要给出**最终结论**。

【原始问题】
{question}

【递归轮数】{len(round_conclusions)} 轮
【停止原因】{stop_reason}

【各轮结论与模拟推演】
{chr(10).join(rounds_summary) if rounds_summary else '（无）'}

【最终 & 张力（与问题共存的存在性矛盾）】
{chr(10).join(amp_lines) if amp_lines else '（无）'}

【最终元矛盾（关于问题本身的框架条件）】
{chr(10).join(meta_lines) if meta_lines else '（无）'}

═══════════════════════════════════════
请严格按以下四段输出，不要加其他段落：

## 一、核心结论
综合所有轮次的模拟推演，直接给出最终判断。5-8 句话。
- 如果有明确结论，直接给出。
- 如果是空集，说清楚卡在哪里、为什么卡。
- 如果是分层的，标明每层的结论。
- 如果有条件性结论，明确写出反转条件。
禁止写"综上所述""回顾一下""经过多轮思考"这类过渡语。

## 二、关键推演链条
从第1轮到最后一轮，哪些模拟走向被证实、哪些被证伪、哪些被搁置？
用紧凑的链条形式，3-6 条。
每条格式："假设X → 推演结果Y → 影响Z"
不要复述每轮结论，只提炼逻辑链。

## 三、不可消解的张力与边界
列出最终未解决的 & 张力与元矛盾，4-7 条。
每条一句话：张力是什么，为什么不可消解，与它相处的实际做法是什么。
不要写"这需要进一步研究"。

## 四、可执行的结论应用
如果用户要把这个结论用在行动上，具体能做什么？
3-5 条，每条具体、可操作、有指向。
禁止写"保持谦逊""继续思考""保持开放"这类空话。

语气要求：
- 像医生给出最终诊断报告：直接、清醒、不煽情。
- 禁止出现"回望""修行""旅程""探索"这类修辞。
- 禁止对未来展望，只对当前状态下结论。
- 禁止写"或许""也许""可能"这类模糊词（除非是张力本身）。
"""
        try:
            return self._call(
                system="你是 DGTF 的终态收敛者。给出诊断式的硬结论，不回望，不煽情。",
                user=prompt, temperature=0.3, max_tokens=5000,
                model=self.reasoner_model,
            )
        except Exception as e:
            logger.error("最终结论生成失败: %s", e)
            return "（最终结论生成失败，请查看完整张力演化史）"

    # ---------- 去重工具 ----------
    def _text_similar(self, desc1, desc2, threshold: float) -> bool:
        if not desc1 or not desc2:
            return False
        if not isinstance(desc1, str):
            desc1 = str(desc1)
        if not isinstance(desc2, str):
            desc2 = str(desc2)
        kw1 = extract_keywords(desc1, top_n=10)
        kw2 = extract_keywords(desc2, top_n=10)
        if not kw1 or not kw2:
            return False
        return len(kw1 & kw2) / max(len(kw1), len(kw2)) >= threshold

    def _ampersand_similar(self, desc1, desc2, threshold=None) -> bool:
        if threshold is None:
            threshold = self.config["recursion"].get("ampersand_dedup_threshold", 0.5)
        return self._text_similar(desc1, desc2, threshold)

    def _meta_similar(self, desc1, desc2, threshold=None) -> bool:
        if threshold is None:
            threshold = self.config["recursion"].get("meta_dedup_threshold", 0.5)
        return self._text_similar(desc1, desc2, threshold)

    def _is_duplicate_ampersand(self, desc, ampersand_list) -> bool:
        if not desc or not str(desc).strip():
            return True
        return any(self._ampersand_similar(desc, a.get("描述", "")) for a in ampersand_list)

    def _is_duplicate_meta(self, desc, meta_list) -> bool:
        if not desc or not str(desc).strip():
            return True
        return any(self._meta_similar(desc, m.get("描述", "")) for m in meta_list)

    def _actions_overlap(self, prev_actions, curr_actions, threshold=None) -> int:
        if threshold is None:
            threshold = self.config["recursion"].get("action_dedup_threshold", 0.6)
        if not prev_actions or not curr_actions:
            return 0
        prev_kw: Set[str] = set()
        for a in prev_actions:
            prev_kw |= extract_keywords(a, top_n=5)
        if not prev_kw:
            return 0
        matches = 0
        for a in curr_actions:
            a_kw = extract_keywords(a, top_n=5)
            if not a_kw:
                continue
            if len(a_kw & prev_kw) / max(len(a_kw), 1) >= threshold:
                matches += 1
        return matches

    def _count_total_tensions(self, tension: dict) -> int:
        return (
            tension.get("resolved_count", 0)
            + tension.get("conditional_count", 0)
            + tension.get("info_gap_count", 0)
            + tension.get("resolvable_count", 0)
            + tension.get("permanent_count", 0)
            + tension.get("meta_boundaries_count", 0)
        )

    # ---------- ★ 张力检测：增加失败标记 + 大 max_tokens 重试 ----------
    def _detect_tensions(self, ing_output: str, asked_summary: str = "") -> dict:
        empty = {
            "resolved": [], "conditional": [], "action_choice": [],
            "info_gap": [], "user_constraint": [], "resolvable": [], "permanent": [],
            "meta_boundaries": [], "meta_updates": [], "ampersand_updates": [],
            "pending_questions": [], "conditional_questions": [],
            "actions_mentioned": [], "actions_mentioned_count": 0,
            "resolved_count": 0, "conditional_count": 0, "action_choice_count": 0,
            "info_gap_count": 0, "user_constraint_count": 0, "resolvable_count": 0,
            "permanent_count": 0, "meta_boundaries_count": 0,
            "meta_updates_count": 0, "ampersand_updates_count": 0,
            "_detector_failed": True,
            "_detector_reason": "unknown",
        }
        cfg = self.config.get("tension_detector", {})
        if not cfg.get("enabled"):
            empty["_detector_reason"] = "disabled"
            return empty

        detector_model = cfg.get("model") or self.default_model
        base_max_tokens = cfg["max_tokens"]

        # ---------- 第一次尝试 ----------
        raw = ""
        try:
            raw = self._call(self._build_tension_system(asked_summary), ing_output,
                             cfg["temperature"], base_max_tokens,
                             json_mode=True, model=detector_model)
        except Exception as e:
            logger.error("张力检测调用失败: %s", e)
            empty["_detector_reason"] = f"call_failed: {e}"
            return empty

        data = self._parse_json_safe(raw)

        # ---------- ★ JSON 解析失败：用更大 max_tokens 重试一次 ----------
        if not isinstance(data, dict):
            larger = min(int(base_max_tokens * 1.8), 8000)
            if larger > base_max_tokens:
                logger.warning(
                    "张力检测首次 JSON 解析失败（原 max_tokens=%d，响应长度=%d），"
                    "用 max_tokens=%d 重试",
                    base_max_tokens, len(raw), larger
                )
                print(f"   ⚠️ 张力检测 JSON 被截断，用 max_tokens={larger} 重试...")
                try:
                    raw2 = self._call(self._build_tension_system(asked_summary), ing_output,
                                      cfg["temperature"], larger,
                                      json_mode=True, model=detector_model)
                    data2 = self._parse_json_safe(raw2)
                    if isinstance(data2, dict):
                        data = data2
                        logger.info("张力检测重试成功（max_tokens=%d）", larger)
                    else:
                        raw = raw2
                except Exception as e:
                    logger.warning("张力检测重试调用失败: %s", e)

        if not isinstance(data, dict):
            logger.error("张力检测 JSON 解析失败（含重试），原始响应前 200 字: %r", raw[:200])
            empty["_detector_reason"] = "json_parse_failed"
            return empty

        # 成功 → 清除失败标记
        data.pop("_detector_failed", None)
        data.pop("_detector_reason", None)

        if "tensions" in data and "resolvable" not in data:
            data["resolvable"] = data["tensions"]

        for k in ("resolved", "conditional", "action_choice",
                  "info_gap", "user_constraint", "resolvable"):
            data[k] = self._normalize_tension_list(data.get(k, []))
            data[f"{k}_count"] = len(data[k])

        data["permanent"] = self._normalize_tension_list(
            data.get("permanent", []), default_type="permanent")
        data["permanent_count"] = len(data["permanent"])

        data["meta_boundaries"] = self._normalize_meta_list(data.get("meta_boundaries", []))
        data["meta_boundaries_count"] = len(data["meta_boundaries"])

        data["meta_updates"] = self._normalize_meta_updates(data.get("meta_updates", []))
        data["meta_updates_count"] = len(data["meta_updates"])

        data["ampersand_updates"] = self._normalize_ampersand_updates(data.get("ampersand_updates", []))
        data["ampersand_updates_count"] = len(data["ampersand_updates"])

        data["actions_mentioned"] = self._normalize_actions(data.get("actions_mentioned", []))
        data["actions_mentioned_count"] = len(data["actions_mentioned"])

        data["user_constraint"] = self._filter_user_constraints(data["user_constraint"])
        data["user_constraint_count"] = len(data["user_constraint"])

        max_philo = self.config["interaction"].get("max_philosophical_per_round", 1)
        max_total = self.config["interaction"].get("max_total_questions", 5)
        priority_order = self.config["interaction"].get(
            "question_priority_order", ["resolvable", "conditional", "info_gap"])

        raw_pending = self._normalize_questions(data.get("pending_questions", []))
        raw_conditional = self._normalize_questions(data.get("conditional_questions", []))
        for q in raw_conditional:
            q["source"] = "conditional"
            if not q.get("related_tension_id"):
                q_text = q.get("question", "")
                for idx, cond in enumerate(data.get("conditional", []), start=1):
                    cond_desc = cond.get("描述", "") if isinstance(cond, dict) else str(cond)
                    if cond_desc and self._text_similar(q_text, cond_desc, 0.5):
                        q["related_tension_id"] = idx
                        break

        for q in raw_pending:
            if q.get("source") == "resolvable" and q.get("related_tension_id") is None:
                q_text = q.get("question", "")
                matched = False
                for idx, res in enumerate(data.get("resolvable", []), start=1):
                    res_desc = res.get("描述", "") if isinstance(res, dict) else str(res)
                    if res_desc and self._text_similar(q_text, res_desc, 0.4):
                        q["related_tension_id"] = idx
                        matched = True
                        break
                if not matched:
                    q["related_tension_id"] = 0

        all_q = raw_pending + raw_conditional
        philo = [q for q in all_q if q.get("question_type") == "philosophical"][:max_philo]
        non_philo = [q for q in all_q if q.get("question_type") != "philosophical"]

        def src_rank(q):
            s = q.get("source", "resolvable")
            try:
                return priority_order.index(s)
            except ValueError:
                return 99

        non_philo.sort(key=src_rank)
        data["pending_questions"] = (philo + non_philo)[:max_total]
        data["conditional_questions"] = []
        return data

    def _update_ampersand_tensions(self, current, updates) -> Tuple[list, list]:
        log = []
        new_list = list(current)
        for u in updates:
            status = u.get("状态", "continued")
            old_desc = u.get("原描述", "")
            new_desc = u.get("新描述", "")
            ptype = u.get("类型", "ontological")

            if status == "dissolved":
                new_list = [a for a in new_list
                            if not self._ampersand_similar(a.get("描述", ""), old_desc)]
                log.append(f"  ✨ & 张力消解: {str(old_desc)[:50]}")

            elif status == "new":
                if not new_desc or not str(new_desc).strip():
                    log.append("  ⚠️ 跳过空描述的 & 张力")
                    continue
                if self._is_duplicate_ampersand(new_desc, new_list):
                    log.append(f"  ↩️ & 张力已存在: {str(new_desc)[:50]}")
                    continue
                new_list.append({
                    "描述": new_desc, "permanent_type": ptype,
                    "为什么永久": u.get("为什么永久", ""),
                    "首次出现轮次": u.get("round", "?"),
                })
                type_label = PERMANENT_TYPES.get(ptype, {}).get("label", ptype)
                log.append(f"  ➕ 新 & 张力 [{type_label}]: {str(new_desc)[:50]}")

            elif status == "transformed":
                for i, a in enumerate(new_list):
                    if self._ampersand_similar(a.get("描述", ""), old_desc):
                        if new_desc and str(new_desc).strip():
                            new_list[i]["描述"] = new_desc
                        new_list[i]["permanent_type"] = ptype
                        log.append(f"  🔄 & 张力转化: {str(old_desc)[:40]} → {str(new_desc or old_desc)[:40]}")
                        break

            elif status == "continued":
                for i, a in enumerate(new_list):
                    if self._ampersand_similar(a.get("描述", ""), old_desc):
                        if new_desc and str(new_desc).strip():
                            new_list[i]["描述"] = new_desc
                        log.append(f"  ↻ & 张力延续: {str(new_desc or old_desc)[:50]}")
                        break

        return new_list, log

    def _update_meta_boundaries(self, current, updates) -> Tuple[list, list]:
        log = []
        new_list = list(current)
        for u in updates:
            status = u.get("状态", "continued")
            old_desc = u.get("原描述", "")
            new_desc = u.get("新描述", "")
            mtype = u.get("类型", "epistemic")

            if status == "dissolved":
                new_list = [m for m in new_list
                            if not self._meta_similar(m.get("描述", ""), old_desc)]
                log.append(f"  ✨ 元矛盾消解: {str(old_desc)[:50]}")

            elif status == "new":
                if not new_desc or not str(new_desc).strip():
                    log.append("  ⚠️ 跳过空描述的元矛盾")
                    continue
                if self._is_duplicate_meta(new_desc, new_list):
                    log.append(f"  ↩️ 元矛盾已存在: {str(new_desc)[:50]}")
                    continue
                new_list.append({
                    "描述": new_desc, "meta_type": mtype,
                    "为什么是元矛盾": u.get("为什么是元矛盾", ""),
                    "首次出现轮次": u.get("round", "?"), "_状态": "new",
                })
                type_label = META_TYPES.get(mtype, {}).get("label", mtype)
                log.append(f"  ➕ 新元矛盾 [{type_label}]: {str(new_desc)[:50]}")

            elif status == "transformed":
                for i, m in enumerate(new_list):
                    if self._meta_similar(m.get("描述", ""), old_desc):
                        if new_desc and str(new_desc).strip():
                            new_list[i]["描述"] = new_desc
                        new_list[i]["meta_type"] = mtype
                        new_list[i]["_状态"] = "transformed"
                        log.append(f"  🔄 元矛盾转化: {str(old_desc)[:40]} → {str(new_desc or old_desc)[:40]}")
                        break

            elif status == "continued":
                for i, m in enumerate(new_list):
                    if self._meta_similar(m.get("描述", ""), old_desc):
                        if new_desc and str(new_desc).strip():
                            new_list[i]["描述"] = new_desc
                        new_list[i]["_状态"] = "continued"
                        log.append(f"  ↻ 元矛盾延续: {str(new_desc or old_desc)[:50]}")
                        break

        return new_list, log

    # ---------- 主流程 ----------
    def run(self, question: str) -> str:
        start = time.time()
        interaction_enabled = self.config["interaction"].get("enabled", True)
        ask_q_base = self.config["interaction"].get("ask_questions_when_stuck", True)
        ask_converged = self.config["interaction"].get("ask_continue_when_converged", True)
        max_q_per_round = self.config["interaction"].get("max_questions_per_round", 3)
        dedup_q = self.config["interaction"].get("dedup_questions", True)
        dedup_threshold = self.config["interaction"].get("question_dedup_threshold", 0.6)
        unknown_streak_threshold = self.config["interaction"].get("unknown_streak_threshold", 2)
        input_timeout = self.config["interaction"].get("input_timeout", 10)
        auto_assumptions = self.config["interaction"].get("auto_assumptions", True)
        no_progress_stop = self.config["interaction"].get("no_progress_stop", True)

        if interaction_enabled and self.config["interaction"].get("ask_mode_on_start", True):
            self.mode_cfg = Interaction.ask_mode(self)
        else:
            self.mode_cfg = dict(self.config["exploration_modes"]["balanced"])

        rec_cfg = self.config["recursion"]
        rec_cfg["soft_max_rounds"] = self.mode_cfg["soft_max_rounds"]
        rec_cfg["hard_max_rounds"] = self.mode_cfg["hard_max_rounds"]

        soft_max = rec_cfg.get("soft_max_rounds", 3)
        hard_max = rec_cfg.get("hard_max_rounds", 6)
        extend_cfg = rec_cfg.get("extend_if", {})
        new_action_check = rec_cfg.get("new_action_check", True)
        sim_threshold = rec_cfg.get("similarity_threshold", 0.5)
        empty_set_stop = rec_cfg.get("empty_set_early_stop", True)
        conclusion_sim_threshold = rec_cfg.get("conclusion_similarity_threshold", 0.35)
        frozen_streak_threshold = rec_cfg.get("frozen_streak_threshold", 2)
        base_temp_0 = self.config["phases"]["phase_0"]["temperature"]

        context_text = ""
        if self.context_store.docs:
            context_text = self.context_store.retrieve(question)
            if context_text:
                print("📚 命中外部事实库片段")

        print(f"\n{'=' * 64}\n🤔 提问: {question}\n{'=' * 64}")
        print(f"   模式: {self.mode_cfg['label']} | 软上限 {soft_max} | 硬上限 {hard_max}")
        print(f"   Phase0/证据: {self.config['phases']['phase_0'].get('model', self.default_model)}"
              f" | Phase1/ing: {self.config['phases']['phase_1'].get('model', self.default_model)}"
              f" | 检测器: {self.config['tension_detector'].get('model', self.default_model)}"
              f" | 结论: {self.reasoner_model}")

        prior_conclusion = ""
        prior_r1 = ""
        prior_resolvable: list = []
        prior_actions: Set[str] = set()
        prior_total_tensions: Optional[int] = None
        current_supplement = ""
        current_constraints = ""
        current_info_gaps: list = []
        current_assumptions = ""
        asked_keywords: list = []
        unknown_streak = 0
        ampersand_tensions: list = []
        meta_boundaries: list = []
        ampersand_timeline: list = []
        meta_timeline: list = []
        prior_ampersand_snapshot: list = []
        prior_meta_snapshot: list = []
        final_ing = ""
        tension_history: list = []
        supplement_history: list = []
        round_conclusions: list = []
        stop_reason = ""
        prev_empty_set = False
        frozen_streak = 0
        simulation_targets_text = ""

        rnd = 1
        force_mode: Optional[str] = None

        while True:
            if rnd > hard_max:
                stop_reason = f"已达硬上限 {hard_max} 轮"
                break

            temp_0 = max(0.7, base_temp_0 - 0.2 * (rnd - 1))
            print(f"\n🌀 ========== 第 {rnd} 轮递归 ==========")
            if rnd > 1:
                print(f"   （0态温度 {temp_0:.2f}）")
            if simulation_targets_text:
                print(f"   （本轮模拟上一轮的 {len(round_conclusions[-1].get('下一轮模拟方向', []))} 个挑战）")
            if current_supplement:
                print(f"   （含用户补充 {len(current_supplement)} 字）")
            if ampersand_tensions:
                print(f"   （与 {len(ampersand_tensions)} 个 & 张力共存）")
            if meta_boundaries:
                print(f"   （{len(meta_boundaries)} 个元矛盾参与探讨）")

            info_gaps_text = self._build_info_gaps_text(current_info_gaps)
            ampersand_text = self._build_ampersand_text(ampersand_tensions)
            meta_text = self._build_meta_text(meta_boundaries)

            # 0态
            if force_mode == "skip_0":
                print("🌊 [0态] 用户指令：跳过")
                r0 = prior_conclusion or "（跳过0态）"
                force_mode = None
            else:
                print("🌊 [0态] 潜能发散（围绕本轮挑战）...")
                r0 = self._phase_0(question, prior_conclusion,
                                   current_supplement, current_constraints,
                                   info_gaps_text, ampersand_text, meta_text,
                                   current_assumptions, simulation_targets_text,
                                   temp_override=temp_0)
                if self.config["output"]["verbose"]:
                    print(f"\n💡 [0态]\n{r0}\n")

            print("🔍 [证据态] 事实逼供...")
            evidence = self._phase_evidence(question, r0, context_text,
                                            current_constraints, current_assumptions,
                                            simulation_targets_text)
            if self.config["output"]["verbose"]:
                print(f"\n🔍 [证据态]\n{evidence}\n")

            if force_mode == "skip_1":
                print("📐 [1态] 用户指令：跳过")
                r1 = "（跳过1态）"
                force_mode = None
            else:
                print("📐 [1态] 结构收敛...")
                r1 = self._phase_1(question, evidence, prior_conclusion,
                                   current_supplement, current_constraints,
                                   info_gaps_text, ampersand_text, meta_text,
                                   current_assumptions, simulation_targets_text)
                if self.config["output"]["verbose"]:
                    print(f"\n📐 [1态]\n{r1}\n")

            print("☯️ [ing态] 张力融合...")
            ring = self._phase_ing(question, r0, evidence, r1,
                                   current_supplement, current_constraints,
                                   info_gaps_text, ampersand_text, meta_text,
                                   current_assumptions, simulation_targets_text)
            print(f"\n☯️ [ing态]\n{ring}\n")

            final_ing = ring
            prior_conclusion = ring

            print("🔬 [张力检测器] 扫描并分类...")
            asked_summary = self._build_asked_questions_summary(asked_keywords)
            tension = self._detect_tensions(ring, asked_summary)
            tension_history.append({"round": rnd, **tension})

            resolved = tension.get("resolved_count", 0)
            conditional = tension.get("conditional_count", 0)
            action_choice = tension.get("action_choice_count", 0)
            info_gap = tension.get("info_gap_count", 0)
            user_constraint = tension.get("user_constraint_count", 0)
            resolvable = tension.get("resolvable_count", 0)
            permanent = tension.get("permanent_count", 0)
            new_meta = tension.get("meta_boundaries", [])
            meta_updates = tension.get("meta_updates", [])
            ampersand_updates = tension.get("ampersand_updates", [])
            pending_q = tension.get("pending_questions", [])
            detected_actions = tension.get("actions_mentioned", [])

            # ★ 检测失败标记
            detector_failed = tension.get("_detector_failed", False)
            detector_reason = tension.get("_detector_reason", "")

            print(f"   → 已解决 {resolved} | 条件性 {conditional} | "
                  f"行动选择 {action_choice} | 信息缺口 {info_gap} | "
                  f"用户约束 {user_constraint} | 未解决 {resolvable} | "
                  f"永久 {permanent} | 新元矛盾 {len(new_meta)} | "
                  f"元更新 {len(meta_updates)} | "
                  f"&更新 {len(ampersand_updates)} | 待问 {len(pending_q)}")

            if detector_failed:
                print(f"   ⚠️ 张力检测失败（reason={detector_reason}），"
                      f"本轮跳过所有停止判据，继续下一轮")

            # ---------- 更新 & 张力（检测失败时跳过） ----------
            if not detector_failed:
                if rnd == 1:
                    for p in tension.get("permanent", []):
                        desc = p.get("描述", "")
                        if not desc or not str(desc).strip():
                            continue
                        if not self._is_duplicate_ampersand(desc, ampersand_tensions):
                            ampersand_tensions.append({
                                "描述": desc,
                                "permanent_type": p.get("permanent_type", "ontological"),
                                "为什么永久": p.get("为什么永久", ""),
                                "首次出现轮次": 1,
                            })
                else:
                    if ampersand_updates:
                        ampersand_tensions, log_lines = self._update_ampersand_tensions(
                            ampersand_tensions, ampersand_updates)
                        for line in log_lines:
                            print(line)
                    else:
                        added_new = 0
                        for p in tension.get("permanent", []):
                            desc = p.get("描述", "")
                            if not desc or not str(desc).strip():
                                continue
                            if not self._is_duplicate_ampersand(desc, ampersand_tensions):
                                ampersand_tensions.append({
                                    "描述": desc,
                                    "permanent_type": p.get("permanent_type", "ontological"),
                                    "为什么永久": p.get("为什么永久", ""),
                                    "首次出现轮次": rnd,
                                })
                                added_new += 1
                        if added_new:
                            print(f"   ➕ 本轮新增 {added_new} 个 & 张力（已去重）")

                # ---------- 更新元矛盾 ----------
                if rnd == 1:
                    for m in new_meta:
                        desc = m.get("描述", "")
                        if not desc or not str(desc).strip():
                            continue
                        if not self._is_duplicate_meta(desc, meta_boundaries):
                            meta_boundaries.append({
                                "描述": desc,
                                "meta_type": m.get("meta_type", "epistemic"),
                                "为什么是元矛盾": m.get("为什么是元矛盾", ""),
                                "首次出现轮次": 1, "_状态": "new",
                            })
                else:
                    if meta_updates:
                        meta_boundaries, log_lines = self._update_meta_boundaries(
                            meta_boundaries, meta_updates)
                        for line in log_lines:
                            print(line)
                    else:
                        added_new = 0
                        for m in new_meta:
                            desc = m.get("描述", "")
                            if not desc or not str(desc).strip():
                                continue
                            if not self._is_duplicate_meta(desc, meta_boundaries):
                                meta_boundaries.append({
                                    "描述": desc,
                                    "meta_type": m.get("meta_type", "epistemic"),
                                    "为什么是元矛盾": m.get("为什么是元矛盾", ""),
                                    "首次出现轮次": rnd, "_状态": "new",
                                })
                                added_new += 1
                        if added_new:
                            print(f"   ➕ 本轮新增 {added_new} 个元矛盾（已去重）")

            curr_amp_snapshot = [{"描述": a.get("描述", ""),
                                  "类型": a.get("permanent_type", "")}
                                 for a in ampersand_tensions]
            ampersand_timeline.append({"round": rnd, "count": len(ampersand_tensions),
                                       "tensions": curr_amp_snapshot})

            curr_meta_snapshot = [{"描述": m.get("描述", ""),
                                   "类型": m.get("meta_type", ""),
                                   "状态": m.get("_状态", "continued")}
                                  for m in meta_boundaries]
            meta_timeline.append({"round": rnd, "count": len(meta_boundaries),
                                  "tensions": curr_meta_snapshot})

            # 累积用户约束
            if not detector_failed:
                new_constraints = [str(t.get("描述", ""))
                                   for t in tension.get("user_constraint", [])
                                   if isinstance(t, dict) and t.get("描述")]
                if new_constraints:
                    addition = "\n".join(f"- {c}" for c in new_constraints)
                    current_constraints = (current_constraints + "\n" + addition
                                           if current_constraints else addition)

                new_gaps = tension.get("info_gap", [])
                if new_gaps:
                    for g in new_gaps:
                        desc = g.get("描述", "") if isinstance(g, dict) else str(g)
                        if not desc:
                            continue
                        is_dup = False
                        for existing in current_info_gaps:
                            ex_desc = (existing.get("描述", "")
                                       if isinstance(existing, dict) else str(existing))
                            if ex_desc and self._text_similar(desc, ex_desc, 0.6):
                                is_dup = True
                                break
                        if not is_dup:
                            current_info_gaps.append(g)

            if detected_actions:
                curr_actions = set(detected_actions)
                source = "检测器"
            elif new_action_check:
                curr_actions = self._extract_actions_regex(ring)
                source = "正则兜底"
            else:
                curr_actions = set()
                source = "禁用"

            string_new = curr_actions - prior_actions
            if prior_actions:
                semantic_dup_count = self._actions_overlap(prior_actions, curr_actions)
                semantic_new_count = len(curr_actions) - semantic_dup_count
            else:
                semantic_new_count = len(curr_actions)

            self.log.append({
                "round": rnd, "temp_0": temp_0,
                "phase_0_len": len(r0), "evidence_len": len(evidence),
                "phase_1_len": len(r1), "phase_ing_len": len(ring),
                "detector_failed": detector_failed,
                "detector_reason": detector_reason,
                "resolved_count": resolved, "conditional_count": conditional,
                "action_choice_count": action_choice, "info_gap_count": info_gap,
                "user_constraint_count": user_constraint,
                "resolvable_count": resolvable, "permanent_count": permanent,
                "meta_boundaries_count": len(new_meta),
                "meta_boundaries_total": len(meta_boundaries),
                "meta_updates_count": len(meta_updates),
                "ampersand_updates_count": len(ampersand_updates),
                "ampersand_total": len(ampersand_tensions),
                "pending_questions_count": len(pending_q),
                "string_new_actions": len(string_new),
                "semantic_new_actions": semantic_new_count,
                "total_actions_count": len(curr_actions),
                "actions_source": source,
                "unknown_streak": unknown_streak,
                "mode": self.mode_cfg["label"],
            })

            # ---------- 本轮结论 ----------
            print(f"\n📌 [第 {rnd} 轮结论生成] ...")
            round_conclusion = self._generate_round_conclusion(
                rnd, question, r1, ring, tension,
                ampersand_tensions, meta_boundaries,
                simulation_targets_prev=simulation_targets_text)
            round_conclusions.append(round_conclusion)

            # ★ v3.32 新增：本轮进展判据（提前计算，供多个停止判据使用）
            round_has_response = bool(round_conclusion.get("对上轮模拟的回应", []))
            round_has_directions = bool(round_conclusion.get("下一轮模拟方向", []))
            round_has_challenges = bool(round_conclusion.get("未解决问题与挑战", []))
            has_progress = round_has_response or round_has_directions or round_has_challenges

            print("\n" + "━" * 64)
            print(f"📌 第 {rnd} 轮结论")
            print("━" * 64)
            print(f"【结论】{round_conclusion.get('结论', '（无）')}")

            resp = round_conclusion.get("对上轮模拟的回应", [])
            if resp:
                print("\n【对上轮模拟的回应】")
                for r in resp:
                    print(f"  ↳ {r}")

            chs = round_conclusion.get("未解决问题与挑战", [])
            if chs:
                print("\n【未解决问题与挑战】")
                for c in chs:
                    if isinstance(c, dict):
                        t = c.get("类型", "?")
                        ch = c.get("挑战", "")
                        why = c.get("为何未解决", "")
                        print(f"  ⚠️ [{t}] {ch}")
                        if why:
                            print(f"     为何未解决：{why}")
                    else:
                        print(f"  ⚠️ {c}")

            dirs = round_conclusion.get("下一轮模拟方向", [])
            if dirs:
                print("\n【下一轮模拟方向】")
                for d in dirs:
                    print(f"  → {d}")
            print("━" * 64)

            if self.config["output"].get("save_round_conclusion", True):
                tension_history[-1]["round_conclusion"] = round_conclusion

            simulation_targets_text = self._build_simulation_targets_text(round_conclusion)

            if auto_assumptions and not detector_failed:
                print(f"\n🧠 [假设生成器] ...")
                current_assumptions = self._generate_assumptions(rnd, tension, question)
                if current_assumptions:
                    print(f"{'─' * 64}")
                    print(f"🧠 第 {rnd} 轮假设与补充")
                    print(f"{'─' * 64}")
                    print(current_assumptions)
                    print(f"{'─' * 64}")
                    if self.config["output"].get("save_assumptions", True):
                        tension_history[-1]["assumptions"] = current_assumptions

            # ---------- ★ 检测失败：跳过所有停止判据，继续下一轮 ----------
            if detector_failed and rnd < hard_max:
                print(f"   ⏭️ 跳过所有停止判据，直接进入第 {rnd + 1} 轮")
                prior_r1 = r1
                # 保留 prior_actions/prior_total_tensions 等为原有值
                rnd += 1
                continue

            # ---------- 无进展即停（检测失败时跳过） ----------
            curr_total_tensions = self._count_total_tensions(tension)
            if (no_progress_stop and not detector_failed
                    and rnd >= 2 and prior_total_tensions is not None):
                if curr_total_tensions >= prior_total_tensions and resolved == 0:
                    stop_reason = (f"第 {rnd} 轮：无进展"
                                   f"（张力总数 {curr_total_tensions} ≥ 上轮 {prior_total_tensions}）")
                    print(f"🛑 {stop_reason}")
                    break
            prior_total_tensions = curr_total_tensions

            # ---------- 冻结检测（连续两轮） ----------
            amp_frozen = False
            meta_frozen = False
            if rnd >= 2 and prior_ampersand_snapshot:
                if len(prior_ampersand_snapshot) == len(curr_amp_snapshot):
                    same_count = sum(
                        1 for curr in curr_amp_snapshot
                        if any(self._ampersand_similar(curr["描述"], prev["描述"])
                               for prev in prior_ampersand_snapshot)
                    )
                    if same_count == len(curr_amp_snapshot):
                        amp_frozen = True
            if rnd >= 2 and prior_meta_snapshot:
                if len(prior_meta_snapshot) == len(curr_meta_snapshot):
                    same_count = 0
                    has_state_change = False
                    for curr in curr_meta_snapshot:
                        for prev in prior_meta_snapshot:
                            if self._meta_similar(curr["描述"], prev["描述"]):
                                if curr.get("状态") != prev.get("状态"):
                                    has_state_change = True
                                same_count += 1
                                break
                    if same_count == len(curr_meta_snapshot) and not has_state_change:
                        meta_frozen = True

            if rnd >= 2 and not detector_failed:
                all_frozen = ((amp_frozen or len(curr_amp_snapshot) == 0)
                              and (meta_frozen or len(curr_meta_snapshot) == 0))
                # ★ v3.32 修复：本轮有进展则重置冻结计数
                if has_progress:
                    if frozen_streak > 0:
                        print(f"   🔄 本轮有新进展，重置冻结计数（原 {frozen_streak}/{frozen_streak_threshold}）")
                    frozen_streak = 0
                elif all_frozen and (curr_amp_snapshot or curr_meta_snapshot):
                    frozen_streak += 1
                    print(f"   🧊 冻结计数 {frozen_streak}/{frozen_streak_threshold}")
                    if frozen_streak >= frozen_streak_threshold:
                        stop_reason = f"第 {rnd} 轮：连续 {frozen_streak} 轮全部冻结且无进展，终止"
                        print(f"🛑 {stop_reason}")
                        break
                else:
                    frozen_streak = 0

            prior_ampersand_snapshot = curr_amp_snapshot
            prior_meta_snapshot = curr_meta_snapshot

            # ---------- 早停判据（检测失败时跳过所有） ----------
            curr_resolvable = tension.get("resolvable", [])

            if detector_failed:
                # 检测失败时跳过所有早停判据，直接进入下一轮
                prior_r1 = r1
                prior_resolvable = curr_resolvable
                prior_actions = curr_actions
                print("↩️ 进入下一轮（检测失败，跳过停止判据）...")
                rnd += 1
                continue

            if resolvable == 0:
                has_semantic_new = semantic_new_count > 0
                if (ask_converged and interaction_enabled
                        and has_semantic_new and rnd < hard_max):
                    choice = Interaction.ask_converged_continue(rnd, semantic_new_count)
                    if choice == "continue":
                        prior_r1 = r1
                        prior_resolvable = curr_resolvable
                        prior_actions = curr_actions
                        rnd += 1
                        continue
                    stop_reason = f"第 {rnd} 轮：用户确认收敛"
                    print(f"🧘 {stop_reason}")
                    break
                stop_reason = (f"第 {rnd} 轮：无纯未解决矛盾"
                               + ("" if has_semantic_new else "且无语义新动作"))
                print(f"🧘 {stop_reason}，终止。")
                break

            if new_action_check and prior_actions and semantic_new_count == 0:
                stop_reason = f"第 {rnd} 轮：无语义新动作"
                print(f"🛑 {stop_reason}，终止。")
                break

            # ★ v3.32 修复：加"本轮有进展"保护
            if prior_resolvable and self._tensions_overlap_v2(
                    prior_resolvable, curr_resolvable, sim_threshold):
                if has_progress:
                    print(f"   ℹ️ 与上轮 resolvable 重叠，但本轮有模拟进展，不触发停止")
                else:
                    stop_reason = f"第 {rnd} 轮：与上轮语义重复且无进展"
                    print(f"🛑 {stop_reason}，终止。")
                    break

            curr_empty_set = self._is_empty_set_conclusion(r1)
            # ★ v3.32 修复：加 has_progress 保护
            # 空集本身不是停止理由——本轮若有新模拟方向，仍应继续
            if (empty_set_stop and rnd >= 2 and curr_empty_set and prev_empty_set):
                if has_progress:
                    print(f"   ℹ️ 连续两轮空集，但本轮有模拟进展，不触发停止")
                    prev_empty_set = False  # 重置，避免下一轮立刻又触发
                else:
                    stop_reason = f"第 {rnd} 轮：连续两轮判定为空集且无进展，终止"
                    print(f"🧘 {stop_reason}")
                    break
            else:
                prev_empty_set = curr_empty_set

            if (prior_r1 and rnd >= 2 and
                    self._conclusions_similar(prior_r1, r1, conclusion_sim_threshold)):
                # ★ v3.32 修复：加 has_progress 保护
                # 空集问题会导致 1 态反复判空集，这是问题性质而非无进展
                if has_progress:
                    print(f"   ℹ️ 结论与上轮相似，但本轮有模拟进展，不触发停止")
                else:
                    stop_reason = f"第 {rnd} 轮：结论与上轮高度相似且无进展，终止"
                    print(f"🛑 {stop_reason}")
                    break

            prior_r1 = r1

            # ---------- 条件探针 ----------
            ask_q_this_round = (ask_q_base and unknown_streak < unknown_streak_threshold)

            if ask_q_this_round and pending_q and interaction_enabled and rnd < hard_max:
                before_q = len(pending_q)
                pending_q = self._filter_questions_by_quality(pending_q)
                if len(pending_q) < before_q:
                    print(f"   🎯 质量过滤：{before_q} → {len(pending_q)} 个")

                if dedup_q and asked_keywords and pending_q:
                    before_q = len(pending_q)
                    pending_q = self._filter_duplicate_questions(
                        pending_q, asked_keywords, dedup_threshold)
                    if len(pending_q) < before_q:
                        print(f"   🔁 去重：{before_q} → {len(pending_q)} 个")

                if pending_q:
                    print(f"\n📋 [条件探针] {len(pending_q)} 个问题（上限{max_q_per_round}）")
                    answers = Interaction.ask_questions(pending_q, max_q_per_round)
                    supplement_history.append({"round": rnd, "qa": answers})

                    supplement_parts = []
                    skipped_ids = set()
                    unknown_count = 0
                    source_stats = {"resolvable": 0, "conditional": 0, "info_gap": 0}

                    for q in pending_q:
                        if isinstance(q, dict):
                            qid = q.get("id")
                            q_text = q.get("question", "")
                            q_src = q.get("source", "resolvable")
                        else:
                            qid = None
                            q_text = str(q)
                            q_src = "resolvable"

                        if q_text:
                            q_kw = extract_keywords(q_text, top_n=8)
                            if q_kw:
                                asked_keywords.append(q_kw)

                        a = answers.get(qid, {}) if qid is not None else {}
                        if a.get("skip"):
                            if qid is not None:
                                skipped_ids.add(qid)
                            supplement_parts.append(f"【问题·{q_src}】{q_text}\n【用户】跳过")
                        elif a.get("unknown"):
                            unknown_count += 1
                            source_stats[q_src] = source_stats.get(q_src, 0) + 1
                            supplement_parts.append(f"【问题·{q_src}】{q_text}\n【用户】不确定")
                            if q_src in ("info_gap", "resolvable"):
                                current_info_gaps.append({
                                    "描述": q_text,
                                    "信息缺口": "用户不确定",
                                    "最小验证动作": "",
                                })
                        elif a.get("answer"):
                            supplement_parts.append(
                                f"【问题·{q_src}】{q_text}\n【用户】{a.get('answer')}")

                    total_answered = len(pending_q)
                    if total_answered > 0 and unknown_count == total_answered:
                        unknown_streak += 1
                    else:
                        unknown_streak = 0

                    if supplement_parts:
                        new_supplement = "\n\n".join(supplement_parts)
                        current_supplement = (current_supplement + "\n\n" + new_supplement
                                              if current_supplement else new_supplement)
                        stat_line = " | ".join(f"{k}:{v}" for k, v in source_stats.items() if v > 0)
                        print(f"\n✓ 已收集 {len(supplement_parts)} 条补充信息"
                              + (f"（unknown分布：{stat_line}）" if stat_line else ""))

                    if skipped_ids:
                        promoted = []
                        for t in curr_resolvable:
                            if isinstance(t, dict) and t.get("id") in skipped_ids:
                                promoted.append(t)
                        for t in promoted:
                            curr_resolvable.remove(t)
                            tension["permanent"].append({
                                "id": t.get("id"),
                                "描述": t.get("描述", ""),
                                "permanent_type": "pseudo",
                                "为什么永久": "用户跳过",
                            })
                        tension["resolvable_count"] = len(curr_resolvable)
                        resolvable = len(curr_resolvable)

            if resolvable > 0:
                if interaction_enabled:
                    choice = Interaction.ask_continue_auto(
                        rnd, resolvable, semantic_new_count, timeout=input_timeout)
                    if choice == "stop":
                        stop_reason = f"第 {rnd} 轮：用户主动停止"
                        print(f"🛑 {stop_reason}")
                        break
                    if choice == "force_1":
                        force_mode = "skip_0"
                    if choice == "force_0":
                        force_mode = "skip_1"

            if rnd >= soft_max and not force_mode:
                has_resolvable = resolvable >= 1
                has_next_targets = bool(round_conclusion.get("下一轮模拟方向", []))
                can_extend = (has_resolvable or has_next_targets) and rnd < hard_max
                if can_extend:
                    print(f"🔄 软上限 {soft_max} 到，续期（模拟方向 {len(round_conclusion.get('下一轮模拟方向', []))} 个）")
                else:
                    reasons = []
                    if not has_resolvable:
                        reasons.append("无未解决矛盾")
                    if not has_next_targets:
                        reasons.append("无下一轮模拟方向")
                    stop_reason = f"第 {rnd} 轮：软上限，{', '.join(reasons)}"
                    print(f"🛑 {stop_reason}，终止。")
                    break

            prior_resolvable = curr_resolvable
            prior_actions = curr_actions
            print("↩️ 进入下一轮（携带模拟目标）...")
            rnd += 1

        # ---------- 收敛完成 ----------
        self.stop_reason = stop_reason
        elapsed = time.time() - start
        print(f"\n{'=' * 64}")
        print(f"✨ 收敛完成 | 耗时 {elapsed:.1f}s | 递归 {len(self.log)} 轮")
        print(f"🛑 停止原因: {stop_reason}")
        print(f"📊 共调用 {self.total_calls} 次 LLM | 消耗 {self.total_tokens} tokens")
        logger.info("stop_reason=%s rounds=%d elapsed=%.1fs calls=%d tokens=%d",
                    stop_reason, len(self.log), elapsed,
                    self.total_calls, self.total_tokens)

        if ampersand_tensions:
            print("\n🧘 与以下 & 张力共存：")
            by_type: Dict[str, list] = {}
            for a in ampersand_tensions:
                by_type.setdefault(a.get("permanent_type", "ontological"), []).append(a)
            for ptype, items in by_type.items():
                type_info = PERMANENT_TYPES.get(ptype, {})
                print(f"\n   【{type_info.get('label', ptype)}】（{type_info.get('advice', '')}）")
                for i, a in enumerate(items, 1):
                    desc = a.get('描述', '')
                    if not isinstance(desc, str):
                        desc = str(desc)
                    print(f"     {i}. {desc}")

        if meta_boundaries:
            print("\n🌐 对话的元矛盾（参与探讨）：")
            by_type = {}
            for m in meta_boundaries:
                by_type.setdefault(m.get("meta_type", "epistemic"), []).append(m)
            for mtype, items in by_type.items():
                type_info = META_TYPES.get(mtype, {})
                print(f"\n   【{type_info.get('label', mtype)}】（{type_info.get('advice', '')}）")
                for i, m in enumerate(items, 1):
                    desc = m.get('描述', '')
                    if not isinstance(desc, str):
                        desc = str(desc)
                    print(f"     {i}. {desc}")

        if not ampersand_tensions and not meta_boundaries:
            print("\n✨ 无 & 张力，无元矛盾，完全消解。")
        print("=" * 64)

        final_conclusion = ""
        if self.config["output"].get("save_final_conclusion", True) and tension_history:
            print("\n🎯 生成最终结论（综合所有轮次的模拟推演）...")
            final_conclusion = self._generate_final_conclusion(
                question, tension_history, round_conclusions, self.log,
                ampersand_tensions, meta_boundaries, stop_reason)
            print(f"\n{'=' * 64}\n🎯 最终结论\n{'=' * 64}")
            print(final_conclusion)
            print(f"{'=' * 64}\n")

        self._save(question, final_ing, tension_history, stop_reason,
                   supplement_history, ampersand_tensions, ampersand_timeline,
                   meta_boundaries, meta_timeline, round_conclusions,
                   final_conclusion)
        return final_ing

    def _save(self, question, answer, tension_history, stop_reason,
              supplement_history, ampersand_tensions, ampersand_timeline,
              meta_boundaries, meta_timeline, round_conclusions,
              final_conclusion=""):
        save_dir = Path(self.config["output"]["save_dir"])
        save_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_q = "".join(c for c in question[:20] if c.isalnum() or c in "，。？ ") or "question"
        path = save_dir / f"{ts}_{safe_q}.md"

        with open(path, "w", encoding="utf-8") as f:
            f.write("# DGTF 对话记录 (v3.32)\n\n")
            f.write(f"**时间**: {datetime.now().isoformat()}\n\n")
            f.write(f"**问题**: {question}\n\n")
            f.write(f"**探索模式**: {self.mode_cfg['label']}\n\n")
            f.write(f"**递归轮数**: {len(tension_history)} 轮\n\n")
            f.write(f"**停止原因**: {stop_reason}\n\n")
            f.write(f"**资源消耗**: {self.total_calls} 次 LLM 调用 | {self.total_tokens} tokens\n\n")
            f.write(f"**模型配置**:\n\n")
            f.write(f"- phase_0/evidence: `{self.config['phases']['phase_0'].get('model', self.default_model)}`\n")
            f.write(f"- phase_1: `{self.config['phases']['phase_1'].get('model', self.default_model)}`\n")
            f.write(f"- phase_ing: `{self.config['phases']['phase_ing'].get('model', self.default_model)}`\n")
            f.write(f"- tension_detector: `{self.config['tension_detector'].get('model', self.default_model)}`\n")
            f.write(f"- final_conclusion: `{self.reasoner_model}`\n\n")
            f.write(f"---\n\n## ing态最终输出\n\n{answer}\n\n---\n\n")

            f.write("## 📌 每轮结论与挑战模拟\n\n")
            for i, rc in enumerate(round_conclusions, 1):
                if not rc:
                    continue
                f.write(f"### 第 {i} 轮\n\n")
                f.write(f"**结论**：{rc.get('结论', '（无）')}\n\n")
                resp = rc.get("对上轮模拟的回应", [])
                if resp:
                    f.write("**对上轮模拟的回应**：\n\n")
                    for r in resp:
                        f.write(f"- {r}\n")
                    f.write("\n")
                chs = rc.get("未解决问题与挑战", [])
                if chs:
                    f.write("**未解决问题与挑战**：\n\n")
                    for c in chs:
                        if isinstance(c, dict):
                            f.write(f"- [{c.get('类型', '?')}] **{c.get('挑战', '')}**\n")
                            if c.get("为何未解决"):
                                f.write(f"  - 为何未解决：{c['为何未解决']}\n")
                        else:
                            f.write(f"- {c}\n")
                    f.write("\n")
                dirs = rc.get("下一轮模拟方向", [])
                if dirs:
                    f.write("**下一轮模拟方向**：\n\n")
                    for d in dirs:
                        f.write(f"- {d}\n")
                    f.write("\n")
            f.write("---\n\n")

            if supplement_history:
                f.write("## 📋 条件探针记录\n\n")
                for sh in supplement_history:
                    f.write(f"### 第 {sh['round']} 轮\n\n")
                    for qid, ans in sh["qa"].items():
                        if ans.get("skip"):
                            f.write(f"- 问题#{qid}: [跳过]\n")
                        elif ans.get("unknown"):
                            f.write(f"- 问题#{qid}: [不确定]\n")
                        else:
                            f.write(f"- 问题#{qid}: {ans.get('answer', '')}\n")
                    f.write("\n")

            if self.config["output"].get("save_assumptions", True):
                if any(th.get("assumptions") for th in tension_history):
                    f.write("## 🧠 每轮假设与补充\n\n")
                    for th in tension_history:
                        if th.get("assumptions"):
                            f.write(f"### 第 {th.get('round')} 轮假设\n\n{th['assumptions']}\n\n")
                    f.write("---\n\n")

            if final_conclusion:
                f.write(f"## 🎯 最终结论\n\n{final_conclusion}\n\n---\n\n")

            if ampersand_tensions:
                f.write("## 🧘 与以下 & 张力共存\n\n")
                by_type: Dict[str, list] = {}
                for a in ampersand_tensions:
                    by_type.setdefault(a.get("permanent_type", "ontological"), []).append(a)
                for ptype, items in by_type.items():
                    type_info = PERMANENT_TYPES.get(ptype, {})
                    f.write(f"### 【{type_info.get('label', ptype)}】{type_info.get('advice', '')}\n\n")
                    for i, a in enumerate(items, 1):
                        desc = a.get('描述', '')
                        if not isinstance(desc, str):
                            desc = str(desc)
                        f.write(f"{i}. **{desc}**\n")
                        if a.get("为什么永久"):
                            f.write(f"   - 为什么永久：{a['为什么永久']}\n")
                        if a.get("首次出现轮次"):
                            f.write(f"   - 首次出现：第 {a['首次出现轮次']} 轮\n")
                    f.write("\n")

            if meta_boundaries:
                f.write("## 🌐 对话的元矛盾（参与探讨）\n\n")
                by_type = {}
                for m in meta_boundaries:
                    by_type.setdefault(m.get("meta_type", "epistemic"), []).append(m)
                for mtype, items in by_type.items():
                    type_info = META_TYPES.get(mtype, {})
                    f.write(f"### 【{type_info.get('label', mtype)}】{type_info.get('advice', '')}\n\n")
                    for i, m in enumerate(items, 1):
                        desc = m.get('描述', '')
                        if not isinstance(desc, str):
                            desc = str(desc)
                        f.write(f"{i}. **{desc}**\n")
                        if m.get("为什么是元矛盾"):
                            f.write(f"   - 为什么是元矛盾：{m['为什么是元矛盾']}\n")
                        if m.get("首次出现轮次"):
                            f.write(f"   - 首次出现：第 {m['首次出现轮次']} 轮\n")
                    f.write("\n")

            f.write(f"## 收敛日志\n```json\n"
                    f"{json.dumps(self.log, ensure_ascii=False, indent=2)}\n```\n\n")

            def dump_category(key, title, extra_field):
                items = []
                for th in tension_history:
                    for t in th.get(key, []):
                        if isinstance(t, dict):
                            items.append({"round": th.get("round"), **t})
                if items:
                    f.write(f"## {title}\n\n")
                    for t in items:
                        desc = t.get('描述', '')
                        if not isinstance(desc, str):
                            desc = str(desc)
                        f.write(f"- **第{t.get('round')}轮**: {desc}\n")
                        if t.get(extra_field):
                            v = t.get(extra_field)
                            if not isinstance(v, str):
                                v = str(v)
                            f.write(f"  - {extra_field}: {v}\n")
                    f.write("\n")

            dump_category("resolved", "✓ 已消解矛盾", "如何消解的")
            dump_category("conditional", "◐ 条件性解", "条件")
            dump_category("action_choice", "▶ 行动选择", "用户需要决定什么")
            dump_category("info_gap", "❓ 信息缺口", "最小验证动作")
            dump_category("user_constraint", "⛔ 用户约束", "为什么是约束")
            dump_category("resolvable", "⚡ 未解决矛盾", "为什么没有方向")

            if self.config["output"].get("save_ampersand_timeline"):
                f.write(f"## & 张力演化史\n```json\n"
                        f"{json.dumps(ampersand_timeline, ensure_ascii=False, indent=2)}\n```\n")
            if self.config["output"].get("save_meta_timeline"):
                f.write(f"## 元矛盾演化史\n```json\n"
                        f"{json.dumps(meta_timeline, ensure_ascii=False, indent=2)}\n```\n")
            if self.config["output"].get("save_tension_log"):
                f.write(f"## 完整张力演化史\n```json\n"
                        f"{json.dumps(tension_history, ensure_ascii=False, indent=2)}\n```\n")

        print(f"📁 已保存: {path}")

        if self.config["output"].get("export_json", True):
            json_path = save_dir / f"{ts}_{safe_q}.json"
            with open(json_path, "w", encoding="utf-8") as jf:
                json.dump({
                    "meta": {
                        "version": "v3.32",
                        "time": datetime.now().isoformat(),
                        "question": question,
                        "mode": self.mode_cfg["label"],
                        "rounds": len(tension_history),
                        "stop_reason": stop_reason,
                        "total_calls": self.total_calls,
                        "total_tokens": self.total_tokens,
                        "models": {
                            "phase_0": self.config["phases"]["phase_0"].get("model", self.default_model),
                            "evidence": self.config["phases"]["evidence"].get("model", self.default_model),
                            "phase_1": self.config["phases"]["phase_1"].get("model", self.default_model),
                            "phase_ing": self.config["phases"]["phase_ing"].get("model", self.default_model),
                            "tension_detector": self.config["tension_detector"].get("model", self.default_model),
                            "final_conclusion": self.reasoner_model,
                        },
                        "elapsed_rounds_log": self.log,
                    },
                    "final_ing": answer,
                    "final_conclusion": final_conclusion,
                    "round_conclusions": round_conclusions,
                    "tension_history": tension_history,
                    "ampersand_tensions": ampersand_tensions,
                    "ampersand_timeline": ampersand_timeline,
                    "meta_boundaries": meta_boundaries,
                    "meta_timeline": meta_timeline,
                    "supplement_history": supplement_history,
                }, jf, ensure_ascii=False, indent=2)
            print(f"📁 已导出 JSON: {json_path}")

        if ampersand_tensions:
            for ptype in PERMANENT_TYPES:
                items = [a for a in ampersand_tensions if a.get("permanent_type") == ptype]
                if not items:
                    continue
                sub_dir = save_dir / PERMANENT_TYPES[ptype]["dir"]
                sub_dir.mkdir(parents=True, exist_ok=True)
                sub_path = sub_dir / f"{ts}_{safe_q}_ampersand.md"
                with open(sub_path, "w", encoding="utf-8") as sf:
                    type_info = PERMANENT_TYPES[ptype]
                    sf.write(f"# & 张力归档 · {type_info['label']}\n\n")
                    sf.write(f"**来源问题**: {question}\n\n")
                    sf.write(f"**处理建议**: {type_info['advice']}\n\n")
                    sf.write(f"**生成时间**: {datetime.now().isoformat()}\n\n---\n\n")
                    for i, a in enumerate(items, 1):
                        desc = a.get('描述', '')
                        if not isinstance(desc, str):
                            desc = str(desc)
                        sf.write(f"## {i}. {desc}\n\n")
                        if a.get("为什么永久"):
                            sf.write(f"- **为什么永久**: {a['为什么永久']}\n")
                        if a.get("首次出现轮次"):
                            sf.write(f"- **首次出现**: 第 {a['首次出现轮次']} 轮\n")
                        sf.write("\n")
                print(f"   📂 [{type_info['label']}] {len(items)} 条 → {sub_path}")

        if meta_boundaries:
            sub_dir = save_dir / "boundaries"
            sub_dir.mkdir(parents=True, exist_ok=True)
            sub_path = sub_dir / f"{ts}_{safe_q}_meta.md"
            with open(sub_path, "w", encoding="utf-8") as sf:
                sf.write("# 对话的元矛盾\n\n")
                sf.write(f"**来源问题**: {question}\n\n")
                sf.write("**性质**: 框架条件，参与探讨，每轮照面\n\n")
                sf.write(f"**生成时间**: {datetime.now().isoformat()}\n\n---\n\n")
                by_type: Dict[str, list] = {}
                for m in meta_boundaries:
                    by_type.setdefault(m.get("meta_type", "epistemic"), []).append(m)
                for mtype, items in by_type.items():
                    type_info = META_TYPES.get(mtype, {})
                    sf.write(f"## 【{type_info.get('label', mtype)}】{type_info.get('advice', '')}\n\n")
                    for i, m in enumerate(items, 1):
                        desc = m.get('描述', '')
                        if not isinstance(desc, str):
                            desc = str(desc)
                        sf.write(f"### {i}. {desc}\n\n")
                        if m.get("为什么是元矛盾"):
                            sf.write(f"- **为什么是元矛盾**: {m['为什么是元矛盾']}\n")
                        if m.get("首次出现轮次"):
                            sf.write(f"- **首次出现**: 第 {m['首次出现轮次']} 轮\n")
                        sf.write("\n")
            print(f"   🌐 [元矛盾] {len(meta_boundaries)} 条 → {sub_path}")


# ============================================================
# CLI
# ============================================================
def main():
    parser = argparse.ArgumentParser(description="DGTF 道生三阶引擎 v3.32")
    parser.add_argument("question", nargs="*", help="问题")
    parser.add_argument("-c", "--config", default="dgtf_config.yaml")
    parser.add_argument("--auto", action="store_true")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--use-context", action="store_true")
    parser.add_argument("--debug", action="store_true", help="开启调试日志")
    args = parser.parse_args()

    setup_logging(args.debug)

    engine = DGTFEngine(args.config)
    if args.auto:
        engine.config["interaction"]["enabled"] = False
    if args.quiet:
        engine.config["output"]["verbose"] = False
    if args.use_context:
        engine.config["context"]["enabled"] = True
        engine.context_store = ContextStore(engine.config["context"])

    if args.question:
        engine.run(" ".join(args.question))
        return

    print("\n" + "=" * 64)
    print("  DGTF v3.32 · 全判据进展保护版（输入 q 退出）")
    print("=" * 64)

    while True:
        try:
            q = input("\n你问> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n👋 再见")
            break
        if q.lower() in ("q", "quit", "exit", "退出"):
            print("👋 再见")
            break
        if not q:
            q = "世界是虚拟的吗"
        try:
            engine.run(q)
        except Exception as e:
            logger.exception("运行失败: %s", e)
            print(f"❌ 运行失败: {e}")


if __name__ == "__main__":
    main()