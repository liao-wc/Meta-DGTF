#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DGTF v8.1 — 双通道并行 · 评估结果贯穿 · 哲学伴侣 + 研究助手 + 归用结晶

v8.1 修复（基于 v8.0 实测）：
    [v8.1-1] 可判定性评估增加 sanity check：状态与 aspects 一致性
    [v8.1-2] 子问题拆解接收评估结果，拆解后兜底强加 undecidable 子问题
    [v8.1-3] 可判定通道收敛条件收紧：covered >= 0.6 + 至少 50% 子问题
    [v8.1-4] 不可判定通道空子问题兜底：从 aspects 构造
    [v8.1-5] 渲染 prompt 明确实际层数，防止 LLM 幻觉多层
    [v8.1-6] 第二视角层数与主视角对齐（避免主 1 层、第二 2 层）
    [v8.1-7] 双通道过早收敛保护：最小层数确认

v8.0 核心架构（保留）：
    双通道并行、ChannelTracker、三态可判定性、动态切换

v7.0 / v6.90 / v6.80 所有功能保留。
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
import urllib.error
import urllib.parse
import urllib.request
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


__version__ = "8.1"

logger = logging.getLogger("dgtf")


PHILOSOPHY = f"""
════════════════════════════════════════════════════════════
  道生三阶模型 (DGTF) · v{__version__} · 双通道并行
  哲学伴侣 + 研究助手 + 归用结晶
════════════════════════════════════════════════════════════

    1/ing...0.1.1...10&...0
    0/ing...1.1.1...10&...1
    1/ing...0/ing...1/ing...1...(all)

  0 = 尚未显形的那一面
  1 = 已经显形的那一面

  双通道并行：
    每层同时生成两个产物——
      可判定产物：回答具体可检验的子问题
      不可判定产物：揭示不可判定的结构
    两个通道独立追踪、独立收敛
    评估结果贯穿评估 → 拆解 → 判据 → 渲染

  归用 · 结晶：
    all...1 是思想态的确定。
    归用是把这个 1 落到可用态。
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
    "concept": "概念", "event": "事件", "person": "人", "object": "物品",
    "startpoint": "新起点", "question": "探针问题", "thread": "悬空线头",
    "meta": "元反思", "other": "其他",
}

AMP_TYPES = {
    "logical": "逻辑性", "ontological": "存在论", "structural": "结构性",
    "axiological": "价值性", "pseudo": "伪合",
}

_STOPWORDS = set(
    "的了是在和与或及之于以及为此则就也都还但而所以因为如果那么这那这些那些一种一个"
    "进行已经可以通过我们你们他们它们什么怎么如何为何哪些这个那个哪个"
)

_KEYWORD_BLOCKLIST = _STOPWORDS | {
    "世界", "问题", "感知", "东西", "事物", "方式", "情况",
    "可能", "应该", "能够", "作为", "如果", "因为", "这个",
    "那个", "一种", "一个", "以及", "或者", "但是", "所以",
    "就是", "只是", "还是", "不是", "没有", "我们", "你们",
    "他们", "自己", "之间", "之中", "上面", "下面",
}

_FRAMEWORK_MARKERS = (
    "加框架", "加包装", "加限定", "未回答", "回避",
    "转移", "另起话题", "没有回答", "并未回答", "未直接",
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
    a = (a or "").strip()
    b = (b or "").strip()
    if not a or not b:
        return False
    if a == b:
        return True
    min_len = min(len(a), len(b))
    if min_len <= 8:
        return a in b or b in a
    ka, kb = _kw(a), _kw(b)
    if not ka or not kb:
        return a == b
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


def _input_timeout_windows(prompt, timeout):
    import msvcrt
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


def _input_timeout_unix(prompt, timeout):
    import select
    if not sys.stdin.isatty():
        try:
            rlist, _, _ = select.select([sys.stdin], [], [], timeout)
        except (OSError, ValueError):
            return None
        if not rlist:
            return None
        try:
            line = sys.stdin.readline()
            if not line:
                return None
            return line.rstrip("\n")
        except (EOFError, KeyboardInterrupt):
            return None
    sys.stdout.write(prompt)
    sys.stdout.flush()
    try:
        rlist, _, _ = select.select([sys.stdin], [], [], timeout)
    except (OSError, ValueError):
        try:
            return input(prompt)
        except (EOFError, KeyboardInterrupt):
            return None
    if rlist:
        try:
            return sys.stdin.readline().rstrip("\n")
        except (EOFError, KeyboardInterrupt):
            return None
    else:
        sys.stdout.write("[超时，自动继续]\n")
        sys.stdout.flush()
        return None


def input_with_timeout(prompt: str = "", timeout: float = 10.0) -> Optional[str]:
    try:
        import msvcrt  # noqa: F401
        return _input_timeout_windows(prompt, timeout)
    except ImportError:
        return _input_timeout_unix(prompt, timeout)


# ============================================================
# [v8.1] 双通道追踪器（增加 confirmation_layer）
# ============================================================
class ChannelTracker:
    def __init__(self, name: str, min_stall_limit: int = 2,
                 min_distance_improvement: float = 0.03):
        self.name = name
        self.min_stall_limit = min_stall_limit
        self.min_improvement = min_distance_improvement
        self.stall_streak = 0
        self.last_qdist = 1.0
        self.converged = False
        self.converged_layer: Optional[int] = None
        # [v8.1] 双通道过早收敛保护
        self.confirmation_layer: Optional[int] = None
        self.products: List[dict] = []
        self.qdist_history: List[float] = []
        self.coverage_history: List[float] = []
        self.structural_history: List[List[str]] = []
        self.und_clarity_history: List[float] = []

    def update_decidable(self, coverage_ratio: float, answered_count: int) -> dict:
        qdist = max(0.0, min(1.0, 1.0 - coverage_ratio))
        improvement = self.last_qdist - qdist
        if improvement < self.min_improvement and len(self.qdist_history) >= 1:
            self.stall_streak += 1
        else:
            self.stall_streak = 0
        self.last_qdist = qdist
        self.qdist_history.append(qdist)
        self.coverage_history.append(coverage_ratio)
        return {"qdist": qdist, "improvement": improvement,
                "stall_streak": self.stall_streak}

    def update_undecidable(self, structural_amps: List[str], clarity: float) -> dict:
        qdist = max(0.0, min(1.0, 1.0 - clarity))
        improvement = self.last_qdist - qdist
        if improvement < self.min_improvement and len(self.qdist_history) >= 1:
            self.stall_streak += 1
        else:
            self.stall_streak = 0
        self.last_qdist = qdist
        self.qdist_history.append(qdist)
        self.structural_history.append(list(structural_amps))
        self.und_clarity_history.append(clarity)
        return {"qdist": qdist, "improvement": improvement,
                "stall_streak": self.stall_streak}

    def is_stalled(self) -> bool:
        return self.stall_streak >= self.min_stall_limit

    def mark_converged(self, layer: int):
        self.converged = True
        self.converged_layer = layer

    def reset_convergence_for_confirmation(self):
        """[v8.1] 双收敛但层数不足时，重置 converged 以再跑一层。"""
        self.converged = False
        # 保留 converged_layer 作为历史，但重新标记
        self.confirmation_layer = self.converged_layer

    def get_state(self) -> dict:
        return {
            "name": self.name,
            "stall_streak": self.stall_streak,
            "last_qdist": self.last_qdist,
            "converged": self.converged,
            "converged_layer": self.converged_layer,
            "confirmation_layer": self.confirmation_layer,
            "qdist_history": list(self.qdist_history),
        }


# ============================================================
# 默认配置
# ============================================================
DEFAULT_CONFIG = {
    "api": {
        "key": "",
        "base_url": os.getenv("DGTF_BASE_URL", "https://api.deepseek.com/v1"),
        "default_model": os.getenv("DGTF_MODEL", "deepseek-chat"),
        "reasoner_model": os.getenv("DGTF_REASONER_MODEL", "deepseek-reasoner"),
        "timeout": 180, "max_retries": 3, "retry_backoff": 1.8,
    },
    "interaction": {
        "enabled": True, "input_timeout": 10, "extend_timeout": 15,
        "show_philosophy": True, "ask_origin": True, "ask_mode_search": True,
        "ask_crystallize": True, "show_dual_judge": True,
    },
    "search": {
        "provider": "bing_cn", "api_key": "", "max_results": 5,
        "max_chars_per_result": 500, "cache_per_layer": True,
    },
    "modes": {
        "instant":   {"label": "一念", "description": "1层", "soft_max": 1, "hard_max": 1},
        "flow":      {"label": "流转", "description": "3层", "soft_max": 3, "hard_max": 5},
        "deep":      {"label": "深潜", "description": "7层", "soft_max": 7, "hard_max": 10},
        "boundless": {"label": "无涯", "description": "至收敛或 12 层", "soft_max": 12, "hard_max": 12},
        "custom":    {"label": "自定义", "description": "逐项配置", "soft_max": 3, "hard_max": 6},
    },
    "pool": {
        "retrieve_top_k": 15, "compress_threshold": 0.75, "compress_every_n": 1,
        "growth_epsilon": 5, "saturation_streak": 2, "max_pool_size": 200,
        "amp_min_count": 3, "re_eval_every_n": 2, "re_eval_recent_k": 10,
        "min_expected_gain": 0.3, "min_distance_improvement": 0.03,
        "stall_streak_limit": 2, "coverage_threshold": 0.7,
        "probe_forced_targets_n": 2, "probe_fallback_streak_limit": 2,
        "probe_fallback_gain_floor": 0.2, "framework_streak_limit": 2,
        "framework_streak_limit_partial": 3, "koan_coverage_stop": 3,
        "distance_mode": "coverage",
        "koan_stall_similarity_threshold": 0.7,
        "koan_amp_count_min": 5, "koan_structural_amps_min": 2,
        "koan_min_layers": 2,
        "hybrid_coverage_weight": 0.5, "hybrid_structural_weight": 0.5,
        "re_assess_every_n": 1, "probe_keyword_coverage_min": 0.5,
        "stall_similarity_threshold": 0.7,
        "decidable_min_answered": 1,
        "undecidable_min_structural_amps": 2,
        "undecidable_min_clarity": 0.6,
        "decidable_converge_coverage": 0.7,
        # [v8.1] 新增
        "decidable_answered_threshold": 0.6,
        "decidable_min_coverage_partial": 0.4,
        "min_dual_converge_layers": 2,
    },
    "phases": {
        "yin_view":   {"model": "deepseek-chat", "temperature": 1.3, "max_tokens": 1800},
        "yang_view":  {"model": "deepseek-chat", "temperature": 0.9, "max_tokens": 2000},
        "dual_judge": {"model": "deepseek-chat", "temperature": 0.3, "max_tokens": 3000},
        "ing":        {"model": "deepseek-reasoner", "max_tokens": 7000},
        "he_dual":    {"model": "deepseek-chat", "temperature": 0.4, "max_tokens": 4500},
        "probe":      {"model": "deepseek-chat", "temperature": 0.6, "max_tokens": 2500},
        "check_decidable":   {"model": "deepseek-chat", "temperature": 0.2, "max_tokens": 1800},
        "check_undecidable": {"model": "deepseek-chat", "temperature": 0.2, "max_tokens": 1500},
        "render_all":  {"max_tokens": 8000},
        "render_koan": {"max_tokens": 6000},
        "render_hybrid": {"max_tokens": 8000},
        "render_dual":   {"max_tokens": 9000},
        "explain":    {"model": "", "temperature": 0.5, "max_tokens": 400},
        "re_anchor":  {"model": "", "temperature": 0.4, "max_tokens": 900},
        "re_eval":    {"model": "", "temperature": 0.3, "max_tokens": 2200},
        "decompose":  {"model": "", "temperature": 0.3, "max_tokens": 1300},
        "coverage":   {"model": "", "temperature": 0.3, "max_tokens": 2200},
        "decidability": {"model": "", "temperature": 0.2, "max_tokens": 1100},
        "re_assess":  {"model": "", "temperature": 0.2, "max_tokens": 900},
    },
    "crystal": {
        "model": "", "json_model": "", "max_tokens": 4000, "auto_modes": [],
    },
    "second_perspective": {
        "enabled": True, "trigger": "after_main_end", "max_layers": 3,
        "perspective": "buddhist",
        "align_model": "", "align_temperature": 0.3, "align_max_tokens": 1500,
        "perspectives": {
            "daoist": {
                "name": "道家",
                "language_boundary": "本视角的语域倾向：自然、无为、反者道之动、柔弱胜刚强、大巧若拙。",
                "ing_flavor": "六步对撞时，像观察四季更替一样观察 0/1 的转化。不催促，不强行融合。反者道之动。",
            },
            "buddhist": {
                "name": "佛家",
                "language_boundary": "本视角的语域倾向：缘起、无常、苦、集、灭、道、执取与放下。",
                "ing_flavor": "六步对撞时，注意哪些是执取，哪些是放下。苦的止息不在对撞里，在对撞的止息里。",
            },
            "scientific": {
                "name": "科学",
                "language_boundary": "本视角的语域倾向：可观测、可证伪、机制、因果、量。",
                "ing_flavor": "六步对撞时，问：哪一步可观测？哪一步可证伪？不可观测的，标为悬空线头。",
            },
            "engineering": {
                "name": "工程",
                "language_boundary": "本视角的语域倾向：输入、输出、约束、权衡、可复现、迭代、失效模式。",
                "ing_flavor": "六步对撞时，问：这一步的输入是什么？输出是什么？什么条件下会失效？",
            },
            "poetic": {
                "name": "诗学",
                "language_boundary": "本视角的语域倾向：意象、节奏、留白、隐喻、不可言说之处。",
                "ing_flavor": "六步对撞时，注意哪些东西一说就破，哪些东西只能靠近、不能抵达。",
            },
            "zen": {
                "name": "禅宗",
                "language_boundary": "本视角的语域倾向：直指、不立文字、公案、机锋、当下。",
                "ing_flavor": "六步对撞时，不绕路，不装饰。若对撞本身是多余，那就撞破它。",
            },
        },
    },
    "output": {"save_dir": "outputs", "verbose": True, "export_json": True},
}


def _deep_merge(base, override):
    result = dict(base)
    for k, v in override.items():
        if k in result and isinstance(result[k], dict) and isinstance(v, dict):
            result[k] = _deep_merge(result[k], v)
        else:
            result[k] = v
    return result


# ============================================================
# 联网
# ============================================================
class WebSearch:
    def __init__(self, cfg):
        self.provider = (cfg.get("provider") or "bing_cn").lower()
        self.api_key = (cfg.get("api_key") or "").strip()
        self.max_results = int(cfg.get("max_results", 5))
        self.max_chars = int(cfg.get("max_chars_per_result", 500))
        self._cache = {}

    @staticmethod
    def _http_get(url, headers=None, timeout=20.0):
        req = urllib.request.Request(url, headers=headers or {})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="ignore")

    @staticmethod
    def _http_post_json(url, payload, headers=None, timeout=30.0):
        data = json.dumps(payload).encode("utf-8")
        h = {"Content-Type": "application/json"}
        if headers:
            h.update(headers)
        req = urllib.request.Request(url, data=data, headers=h, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def search(self, query):
        query = query.strip()
        if not query:
            return []
        if query in self._cache:
            return self._cache[query]
        chain = {
            "bing_cn": ["bing_cn", "baidu", "duckduckgo"],
            "baidu": ["baidu", "bing_cn", "duckduckgo"],
            "bocha": ["bocha", "bing_cn", "baidu"],
            "duckduckgo": ["duckduckgo", "bing_cn", "baidu"],
            "tavily": ["tavily", "bing_cn", "baidu"],
            "serper": ["serper", "bing_cn", "baidu"],
        }.get(self.provider, [self.provider, "bing_cn", "baidu"])
        results = []
        for prov in chain:
            try:
                if prov == "bing_cn":
                    results = self._search_bing_cn(query)
                elif prov == "bocha":
                    results = self._search_bocha(query)
                elif prov == "baidu":
                    results = self._search_baidu(query)
                elif prov == "tavily":
                    results = self._search_tavily(query)
                elif prov == "serper":
                    results = self._search_serper(query)
                elif prov == "duckduckgo":
                    results = self._search_duckduckgo(query)
                else:
                    continue
                if results:
                    break
            except Exception as e:
                logger.warning("搜索源 %s 失败：%s", prov, e)
                results = []
        for r in results:
            if r.get("snippet"):
                r["snippet"] = r["snippet"][: self.max_chars]
        results = results[: self.max_results]
        if results and self._is_low_quality(results, query):
            results = []
        self._cache[query] = results
        return results

    @staticmethod
    def _is_low_quality(results, query):
        if not results:
            return True
        bad_markers = ("百科", "汉典", "词典", "字典", "字义", "汉语",
                       "在线字典", "维基词典", "字词", "拼音", "部首", "笔顺")
        bad_count = sum(1 for r in results if any(m in r.get("title", "") for m in bad_markers))
        if bad_count >= max(2, len(results) // 2):
            return True
        snippets = [r.get("snippet", "") for r in results if r.get("snippet")]
        if snippets and sum(len(s) for s in snippets) / len(snippets) < 30:
            return True
        return False

    def _search_bing_cn(self, query):
        params = urllib.parse.urlencode({"q": query, "setlang": "zh-CN", "ensearch": "0"})
        html = self._http_get(f"https://cn.bing.com/search?{params}", headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
            "Accept-Language": "zh-CN,zh;q=0.9"})
        out = []
        blocks = re.findall(r'<li class="b_algo"[^>]*>(.*?)</li>', html, re.DOTALL)
        for block in blocks[: self.max_results]:
            try:
                m = re.search(r'<h2[^>]*>\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', block, re.DOTALL)
                if not m:
                    continue
                title = re.sub(r"<[^>]+>", "", m.group(2)).strip()
                m_snip = re.search(r'<p[^>]*>(.*?)</p>', block, re.DOTALL)
                snippet = re.sub(r"<[^>]+>", "", m_snip.group(1)).strip() if m_snip else ""
                if title:
                    out.append({"title": title, "url": m.group(1), "snippet": snippet})
            except Exception:
                pass
        return out

    def _search_bocha(self, query):
        if not self.api_key:
            raise RuntimeError("bocha 需要 api_key")
        data = self._http_post_json("https://api.bochaai.com/v1/web-search",
                                     {"query": query, "summary": True, "count": self.max_results},
                                     headers={"Authorization": f"Bearer {self.api_key}"},
                                     timeout=25)
        return [{"title": r.get("name", ""), "url": r.get("url", ""),
                 "snippet": r.get("summary", "") or r.get("snippet", "")}
                for r in (data.get("data") or {}).get("webPages", {}).get("value", [])]

    def _search_baidu(self, query):
        params = urllib.parse.urlencode({"wd": query, "rn": self.max_results})
        html = self._http_get(f"https://www.baidu.com/s?{params}", headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"})
        out = []
        blocks = re.findall(
            r'<div[^>]*class="result[^"]*c-container[^"]*"[^>]*>(.*?)</div>\s*</div>',
            html, re.DOTALL)
        for block in blocks[: self.max_results]:
            try:
                m = re.search(r'<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', block, re.DOTALL)
                if m:
                    title = re.sub(r"<[^>]+>", "", m.group(2)).strip()
                    if title:
                        out.append({"title": title, "url": m.group(1), "snippet": ""})
            except Exception:
                pass
        return out

    def _search_tavily(self, query):
        if not self.api_key:
            raise RuntimeError("tavily 需要 api_key")
        data = self._http_post_json("https://api.tavily.com/search",
                                     {"api_key": self.api_key, "query": query,
                                      "max_results": self.max_results, "search_depth": "basic"},
                                     timeout=30)
        return [{"title": r.get("title", ""), "url": r.get("url", ""),
                 "snippet": r.get("content", "")} for r in data.get("results", [])]

    def _search_serper(self, query):
        if not self.api_key:
            raise RuntimeError("serper 需要 api_key")
        data = self._http_post_json("https://google.serper.dev/search",
                                     {"q": query, "num": self.max_results},
                                     headers={"X-API-KEY": self.api_key}, timeout=30)
        return [{"title": r.get("title", ""), "url": r.get("link", ""),
                 "snippet": r.get("snippet", "")} for r in data.get("organic", [])]

    def _search_duckduckgo(self, query):
        params = urllib.parse.urlencode({"q": query})
        html = self._http_get(f"https://html.duckduckgo.com/html/?{params}", headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"})
        out = []
        blocks = re.findall(
            r'<a[^>]*class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>.*?'
            r'class="result__snippet"[^>]*>(.*?)</a>', html, re.DOTALL)
        for url_raw, title_raw, snippet_raw in blocks[: self.max_results]:
            title = re.sub(r"<[^>]+>", "", title_raw).strip()
            snippet = re.sub(r"<[^>]+>", "", snippet_raw).strip()
            if url_raw.startswith("//duckduckgo.com/l/?uddg="):
                try:
                    url_raw = urllib.parse.unquote(url_raw.split("uddg=")[1].split("&")[0])
                except Exception:
                    pass
            out.append({"title": title, "url": url_raw, "snippet": snippet})
        return out

    @staticmethod
    def build_query(original_question, seed_text):
        def clean(s):
            s = re.sub(r"【[^】]*】", " ", s)
            s = re.sub(r"\[[^\]]{0,10}\]", " ", s)
            s = re.sub(r"\s+", " ", s).strip()
            s = re.sub(r"^(上一层产物|归问|本层种子|上一层融合产物)[:：]?\s*", "", s)
            return s
        return (clean(original_question) or clean(seed_text) or "什么是意识")[:40]


# ============================================================
# 归用 · 结晶
# ============================================================
CRYSTAL_LABELS = {"plain": "大白话", "steps": "可操作步骤",
                   "code": "可执行代码", "insight": "启发延伸"}

_CRYSTAL_FORBIDDEN = (
    "虚空、潜能、对偶、阴阳、结晶、涌现、本真、本己、存在性、主体性、"
    "超越、内在、他者、场域、生成、解构、递归、螺旋、张力、悖论、"
    "如其所是、某种程度上、某种意义上、从本质上讲、归根结底"
)


class Crystallizer:
    def __init__(self, engine):
        self.engine = engine
        cfg = engine.config.get("crystal", {})
        self.model = cfg.get("model") or engine.reasoner_model
        self.json_model = cfg.get("json_model") or engine.default_model
        self.max_tokens = int(cfg.get("max_tokens", 4000))

    def run(self, question, all_view, pool, layers_data, modes):
        crystal = {}
        if not all_view:
            return crystal
        if "plain" in modes:
            try:
                crystal["plain"] = self._plain(question, all_view, pool)
            except Exception as e:
                crystal["plain"] = f"（大白话生成失败：{e}）"
        if "steps" in modes:
            try:
                crystal["steps"] = self._steps(question, all_view, pool, layers_data)
            except Exception as e:
                crystal["steps"] = {"applicable": False, "inapplicable_reason": f"生成失败：{e}"}
        if "code" in modes:
            try:
                crystal["code"] = self._code(question, all_view, pool)
            except Exception as e:
                crystal["code"] = {"applicable": False, "inapplicable_reason": f"生成失败：{e}"}
        if "insight" in modes:
            try:
                crystal["insight"] = self._insight(question, all_view, pool)
            except Exception as e:
                crystal["insight"] = {"insights": []}
        return crystal

    def _build_context(self, question, all_view, pool):
        amp_text = "\n".join(
            f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}"
            for a in pool.get("amp", [])[-10:]) or "（无 & 印记）"
        both_threads = [t for t in pool.get("threads", []) if t.get("polarity") == "both"]
        threads_text = "\n".join(f"- {t.get('desc','')}" for t in both_threads[-8:]) or "（无线头）"
        return (f"【原始问题】\n{question}\n\n"
                f"【DGTF · 最终回答】\n{all_view}\n\n"
                f"【& 印记】\n{amp_text}\n\n"
                f"【悬空线头】\n{threads_text}\n")

    def _plain(self, question, all_view, pool):
        system = (
            "你是一位『翻译官』。把深奥的哲学回答翻译成人人能懂的日常语言。\n"
            "【硬规则】\n"
            f"1. 不要出现：{_CRYSTAL_FORBIDDEN}\n"
            "2. 每句话都要能『看到画面』\n"
            "3. 用短句\n"
            "4. 允许举例\n"
            "5. 直接说结论，然后说理\n"
            "【输出格式】\n"
            "## 一句话版本\n[≤30字]\n\n"
            "## 展开版本\n[3-5 段]\n\n"
            "## 举个例子\n[具体场景]\n"
        )
        return self.engine._call(system=system,
                                  user=self._build_context(question, all_view, pool),
                                  temperature=0.5, max_tokens=self.max_tokens, model=self.model)

    def _steps(self, question, all_view, pool, layers_data):
        chain_text = "\n".join(
            f"- 第 {ld.get('layer','?')} 层 → [{ld.get('product',{}).get('polarity','?')}] "
            f"{ld.get('product',{}).get('desc','')}" for ld in layers_data) or "（无产物链）"
        system = (
            "你是一位『行动设计师』。\n"
            "【硬规则】\n"
            "1. 每步以动词开头\n"
            "2. 每步有『验收标准』\n"
            "3. 每步有『耗时预估』\n"
            "4. 步骤之间有依赖\n"
            "5. 不允许『思考』『反思』这类不可验收动词\n"
            "6. 3-8 步\n"
            "7. 若不适合转步骤，applicable=false\n"
            "严格 JSON：\n"
            '{"applicable": true/false, "inapplicable_reason": "...", "goal": "...", '
            '"preconditions": ["..."], "steps": [{"n":1,"action":"...","why":"...",'
            '"verify":"...","time_estimate":"...","risk":"...","fallback":"..."}], '
            '"success_criteria": "...", "kill_criteria": "...", "review_cycle": "..."}'
        )
        user = self._build_context(question, all_view, pool) + f"\n\n【产物链】\n{chain_text}"
        raw = self.engine._call(system=system, user=user, temperature=0.4,
                                max_tokens=self.max_tokens, json_mode=True,
                                model=self.json_model)
        return self.engine._parse_json_safe(raw) or {"applicable": False,
                                                       "inapplicable_reason": "JSON 解析失败"}

    def _code(self, question, all_view, pool):
        system = (
            "你是一位『把想法变成代码』的工程师。\n"
            "先用 applicable 判断适配性。\n"
            "严格 JSON：\n"
            '{"applicable": true/false, "inapplicable_reason": "...", "language": "python", '
            '"dependencies": ["..."], "code": "完整代码字符串", "usage": "...", "key_decisions": ["..."]}'
        )
        raw = self.engine._call(system=system,
                                 user=self._build_context(question, all_view, pool),
                                 temperature=0.3, max_tokens=self.max_tokens,
                                 json_mode=True, model=self.json_model)
        return self.engine._parse_json_safe(raw) or {"applicable": False,
                                                       "inapplicable_reason": "JSON 解析失败"}

    def _insight(self, question, all_view, pool):
        system = (
            "你是一位『把具体映射到普遍』的思想者。\n"
            "从 DGTF 回答里给出 5-7 条启发。\n"
            "每条含：insight / scenario / caution。\n"
            f"避免词：{_CRYSTAL_FORBIDDEN}\n"
            "至少 2 条反常识。\n"
            '严格 JSON：{"insights": [{"insight":"...","scenario":"...","caution":"..."}]}'
        )
        raw = self.engine._call(system=system,
                                 user=self._build_context(question, all_view, pool),
                                 temperature=0.7, max_tokens=self.max_tokens,
                                 json_mode=True, model=self.json_model)
        return self.engine._parse_json_safe(raw) or {"insights": []}


# ============================================================
# 交互
# ============================================================
class Interaction:
    @staticmethod
    def ask_mode(engine):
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
    def ask_custom(engine, base):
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
    def ask_origin():
        timeout = 10
        print("\n" + "=" * 64)
        print("  选择起点")
        print("=" * 64)
        print("  [1] 从 0 起（阴 · 潜能）")
        print("  [2] 从 1 起（阳 · 结构）")
        print("  [3] 从 all 起（全息）")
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
    def ask_search_mode():
        timeout = 15
        print("\n" + "=" * 64)
        print("  选择模式")
        print("=" * 64)
        print("  [1] 纯内部 — 哲学伴侣（默认）")
        print("  [2] 联网辅助 — 研究助手")
        print("=" * 64)
        try:
            raw = input_with_timeout("请选择 [1-2，回车=1]> ", timeout=timeout)
        except (EOFError, KeyboardInterrupt):
            raw = None
        choice = (raw.strip() if raw else "1") or "1"
        if choice != "2":
            return {"enabled": False, "provider": "", "api_key": ""}
        print("\n  [1] Bing 中国  [2] 百度  [3] Bocha  [4] DuckDuckGo  [5] Tavily")
        try:
            raw2 = input_with_timeout("请选择 [1-5，回车=1]> ", timeout=timeout)
        except (EOFError, KeyboardInterrupt):
            raw2 = None
        p = (raw2.strip() if raw2 else "1") or "1"
        provider_map = {"1": "bing_cn", "2": "baidu", "3": "bocha",
                        "4": "duckduckgo", "5": "tavily"}
        provider = provider_map.get(p, "bing_cn")
        api_key = ""
        if provider == "bocha":
            env_key = os.getenv("BOCHA_API_KEY", "").strip()
            if env_key:
                api_key = env_key
            else:
                try:
                    api_key = input("  请输入 Bocha API key> ").strip()
                except (EOFError, KeyboardInterrupt):
                    api_key = ""
                if not api_key:
                    provider = "bing_cn"
        elif provider == "tavily":
            env_key = os.getenv("TAVILY_API_KEY", "").strip()
            if env_key:
                api_key = env_key
            else:
                try:
                    api_key = input("  请输入 Tavily API key> ").strip()
                except (EOFError, KeyboardInterrupt):
                    api_key = ""
                if not api_key:
                    provider = "bing_cn"
        return {"enabled": True, "provider": provider, "api_key": api_key}

    @staticmethod
    def ask_stop_or_continue(layer, pool_z, pool_o, pool_both, amp_count,
                              thread_count, ext_count, last_product, timeout=10.0):
        print("\n" + "-" * 64)
        print(f"  第 {layer} 层 | 池: 0有{pool_z} 1有{pool_o} both有{pool_both} "
              f"| &{amp_count} | 线头{thread_count} | 外部事实{ext_count}")
        print(f"  上一层产物：[{last_product.get('polarity','?')}] "
              f"{last_product.get('desc','')[:50]}")
        print(f"  {timeout:.0f}秒后自动探针。可输入：[回车] 继续  [stop] 安住")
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

    @staticmethod
    def ask_crystallize():
        timeout = 15
        print("\n" + "=" * 64)
        print("  💎 归用 · 结晶")
        print("=" * 64)
        print("  [1] 大白话  [2] 可操作步骤  [3] 可执行代码  [4] 启发延伸  [5] 全部")
        print("  [回车] 跳过")
        print("=" * 64)
        try:
            raw = input_with_timeout("请选择 [1-5]> ", timeout=timeout)
        except (EOFError, KeyboardInterrupt):
            raw = None
        if raw is None:
            return ("plain", "steps", "code", "insight")
        c = (raw.strip() if raw else "") or ""
        return {"1": ("plain",), "2": ("steps",), "3": ("code",),
                "4": ("insight",), "5": ("plain", "steps", "code", "insight")}.get(c, ())

    @staticmethod
    def ask_extend_or_stop(layer, soft_max, hard_max, last_products, timeout=15.0):
        print("\n" + "=" * 64)
        print(f"  ⚠️  第 {layer} 层停下，未达收敛")
        print("=" * 64)
        print(f"  当前：软上限 {soft_max} | 硬上限 {hard_max}")
        if last_products:
            print(f"  产物链（最近 3 层）：")
            for p in last_products[-3:]:
                pol = p.get("polarity", "?")
                desc = p.get("desc", "")[:50]
                dec_d = p.get("dec_qdist", None)
                und_d = p.get("und_qdist", None)
                dist_str = ""
                if isinstance(dec_d, (int, float)):
                    dist_str += f" dec={dec_d:.2f}"
                if isinstance(und_d, (int, float)):
                    dist_str += f" und={und_d:.2f}"
                print(f"    [{pol}]{dist_str} {desc}")
        print("-" * 64)
        print("  [数字] 设置新的软上限")
        print("  [stop] 就此停下")
        print(f"  {timeout:.0f} 秒未输入将自动 stop")
        print("=" * 64)
        try:
            raw = input_with_timeout("继续到几层？> ", timeout=timeout)
        except (EOFError, KeyboardInterrupt):
            raw = None
        if raw is None:
            return None
        s = raw.strip().lower()
        if not s or s in ("stop", "q", "quit", "停", "安住"):
            return None
        try:
            n = int(s)
        except ValueError:
            return None
        if n <= layer:
            return None
        return n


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
        self.search_enabled = False
        self.web_search: Optional[WebSearch] = None
        self.pool_evictions = 0
        self.sub_questions: List[dict] = []
        self.anchor_history: List[dict] = []
        self.decidability_result: Dict[str, Any] = {}
        self.mode_switches: List[dict] = []
        self.forced_mode: str = ""

    def _load_config(self, path):
        merged = json.loads(json.dumps(DEFAULT_CONFIG))
        if not HAS_YAML:
            return merged
        p = Path(path)
        if not p.exists():
            return merged
        with open(p, "r", encoding="utf-8") as f:
            user_cfg = yaml.safe_load(f) or {}
        return _deep_merge(merged, user_cfg)

    @staticmethod
    def _is_reasoner(name):
        if not name:
            return False
        m = name.lower()
        return "reasoner" in m or "-r1" in m or "reasoning" in m

    def _call(self, system, user, temperature, max_tokens,
              json_mode=False, model=None):
        model = model or self.default_model
        is_r = self._is_reasoner(model)
        kwargs = dict(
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
            if is_r:
                system += ("\n【再次强调】你的回复必须能被 json.loads 直接解析，"
                           "不要输出解释、前言、markdown 代码块。")
            kwargs["messages"][0]["content"] = system
        if is_r:
            kwargs["max_tokens"] = max(max_tokens, 4000)

        last_err = None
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
                        time.sleep(self.retry_backoff ** attempt)
                        continue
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
    def _parse_json_safe(raw):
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
    # [v8.1-1] 可判定性评估（含 sanity check）
    # ========================================================
    def _assess_decidability(self, original_question):
        cfg = self.config["phases"].get("decidability", {})
        model = cfg.get("model") or self.default_model
        system = """你是【问题可判定性评估者】。

判断一个问题的可判定性，输出三态之一：
- decidable：主要由可判定子问题构成
- partial：可判定与不可判定子问题并存
- undecidable：主要由不可判定子问题构成

【不可判定的特征（满足任一项）】
1. 预设了无法获得的参照系
2. 无法设计判决实验
3. 是本体论判断而非经验判断
4. 是自指循环

【可判定的特征（满足任一项）】
1. 可通过操作化定义转化为可测命题
2. 有明确的判决实验
3. 是经验问题或定义问题

【★ 关键原则】
- 若问题同时含可判定和不可判定子问题，必判 partial
- 必须同时列出 decidable_aspects 和 undecidable_aspects

严格 JSON：
{
  "decidability": "decidable|partial|undecidable",
  "reason": "80字内",
  "features": ["命中的特征，最多3条"],
  "decidable_aspects": ["可判定的方面，最多5条"],
  "undecidable_aspects": ["不可判定的方面，最多5条"]
}
"""
        try:
            raw = self._call(system, f"【问题】\n{original_question}",
                              0.2, 1100, json_mode=True, model=model)
        except Exception as e:
            return {"decidability": "decidable", "reason": "评估失败",
                    "features": [], "decidable_aspects": [],
                    "undecidable_aspects": []}
        data = self._parse_json_safe(raw) or {}
        status = str(data.get("decidability", "decidable")).lower()
        if status not in ("decidable", "partial", "undecidable"):
            status = "decidable"

        def _list(key):
            v = data.get(key, [])
            if not isinstance(v, list):
                return []
            return [str(x)[:120] for x in v[:5]]

        dec_aspects = _list("decidable_aspects")
        und_aspects = _list("undecidable_aspects")

        # [v8.1-1] sanity check
        original_status = status
        if status == "decidable" and und_aspects:
            status = "partial"
        if status == "undecidable" and dec_aspects:
            status = "partial"
        if status == "partial" and not und_aspects and not dec_aspects:
            status = "decidable"
        if dec_aspects and und_aspects:
            status = "partial"
        if status != original_status:
            logger.info("可判定性 sanity check：%s → %s", original_status, status)

        return {"decidability": status,
                "reason": str(data.get("reason", ""))[:200],
                "features": _list("features"),
                "decidable_aspects": dec_aspects,
                "undecidable_aspects": und_aspects,
                "_original_status": original_status}

    # ========================================================
    # [v8.1-2] 子问题拆解（接收评估 + 兜底）
    # ========================================================
    def _decompose_question(self, original_question):
        status = self.decidability_result.get("decidability", "decidable")
        if status == "undecidable":
            return self._decompose_koan(original_question)
        elif status == "partial":
            return self._decompose_hybrid(original_question,
                                            self.decidability_result)
        else:
            return self._decompose_normal(original_question,
                                            self.decidability_result)

    def _decompose_normal(self, original_question, decidability_result=None):
        cfg = self.config["phases"].get("decompose", {})
        model = cfg.get("model") or self.default_model
        dec_aspects, und_aspects = [], []
        if decidability_result:
            dec_aspects = decidability_result.get("decidable_aspects", [])
            und_aspects = decidability_result.get("undecidable_aspects", [])
        dec_hint = "\n".join(f"- {a}" for a in dec_aspects) or "（无）"
        und_hint = "\n".join(f"- {a}" for a in und_aspects) or "（无）"
        system = """你是【问题拆解者】。
把一个复杂问题拆解成 3-7 个可独立回答的子问题。
【★ 重要】若上方给出了评估阶段的方面，你的拆解必须覆盖它们。
严格 JSON：
{"sub_questions": [{"id": 1, "question": "...", "weight": 0.5, "decidability": "decidable|undecidable"}]}
"""
        user = (f"【原始问题】\n{original_question}\n\n"
                f"【评估阶段识别的可判定方面】\n{dec_hint}\n\n"
                f"【评估阶段识别的不可判定方面】\n{und_hint}")
        try:
            raw = self._call(system, user, 0.3, 1300, json_mode=True, model=model)
        except Exception as e:
            return []
        subs = self._parse_subs(raw, default_decidability="decidable")
        return self._ensure_undecidable_subs(subs, und_aspects)

    def _decompose_hybrid(self, original_question, decidability_result=None):
        cfg = self.config["phases"].get("decompose", {})
        model = cfg.get("model") or self.default_model
        dec_aspects, und_aspects = [], []
        if decidability_result:
            dec_aspects = decidability_result.get("decidable_aspects", [])
            und_aspects = decidability_result.get("undecidable_aspects", [])
        dec_hint = "\n".join(f"- {a}" for a in dec_aspects) or "（无）"
        und_hint = "\n".join(f"- {a}" for a in und_aspects) or "（无）"
        system = """你是【混合问题拆解者】。

一个问题同时包含可判定和不可判定的成分。
拆解成 3-7 个子问题，**必须同时包含至少 1 个 decidable 和至少 1 个 undecidable**。

【★ 关键约束 · 最重要】
1. 上方给出了评估阶段识别的方面。
2. 你必须把每个【不可判定方面】转化为一个 undecidable 子问题。
3. 你必须至少拆出 1 个 undecidable 子问题，否则拆解无效。
4. 可判定方面应转化为 decidable 子问题。

严格 JSON：
{
  "sub_questions": [
    {"id": 1, "question": "...", "weight": 0.5, "decidability": "decidable|undecidable"}
  ]
}
"""
        user = (f"【原始问题】\n{original_question}\n\n"
                f"【评估阶段识别的可判定方面】\n{dec_hint}\n\n"
                f"【评估阶段识别的不可判定方面】\n{und_hint}")
        try:
            raw = self._call(system, user, 0.3, 1300, json_mode=True, model=model)
        except Exception as e:
            return []
        subs = self._parse_subs(raw, default_decidability="decidable")
        return self._ensure_undecidable_subs(subs, und_aspects)

    def _decompose_koan(self, original_question):
        cfg = self.config["phases"].get("decompose", {})
        model = cfg.get("model") or self.default_model
        system = """你是【不可判定结构拆解者】。
把一个不可判定问题拆解成 3-6 个维度。
严格 JSON：
{
  "dimensions": [
    {"id": 1, "dimension": "...", "why_undecidable": "...", "what_can_probe": "..."}
  ]
}
"""
        try:
            raw = self._call(system, f"【原始问题】\n{original_question}",
                              0.3, 1100, json_mode=True, model=model)
        except Exception as e:
            return []
        data = self._parse_json_safe(raw) or {}
        dims = data.get("dimensions", [])
        if not isinstance(dims, list):
            return []
        out = []
        for d in dims:
            if not isinstance(d, dict):
                continue
            dim = str(d.get("dimension", "")).strip()
            if not dim:
                continue
            out.append({"id": len(out) + 1, "dimension": dim[:100],
                         "question": dim[:100], "weight": 1.0,
                         "decidability": "undecidable",
                         "why_undecidable": str(d.get("why_undecidable", ""))[:150],
                         "what_can_probe": str(d.get("what_can_probe", ""))[:150]})
            if len(out) >= 6:
                break
        return out

    @staticmethod
    def _ensure_undecidable_subs(subs, und_aspects):
        """[v8.1-2] 兜底：若拆解后无 undecidable 子问题，用评估阶段的方面强加。"""
        has_und = any(sq.get("decidability") == "undecidable" for sq in subs)
        if has_und:
            return subs
        if not und_aspects:
            return subs
        for aspect in und_aspects[:3]:
            subs.append({
                "id": len(subs) + 1,
                "question": aspect,
                "weight": 0.5,
                "decidability": "undecidable",
                "_from_assessment": True,
            })
        logger.info("拆解未产生 undecidable 子问题，从评估阶段兜底强加 %d 条",
                    min(len(und_aspects), 3))
        return subs

    @staticmethod
    def _parse_subs(raw, default_decidability="decidable"):
        data = DGTFEngine._parse_json_safe(raw) or {}
        subs = data.get("sub_questions", [])
        if not isinstance(subs, list):
            return []
        out = []
        for sq in subs:
            if not isinstance(sq, dict):
                continue
            q = str(sq.get("question", "")).strip()
            if not q or len(q) < 4:
                continue
            try:
                sid = int(sq.get("id", len(out) + 1))
            except (ValueError, TypeError):
                sid = len(out) + 1
            try:
                w = float(sq.get("weight", 0.5))
            except (ValueError, TypeError):
                w = 0.5
            w = max(0.0, min(1.0, w))
            dec = str(sq.get("decidability", default_decidability)).lower()
            if dec not in ("decidable", "undecidable"):
                dec = default_decidability
            out.append({"id": sid, "question": q[:200], "weight": w,
                         "decidability": dec})
            if len(out) >= 7:
                break
        return out

    # ========================================================
    # 锚点重述
    # ========================================================
    def _re_anchor_question(self, original_question, seed_text, pool,
                              prev_products, layer):
        cfg = self.config["phases"].get("re_anchor", {})
        model = cfg.get("model") or self.default_model
        recent = "\n".join(
            f"- [{p.get('polarity','?')}] {p.get('desc','')} "
            f"（归问：{p.get('link_to_question','')}）"
            for p in prev_products[-3:]) or "（无）"
        both_threads = [t for t in pool.get("threads", []) if t.get("polarity") == "both"]
        threads_text = "\n".join(f"- {t.get('desc','')}" for t in both_threads[-5:]) or "（无）"

        system = """你是【问题锚点重述者】。
严格 JSON：
{
  "restated": "重述后的原始问题（≤80字）",
  "touched": ["已被触及的部分"],
  "untouched": ["还没被触及的部分"]
}
"""
        user = (f"【原始问题】\n{original_question}\n\n"
                f"【当前层】第 {layer} 层\n\n"
                f"【当前种子】\n{seed_text[:300]}\n\n"
                f"【最近产物】\n{recent}\n\n"
                f"【悬空线头】\n{threads_text}")
        try:
            raw = self._call(system, user, 0.4, 900, json_mode=True, model=model)
        except Exception:
            return {"restated": original_question, "touched": [],
                    "untouched": [], "_failed": True}
        data = self._parse_json_safe(raw) or {}
        restated = str(data.get("restated", "")).strip() or original_question
        touched = data.get("touched", [])
        untouched = data.get("untouched", [])
        if not isinstance(touched, list):
            touched = []
        if not isinstance(untouched, list):
            untouched = []
        return {"restated": restated[:200],
                "touched": [str(t)[:120] for t in touched[:4]],
                "untouched": [str(t)[:120] for t in untouched[:4]],
                "layer": layer}

    # ========================================================
    # 极性重估
    # ========================================================
    def _move_pool_item(self, pool, desc, from_pol, to_pol):
        src_key = {"0": "zeros", "1": "ones", "both": "both"}.get(from_pol)
        dst_key = {"0": "zeros", "1": "ones", "both": "both"}.get(to_pol)
        if not src_key or not dst_key or src_key == dst_key:
            return False
        found = None
        for i, item in enumerate(pool[src_key]):
            if item.get("desc", "") == desc:
                found = pool[src_key].pop(i)
                break
        if not found:
            return False
        found["re_eval_from"] = from_pol
        found["re_eval_to"] = to_pol
        if not self._is_dup(found, pool[dst_key]):
            pool[dst_key].append(found)
        return True

    def _re_evaluate_pool(self, original_question, pool, layer):
        every_n = int(self.config["pool"].get("re_eval_every_n", 2))
        recent_k = int(self.config["pool"].get("re_eval_recent_k", 10))
        if every_n <= 0 or layer % every_n != 0:
            return {"moved": 0, "details": [], "evaluated": 0}
        candidates = []
        for key, cur in [("zeros", "0"), ("ones", "1"), ("both", "both")]:
            for it in pool[key][-recent_k:]:
                candidates.append({"desc": it.get("desc", ""),
                                     "kind": it.get("kind", "concept"),
                                     "current": cur})
        candidates = [c for c in candidates if c["desc"]]
        if not candidates:
            return {"moved": 0, "details": [], "evaluated": 0}
        cfg = self.config["phases"].get("re_eval", {})
        model = cfg.get("model") or self.default_model
        candidates_text = "\n".join(
            f"{i+1}. [{c['current']}] {c['desc']}" for i, c in enumerate(candidates))
        system = """你是【极性重估者】。
0 = 尚未显形。1 = 已经显形。both = 阴阳同具。
从【原始问题】的角度看，重新判断每条候选的位置。
默认保持原极性。只在有明确理由时才改。
严格 JSON：{"judgments": [{"idx": 1, "new_polarity": "0|1|both", "reason": "30字内"}]}
"""
        user = f"【原始问题】\n{original_question}\n\n【候选列表】\n{candidates_text}"
        try:
            raw = self._call(system, user, 0.3, 2200, json_mode=True, model=model)
        except Exception:
            return {"moved": 0, "details": [], "evaluated": len(candidates)}
        data = self._parse_json_safe(raw) or {}
        judgments = data.get("judgments", [])
        if not isinstance(judgments, list):
            judgments = []
        jmap = {}
        for j in judgments:
            if not isinstance(j, dict):
                continue
            try:
                idx = int(j.get("idx", 0))
            except (ValueError, TypeError):
                continue
            jmap[idx] = j
        moves = []
        for i, c in enumerate(candidates, 1):
            j = jmap.get(i)
            if not j:
                continue
            new_pol = str(j.get("new_polarity", c["current"])).lower()
            if new_pol not in ("0", "1", "both"):
                continue
            if new_pol == c["current"]:
                continue
            moves.append((c["desc"], c["current"], new_pol,
                          str(j.get("reason", ""))[:60]))
        moved = 0
        details = []
        for desc, fp, tp, reason in moves:
            if self._move_pool_item(pool, desc, fp, tp):
                moved += 1
                details.append({"desc": desc[:80], "from": fp,
                                 "to": tp, "reason": reason})
        return {"moved": moved, "details": details, "evaluated": len(candidates)}

    # ========================================================
    # 覆盖率检查
    # ========================================================
    def _check_coverage(self, original_question, product, product_judgment,
                          sub_questions_override=None):
        subs = sub_questions_override if sub_questions_override is not None \
            else self.sub_questions
        decidable_subs = [sq for sq in subs
                          if sq.get("decidability", "decidable") == "decidable"]
        if not decidable_subs:
            return {"coverage_ratio": 1.0, "coverage_details": [],
                    "sub_questions": []}
        cfg = self.config["phases"].get("coverage", {})
        model = cfg.get("model") or self.default_model
        sub_text = "\n".join(
            f"{sq['id']}. {sq['question']} (权重 {sq.get('weight', 0.5):.2f})"
            for sq in decidable_subs)
        system = """你是【子问题覆盖检查者】。
判断当前产物是否覆盖了每个子问题。
covered: 0.0-1.0
严格 JSON：{"coverage": [{"id": 1, "covered": 0.0-1.0, "evidence": "..."}]}
"""
        user = (f"【原始问题】\n{original_question}\n\n"
                f"【子问题列表】\n{sub_text}\n\n"
                f"【当前产物】\n{product.get('desc','')}\n"
                f"归问：{product.get('link_to_question','')}")
        try:
            raw = self._call(system, user, 0.3, 2200, json_mode=True, model=model)
        except Exception:
            return {"coverage_ratio": 0.0, "coverage_details": [],
                    "sub_questions": decidable_subs}
        data = self._parse_json_safe(raw) or {}
        coverage = data.get("coverage", [])
        if not isinstance(coverage, list):
            coverage = []
        cmap = {}
        for c in coverage:
            if not isinstance(c, dict):
                continue
            try:
                cid = int(c.get("id", 0))
            except (ValueError, TypeError):
                continue
            cmap[cid] = c
        total_weight = sum(sq.get("weight", 0.5) for sq in decidable_subs) or 1.0
        covered_weight = 0.0
        details = []
        for sq in decidable_subs:
            c = cmap.get(sq["id"], {})
            try:
                cov = float(c.get("covered", 0.0))
            except (ValueError, TypeError):
                cov = 0.0
            cov = max(0.0, min(1.0, cov))
            covered_weight += sq.get("weight", 0.5) * cov
            details.append({"id": sq["id"], "question": sq["question"][:80],
                             "weight": sq.get("weight", 0.5), "covered": cov,
                             "evidence": str(c.get("evidence", ""))[:80]})
        return {"coverage_ratio": covered_weight / total_weight,
                "coverage_details": details, "sub_questions": decidable_subs}

    # ========================================================
    # 池管理
    # ========================================================
    def _retrieve_relevant(self, pool, seed_text, k):
        seed_kw = _kw(seed_text, top_n=12)
        if not seed_kw:
            return {"zeros": pool["zeros"][-k:], "ones": pool["ones"][-k:],
                    "amp": pool["amp"][-k:], "threads": pool["threads"][-k:]}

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

        return {"zeros": topk(pool["zeros"], k), "ones": topk(pool["ones"], k),
                "amp": topk(pool["amp"], k), "threads": topk(pool["threads"], k)}

    def _compress_pool(self, pool):
        threshold = self.config["pool"].get("compress_threshold", 0.75)
        stats = {}

        def compress(items, name):
            if len(items) <= 1:
                return items, 0
            kept, merged = [], 0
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

        for key in ("zeros", "ones", "threads", "amp", "both"):
            pool[key], _ = compress(pool[key], key)
        self._enforce_pool_limit(pool)
        return stats

    def _enforce_pool_limit(self, pool):
        limit = int(self.config["pool"].get("max_pool_size", 200))
        if limit <= 0:
            return
        for key in ("zeros", "ones", "both", "threads", "amp", "external", "meta"):
            if key in pool and len(pool[key]) > limit:
                evict = len(pool[key]) - limit
                pool[key] = pool[key][-limit:]
                self.pool_evictions += evict

    def _pool_health(self, pool):
        return {"zeros": len(pool["zeros"]), "ones": len(pool["ones"]),
                "both": len(pool["both"]), "amp": len(pool["amp"]),
                "threads": len(pool["threads"]),
                "external": len(pool.get("external", [])),
                "total": len(pool["zeros"]) + len(pool["ones"])}

    @staticmethod
    def _is_dup(new, existing):
        nd = new.get("desc", "")
        if not nd:
            return True
        for e in existing:
            ed = e.get("desc", "") if isinstance(e, dict) else str(e)
            if not ed:
                continue
            if nd == ed or _similar(nd, ed, 0.75):
                return True
        return False

    def _merge_into_pool(self, pool, items, target, source, layer):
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
            if "why_0" in item:
                n["why_0"] = str(item.get("why_0", ""))[:200]
            if "why_1" in item:
                n["why_1"] = str(item.get("why_1", ""))[:200]
            if self._is_dup(n, pool[target]):
                continue
            pool[target].append(n)
            added += 1
        return added

    # ========================================================
    # 阴阳展开
    # ========================================================
    def _expand_yin_view(self, anchor_text, original_question, seed_text,
                          relevant, perspective_cfg=None):
        cfg = self.config["phases"]["yin_view"]
        model = cfg.get("model") or self.default_model
        parts = [
            f"【原始问题（锚点 · 不可变）】\n{original_question}",
            f"【本层问题锚点重述（可变）】\n{anchor_text}",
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
        system = '''你处于【0 · 阴视角】。
【核心】0 是"尚未显形"的那一面。
从锚点重述里看出去，看哪些面向还没显形。
输出格式：`- [kind] 描述`，每行一条
  kind 从：concept/event/person/object/startpoint/question/thread/other
  描述 20-80 字
【质量规则】提 4-8 条。与已知 0 重复的跳过。
'''
        if perspective_cfg and perspective_cfg.get("language_boundary"):
            system += "\n\n【本视角的语域倾向】\n" + perspective_cfg["language_boundary"]
        return self._call(system, "\n\n".join(parts),
                          cfg["temperature"], cfg["max_tokens"], model=model)

    def _expand_yang_view(self, anchor_text, original_question, seed_text,
                           relevant, external_facts=None, perspective_cfg=None):
        cfg = self.config["phases"]["yang_view"]
        model = cfg.get("model") or self.default_model
        parts = [
            f"【原始问题（锚点 · 不可变）】\n{original_question}",
            f"【本层问题锚点重述（可变）】\n{anchor_text}",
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
        if external_facts:
            parts.append("【外部事实（联网获取 · 供参考）】")
            for i, r in enumerate(external_facts, 1):
                parts.append(f"[{i}] {r.get('title','')}\n    {r.get('snippet','')}\n    来源：{r.get('url','')}")
        system = '''你处于【1 · 阳视角】。
【核心】1 是"已经显形"的那一面。
从锚点重述里看出去，看哪些面向已经显形。
输出格式：`- [kind] 描述`，每行一条
  kind 从：concept/event/person/object/startpoint/question/thread/other
  描述 20-80 字
【质量规则】提 4-8 条。与已知 1 重复的跳过。
'''
        if perspective_cfg and perspective_cfg.get("language_boundary"):
            system += "\n\n【本视角的语域倾向】\n" + perspective_cfg["language_boundary"]
        return self._call(system, "\n\n".join(parts),
                          cfg["temperature"], cfg["max_tokens"], model=model)

    @staticmethod
    def _extract_items(text):
        if not text:
            return []
        items = []
        for line in text.splitlines():
            line = line.strip()
            m = re.match(r"^[-•·]\s*(?:\[(\w+)\]\s*)?(.+)$", line)
            if not m:
                continue
            kind = (m.group(1) or "concept").lower()
            desc = re.sub(r"[。；;]+$", "", m.group(2).strip()).strip()
            if not desc or len(desc) < 5 or len(desc) > 200:
                continue
            if desc.count("?") > 2 or desc.count("...") > 1:
                continue
            if kind not in KINDS:
                kind = "concept"
            items.append({"desc": desc, "kind": kind})
        return items

    # ========================================================
    # 对偶判断
    # ========================================================
    def _tighten_both(self, enriched, max_ratio=0.3):
        if not enriched:
            return enriched
        both_idx = [i for i, e in enumerate(enriched) if e.get("polarity") == "both"]
        if not both_idx:
            return enriched
        max_both = max(1, int(len(enriched) * max_ratio))
        if len(both_idx) <= max_both:
            return enriched

        def sym(e):
            w0, w1 = e.get("why_0", "") or "", e.get("why_1", "") or ""
            if not w0 or not w1:
                return 0.0
            return min(len(w0), len(w1)) / max(len(w0), len(w1), 1)

        scored = [(sym(enriched[i]), i) for i in both_idx]
        scored.sort(key=lambda x: -x[0])
        keep = {i for _, i in scored[:max_both]}
        for i in both_idx:
            if i in keep:
                continue
            e = enriched[i]
            w0, w1 = e.get("why_0", "") or "", e.get("why_1", "") or ""
            if len(w0) > len(w1):
                e["polarity"] = "0"
            elif len(w1) > len(w0):
                e["polarity"] = "1"
            else:
                e["polarity"] = "0"
        return enriched

    def _dual_judge(self, anchor_text, original_question, seed_text, candidates):
        if not candidates:
            return []
        cfg = self.config["phases"]["dual_judge"]
        model = cfg.get("model") or self.default_model
        candidates_text = "\n".join(
            f"{i+1}. [{c.get('kind', 'concept')}] {c.get('desc', '')}"
            for i, c in enumerate(candidates))
        parts = [
            f"【原始问题（锚点 · 不可变）】\n{original_question}",
            f"【本层问题锚点重述（可变）】\n{anchor_text}",
            f"【本层种子】\n{seed_text}",
            f"【候选列表（共 {len(candidates)} 条）】\n{candidates_text}",
        ]
        system = '''你是【对偶判断】阶段。
0 = 尚未显形。1 = 已经显形。both = 阴阳同具。
从【原始问题】的角度看，这条候选现在处于哪个位置？
both 不超过 30%。
严格 JSON：{"judgments": [{"idx": 1, "polarity": "0", "why_0": "...", "why_1": "..."}]}
'''
        try:
            raw = self._call(system, "\n\n".join(parts),
                              cfg["temperature"], cfg["max_tokens"],
                              json_mode=True, model=model)
        except Exception:
            fallback = [{**c, "polarity": "0", "why_0": "失败", "why_1": "失败"}
                        for c in candidates]
            return self._tighten_both(fallback, 0.3)
        data = self._parse_json_safe(raw)
        if not isinstance(data, dict):
            fallback = [{**c, "polarity": "0", "why_0": "解析失败", "why_1": "解析失败"}
                        for c in candidates]
            return self._tighten_both(fallback, 0.3)
        judgments = data.get("judgments", [])
        jmap = {}
        for j in judgments:
            if not isinstance(j, dict):
                continue
            try:
                idx = int(j.get("idx", 0))
            except (ValueError, TypeError):
                continue
            pol = str(j.get("polarity", "0")).lower()
            if pol not in ("0", "1", "both"):
                pol = "0"
            jmap[idx] = {"polarity": pol,
                          "why_0": str(j.get("why_0", ""))[:200],
                          "why_1": str(j.get("why_1", ""))[:200]}
        enriched = []
        for i, c in enumerate(candidates, 1):
            j = jmap.get(i, {"polarity": "0", "why_0": "", "why_1": ""})
            enriched.append({"desc": c.get("desc", ""),
                              "kind": c.get("kind", "concept"),
                              "polarity": j["polarity"],
                              "why_0": j["why_0"], "why_1": j["why_1"]})
        return self._tighten_both(enriched, 0.3)

    # ========================================================
    # ing
    # ========================================================
    def _phase_ing(self, anchor_text, original_question, seed_text,
                    relevant, full_pool, short=False, perspective_cfg=None):
        cfg = self.config["phases"]["ing"]
        model = cfg.get("model") or self.default_model
        z_list = relevant["zeros"] if not short else full_pool["zeros"][-8:]
        o_list = relevant["ones"] if not short else full_pool["ones"][-8:]
        zeros_text = "\n".join(
            f"- [{KINDS.get(z.get('kind','concept'),'?')}] {z.get('desc','')}"
            for z in z_list) or "（无）"
        ones_text = "\n".join(
            f"- [{KINDS.get(o.get('kind','concept'),'?')}] {o.get('desc','')}"
            for o in o_list) or "（无）"
        parts = [
            f"【原始问题（锚点 · 不可变）】\n{original_question}",
            f"【本层问题锚点重述（可变）】\n{anchor_text}",
            f"【本层种子】\n{seed_text}",
            f"【0 · 阴 · 相关片段】\n{zeros_text}",
            f"【1 · 阳 · 相关片段】\n{ones_text}",
        ]
        if relevant["amp"] and not short:
            amp_text = "\n".join(
                f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}"
                for a in relevant["amp"][:8])
            parts.append(f"【& 印记】\n{amp_text}")
        system = '''你处于【ing · 修行对撞】。
按六步展开：
一、让 0 和 1 各把话说完。
二、各推到极端。
三、找反转点。
四、让对撞生成新东西。
五、标出撞不动的地方：用 '&' 标记，用 '...' 标记可继续，用 '/' 标记正在进入的转化。
六、回到原始问题。
【重要】必须输出完整的六步。
'''
        if perspective_cfg and perspective_cfg.get("ing_flavor"):
            system += "\n\n【本视角的对撞气质】\n" + perspective_cfg["ing_flavor"]
        return self._call(system, "\n\n".join(parts), 0.7, cfg["max_tokens"], model=model)

    @staticmethod
    def _is_ing_complete(text):
        if not text or len(text.strip()) < 800:
            return False
        markers = ("六、", "六.", "六:", "六 ·", "【六", "第六步", "第六阶段",
                   "回到原始问题", "回到原初", "回到问题")
        return any(m in text for m in markers)

    def _check_and_retry_ing(self, ring, anchor_text, original_question,
                              seed_text, relevant, pool):
        if ring and self._is_ing_complete(ring):
            return ring
        print(f"   ⚠️ ing 输出疑似截断（长度={len(ring or '')}），重试...")
        ring2 = self._phase_ing(anchor_text, original_question, seed_text,
                                 relevant, pool, short=True)
        if ring2 and self._is_ing_complete(ring2):
            return ring2
        if len(ring2 or "") > len(ring or ""):
            return ring2
        return ring

    # ========================================================
    # 双通道产物生成
    # ========================================================
    def _phase_he_dual(self, anchor_text, original_question, seed_text,
                        ring, relevant,
                        decidable_subs=None, undecidable_subs=None):
        cfg = self.config["phases"].get("he_dual", {})
        model = cfg.get("model") or self.default_model
        existing_amp = "\n".join(
            f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}"
            for a in relevant["amp"][:10]) or "（无）"

        dec_text = ""
        if decidable_subs:
            dec_lines = [f"- {sq['id']}. {sq['question']}" for sq in decidable_subs]
            dec_text = "\n".join(dec_lines)

        und_text = ""
        if undecidable_subs:
            und_lines = [f"- {sq['id']}. {sq['question']}" for sq in undecidable_subs]
            und_text = "\n".join(und_lines)

        parts = [
            f"【原始问题（锚点 · 不可变）】\n{original_question}",
            f"【本层问题锚点重述（可变）】\n{anchor_text}",
            f"【本层种子】\n{seed_text}",
            f"【ing · 修行对撞的输出】\n{ring}",
            f"【已存在的 & 印记】\n{existing_amp}",
        ]
        if dec_text:
            parts.append(f"【★ 本层必须回答的可判定子问题（至少回答 1 个）】\n{dec_text}")
        if und_text:
            parts.append(f"【★ 本层必须揭示结构的不可判定子问题（至少针对 1 个）】\n{und_text}")

        system = (
            "你处于【& · 双通道融合】。\n"
            "\n"
            "【核心任务 · 双通道】\n"
            "从 ing 的对撞余烬里，同时生成**两个产物**：\n"
            "  A. decidable_product：针对可判定子问题的直接回答\n"
            "  B. undecidable_product：针对不可判定子问题的结构揭示\n"
            "\n"
            "【A. decidable_product 要求】\n"
            "  - 必须直接回答【可判定子问题】里的至少 1 个\n"
            "  - answer：具体、可检验的回答（不是抽象重构）\n"
            "  - answered_sub_ids：回答的子问题编号列表\n"
            "  - evidence：支持这个回答的证据或推理（≤2 条）\n"
            "  - distance：距离完整回答全部可判定子问题还有多远（0-1）\n"
            "\n"
            "【B. undecidable_product 要求】\n"
            "  - 必须揭示【不可判定子问题】的至少 1 个的结构\n"
            "  - why_undecidable：为什么这个子问题不可判定\n"
            "  - structural_amps：结构性 & 印记（至少 2 条）\n"
            "  - clarity：对不可判定结构的揭示清晰度（0-1）\n"
            "  - distance：距离完整揭示全部不可判定结构还有多远（0-1）\n"
            "\n"
            "【重要】\n"
            "  - 两个产物必须**实质性不同**\n"
            "  - 不要把两个产物写成同一段话\n"
            "  - 综合产物 desc 是两个子产物的凝练（≤60字）\n"
            "\n"
            "【& 印记】从 ing 中提炼 2-4 条本层新产生的结构性 &\n"
            "\n"
            "严格 JSON：\n"
            "{\n"
            '  "desc": "综合产物，≤60字",\n'
            '  "reason": "为什么是本层产物，≤80字",\n'
            '  "link_to_question": "如何指向原始问题，≤50字",\n'
            '  "distance_to_question": 0.0-1.0,\n'
            '  "covered_aspects": ["本层涉及的问题方面"],\n'
            '  "uncovered_aspects": ["本层未涉及的方面"],\n'
            '  "decidable_product": {\n'
            '    "answer": "针对可判定子问题的具体回答",\n'
            '    "answered_sub_ids": [1],\n'
            '    "evidence": ["证据/推理1", "证据/推理2"],\n'
            '    "distance": 0.0-1.0\n'
            "  },\n"
            '  "undecidable_product": {\n'
            '    "why_undecidable": "为什么不可判定",\n'
            '    "structural_amps": ["结构性&1", "结构性&2"],\n'
            '    "clarity": 0.0-1.0,\n'
            '    "distance": 0.0-1.0\n'
            "  },\n"
            '  "amp": [{"type": "ontological", "desc": "..."}],\n'
            '  "threads": [{"desc": "...", "kind": "concept", "why": "..."}],\n'
            '  "meta": ["..."]\n'
            "}\n"
        )
        try:
            raw = self._call(system, "\n\n".join(parts),
                              cfg.get("temperature", 0.4),
                              cfg.get("max_tokens", 4500),
                              json_mode=True, model=model)
        except Exception as e:
            logger.error("双通道 he 调用失败: %s", e)
            return self._empty_dual_product()

        data = self._parse_json_safe(raw)
        if not isinstance(data, dict):
            return self._empty_dual_product()

        data.setdefault("desc", "未定")
        data.setdefault("reason", "")
        data.setdefault("link_to_question", "")
        data.setdefault("distance_to_question", 1.0)
        data.setdefault("covered_aspects", [])
        data.setdefault("uncovered_aspects", [])
        data.setdefault("amp", [])
        data.setdefault("threads", [])
        data.setdefault("meta", [])

        dec = data.get("decidable_product") or {}
        if not isinstance(dec, dict):
            dec = {}
        dec.setdefault("answer", "")
        dec.setdefault("answered_sub_ids", [])
        dec.setdefault("evidence", [])
        dec.setdefault("distance", 1.0)
        try:
            dec["distance"] = max(0.0, min(1.0, float(dec.get("distance", 1.0))))
        except (ValueError, TypeError):
            dec["distance"] = 1.0
        if not isinstance(dec["answered_sub_ids"], list):
            dec["answered_sub_ids"] = []
        if not isinstance(dec["evidence"], list):
            dec["evidence"] = []
        dec["answer"] = str(dec.get("answer", ""))[:800]
        dec["evidence"] = [str(e)[:200] for e in dec["evidence"][:5]]
        data["decidable_product"] = dec

        und = data.get("undecidable_product") or {}
        if not isinstance(und, dict):
            und = {}
        und.setdefault("why_undecidable", "")
        und.setdefault("structural_amps", [])
        und.setdefault("clarity", 0.0)
        und.setdefault("distance", 1.0)
        try:
            und["clarity"] = max(0.0, min(1.0, float(und.get("clarity", 0.0))))
        except (ValueError, TypeError):
            und["clarity"] = 0.0
        try:
            und["distance"] = max(0.0, min(1.0, float(und.get("distance", 1.0))))
        except (ValueError, TypeError):
            und["distance"] = 1.0
        if not isinstance(und["structural_amps"], list):
            und["structural_amps"] = []
        und["structural_amps"] = [str(s)[:200] for s in und["structural_amps"][:5]]
        und["why_undecidable"] = str(und.get("why_undecidable", ""))[:300]
        data["undecidable_product"] = und

        try:
            dist = float(data.get("distance_to_question", 1.0))
        except (ValueError, TypeError):
            dist = 1.0
        data["distance_to_question"] = max(0.0, min(1.0, dist))

        for k in ("covered_aspects", "uncovered_aspects"):
            v = data.get(k, [])
            if not isinstance(v, list):
                v = []
            data[k] = [str(x)[:120] for x in v[:5]]

        return data

    @staticmethod
    def _empty_dual_product():
        return {
            "desc": "未定", "reason": "双通道 he 调用失败",
            "link_to_question": "", "distance_to_question": 1.0,
            "covered_aspects": [], "uncovered_aspects": [],
            "decidable_product": {"answer": "", "answered_sub_ids": [],
                                    "evidence": [], "distance": 1.0},
            "undecidable_product": {"why_undecidable": "",
                                      "structural_amps": [],
                                      "clarity": 0.0, "distance": 1.0},
            "amp": [], "threads": [], "meta": [], "_failed": True,
        }

    def _explain_product(self, original_question, product):
        pdesc = str(product.get("desc", "")).strip()
        if not pdesc or pdesc == "未定":
            return ""
        cfg = self.config["phases"].get("explain", {})
        model = cfg.get("model") or self.default_model
        system = ("你是一位『翻译官』。把一句抽象的话翻译成大白话。\n"
                  "【硬规则】用日常用语；每句话能『看到画面』；用短句；2-3 句即可。\n")
        user = (f"【原始问题】\n{original_question}\n\n"
                f"【本层融合产物】\n{pdesc}\n\n"
                f"【为什么是它】\n{product.get('reason','')}\n\n"
                "用大白话（2-3 句）解释这个产物。")
        try:
            return self._call(system=system, user=user,
                              temperature=float(cfg.get("temperature", 0.5)),
                              max_tokens=int(cfg.get("max_tokens", 400)),
                              model=model).strip()
        except Exception:
            return ""

    # ========================================================
    # ing 原材料
    # ========================================================
    @staticmethod
    def _extract_ing_materials(ring):
        if not ring:
            return {"amps": [], "threads": [], "transitions": []}
        amps, threads, transitions = [], [], []

        def clean_line(s):
            s = s.strip()
            s = re.sub(r"^\*+\s*|\s*\*+$", "", s).strip()
            s = re.sub(r"^[-•·]\s+", "", s).strip()
            return s

        for raw_line in ring.splitlines():
            line = clean_line(raw_line)
            if not line:
                continue
            if line.startswith("&"):
                desc = line.lstrip("&").strip(" ：:，,、").strip()
                if 5 <= len(desc) <= 200:
                    amps.append({"type": "ontological", "desc": desc})
                continue
            if line.startswith("..."):
                desc = line[3:].strip(" ：:，,、").strip()
                desc = re.sub(r"^(可继续的方向|可继续追踪|可继续|继续追踪|追踪的方向|追踪)"
                              r"[：:，,、]?\s*", "", desc)
                if 5 <= len(desc) <= 200:
                    threads.append({"desc": desc, "kind": "thread",
                                    "polarity": "both", "why": "（ing 原始标记）"})
                continue
            if line.startswith("/"):
                desc = line.lstrip("/").strip(" ：:，,、").strip()
                desc = re.sub(r"^(正在进入的转化|正在进入|正从|正转向|正在转向|正)"
                              r"[：:，,、]?\s*", "", desc)
                if 5 <= len(desc) <= 200:
                    transitions.append(desc)
        return {"amps": amps, "threads": threads, "transitions": transitions}

    def _recycle_ing_materials(self, pool, ring, layer):
        materials = self._extract_ing_materials(ring)
        stats = {"amps": 0, "threads": 0, "transitions": 0}
        for a in materials["amps"]:
            adesc = a["desc"]
            if len(adesc) < 5:
                continue
            if any(_similar(adesc, x.get("desc", ""), 0.9) for x in pool["amp"]):
                continue
            pool["amp"].append({"type": a.get("type", "ontological"),
                                 "desc": adesc, "layer": layer, "source": "ing"})
            stats["amps"] += 1
        for t in materials["threads"]:
            tdesc = t["desc"]
            if len(tdesc) < 5:
                continue
            if any(_similar(tdesc, x.get("desc", ""), 0.9) for x in pool["threads"]):
                continue
            pool["threads"].append({"desc": tdesc, "kind": "thread",
                                     "polarity": "both",
                                     "why": "（ing 原始标记）",
                                     "layer": layer, "source": "ing"})
            stats["threads"] += 1
        for t in materials["transitions"]:
            item = f"[ing 转化] {t}"
            if item not in pool["meta"]:
                pool["meta"].append(item)
                stats["transitions"] += 1
        return stats

    def _recycle(self, pool, product, product_judgment, layer):
        stats = {"fusion_to_0": 0, "fusion_to_1": 0, "fusion_to_both": 0,
                 "amp_added": 0, "threads_to_0": 0, "threads_to_1": 0,
                 "threads_stay": 0}
        pdesc = str(product.get("desc", "")).strip()
        link = str(product.get("link_to_question", "")).strip()
        pol = product_judgment.get("polarity", "both")
        why_0 = product_judgment.get("why_0", "")
        why_1 = product_judgment.get("why_1", "")
        if pdesc and pdesc != "未定" and len(pdesc) >= 5:
            full_desc = pdesc if not link else f"{pdesc}【归问：{link}】"
            item = {"desc": full_desc, "kind": "startpoint", "source": "fusion",
                    "layer": layer, "link": link, "why_0": why_0, "why_1": why_1,
                    "distance_to_question": product.get("distance_to_question", 1.0)}
            if pol == "0":
                target = "zeros"; stats["fusion_to_0"] = 1
            elif pol == "1":
                target = "ones"; stats["fusion_to_1"] = 1
            else:
                target = "both"; stats["fusion_to_both"] = 1
            if not self._is_dup(item, pool[target]):
                pool[target].append(item)
        for a in product.get("amp", []):
            adesc = str(a.get("desc", "")).strip()
            if not adesc or len(adesc) < 5:
                continue
            atype = str(a.get("type", "ontological")).lower()
            if atype not in AMP_TYPES:
                atype = "ontological"
            if any(_similar(adesc, x.get("desc", ""), 0.8) for x in pool["amp"]):
                continue
            pool["amp"].append({"type": atype, "desc": adesc,
                                 "layer": layer, "source": "he"})
            stats["amp_added"] += 1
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
            if tpol not in ("0", "1", "both"):
                tpol = "both"
            if any(_similar(tdesc, x.get("desc", ""), 0.8) for x in pool["threads"]):
                continue
            item = {"desc": tdesc, "kind": tkind, "polarity": tpol,
                    "why": twhy, "layer": layer, "source": "he"}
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
    # 关键词提取
    # ========================================================
    @staticmethod
    def _extract_key_terms(question):
        toks = _tokenize(question)
        out = []
        for t in toks:
            if 2 <= len(t) <= 4 and t not in _KEYWORD_BLOCKLIST:
                if t[0] not in "的了是在和与或":
                    out.append(t)
        seen = set()
        unique = []
        for t in out:
            if t not in seen:
                seen.add(t)
                unique.append(t)
        return unique[:10]

    @staticmethod
    def _check_probe_keyword_coverage(probes, key_terms):
        if not key_terms:
            return []
        probe_text = " ".join((p.get("desc", "") or "") + " " +
                               (p.get("link", "") or "") for p in probes)
        probe_kw = _kw(probe_text, top_n=30)
        return [t for t in key_terms if t not in probe_kw]

    # ========================================================
    # 探针
    # ========================================================
    def _phase_probe(self, anchor_text, original_question, seed_text,
                      relevant, last_product, last_judgment,
                      untouched_aspects=None, forced_targets=None,
                      min_gain_override=None, key_terms_to_cover=None):
        cfg = self.config["phases"]["probe"]
        model = cfg.get("model") or self.default_model
        zeros_text = "\n".join(
            f"- [{KINDS.get(z.get('kind','concept'),'?')}] {z.get('desc','')}"
            for z in relevant["zeros"][:10]) or "（无）"
        ones_text = "\n".join(
            f"- [{KINDS.get(o.get('kind','concept'),'?')}] {o.get('desc','')}"
            for o in relevant["ones"][:10]) or "（无）"
        amp_text = "\n".join(
            f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}"
            for a in relevant["amp"][:6]) or "（无）"
        untouched_text = "\n".join(f"- {t}" for t in (untouched_aspects or [])) or "（无）"
        forced_text = "\n".join(f"- {t}" for t in (forced_targets or [])) or "（无）"
        keywords_text = "\n".join(f"- {t}" for t in (key_terms_to_cover or [])) or "（无）"

        parts = [
            f"【原始问题（锚点 · 必须回归）】\n{original_question}",
            f"【本层问题锚点重述】\n{anchor_text}",
            f"【本层种子】\n{seed_text}",
            f"【上一层融合产物】\n"
            f"描述: {last_product.get('desc','')}\n"
            f"归问: {last_product.get('link_to_question','')}\n"
            f"极性: {last_judgment.get('polarity','?')}",
            f"【★ 强制目标 · 探针必须直接针对这些】\n{forced_text}",
            f"【尚未触及的方面】\n{untouched_text}",
            f"【★ 问题关键词 · 至少有一个探针涉及】\n{keywords_text}",
            f"【相关 0 池】\n{zeros_text}",
            f"【相关 1 池】\n{ones_text}",
            f"【相关 & 印记】\n{amp_text}",
        ]
        system = (
            "你是【探针 · 自问】阶段。\n"
            "【强制要求】\n"
            "1. 若上方给出了【强制目标】，你必须生成至少一个探针直接针对第一个条目。\n"
            "2. 若上方给出了【问题关键词】，至少有一个探针要明确涉及其中一个。\n"
            "【核心要求】\n"
            "1. 探针必须推进，不能重复上一层内容\n"
            "2. 探针必须能把探索带回原始问题\n"
            "3. 生成 1-3 个探针\n"
            "4. 每个探针必须给出 expected_gain（0.0-1.0）\n"
            "严格 JSON：\n"
            '{"probes": [{"desc": "...", "kind": "question", "why": "...", '
            '"link": "...", "expected_gain": 0.0-1.0}]}\n'
        )
        try:
            raw = self._call(system, "\n\n".join(parts),
                              cfg["temperature"], cfg["max_tokens"],
                              json_mode=True, model=model)
        except Exception:
            return {"probes": [], "_failed": True}
        data = self._parse_json_safe(raw)
        if not isinstance(data, dict):
            return {"probes": [], "_failed": True}
        probes = data.get("probes", [])
        if not isinstance(probes, list):
            probes = []
        min_gain = (min_gain_override if min_gain_override is not None
                    else float(self.config["pool"].get("min_expected_gain", 0.3)))
        normalized = []
        for p in probes:
            if not isinstance(p, dict):
                continue
            desc = str(p.get("desc", "")).strip()
            if not desc or len(desc) < 5 or len(desc) > 120:
                continue
            try:
                gain = float(p.get("expected_gain", 0.5))
            except (ValueError, TypeError):
                gain = 0.5
            gain = max(0.0, min(1.0, gain))
            if gain < min_gain:
                continue
            normalized.append({"desc": desc, "kind": "question",
                                "why": str(p.get("why", "")).strip(),
                                "link": str(p.get("link", "")).strip(),
                                "expected_gain": gain, "source": "llm"})
        if not normalized:
            normalized = self._probe_fallback_from_raw(raw)
            floor_gain = float(self.config["pool"].get("probe_fallback_gain_floor", 0.2))
            for p in normalized:
                p["expected_gain"] = floor_gain
                p["source"] = "fallback"
        return {"probes": normalized, "min_gain_used": min_gain}

    @staticmethod
    def _probe_fallback_from_raw(raw):
        if not raw:
            return []
        s = re.sub(r"[{}\[\]\"]", " ", raw)
        candidates = []
        for m in re.finditer(r"([^。！？\n?]{5,120}[？?])", s):
            q = m.group(1).strip()
            q = re.sub(r"^[\d\s\-•·\.、]+", "", q).strip()
            while True:
                new_q = re.sub(r"^[a-zA-Z_]+\s*[:：]\s*", "", q).strip()
                new_q = re.sub(r"^[\d\s\-•·\.、,]+", "", new_q).strip()
                new_q = re.sub(r"^[:：]+\s*", "", new_q).strip()
                if new_q == q:
                    break
                q = new_q
            if q and 5 <= len(q) <= 120:
                candidates.append(q)
            if len(candidates) >= 3:
                break
        return [{"desc": c, "kind": "question", "why": "（正则 fallback）",
                 "link": "", "expected_gain": 0.2, "source": "fallback"}
                for c in candidates[:3]]

    @staticmethod
    def _probe_covers_untouched(probe, untouched):
        if not untouched:
            return True
        text = (probe.get("desc", "") + " " + probe.get("link", "")).lower()
        for u in untouched:
            u_kw = _kw(u, top_n=8)
            t_kw = _kw(text, top_n=12)
            if u_kw and t_kw:
                if len(u_kw & t_kw) / max(len(u_kw), 1) >= 0.3:
                    return True
            if len(u) >= 6 and (u.lower()[:6] in text or u.lower()[:4] in text):
                return True
        return False

    @staticmethod
    def _is_framework_product(why_text):
        why = (why_text or "").lower()
        return any(m in why for m in _FRAMEWORK_MARKERS)

    # ========================================================
    # [v8.1-3] 可判定通道判据（收紧）
    # ========================================================
    def _check_decidable_channel(self, original_question, product,
                                   decidable_subs):
        if not decidable_subs:
            return {"converged": True, "coverage_ratio": 1.0,
                    "answered": 0, "required_answered": 0,
                    "details": [], "reason_kind": "no_subs",
                    "why": "无可判定子问题"}

        dec_prod = product.get("decidable_product", {}) or {}
        answer = str(dec_prod.get("answer", "")).strip()

        coverage_result = self._check_coverage(
            original_question, product, {"polarity": "?"}, decidable_subs)
        cov_ratio = coverage_result["coverage_ratio"]
        details = coverage_result["coverage_details"]

        # [v8.1-3] 收紧：covered >= 0.6 才算"已回答"
        answered_threshold = float(self.config["pool"].get(
            "decidable_answered_threshold", 0.6))
        answered_count = sum(1 for d in details
                             if d["covered"] >= answered_threshold)

        min_answered = int(self.config["pool"].get("decidable_min_answered", 1))
        cov_threshold = float(self.config["pool"].get(
            "decidable_converge_coverage", 0.7))
        min_cov_partial = float(self.config["pool"].get(
            "decidable_min_coverage_partial", 0.4))
        required_answered = max(min_answered,
                                  math.ceil(len(decidable_subs) * 0.5))

        # [v8.1-3] 双重收敛：完整 or 部分
        if cov_ratio >= cov_threshold:
            converged = True
            reason_kind = "coverage_full"
        elif (answered_count >= required_answered
              and cov_ratio >= min_cov_partial):
            converged = True
            reason_kind = "answered_enough"
        else:
            converged = False
            reason_kind = "not_enough"

        if not answer or len(answer) < 20:
            converged = False
            reason_kind = "no_answer"

        return {"converged": converged,
                "coverage_ratio": cov_ratio,
                "answered": answered_count,
                "required_answered": required_answered,
                "details": details,
                "reason_kind": reason_kind,
                "why": (f"覆盖率 {cov_ratio:.2f}，"
                        f"已答 {answered_count}/{len(decidable_subs)} "
                        f"(需 {required_answered}, cov≥{min_cov_partial}) "
                        f"[{reason_kind}]")}

    # ========================================================
    # [v8.1-4] 不可判定通道判据（空子问题兜底）
    # ========================================================
    def _check_undecidable_channel(self, original_question, product,
                                     undecidable_subs):
        # 若空但有评估阶段的 undecidable_aspects，兜底构造
        if not undecidable_subs:
            und_aspects = self.decidability_result.get("undecidable_aspects", [])
            if und_aspects:
                undecidable_subs = [
                    {"id": i + 1, "question": a, "weight": 0.5,
                     "decidability": "undecidable"}
                    for i, a in enumerate(und_aspects[:5])]
                logger.info("不可判定通道兜底：从 aspects 构造 %d 个子问题",
                            len(undecidable_subs))
            else:
                return {"converged": True, "clarity": 1.0,
                        "structural_amps": [],
                        "why": "无不可判定子问题"}

        und_prod = product.get("undecidable_product", {}) or {}
        structural_amps = und_prod.get("structural_amps", []) or []
        clarity = und_prod.get("clarity", 0.0)
        try:
            clarity = float(clarity)
        except (ValueError, TypeError):
            clarity = 0.0
        clarity = max(0.0, min(1.0, clarity))

        min_struct = int(self.config["pool"].get(
            "undecidable_min_structural_amps", 2))
        min_clarity = float(self.config["pool"].get(
            "undecidable_min_clarity", 0.6))

        converged = (len(structural_amps) >= min_struct
                     and clarity >= min_clarity)
        return {"converged": converged,
                "clarity": clarity,
                "structural_amps": structural_amps,
                "subs": undecidable_subs,
                "why": (f"结构性 & {len(structural_amps)} 条，"
                        f"清晰度 {clarity:.2f}")}

    # ========================================================
    # [v8.1-5] 双通道渲染（明确层数）
    # ========================================================
    def _render_dual_view(self, question, layers_data, pool, stop_reason,
                            dec_tracker, und_tracker,
                            decidable_subs, undecidable_subs,
                            perspective_cfg=None):
        actual_layer_count = len(layers_data)
        products_text = []
        for ld in layers_data:
            n = ld["layer"]
            p = ld.get("product", {})
            j = ld.get("product_judgment", {})
            pol = j.get("polarity", "?")
            dec_q = ld.get("dec_qdist", None)
            und_q = ld.get("und_qdist", None)
            dist_str = ""
            if isinstance(dec_q, (int, float)):
                dist_str += f" dec={dec_q:.2f}"
            if isinstance(und_q, (int, float)):
                dist_str += f" und={und_q:.2f}"
            products_text.append(
                f"第 {n} 层 · [{pol}]{dist_str} {p.get('desc','')}")

        dec_answers = []
        for ld in layers_data:
            dp = ld.get("product", {}).get("decidable_product", {}) or {}
            ans = dp.get("answer", "")
            if ans and len(ans) > 20:
                dec_answers.append({
                    "layer": ld["layer"],
                    "answer": ans,
                    "answered_sub_ids": dp.get("answered_sub_ids", []),
                    "evidence": dp.get("evidence", []),
                })

        und_structs = []
        for ld in layers_data:
            up = ld.get("product", {}).get("undecidable_product", {}) or {}
            for sa in up.get("structural_amps", []):
                und_structs.append({"layer": ld["layer"], "amp": sa})

        amp_text = "\n".join(
            f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}"
            for a in pool["amp"][-15:]) or "（无 & 印记）"
        both_threads = [t for t in pool["threads"] if t.get("polarity") == "both"]
        threads_text = "\n".join(f"- {t.get('desc','')}" for t in both_threads[-8:]) or "（无）"

        dec_lines = [f"{sq['id']}. {sq['question']}" for sq in decidable_subs]
        dec_subs_text = "\n".join(dec_lines) or "（无）"
        und_lines = [f"{sq['id']}. {sq['question']}" for sq in undecidable_subs]
        und_subs_text = "\n".join(und_lines) or "（无）"

        dec_answers_text = ""
        seen_answers = []
        for da in dec_answers:
            ans = da["answer"]
            if any(_similar(ans, s, 0.8) for s in seen_answers):
                continue
            seen_answers.append(ans)
            dec_answers_text += f"\n【第 {da['layer']} 层回答】\n{ans}\n"
            if da.get("evidence"):
                dec_answers_text += "证据：\n"
                for ev in da["evidence"][:2]:
                    dec_answers_text += f"  - {ev}\n"

        und_structs_text = ""
        seen_structs = []
        for us in und_structs:
            if any(_similar(us["amp"], s, 0.8) for s in seen_structs):
                continue
            seen_structs.append(us["amp"])
            und_structs_text += f"- {us['amp']}\n"

        dec_state = dec_tracker.get_state()
        und_state = und_tracker.get_state()

        # [v8.1-5] 动态层数提示
        if actual_layer_count == 1:
            trace_hint = "本次探索**只有 1 层**。螺旋轨迹部分只需 1 条。不要编造第 2、3、4 层。"
        else:
            trace_hint = (f"本次探索**共 {actual_layer_count} 层**。"
                           f"螺旋轨迹部分写 {actual_layer_count} 条，"
                           f"每层一条，不要多也不要少。")

        prompt = f"""你是 DGTF 的【双通道合并回答生成者】。

【★ 事实约束 · 最重要】
本次探索**实际只有 {actual_layer_count} 层**。
不要编造不存在的层。
"螺旋轨迹"部分就写这 {actual_layer_count} 层的实际情况。

【原始问题】
{question}

【安住原因】
{stop_reason}

【可判定通道状态】
收敛：{dec_state['converged']} | 停滞：{dec_state['stall_streak']} | 最终距离：{dec_state['last_qdist']:.2f}

【不可判定通道状态】
收敛：{und_state['converged']} | 停滞：{und_state['stall_streak']} | 最终距离：{und_state['last_qdist']:.2f}

【可判定子问题】
{dec_subs_text}

【不可判定子问题】
{und_subs_text}

【各层产物】
{chr(10).join(products_text)}

【可判定通道的答案汇总】
{dec_answers_text or "（无可判定答案）"}

【不可判定通道的结构汇总】
{und_structs_text or "（无结构性 &）"}

【& 印记】
{amp_text}

【悬空线头】
{threads_text}

════════════════════════════════════════════════════════════
严格四段输出：

## 一、可判定部分 · 直接回答
针对可判定子问题，给出直接、可检验的答案。
若有多个子问题，逐条编号回答。
若某子问题未完全回答，说明还缺什么。

## 二、不可判定部分 · 结构揭示
针对不可判定子问题，逐条揭示其不可判定的结构。
每条说清：它为什么不可判定 / 与之相处的方式。
若子问题列表为"（无）"，此段写"本次无显式不可判定子问题"，然后基于 & 印记揭示隐含的结构。

## 三、螺旋轨迹
{trace_hint}
格式：第N层：[极性] 产物 → 对原始问题推进了什么

## 四、& 张力与悬空线头
- 逐条列出 & 印记
- 3-5 条悬空线头

【长度约束】四段齐全，总计不超过 2000 字。
════════════════════════════════════════════════════════════
"""
        render_cfg = self.config["phases"].get("render_dual", {})
        max_tokens = int(render_cfg.get("max_tokens", 9000))
        system_base = ("你是 DGTF 的【双通道合并回答生成者】。"
                        "可判定的给答案，不可判定的揭示结构。")
        if perspective_cfg and perspective_cfg.get("language_boundary"):
            system_base += "\n\n【本视角的语域倾向】\n" + perspective_cfg["language_boundary"]

        try:
            return self._call(system=system_base, user=prompt, temperature=0.5,
                              max_tokens=max_tokens, model=self.reasoner_model)
        except Exception as e:
            logger.warning("双通道渲染失败（reasoner）：%s", e)
            try:
                return self._call(system=system_base, user=prompt, temperature=0.5,
                                  max_tokens=max_tokens, model=self.default_model)
            except Exception as e2:
                return "（双通道渲染失败）"

    def _print_crystal(self, crystal):
        if not crystal:
            return
        print(f"\n{'=' * 64}\n💎 归用 · 结晶 · 落地成果\n{'=' * 64}")
        if "plain" in crystal and crystal["plain"]:
            print(f"\n【一、大白话】\n{'─' * 64}")
            print(crystal["plain"])
        if "steps" in crystal:
            s = crystal["steps"]
            print(f"\n【二、可操作步骤】\n{'─' * 64}")
            if not isinstance(s, dict) or not s.get("applicable", False):
                print(f"  ⊘ 不适合转为可操作步骤。")
                if isinstance(s, dict):
                    print(f"    原因：{s.get('inapplicable_reason', '未说明')}")
            else:
                print(f"  目标：{s.get('goal', '')}")
                for st in s.get("steps", []):
                    print(f"    {st.get('n','?')}. {st.get('action','')}")
                    if st.get("verify"):
                        print(f"       验收：{st['verify']}")
        if "code" in crystal:
            c = crystal["code"]
            print(f"\n【三、可执行代码】\n{'─' * 64}")
            if not isinstance(c, dict) or not c.get("applicable", False):
                print(f"  ⊘ 不适合转为可执行代码。")
                if isinstance(c, dict) and c.get("inapplicable_reason"):
                    print(f"    原因：{c['inapplicable_reason']}")
            else:
                print(f"  语言：{c.get('language','python')}")
                print(f"\n  ```{c.get('language','python')}")
                print(c.get("code", ""))
                print(f"  ```")
        if "insight" in crystal:
            ins = crystal["insight"]
            insights = ins.get("insights", []) if isinstance(ins, dict) else []
            print(f"\n【四、启发延伸】\n{'─' * 64}")
            for i, item in enumerate(insights, 1):
                print(f"  {i}. 洞察：{item.get('insight','')}")
                print(f"     场景：{item.get('scenario','')}")
                print(f"     提醒：{item.get('caution','')}")
        print(f"\n{'=' * 64}\n")

    # ========================================================
    # 螺旋核心（双通道）
    # ========================================================
    def _spiral_core(self, question, mode_cfg, origin="zero",
                      perspective_cfg=None, search_enabled=False,
                      web_search=None, verbose=True, show_dual_judge=True,
                      on_layer_pause=None, on_soft_max_reached=None,
                      sub_questions=None):
        soft_max = int(mode_cfg["soft_max"])
        hard_max = int(mode_cfg["hard_max"])

        if sub_questions is None:
            if not self.sub_questions:
                if verbose:
                    print(f"\n🔎 [问题拆解]...")
                self.sub_questions = self._decompose_question(question)
                if verbose:
                    if self.sub_questions:
                        for sq in self.sub_questions:
                            dec = sq.get("decidability", "decidable")
                            print(f"   {sq['id']}. [{dec}] {sq['question']}")
                    else:
                        print(f"   ⚠️ 未拆解出子问题")
            sub_questions = list(self.sub_questions)

        decidable_subs = [sq for sq in sub_questions
                          if sq.get("decidability", "decidable") == "decidable"]
        undecidable_subs = [sq for sq in sub_questions
                            if sq.get("decidability") == "undecidable"]

        stall_limit = int(self.config["pool"].get("stall_streak_limit", 2))
        min_improve = float(self.config["pool"].get("min_distance_improvement", 0.03))
        dec_tracker = ChannelTracker("decidable", stall_limit, min_improve)
        und_tracker = ChannelTracker("undecidable", stall_limit, min_improve)

        pool: Dict[str, Any] = {
            "zeros": [], "ones": [], "both": [],
            "amp": [], "threads": [], "meta": [], "external": [],
        }
        layers_data: List[dict] = []
        prev_products: List[dict] = []
        growth_history: List[dict] = []
        saturation_streak = 0
        framework_streak = 0
        probe_fallback_streak = 0
        seed_text = question
        stop_reason = ""
        stop_kind = "max"
        anchor_history = []
        key_terms = self._extract_key_terms(question)

        def vp(*args, **kwargs):
            if verbose:
                print(*args, **kwargs)

        layer = 1
        while True:
            while True:
                if layer > hard_max:
                    stop_reason = f"已达硬上限 {hard_max} 层"
                    stop_kind = "hard_max"
                    vp(f"\n🌙 {stop_reason}")
                    break

                vp(f"\n🪞 [问题锚点重述]...")
                anchor = self._re_anchor_question(question, seed_text, pool,
                                                    prev_products, layer)
                anchor_text = anchor.get("restated", question)
                anchor_history.append(anchor)
                vp(f"   重述：{anchor_text}")
                if anchor.get("untouched"):
                    vp(f"   未触及：{' | '.join(anchor['untouched'])}")

                top_k = self.config["pool"].get("retrieve_top_k", 15)
                retrieve_seed = f"{question}\n{anchor_text}\n{seed_text}"
                relevant = self._retrieve_relevant(pool, retrieve_seed, top_k)
                pool_stats_before = self._pool_health(pool)

                vp(f"\n🌀 ══════ 第 {layer} 层 · 双通道 ══════")
                vp(f"   原始问题: {question[:60]}{'...' if len(question) > 60 else ''}")
                vp(f"   本层种子: {seed_text[:80]}{'...' if len(seed_text) > 80 else ''}")
                vp(f"   池: 0有{pool_stats_before['zeros']} "
                   f"1有{pool_stats_before['ones']} "
                   f"both有{pool_stats_before['both']} "
                   f"| &{pool_stats_before['amp']} "
                   f"| 线头{pool_stats_before['threads']}")
                vp(f"   双通道：可判定 {len(decidable_subs)} 子问题 | "
                   f"不可判定 {len(undecidable_subs)} 子问题")

                external_facts = []
                if search_enabled and web_search:
                    query = WebSearch.build_query(question, seed_text)
                    vp(f"\n🌐 [联网] 查询：{query}")
                    external_facts = web_search.search(query)
                    vp(f"   ✓ 获取 {len(external_facts)} 条")
                    for r in external_facts:
                        url = r.get("url", "")
                        if not url:
                            continue
                        if any(x.get("url") == url for x in pool["external"]):
                            continue
                        pool["external"].append({"title": r.get("title", ""),
                                                   "url": url,
                                                   "snippet": r.get("snippet", ""),
                                                   "layer": layer})

                vp(f"\n🌌 [展开] 阴阳两视角...")
                if origin == "one":
                    r_yang = self._expand_yang_view(anchor_text, question, seed_text,
                                                      relevant, external_facts, perspective_cfg)
                    vp(f"\n☀️ [阳视角]\n{r_yang}\n")
                    candidates_yang = self._extract_items(r_yang)
                    r_yin = self._expand_yin_view(anchor_text, question, seed_text,
                                                    relevant, perspective_cfg)
                    vp(f"\n💧 [阴视角]\n{r_yin}\n")
                    candidates_yin = self._extract_items(r_yin)
                elif origin == "all":
                    all_seed = f"【all 起点】从全息看：{seed_text}"
                    r_yin = self._expand_yin_view(anchor_text, question, all_seed,
                                                    relevant, perspective_cfg)
                    vp(f"\n💧 [阴视角]\n{r_yin}\n")
                    candidates_yin = self._extract_items(r_yin)
                    r_yang = self._expand_yang_view(anchor_text, question, all_seed,
                                                      relevant, external_facts, perspective_cfg)
                    vp(f"\n☀️ [阳视角]\n{r_yang}\n")
                    candidates_yang = self._extract_items(r_yang)
                else:
                    r_yin = self._expand_yin_view(anchor_text, question, seed_text,
                                                    relevant, perspective_cfg)
                    vp(f"\n💧 [阴视角]\n{r_yin}\n")
                    candidates_yin = self._extract_items(r_yin)
                    r_yang = self._expand_yang_view(anchor_text, question, seed_text,
                                                      relevant, external_facts, perspective_cfg)
                    vp(f"\n☀️ [阳视角]\n{r_yang}\n")
                    candidates_yang = self._extract_items(r_yang)

                all_candidates = []
                seen_descs = []
                for c in candidates_yin + candidates_yang:
                    d = c.get("desc", "")
                    if any(d == s or d in s or s in d for s in seen_descs):
                        continue
                    seen_descs.append(d)
                    all_candidates.append(c)
                vp(f"   📋 候选共 {len(all_candidates)} 条")

                vp(f"\n🔮 [对偶判断]...")
                judged = self._dual_judge(anchor_text, question, seed_text, all_candidates)
                for i, j in enumerate(judged, 1):
                    pol = j.get("polarity", "both")
                    pol_label = {"0": "0", "1": "1", "both": "both"}[pol]
                    k = KINDS.get(j.get("kind", "concept"), "?")
                    vp(f"   [{i}] [{k}][{pol_label}] {j.get('desc','')}")
                    if show_dual_judge:
                        w0, w1 = j.get("why_0", ""), j.get("why_1", "")
                        if w0:
                            vp(f"       阴视：{w0}")
                        if w1:
                            vp(f"       阳视：{w1}")

                z_items = [j for j in judged if j.get("polarity") == "0"]
                o_items = [j for j in judged if j.get("polarity") == "1"]
                b_items = [j for j in judged if j.get("polarity") == "both"]
                az = self._merge_into_pool(pool, z_items, "zeros", "expand", layer)
                ao = self._merge_into_pool(pool, o_items, "ones", "expand", layer)
                ab = self._merge_into_pool(pool, b_items, "both", "expand", layer)
                vp(f"   ➕ 归入：0 增 {az} | 1 增 {ao} | both 增 {ab}")

                vp(f"\n🌀 [ing · 修行对撞]...")
                ring = self._phase_ing(anchor_text, question, seed_text, relevant,
                                        pool, short=False, perspective_cfg=perspective_cfg)
                ring = self._check_and_retry_ing(ring, anchor_text, question,
                                                   seed_text, relevant, pool)
                if not ring or len(ring.strip()) < 100:
                    ring = f"（本层 ing 未生成）\n\n{seed_text}"
                vp(f"\n   🔥 [ing·修行]\n{ring}\n")

                vp(f"🧘 [& · 双通道融合]...")
                product = self._phase_he_dual(
                    anchor_text, question, seed_text, ring, relevant,
                    decidable_subs=decidable_subs,
                    undecidable_subs=undecidable_subs,
                )
                pdesc = product.get("desc", "")
                plink = product.get("link_to_question", "")
                dec_prod = product.get("decidable_product", {}) or {}
                und_prod = product.get("undecidable_product", {}) or {}

                vp(f"\n   ✨ [综合产物] {pdesc}")
                vp(f"      归问：{plink}")
                if dec_prod.get("answer"):
                    ans_short = dec_prod["answer"][:100]
                    vp(f"   📗 [可判定通道] {ans_short}...")
                    if dec_prod.get("answered_sub_ids"):
                        vp(f"      回答子问题：{dec_prod['answered_sub_ids']}")
                if und_prod.get("structural_amps"):
                    vp(f"   📘 [不可判定通道] "
                       f"{len(und_prod['structural_amps'])} 条结构性 &，"
                       f"清晰度 {und_prod.get('clarity', 0):.2f}")

                vp(f"\n💬 [产物大白话]...")
                product_plain = self._explain_product(question, product)
                if product_plain:
                    vp(f"   → {product_plain}")
                product["plain_explain"] = product_plain

                threads_raw = product.get("threads", [])
                thread_candidates = []
                for t in threads_raw:
                    if isinstance(t, dict):
                        td = str(t.get("desc", "")).strip()
                        if td:
                            thread_candidates.append({"desc": td,
                                                       "kind": str(t.get("kind", "concept")).lower()})
                combined_candidates = [{"desc": pdesc, "kind": "startpoint"}]
                combined_candidates.extend(thread_candidates)
                vp(f"\n🔮 [对偶判断 · 产物]...")
                combined_judged = self._dual_judge(anchor_text, question, seed_text,
                                                    combined_candidates)
                product_judgment = (combined_judged[0] if combined_judged
                                     else {"polarity": "both", "why_0": "", "why_1": ""})
                thread_judged = combined_judged[1:] if len(combined_judged) > 1 else []
                ppol = product_judgment.get("polarity", "both")
                pol_label = {"0": "0", "1": "1", "both": "both"}[ppol]
                vp(f"   → 极性：{pol_label}")
                if show_dual_judge:
                    vp(f"      阴视：{product_judgment.get('why_0','')}")
                    vp(f"      阳视：{product_judgment.get('why_1','')}")
                if thread_candidates:
                    new_threads = []
                    for i, t in enumerate(thread_candidates):
                        if i < len(thread_judged):
                            j = thread_judged[i]
                            new_threads.append({"desc": t["desc"], "kind": t["kind"],
                                                 "polarity": j.get("polarity", "both"),
                                                 "why": (f"阴视：{j.get('why_0','')[:40]}；"
                                                         f"阳视：{j.get('why_1','')[:40]}")})
                    product["threads"] = new_threads

                vp(f"\n♻️  [回流]...")
                stats = self._recycle(pool, product, product_judgment, layer)
                vp(f"   → 归0 {stats['fusion_to_0']} | 归1 {stats['fusion_to_1']} | "
                   f"归both {stats['fusion_to_both']}")
                ing_stats = self._recycle_ing_materials(pool, ring, layer)
                vp(f"   → ing 原材料：& {ing_stats['amps']} | ... {ing_stats['threads']}")

                re_eval_result = self._re_evaluate_pool(question, pool, layer)
                if re_eval_result["moved"] > 0:
                    vp(f"\n🔄 [极性重估] 移动 {re_eval_result['moved']} 条")

                compress_every = self.config["pool"].get("compress_every_n", 1)
                if layer % compress_every == 0:
                    self._compress_pool(pool)

                pool_stats_after = self._pool_health(pool)
                growth = {"layer": layer,
                          "total": (pool_stats_after["total"] - pool_stats_before["total"]),
                          "zeros": pool_stats_after["zeros"],
                          "ones": pool_stats_after["ones"],
                          "both": pool_stats_after["both"]}
                growth_history.append(growth)

                # ============ 双通道判据 ============
                vp(f"\n🔍 [双通道判据]...")
                dec_check = self._check_decidable_channel(
                    question, product, decidable_subs)
                und_check = self._check_undecidable_channel(
                    question, product, undecidable_subs)

                vp(f"   📗 [可判定通道] {dec_check['why']} | "
                   f"converged={dec_check['converged']}")
                vp(f"   📘 [不可判定通道] {und_check['why']} | "
                   f"converged={und_check['converged']}")

                # [v8.1-4] 更新 undecidable_subs（如兜底构造）
                if und_check.get("subs") and not undecidable_subs:
                    undecidable_subs = und_check["subs"]
                    vp(f"   📘 不可判定子问题兜底：{len(undecidable_subs)} 条")

                dec_update = dec_tracker.update_decidable(
                    dec_check["coverage_ratio"], dec_check["answered"])
                und_update = und_tracker.update_undecidable(
                    und_check["structural_amps"], und_check["clarity"])
                vp(f"   📏 可判定距离：{dec_update['qdist']:.2f} "
                   f"(停滞 {dec_update['stall_streak']})")
                vp(f"   📏 不可判定距离：{und_update['qdist']:.2f} "
                   f"(停滞 {und_update['stall_streak']})")

                # 产物相似度检测
                stall_similar = False
                if len(prev_products) >= 1:
                    prev_desc = prev_products[-1].get("desc", "")
                    sim_thresh = float(self.config["pool"].get(
                        "stall_similarity_threshold", 0.7))
                    if _similar(prev_desc, pdesc, sim_thresh):
                        stall_similar = True
                        vp(f"   ⚠️ 与上一层产物高度相似")

                # 加框架检测
                is_framework = self._is_framework_product(
                    f"{dec_check.get('why','')} {und_check.get('why','')} "
                    f"{product.get('reason','')}")
                if dec_check["converged"] or und_check["converged"]:
                    is_framework = False
                if is_framework:
                    framework_streak += 1
                else:
                    framework_streak = 0

                product_with_pol = dict(product)
                product_with_pol["polarity"] = ppol
                product_with_pol["why_0"] = product_judgment.get("why_0", "")
                product_with_pol["why_1"] = product_judgment.get("why_1", "")

                layers_data.append({
                    "layer": layer, "anchor": anchor, "seed": seed_text,
                    "external_facts_count": len(external_facts),
                    "expand_yin_raw": r_yin, "expand_yang_raw": r_yang,
                    "candidates": all_candidates, "judged": judged,
                    "ing": ring, "product": product_with_pol,
                    "product_judgment": product_judgment,
                    "dec_check": dec_check, "und_check": und_check,
                    "recycle_stats": stats, "re_eval": re_eval_result,
                    "growth": growth,
                    "is_framework": is_framework,
                    "framework_streak": framework_streak,
                    "stall_similar": stall_similar,
                    "dec_qdist": dec_update["qdist"],
                    "und_qdist": und_update["qdist"],
                    "probes": [],
                })
                prev_products.append(product_with_pol)

                # 标记通道收敛
                if dec_check["converged"] and not dec_tracker.converged:
                    dec_tracker.mark_converged(layer)
                    vp(f"\n   ✅ 可判定通道收敛（第 {layer} 层）")
                if und_check["converged"] and not und_tracker.converged:
                    und_tracker.mark_converged(layer)
                    vp(f"\n   ✅ 不可判定通道收敛（第 {layer} 层）")

                # [v8.1-7] 双通道收敛保护
                min_dual = int(self.config["pool"].get("min_dual_converge_layers", 2))
                if dec_tracker.converged and und_tracker.converged:
                    if (dec_tracker.confirmation_layer is None
                            and layer < min_dual):
                        # 记录需要确认，重置 converged 以再跑一层
                        dec_tracker.reset_convergence_for_confirmation()
                        und_tracker.reset_convergence_for_confirmation()
                        vp(f"\n   ⚠️ 双通道均收敛但层数 < {min_dual}，"
                           f"再跑 1 层确认")
                        # 不 break，继续
                    else:
                        stop_reason = (f"第 {layer} 层：双通道均收敛 "
                                        f"(dec@L{dec_tracker.converged_layer}, "
                                        f"und@L{und_tracker.converged_layer})")
                        vp(f"\n🌈 {stop_reason}")
                        stop_kind = "dual_converged"
                        break

                # 双通道停滞
                if dec_tracker.is_stalled() and und_tracker.is_stalled():
                    stop_reason = (f"第 {layer} 层：双通道均停滞 "
                                    f"(dec stall={dec_tracker.stall_streak}, "
                                    f"und stall={und_tracker.stall_streak})")
                    vp(f"\n🌙 {stop_reason}")
                    stop_kind = "dual_stalled"
                    break

                if stall_similar:
                    stop_reason = f"第 {layer} 层：产物与上一层相似，自然安住"
                    vp(f"\n🌙 {stop_reason}")
                    stop_kind = "stalled_similar"
                    break

                fw_limit = int(self.config["pool"].get("framework_streak_limit_partial", 3))
                if framework_streak >= fw_limit:
                    stop_reason = (f"第 {layer} 层：连续 {framework_streak} 层加框架，"
                                    f"自然安住")
                    vp(f"\n🌙 {stop_reason}")
                    stop_kind = "framework_stall"
                    break

                eps = self.config["pool"].get("growth_epsilon", 5)
                sat_streak = self.config["pool"].get("saturation_streak", 2)
                if growth["total"] < eps:
                    saturation_streak += 1
                    if saturation_streak >= sat_streak:
                        stop_reason = f"第 {layer} 层：池子连续饱和"
                        vp(f"\n🌙 {stop_reason}")
                        stop_kind = "saturated"
                        break
                else:
                    saturation_streak = 0

                if on_layer_pause is not None:
                    try:
                        decision = on_layer_pause(layer, pool_stats_after,
                                                    product_with_pol, {"why": "双通道"})
                    except Exception:
                        decision = "continue"
                    if decision == "stop":
                        stop_reason = f"第 {layer} 层：用户选择安住"
                        vp(f"\n🌙 {stop_reason}")
                        stop_kind = "user"
                        break

                if layer >= soft_max:
                    stop_reason = f"第 {layer} 层：软上限 {soft_max} 到"
                    vp(f"\n🌙 {stop_reason}")
                    stop_kind = "soft_max"
                    break

                # ============ 探针生成 ============
                vp(f"\n🌱 [探针 · 自问]...")
                forced_targets = []
                if dec_check.get("details"):
                    low_cov = sorted(
                        [c for c in dec_check["details"] if c["covered"] < 0.5],
                        key=lambda x: x["covered"]
                    )[:int(self.config["pool"].get("probe_forced_targets_n", 2))]
                    forced_targets = [c["question"] for c in low_cov]
                    if forced_targets:
                        vp(f"   🎯 强制目标（低覆盖可判定子问题）：")
                        for t in forced_targets:
                            vp(f"      - {t}")

                untouched = anchor.get("untouched", [])

                missing_kw = []
                if key_terms and layers_data and layers_data[-1].get("probes"):
                    prev_probes = layers_data[-1]["probes"]
                    missing_kw = self._check_probe_keyword_coverage(prev_probes, key_terms)
                    if missing_kw:
                        vp(f"   🔑 关键词未覆盖：{' | '.join(missing_kw[:3])}")

                min_gain_override = None
                if probe_fallback_streak >= int(self.config["pool"].get(
                        "probe_fallback_streak_limit", 2)):
                    min_gain_override = float(self.config["pool"].get(
                        "probe_fallback_gain_floor", 0.2))

                relevant_for_probe = self._retrieve_relevant(pool, retrieve_seed, top_k)
                probe_data = self._phase_probe(
                    anchor_text, question, seed_text, relevant_for_probe,
                    product_with_pol, product_judgment,
                    untouched_aspects=untouched,
                    forced_targets=forced_targets + missing_kw[:2],
                    min_gain_override=min_gain_override,
                    key_terms_to_cover=key_terms if missing_kw else None,
                )
                probes = probe_data.get("probes", [])

                if probes and untouched:
                    covered = any(self._probe_covers_untouched(p, untouched)
                                   for p in probes)
                    if not covered:
                        vp(f"   ⚠️ 探针未覆盖 untouched，重试...")
                        probe_data2 = self._phase_probe(
                            anchor_text, question, seed_text, relevant_for_probe,
                            product_with_pol, product_judgment,
                            untouched_aspects=untouched,
                            forced_targets=untouched[:2] + forced_targets,
                            min_gain_override=min_gain_override,
                            key_terms_to_cover=key_terms,
                        )
                        probes2 = probe_data2.get("probes", [])
                        if probes2:
                            probes = probes2

                if probes:
                    all_fallback = all(p.get("source") == "fallback" for p in probes)
                    if all_fallback:
                        probe_fallback_streak += 1
                    else:
                        probe_fallback_streak = 0

                if not probes:
                    vp("   ⚠️ 探针生成失败，用产物作为种子")
                    untouched_str = " | ".join(anchor.get("untouched", []))
                    seed_text = (f"【上一层产物】[{ppol}] {pdesc}\n"
                                 f"归问：{plink}\n"
                                 f"未触及：{untouched_str}")
                else:
                    vp(f"   🌱 生发 {len(probes)} 个探针")
                    probe_candidates = [{"desc": p["desc"], "kind": "question"}
                                         for p in probes]
                    probe_judged = self._dual_judge(anchor_text, question, seed_text,
                                                     probe_candidates)
                    for i, p in enumerate(probes):
                        if i < len(probe_judged):
                            p["polarity"] = probe_judged[i].get("polarity", "both")
                            p["why_0"] = probe_judged[i].get("why_0", "")
                            p["why_1"] = probe_judged[i].get("why_1", "")
                    for i, pr in enumerate(probes, 1):
                        pol = pr.get("polarity", "both")
                        pol_label = {"0": "0", "1": "1", "both": "both"}[pol]
                        vp(f"      [{i}] [{pol_label}] "
                           f"gain={pr.get('expected_gain',0):.2f} "
                           f"src={pr.get('source','?')} {pr['desc']}")
                    probes.sort(key=lambda x: -x.get("expected_gain", 0))
                    for pol_key, target in [("0", "zeros"), ("1", "ones"), ("both", "both")]:
                        items = [p for p in probes if p.get("polarity") == pol_key]
                        self._merge_into_pool(pool, items, target, "probe", layer)
                    first_probe = probes[0]
                    untouched_str = " | ".join(anchor.get("untouched", []))
                    seed_text = (f"【上一层产物】[{ppol}] {pdesc}\n"
                                 f"【归问】{plink}\n"
                                 f"【未触及】{untouched_str}\n\n"
                                 f"【自问探针 · {first_probe.get('polarity','?')} "
                                 f"(gain={first_probe.get('expected_gain',0):.2f})】\n"
                                 f"{first_probe['desc']}\n\n"
                                 f"【探针归问】{first_probe.get('link', '')}")

                layers_data[-1]["probes"] = probes
                layers_data[-1]["forced_targets"] = forced_targets
                vp(f"\n   ... 螺旋递归 → 第 {layer + 1} 层")
                layer += 1

            if stop_kind in ("dual_converged", "dual_stalled", "user",
                              "stalled_similar", "framework_stall",
                              "saturated", "hard_max"):
                break

            if on_soft_max_reached is None:
                break

            try:
                new_soft = on_soft_max_reached(layer, soft_max, hard_max, prev_products)
            except Exception:
                new_soft = None

            if new_soft is None:
                stop_reason = f"第 {layer} 层：用户选择停止"
                vp(f"\n🌙 {stop_reason}")
                stop_kind = "user"
                break

            vp(f"\n📈 用户继续：软上限 {soft_max} → {new_soft}")
            soft_max = new_soft
            if new_soft > hard_max:
                hard_max = new_soft
            saturation_streak = 0
            framework_streak = 0
            layer += 1

        return {
            "layers_data": layers_data,
            "pool": pool,
            "prev_products": prev_products,
            "growth_history": growth_history,
            "stop_reason": stop_reason,
            "stop_kind": stop_kind,
            "anchor_history": anchor_history,
            "dec_tracker": dec_tracker,
            "und_tracker": und_tracker,
            "decidable_subs": decidable_subs,
            "undecidable_subs": undecidable_subs,
        }

    # ========================================================
    # [v8.1-6] 第二视角层数修复
    # ========================================================
    def _run_second_perspective(self, question, main_layers, main_dec_subs,
                                  main_und_subs):
        sp_cfg = self.config.get("second_perspective", {})
        if not sp_cfg.get("enabled"):
            return None
        perspective_key = sp_cfg.get("perspective", "buddhist")
        perspective_cfg = sp_cfg.get("perspectives", {}).get(perspective_key)
        if not perspective_cfg:
            return None

        max_layers = int(sp_cfg.get("max_layers", 3))
        # [v8.1-6] 层数与主视角对齐
        if main_layers <= 1:
            second_max = 1
        elif main_layers <= 2:
            second_max = 2
        elif main_layers <= 4:
            second_max = main_layers
        else:
            second_max = max_layers
        second_max = min(second_max, max(1, main_layers))

        mode_cfg = {"label": f"第二视角 · {perspective_cfg.get('name', perspective_key)}",
                    "description": f"跨视角复核（上限 {second_max} 层）",
                    "soft_max": second_max, "hard_max": second_max}
        print(f"\n🔭 ══════ 第二视角系统 · "
              f"{perspective_cfg.get('name', perspective_key)} ══════")
        print(f"   上限 {second_max} 层（主视角 {main_layers} 层）| 双通道")
        print(f"   ⚠️ 第二视角没有否决权")

        core = self._spiral_core(
            question=question, mode_cfg=mode_cfg, origin="zero",
            perspective_cfg=perspective_cfg, search_enabled=False,
            web_search=None, verbose=False, show_dual_judge=False,
            on_layer_pause=None, on_soft_max_reached=None,
            sub_questions=list(main_dec_subs + main_und_subs))
        layers_data = core["layers_data"]
        if not layers_data:
            return None

        dec_tracker = core["dec_tracker"]
        und_tracker = core["und_tracker"]
        dec_subs = core["decidable_subs"]
        und_subs = core["undecidable_subs"]

        all_view = self._render_dual_view(
            question, layers_data, core["pool"], core["stop_reason"],
            dec_tracker, und_tracker, dec_subs, und_subs, perspective_cfg)

        is_all = dec_tracker.converged and und_tracker.converged
        print(f"\n🔭 第二视角：dec_conv={dec_tracker.converged} | "
              f"und_conv={und_tracker.converged}")

        return {"perspective": perspective_key,
                "perspective_name": perspective_cfg.get("name", perspective_key),
                "layers_data": layers_data, "pool": core["pool"],
                "stop_reason": core["stop_reason"], "stop_kind": core["stop_kind"],
                "is_all": is_all,
                "confidence": 0.8 if is_all else 0.5,
                "answer_quality": 0.8 if is_all else 0.5,
                "all_view": all_view,
                "prev_products": core["prev_products"],
                "dec_converged": dec_tracker.converged,
                "und_converged": und_tracker.converged}

    def _align_views(self, question, all_a, all_b,
                      name_a="主视角", name_b="第二视角"):
        sp_cfg = self.config.get("second_perspective", {})
        model = sp_cfg.get("align_model") or self.reasoner_model
        system = f'''你是【跨视角对齐判定】。
判断两个回答是否指向同一个方向。
五种对齐状态：same / subset / complementary / divergent / orthogonal
严格 JSON：
{{
  "align": "same|subset|complementary|divergent|orthogonal",
  "explain": "80字内",
  "shared_points": ["..."],
  "diff_points": [{{"point": "...", "side_a": "...", "side_b": "..."}}]
}}
'''
        user = (f"【原始问题】\n{question}\n\n"
                f"【{name_a}的回答】\n{all_a}\n\n"
                f"【{name_b}的回答】\n{all_b}\n")
        try:
            raw = self._call(system=system, user=user,
                              temperature=float(sp_cfg.get("align_temperature", 0.3)),
                              max_tokens=int(sp_cfg.get("align_max_tokens", 1500)),
                              json_mode=True, model=model)
        except Exception as e:
            return {"align": "unknown", "explain": f"判定失败：{e}",
                    "shared_points": [], "diff_points": []}
        data = self._parse_json_safe(raw)
        if not isinstance(data, dict):
            return {"align": "unknown", "explain": "JSON 解析失败",
                    "shared_points": [], "diff_points": []}
        align = str(data.get("align", "unknown")).lower()
        if align not in ("same", "subset", "complementary", "divergent", "orthogonal"):
            align = "unknown"
        shared = data.get("shared_points", [])
        diffs = data.get("diff_points", [])
        if not isinstance(shared, list):
            shared = []
        if not isinstance(diffs, list):
            diffs = []
        return {"align": align,
                "explain": str(data.get("explain", ""))[:200],
                "shared_points": [str(s)[:120] for s in shared[:3]],
                "diff_points": [{"point": str(d.get("point", ""))[:120],
                                  "side_a": str(d.get("side_a", ""))[:120],
                                  "side_b": str(d.get("side_b", ""))[:120]}
                                 for d in diffs[:5] if isinstance(d, dict)]}

    @staticmethod
    def _adjust_confidence(conf_a, align):
        if align == "same":
            return min(1.0, conf_a + 0.1)
        if align in ("subset", "complementary"):
            return conf_a
        if align == "divergent":
            return conf_a * 0.9
        if align == "orthogonal":
            return conf_a * 0.85
        return conf_a * 0.95

    def _recycle_cross_view_diff(self, pool, align_result, layer):
        stats = {"amp": 0, "threads": 0}
        align = align_result.get("align", "unknown")
        diffs = align_result.get("diff_points", [])
        if not diffs:
            return stats
        for d in diffs:
            point = str(d.get("point", "")).strip()
            side_a = str(d.get("side_a", "")).strip()
            side_b = str(d.get("side_b", "")).strip()
            if not point:
                continue
            desc = f"跨视角差异：{point}｜主视角：{side_a}｜第二视角：{side_b}"
            if align in ("complementary", "orthogonal"):
                if not any(_similar(desc, x.get("desc", ""), 0.8) for x in pool["amp"]):
                    pool["amp"].append({"type": "ontological", "desc": desc,
                                         "source": "cross_view", "layer": layer})
                    stats["amp"] += 1
            if align in ("divergent", "orthogonal"):
                thread_desc = f"跨视角分歧：{point}"
                if not any(_similar(thread_desc, t.get("desc", ""), 0.8)
                           for t in pool["threads"]):
                    pool["threads"].append({
                        "desc": thread_desc, "kind": "thread",
                        "polarity": "both",
                        "why": f"主视角：{side_a}；第二视角：{side_b}",
                        "source": "cross_view", "layer": layer})
                    stats["threads"] += 1
        return stats

    def _append_cross_view_section(self, all_view, sp_result, align_result,
                                     conf_before, conf_after, main_is_all=True):
        if not sp_result:
            return all_view
        name = sp_result.get("perspective_name", "第二视角")
        sp_is_all = sp_result.get("is_all", False)
        lines = [all_view, ""]
        lines.append(f"## 跨视角差异（第二视角：{name}）")
        lines.append("")
        if not main_is_all and not sp_is_all:
            lines.append("- 对齐状态：**双视角均未收敛**")
            lines.append(f"- 第二视角安住原因：{sp_result.get('stop_reason', '')}")
            return "\n".join(lines)
        if main_is_all and not sp_is_all:
            lines.append("- 对齐状态：**单视角收敛**")
            lines.append(f"- 第二视角安住原因：{sp_result.get('stop_reason', '')}")
            lines.append(f"- 置信度：{conf_before:.2f} → {conf_after:.2f}")
            return "\n".join(lines)
        if not main_is_all and sp_is_all:
            lines.append("- 对齐状态：**第二视角收敛，主视角未达**")
            lines.append(f"- 处理：主视角**不因此翻转**")
            lines.append("")
            lines.append("### 第二视角的回答")
            lines.append("")
            lines.append(sp_result.get("all_view", ""))
            return "\n".join(lines)
        if align_result is None:
            lines.append("- 对齐状态：未知")
            return "\n".join(lines)
        align = align_result.get("align", "unknown")
        align_label = {"same": "same（指向同一方向）", "subset": "subset（包含）",
                        "complementary": "complementary（互补）",
                        "divergent": "divergent（分歧）",
                        "orthogonal": "orthogonal（不可通约）",
                        "unknown": "unknown"}.get(align, align)
        lines.append(f"- 对齐状态：{align_label}")
        if align_result.get("explain"):
            lines.append(f"- 判定说明：{align_result['explain']}")
        lines.append(f"- 置信度：{conf_before:.2f} → {conf_after:.2f}")
        shared = align_result.get("shared_points", [])
        if shared:
            lines.append("")
            lines.append("- **共同指向**：")
            for s in shared:
                lines.append(f"  - {s}")
        diffs = align_result.get("diff_points", [])
        if diffs:
            lines.append("")
            lines.append("- **差异点**：")
            for d in diffs:
                lines.append(f"  - {d.get('point', '')}")
                lines.append(f"    - 主视角：{d.get('side_a', '')}")
                lines.append(f"    - 第二视角：{d.get('side_b', '')}")
        return "\n".join(lines)

    def _run_cross_view_check(self, question, main_layers_data, main_all_view,
                                main_dec_subs, main_und_subs,
                                dec_tracker, und_tracker):
        main_layer_count = len(main_layers_data)
        main_is_all = dec_tracker.converged and und_tracker.converged
        conf_before = 0.85 if main_is_all else 0.5
        sp_result = self._run_second_perspective(
            question, main_layer_count, main_dec_subs, main_und_subs)
        if not sp_result:
            return {"sp_result": None, "align": None,
                    "conf_before": conf_before, "conf_after": conf_before,
                    "new_all_view": main_all_view, "recycle_stats": {},
                    "main_is_all": main_is_all}
        align_result = None
        conf_after = conf_before
        recycle_stats = {}
        sp_is_all = bool(sp_result.get("is_all", False))
        if main_is_all and sp_is_all:
            align_result = self._align_views(
                question, main_all_view, sp_result["all_view"],
                name_a="主视角", name_b=sp_result["perspective_name"])
            conf_after = self._adjust_confidence(
                conf_before, align_result.get("align", "unknown"))
        elif main_is_all and not sp_is_all:
            conf_after = conf_before * 0.95
        elif not main_is_all and sp_is_all:
            conf_after = min(1.0, conf_before + 0.1)
        if align_result and align_result.get("diff_points"):
            try:
                recycle_stats = self._recycle_cross_view_diff(
                    sp_result.get("pool", {}), align_result, main_layer_count)
            except Exception:
                recycle_stats = {"amp": 0, "threads": 0}
        new_all_view = self._append_cross_view_section(
            main_all_view, sp_result, align_result,
            conf_before, conf_after, main_is_all=main_is_all)
        return {"sp_result": sp_result, "align": align_result,
                "conf_before": conf_before, "conf_after": conf_after,
                "new_all_view": new_all_view, "recycle_stats": recycle_stats,
                "main_is_all": main_is_all}

    # ========================================================
    # 主入口
    # ========================================================
    def run(self, question: str) -> str:
        start = time.time()
        original_question = question
        if self.config["interaction"].get("show_philosophy", True):
            print(PHILOSOPHY)
        interaction_enabled = self.config["interaction"].get("enabled", True)

        search_cfg_from_user = {"enabled": False, "provider": "", "api_key": ""}
        cmd_search = self.config.get("_cmd_search", "")
        if cmd_search:
            search_cfg_from_user = {"enabled": True, "provider": cmd_search,
                                     "api_key": os.getenv(f"{cmd_search.upper()}_API_KEY", "")}
        elif interaction_enabled and self.config["interaction"].get("ask_mode_search", True):
            search_cfg_from_user = Interaction.ask_search_mode()
        self.search_enabled = search_cfg_from_user["enabled"]
        if self.search_enabled:
            scfg = dict(self.config.get("search", {}))
            scfg["provider"] = search_cfg_from_user["provider"]
            scfg["api_key"] = search_cfg_from_user["api_key"]
            self.web_search = WebSearch(scfg)

        if interaction_enabled:
            self.mode_cfg = Interaction.ask_mode(self)
        else:
            self.mode_cfg = dict(self.config["modes"]["flow"])

        cmd_origin = self.config.get("_cmd_origin", "")
        if cmd_origin:
            origin = cmd_origin
        elif interaction_enabled and self.config["interaction"].get("ask_origin", True):
            origin = Interaction.ask_origin()
        else:
            origin = "zero"

        print(f"\n{'=' * 64}")
        print(f"🤔 原始问题（锚点）: {original_question}")
        print(f"{'=' * 64}")
        print(f"   节奏: {self.mode_cfg['label']} | "
              f"软 {self.mode_cfg['soft_max']} | 硬 {self.mode_cfg['hard_max']} | "
              f"起点: {origin}")
        print(f"   模式: " +
              (f"联网辅助（{search_cfg_from_user['provider']}）" if self.search_enabled
               else "纯内部"))
        print(f"   ★ 双通道并行 + 评估结果贯穿 + 归用结晶")

        print(f"\n🔎 [可判定性评估]...")
        self.decidability_result = self._assess_decidability(original_question)
        status = self.decidability_result.get("decidability", "decidable")
        status_label = {
            "decidable": "✓ 以可判定为主",
            "partial": "◐ 双通道并行",
            "undecidable": "⚠️ 以不可判定为主",
        }.get(status, status)
        print(f"   {status_label}")
        print(f"   理由：{self.decidability_result.get('reason', '')}")
        for a in self.decidability_result.get("decidable_aspects", []):
            print(f"   📗 可判定：{a}")
        for a in self.decidability_result.get("undecidable_aspects", []):
            print(f"   📘 不可判定：{a}")

        verbose = self.config["output"].get("verbose", True)
        show_dual = self.config["interaction"].get("show_dual_judge", True)

        def on_layer_pause(layer, pool_stats, product, all_check):
            if not interaction_enabled:
                return "continue"
            try:
                return Interaction.ask_stop_or_continue(
                    layer, pool_stats["zeros"], pool_stats["ones"],
                    pool_stats["both"], pool_stats["amp"],
                    pool_stats["threads"], pool_stats["external"], product)
            except Exception:
                return "continue"

        def on_soft_max_reached(layer, soft_max, hard_max, prev_products):
            if not interaction_enabled:
                return None
            extend_timeout = self.config["interaction"].get("extend_timeout", 15)
            try:
                return Interaction.ask_extend_or_stop(
                    layer=layer, soft_max=soft_max, hard_max=hard_max,
                    last_products=prev_products, timeout=extend_timeout)
            except Exception:
                return None

        core = self._spiral_core(
            question=original_question, mode_cfg=self.mode_cfg, origin=origin,
            perspective_cfg=None, search_enabled=self.search_enabled,
            web_search=self.web_search, verbose=verbose, show_dual_judge=show_dual,
            on_layer_pause=on_layer_pause, on_soft_max_reached=on_soft_max_reached)

        layers_data = core["layers_data"]
        pool = core["pool"]
        prev_products = core["prev_products"]
        growth_history = core["growth_history"]
        stop_reason = core["stop_reason"]
        dec_tracker = core["dec_tracker"]
        und_tracker = core["und_tracker"]
        dec_subs = core["decidable_subs"]
        und_subs = core["undecidable_subs"]

        elapsed = time.time() - start
        print(f"\n{'=' * 64}")
        print(f"✨ 螺旋完成 | 耗时 {elapsed:.1f}s | 共 {len(layers_data)} 层")
        print(f"🌙 安住原因: {stop_reason}")
        print(f"📗 可判定通道：converged={dec_tracker.converged} "
              f"(L{dec_tracker.converged_layer}) | "
              f"stall={dec_tracker.stall_streak} | "
              f"距离={dec_tracker.last_qdist:.2f}")
        print(f"📘 不可判定通道：converged={und_tracker.converged} "
              f"(L{und_tracker.converged_layer}) | "
              f"stall={und_tracker.stall_streak} | "
              f"距离={und_tracker.last_qdist:.2f}")
        print(f"📊 {self.total_calls} 次 LLM | {self.total_tokens} tokens")
        print(f"{'=' * 64}")

        if prev_products:
            print("\n🔗 产物链：")
            for i, p in enumerate(prev_products, 1):
                link = p.get("link_to_question", "")
                pol = p.get("polarity", "?")
                dec_q = p.get("dec_qdist", None)
                und_q = p.get("und_qdist", None)
                dist_str = ""
                if isinstance(dec_q, (int, float)):
                    dist_str += f" dec={dec_q:.2f}"
                if isinstance(und_q, (int, float)):
                    dist_str += f" und={und_q:.2f}"
                pexp = p.get("plain_explain", "")
                print(f"   第 {i} 层 → [{pol}]{dist_str} {p.get('desc','')}")
                if pexp:
                    print(f"           大白话：{pexp}")

        print(f"\n📦 池子：")
        print(f"   0（阴）{len(pool['zeros'])} | 1（阳）{len(pool['ones'])} | "
              f"both {len(pool['both'])} | 外部 {len(pool['external'])}")

        all_view = ""
        cross_view_result: Optional[dict] = None
        if layers_data:
            print("\n🎯 生成【双通道合并回答】...")
            all_view = self._render_dual_view(
                original_question, layers_data, pool, stop_reason,
                dec_tracker, und_tracker, dec_subs, und_subs)
            print(f"\n{'=' * 64}\n🎯 双通道合并回答\n{'=' * 64}")
            print(all_view)
            print(f"{'=' * 64}\n")

            sp_cfg = self.config.get("second_perspective", {})
            sp_enabled = sp_cfg.get("enabled", False)
            sp_trigger = sp_cfg.get("trigger", "after_main_end")
            should_trigger = sp_enabled and sp_trigger == "after_main_end"
            if should_trigger:
                print(f">>> 第二视角触发 <<<")
                try:
                    cross_view_result = self._run_cross_view_check(
                        original_question, layers_data, all_view,
                        dec_subs, und_subs, dec_tracker, und_tracker)
                    if cross_view_result.get("sp_result"):
                        sp = cross_view_result["sp_result"]
                        align = cross_view_result.get("align")
                        if align:
                            print(f"\n🔭 [跨视角对齐] {align.get('align', '?')}")
                            if align.get("explain"):
                                print(f"   {align['explain']}")
                        all_view = cross_view_result["new_all_view"]
                        print(f"\n{'=' * 64}\n🎯 回答（含跨视角）\n{'=' * 64}")
                        print(all_view)
                        print(f"{'=' * 64}\n")
                except Exception as e:
                    logger.exception("第二视角系统失败：%s", e)
                    print(f"\n⚠️ 第二视角系统失败：{e}")

        crystal: Dict[str, Any] = {}
        if all_view and layers_data:
            crystal_modes: Tuple[str, ...] = ()
            cmd_crystal = self.config.get("_cmd_crystal", "")
            if cmd_crystal:
                if cmd_crystal == "none":
                    crystal_modes = ()
                elif cmd_crystal == "all":
                    crystal_modes = ("plain", "steps", "code", "insight")
                elif cmd_crystal in CRYSTAL_LABELS:
                    crystal_modes = (cmd_crystal,)
            else:
                ask_crystal = self.config["interaction"].get("ask_crystallize", True)
                if interaction_enabled and ask_crystal:
                    crystal_modes = Interaction.ask_crystallize()
                else:
                    auto = self.config.get("crystal", {}).get("auto_modes", []) or []
                    crystal_modes = tuple(m for m in auto if m in CRYSTAL_LABELS)
            if crystal_modes:
                crystallizer = Crystallizer(self)
                crystal = crystallizer.run(
                    original_question, all_view, pool, layers_data, modes=crystal_modes)
                self._print_crystal(crystal)

        self._save(original_question, layers_data, pool, stop_reason, all_view,
                    growth_history, search_cfg_from_user, crystal,
                    dec_tracker, und_tracker, dec_subs, und_subs,
                    cross_view_result=cross_view_result)
        return prev_products[-1].get("desc", "") if prev_products else ""

    # ========================================================
    # 保存
    # ========================================================
    def _save(self, question, layers_data, pool, stop_reason, all_view,
              growth_history, search_cfg, crystal,
              dec_tracker, und_tracker, dec_subs, und_subs,
              cross_view_result=None):
        save_dir = Path(self.config["output"]["save_dir"])
        save_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_q = "".join(c for c in question[:20]
                         if c.isalnum() or c in "，。？ ") or "question"
        path = save_dir / f"{ts}_{safe_q}.md"

        with open(path, "w", encoding="utf-8") as f:
            f.write(f"# DGTF v{__version__} · 双通道并行 · 归用结晶\n\n")
            f.write(f"**时间**: {datetime.now().isoformat()}\n\n")
            f.write(f"**原始问题**: {question}\n\n")
            f.write(f"**模式**: " +
                    (f"联网辅助（{search_cfg['provider']}）" if search_cfg["enabled"]
                     else "纯内部") + "\n\n")
            f.write(f"**可判定性**: "
                    f"{self.decidability_result.get('decidability', '?')}\n\n")
            f.write(f"**理由**: {self.decidability_result.get('reason', '')}\n\n")
            f.write(f"**节奏**: {self.mode_cfg['label']}\n\n")
            f.write(f"**层数**: {len(layers_data)} 层\n\n")
            f.write(f"**安住原因**: {stop_reason}\n\n")
            f.write(f"**资源**: {self.total_calls} 次 LLM | "
                    f"{self.total_tokens} tokens\n\n")
            f.write(f"**双通道终态**:\n")
            f.write(f"  - 可判定：converged={dec_tracker.converged} "
                    f"(L{dec_tracker.converged_layer}) | "
                    f"stall={dec_tracker.stall_streak} | "
                    f"距离={dec_tracker.last_qdist:.2f}\n")
            f.write(f"  - 不可判定：converged={und_tracker.converged} "
                    f"(L{und_tracker.converged_layer}) | "
                    f"stall={und_tracker.stall_streak} | "
                    f"距离={und_tracker.last_qdist:.2f}\n\n")
            if dec_subs:
                f.write("## 可判定子问题\n\n")
                for sq in dec_subs:
                    src = " [从评估兜底]" if sq.get("_from_assessment") else ""
                    f.write(f"- {sq['id']}. {sq['question']}{src}\n")
                f.write("\n")
            if und_subs:
                f.write("## 不可判定子问题\n\n")
                for sq in und_subs:
                    src = " [从评估兜底]" if sq.get("_from_assessment") else ""
                    f.write(f"- {sq['id']}. {sq['question']}{src}\n")
                f.write("\n")
            f.write("---\n\n")

            if all_view:
                f.write(f"## 🎯 双通道合并回答\n\n{all_view}\n\n---\n\n")

            if crystal:
                f.write("## 💎 归用 · 结晶\n\n")
                if "plain" in crystal and crystal["plain"]:
                    f.write("### 大白话\n\n" + crystal["plain"] + "\n\n")
                if "steps" in crystal:
                    s = crystal["steps"]
                    f.write("### 可操作步骤\n\n")
                    if not isinstance(s, dict) or not s.get("applicable", False):
                        f.write(f"> ⊘ 不适合转为可操作步骤。\n\n")
                        if isinstance(s, dict) and s.get("inapplicable_reason"):
                            f.write(f"> 原因：{s['inapplicable_reason']}\n\n")
                    else:
                        f.write(f"**目标**：{s.get('goal', '')}\n\n")
                        for st in s.get("steps", []):
                            f.write(f"{st.get('n','?')}. **{st.get('action','')}**\n")
                            if st.get("verify"):
                                f.write(f"   - 验收：{st['verify']}\n")
                            f.write("\n")
                if "code" in crystal:
                    c = crystal["code"]
                    f.write("### 可执行代码\n\n")
                    if isinstance(c, dict) and c.get("applicable", False):
                        lang = c.get("language", "python")
                        f.write(f"```{lang}\n{c.get('code','')}\n```\n\n")
                if "insight" in crystal:
                    ins = crystal["insight"]
                    insights = ins.get("insights", []) if isinstance(ins, dict) else []
                    f.write("### 启发延伸\n\n")
                    for i, item in enumerate(insights, 1):
                        f.write(f"{i}. **洞察**：{item.get('insight', '')}\n")
                        f.write(f"   - 场景：{item.get('scenario', '')}\n")
                        f.write(f"   - 提醒：{item.get('caution', '')}\n\n")
                f.write("---\n\n")

            f.write("## 产物链\n\n")
            for ld in layers_data:
                p = ld.get("product", {})
                j = ld.get("product_judgment", {})
                n = ld["layer"]
                link = p.get("link_to_question", "")
                pol = j.get("polarity", "?")
                dec_q = ld.get("dec_qdist", None)
                und_q = ld.get("und_qdist", None)
                dist_str = ""
                if isinstance(dec_q, (int, float)):
                    dist_str += f" dec={dec_q:.2f}"
                if isinstance(und_q, (int, float)):
                    dist_str += f" und={und_q:.2f}"
                f.write(f"- 第 {n} 层 → [{pol}]{dist_str} {p.get('desc','')}\n")
                if link:
                    f.write(f"  - 归问：{link}\n")
                dp = p.get("decidable_product", {}) or {}
                if dp.get("answer"):
                    f.write(f"  - 📗 可判定答案：{dp['answer'][:200]}...\n")
                up = p.get("undecidable_product", {}) or {}
                if up.get("structural_amps"):
                    f.write(f"  - 📘 结构性 &：{len(up['structural_amps'])} 条 | "
                            f"清晰度 {up.get('clarity', 0):.2f}\n")
            f.write("\n")

            f.write("## 池子增长曲线\n\n")
            for g in growth_history:
                f.write(f"- 第 {g['layer']} 层：增长 {g['total']:+d} | "
                        f"0有{g['zeros']} 1有{g['ones']} both有{g.get('both',0)}\n")
            f.write("\n")

            if cross_view_result and cross_view_result.get("sp_result"):
                sp = cross_view_result["sp_result"]
                f.write("## 第二视角系统\n\n")
                f.write(f"**视角**: {sp.get('perspective_name', '')}\n\n")
                f.write(f"**dec_converged**: {sp.get('dec_converged')} | "
                        f"**und_converged**: {sp.get('und_converged')}\n\n")
                if sp.get("all_view"):
                    f.write("### 第二视角 · 双通道回答\n\n" + sp["all_view"] + "\n\n")

            f.write("## 嵌套层\n\n")
            for ld in layers_data:
                f.write(f"### 第 {ld['layer']} 层\n\n")
                anchor = ld.get("anchor", {})
                f.write(f"**锚点重述**：{anchor.get('restated', '')}\n\n")
                if anchor.get("untouched"):
                    f.write(f"- 未触及：{' | '.join(anchor['untouched'])}\n")
                f.write(f"\n**种子**\n\n{ld['seed']}\n\n")
                f.write(f"**【阴视角】**\n\n{ld.get('expand_yin_raw','')}\n\n")
                f.write(f"**【阳视角】**\n\n{ld.get('expand_yang_raw','')}\n\n")
                f.write(f"**【对偶判断】**\n\n")
                for i, j in enumerate(ld.get("judged", []), 1):
                    pol = j.get("polarity", "?")
                    f.write(f"{i}. [{pol}] {j.get('desc','')}\n")
                f.write(f"\n**【ing】**\n\n{ld['ing']}\n\n")
                p = ld["product"]
                j = ld.get("product_judgment", {})
                f.write(f"**【综合产物】** {p.get('desc','')}\n\n")
                f.write(f"- 归问：{p.get('link_to_question','')}\n")
                f.write(f"- 极性：{j.get('polarity','?')}\n\n")
                dp = p.get("decidable_product", {}) or {}
                f.write(f"**【📗 可判定产物】**\n\n")
                f.write(f"- 答案：{dp.get('answer','')}\n")
                f.write(f"- 回答子问题：{dp.get('answered_sub_ids',[])}\n")
                for ev in dp.get("evidence", [])[:3]:
                    f.write(f"- 证据：{ev}\n")
                f.write("\n")
                up = p.get("undecidable_product", {}) or {}
                f.write(f"**【📘 不可判定产物】**\n\n")
                f.write(f"- 为何不可判定：{up.get('why_undecidable','')}\n")
                f.write(f"- 清晰度：{up.get('clarity', 0):.2f}\n")
                for sa in up.get("structural_amps", [])[:5]:
                    f.write(f"- 结构性 &：{sa}\n")
                f.write("\n")
                if ld.get("probes"):
                    f.write(f"**【探针】**\n\n")
                    for i, pr in enumerate(ld["probes"], 1):
                        f.write(f"{i}. [{pr.get('polarity','?')}] "
                                f"gain={pr.get('expected_gain',0):.2f} "
                                f"{pr.get('desc','')}\n")
                    f.write("\n")
                f.write("---\n\n")

            for target, title in [("ones", "1（阳）· 已确立"),
                                    ("zeros", "0（阴）· 潜藏"),
                                    ("both", "both · 阴阳同具")]:
                if pool[target]:
                    f.write(f"## {title}\n\n")
                    for i, item in enumerate(pool[target], 1):
                        k = KINDS.get(item.get("kind", "concept"), "?")
                        s = item.get("source", "")
                        f.write(f"{i}. [{k}/{s}] {item.get('desc', '')}\n")
                    f.write("\n")

            if pool["amp"]:
                f.write("## & 印记\n\n")
                for i, a in enumerate(pool["amp"], 1):
                    f.write(f"{i}. [{AMP_TYPES.get(a.get('type',''),'?')}] "
                            f"{a.get('desc','')}\n")
                f.write("\n")

            if pool["threads"]:
                f.write("## 悬空线头\n\n")
                for i, t in enumerate(pool["threads"], 1):
                    if isinstance(t, dict):
                        f.write(f"{i}. [{t.get('polarity','both')}] "
                                f"{t.get('desc','')}\n")
                f.write("\n")

        print(f"📁 已保存: {path}")

        if self.config["output"].get("export_json", True):
            json_path = save_dir / f"{ts}_{safe_q}.json"
            with open(json_path, "w", encoding="utf-8") as jf:
                json.dump({
                    "meta": {
                        "version": __version__,
                        "time": datetime.now().isoformat(),
                        "question": question,
                        "mode": self.mode_cfg["label"],
                        "search_mode": search_cfg,
                        "decidability_result": self.decidability_result,
                        "dec_tracker": dec_tracker.get_state(),
                        "und_tracker": und_tracker.get_state(),
                        "decidable_subs": dec_subs,
                        "undecidable_subs": und_subs,
                        "layers": len(layers_data),
                        "stop_reason": stop_reason,
                        "total_calls": self.total_calls,
                        "total_tokens": self.total_tokens,
                    },
                    "pool": pool, "layers": layers_data,
                    "growth_history": growth_history,
                    "all_view": all_view, "crystal": crystal,
                    "cross_view": cross_view_result,
                }, jf, ensure_ascii=False, indent=2)
            print(f"📁 已导出 JSON: {json_path}")


def main():
    parser = argparse.ArgumentParser(
        description=f"DGTF 道生三阶模型 v{__version__} · 双通道并行")
    parser.add_argument("question", nargs="*", help="问题")
    parser.add_argument("-c", "--config", default="dgtf_config.yaml")
    parser.add_argument("--auto", action="store_true", help="关闭交互")
    parser.add_argument("--quiet", action="store_true", help="关闭 verbose")
    parser.add_argument("--debug", action="store_true", help="调试日志")
    parser.add_argument("--origin", default="",
                        choices=["", "zero", "one", "all"], help="起点")
    parser.add_argument("--search", default="",
                        choices=["", "bing_cn", "baidu", "bocha",
                                 "duckduckgo", "tavily", "serper"],
                        help="联网模式")
    parser.add_argument("--crystal", default="",
                        choices=["", "plain", "steps", "code", "insight",
                                 "all", "none"], help="归用 · 结晶模式")
    parser.add_argument("--sp", default="",
                        choices=["", "on", "off", "daoist", "buddhist",
                                 "scientific", "engineering", "poetic", "zen"],
                        help="第二视角系统")
    args = parser.parse_args()

    setup_logging(args.debug)
    engine = DGTFEngine(args.config)
    if args.auto:
        engine.config["interaction"]["enabled"] = False
    if args.quiet:
        engine.config["output"]["verbose"] = False

    if args.search:
        engine.config["interaction"]["ask_mode_search"] = False
        engine.config["_cmd_search"] = args.search
    if args.origin:
        engine.config["interaction"]["ask_origin"] = False
        engine.config["_cmd_origin"] = args.origin
    if args.crystal:
        engine.config["_cmd_crystal"] = args.crystal
        engine.config["interaction"]["ask_crystallize"] = False

    if args.sp == "off":
        engine.config["second_perspective"]["enabled"] = False
    elif args.sp == "on":
        engine.config["second_perspective"]["enabled"] = True
    elif args.sp:
        engine.config["second_perspective"]["enabled"] = True
        engine.config["second_perspective"]["perspective"] = args.sp

    if args.question:
        engine.run(" ".join(args.question))
        return

    print(PHILOSOPHY)
    print("  输入 q 退出\n")
    first_run = True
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
        if first_run:
            engine.config["interaction"]["show_philosophy"] = False
            first_run = False
        try:
            engine.run(q)
        except Exception as e:
            logger.exception("运行失败: %s", e)
            print(f"❌ 运行失败：{e}")


if __name__ == "__main__":
    main()