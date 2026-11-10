#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DGTF v6.71 — 双模式 · 哲学伴侣 + 研究助手 + 归用结晶

核心设计：
    模式 1：纯内部（默认）—— 保持纯度
    模式 2：联网辅助 —— 只在阳视角联网获取事实
    外部事实单独存池，不混入 0/1 池。

v6.71 相对 v6.70：
    [完全开放]
    1. 0 和 1 的定义不再属于任何领域
       不是"科学说/宗教说/玄学说"，而是"未显形/已显形"本身
    2. 阴阳展开、对偶判断的 prompt 去掉一切领域暗示
       —— 让词在生成时自然出现，不预设从哪个领域取
    3. all 判据去掉所有结构性前置
       —— 层数/极性/关键词重叠/& 门槛/both 池全部不检查
       —— 收敛完全由"是否真的回答了原始问题"决定
       —— 第 1 层就可能 all，也可跑到软上限

v6.70 相对 v6.69：
    - 语域打开（已被 v6.71 取代为"无领域"）

v6.69 相对 v6.68：
    - ing 原材料独立回流

v6.68 相对 v6.67：
    - 未 all 停下 → 先询问用户续跑

v6.67 相对 v6.66：
    - 归用结晶超时 → 默认全部
    - 每层融合产物 → 附大白话解释
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
import time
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


__version__ = "6.71"

logger = logging.getLogger("dgtf")


PHILOSOPHY = f"""
════════════════════════════════════════════════════════════
  道生三阶模型 (DGTF) · v{__version__} · 双模式
  哲学伴侣 + 研究助手 + 归用结晶
════════════════════════════════════════════════════════════

    1/ing...0.1.1...10&...0
    0/ing...1.1.1...10&...1
    1/ing...0/ing...1/ing...1...(all)

  0 = 尚未显形的那一面
  1 = 已经显形的那一面

  0 和 1 不是事物的属性，
  是事物在特定问题下的位置。

  0 和 1 不属于任何领域。
  它不问"这是科学的还是宗教的"，
  只问"这是还没出来，还是已经出来"。

  任何"还没出来"，不管穿着什么外衣，
  它都是 0。
  任何"已经出来"，不管穿着什么外衣，
  它都是 1。

  对偶判断：
    从阴视角看 → 它是未显形的吗？
    从阳视角看 → 它是已显形的吗？
    综合 → 0 / 1 / both（阴阳同具）

  收敛：
    不问层数，不问形式，不问像不像。
    只问：这个产物是不是对原始问题的回答？

  两种模式：
    纯内部 —— 从此刻思想生成里长出回答
    联网辅助 —— 阳视角可借外部事实

  螺旋回归：
    种子、探针、产物、all——都归宗于原始问题。

  归用 · 结晶：
    all...1 是思想态的确定。
    归用是把这个 1 落到可用态——
    大白话 / 步骤 / 代码 / 启发。
    不新造哲学，只做翻译。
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


# ============================================================
# 跨平台超时输入
# ============================================================
def _input_timeout_windows(prompt: str, timeout: float) -> Optional[str]:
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


def _input_timeout_unix(prompt: str, timeout: float) -> Optional[str]:
    import select

    if not sys.stdin.isatty():
        try:
            return input(prompt)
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
            line = sys.stdin.readline()
            return line.rstrip("\n")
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
        "extend_timeout": 15,
        "show_philosophy": True,
        "ask_origin": True,
        "ask_mode_search": True,
        "ask_crystallize": True,
        "show_dual_judge": True,
    },
    "search": {
        "provider": "bing_cn",
        "api_key": "",
        "max_results": 5,
        "max_chars_per_result": 500,
        "cache_per_layer": True,
    },
    "modes": {
        "instant":   {"label": "一念", "description": "1层", "soft_max": 1, "hard_max": 1},
        "flow":      {"label": "流转", "description": "3层", "soft_max": 3, "hard_max": 5},
        "deep":      {"label": "深潜", "description": "7层", "soft_max": 7, "hard_max": 10},
        "boundless": {"label": "无涯", "description": "至 all 或 12 层", "soft_max": 12, "hard_max": 12},
        "custom":    {"label": "自定义", "description": "逐项配置", "soft_max": 3, "hard_max": 6},
    },
    "pool": {
        "retrieve_top_k": 15,
        "compress_threshold": 0.75,
        "compress_every_n": 1,
        "growth_epsilon": 5,
        "saturation_streak": 2,
        "max_pool_size": 200,
        "amp_min_count": 3,
    },
    "phases": {
        "yin_view":   {"model": "deepseek-chat", "temperature": 1.3, "max_tokens": 1800},
        "yang_view":  {"model": "deepseek-chat", "temperature": 0.9, "max_tokens": 2000},
        "dual_judge": {"model": "deepseek-chat", "temperature": 0.3, "max_tokens": 3000},
        "ing":        {"model": "deepseek-reasoner", "max_tokens": 7000},
        "he":         {"model": "deepseek-chat", "temperature": 0.4, "max_tokens": 3500},
        "probe":      {"model": "deepseek-chat", "temperature": 0.6, "max_tokens": 2500},
        "check_all":  {"model": "deepseek-chat", "temperature": 0.2, "max_tokens": 2000},
        "render_all": {"max_tokens": 8000},
        "explain":    {"model": "", "temperature": 0.5, "max_tokens": 400},
    },
    "crystal": {
        "model": "",
        "json_model": "",
        "max_tokens": 4000,
        "auto_modes": [],
    },
    "second_perspective": {
        "enabled": True,
        "trigger": "after_main_end",
        "max_layers": 3,
        "perspective": "buddhist",
        "align_model": "",
        "align_temperature": 0.3,
        "align_max_tokens": 1500,
        "perspectives": {
            "daoist": {
                "name": "道家",
                "language_boundary": (
                    "本视角的语域倾向：自然、无为、反者道之动、"
                    "柔弱胜刚强、大巧若拙。"
                    "不必先想'这属于哪个领域'。让词在说出时自然出现。"
                ),
                "ing_flavor": (
                    "六步对撞时，像观察四季更替一样观察 0/1 的转化。"
                    "不催促，不强行融合。反者道之动。"
                ),
            },
            "buddhist": {
                "name": "佛家",
                "language_boundary": (
                    "本视角的语域倾向：缘起、无常、苦、集、灭、道、"
                    "执取与放下。"
                    "不必先想'这属于哪个领域'。让词在说出时自然出现。"
                ),
                "ing_flavor": (
                    "六步对撞时，注意哪些是执取，哪些是放下。"
                    "苦的止息不在对撞里，在对撞的止息里。"
                ),
            },
            "scientific": {
                "name": "科学",
                "language_boundary": (
                    "本视角的语域倾向：可观测、可证伪、机制、因果、量。"
                    "不必先想'这属于哪个领域'。让词在说出时自然出现。"
                ),
                "ing_flavor": (
                    "六步对撞时，问：哪一步可观测？哪一步可证伪？"
                    "不可观测的，标为悬空线头。"
                ),
            },
            "engineering": {
                "name": "工程",
                "language_boundary": (
                    "本视角的语域倾向：输入、输出、约束、权衡、可复现、"
                    "迭代、失效模式。"
                    "不必先想'这属于哪个领域'。让词在说出时自然出现。"
                ),
                "ing_flavor": (
                    "六步对撞时，问：这一步的输入是什么？输出是什么？"
                    "什么条件下会失效？"
                ),
            },
            "poetic": {
                "name": "诗学",
                "language_boundary": (
                    "本视角的语域倾向：意象、节奏、留白、隐喻、"
                    "不可言说之处。"
                    "不必先想'这属于哪个领域'。让词在说出时自然出现。"
                ),
                "ing_flavor": (
                    "六步对撞时，注意哪些东西一说就破，"
                    "哪些东西只能靠近、不能抵达。"
                ),
            },
            "zen": {
                "name": "禅宗",
                "language_boundary": (
                    "本视角的语域倾向：直指、不立文字、公案、机锋、"
                    "当下。"
                    "不必先想'这属于哪个领域'。让词在说出时自然出现。"
                ),
                "ing_flavor": (
                    "六步对撞时，不绕路，不装饰。"
                    "若对撞本身是多余，那就撞破它。"
                ),
            },
        },
    },
    "output": {
        "save_dir": "outputs",
        "verbose": True,
        "export_json": True,
    },
}


def _deep_merge(base: dict, override: dict) -> dict:
    result = dict(base)
    for k, v in override.items():
        if k in result and isinstance(result[k], dict) and isinstance(v, dict):
            result[k] = _deep_merge(result[k], v)
        else:
            result[k] = v
    return result


# ============================================================
# 联网模块
# ============================================================
class WebSearch:
    """统一搜索接口。国内可访问优先。"""

    def __init__(self, cfg: dict):
        self.provider = (cfg.get("provider") or "bing_cn").lower()
        self.api_key = (cfg.get("api_key") or "").strip()
        self.max_results = int(cfg.get("max_results", 5))
        self.max_chars = int(cfg.get("max_chars_per_result", 500))
        self._cache: Dict[str, List[dict]] = {}

    def search(self, query: str) -> List[dict]:
        query = query.strip()
        if not query:
            return []
        if query in self._cache:
            return self._cache[query]

        fallback_chain = {
            "bing_cn": ["bing_cn", "baidu", "duckduckgo"],
            "baidu": ["baidu", "bing_cn", "duckduckgo"],
            "bocha": ["bocha", "bing_cn", "baidu"],
            "duckduckgo": ["duckduckgo", "bing_cn", "baidu"],
            "tavily": ["tavily", "bing_cn", "baidu"],
            "serper": ["serper", "bing_cn", "baidu"],
        }
        chain = fallback_chain.get(self.provider, [self.provider, "bing_cn", "baidu"])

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
                    if prov != self.provider:
                        logger.info("搜索主源 %s 失败，已回退到 %s",
                                    self.provider, prov)
                    break
            except Exception as e:
                logger.warning("搜索源 %s 失败：%s", prov, e)
                results = []

        for r in results:
            if r.get("snippet"):
                r["snippet"] = r["snippet"][: self.max_chars]

        results = results[: self.max_results]

        if results and self._is_low_quality(results, query):
            logger.info("搜索结果质量过低（疑似百科/词典类），丢弃：%s", query[:30])
            results = []

        self._cache[query] = results
        return results

    @staticmethod
    def _is_low_quality(results: List[dict], query: str) -> bool:
        if not results:
            return True

        bad_markers = (
            "百科", "汉典", "词典", "字典", "字义", "汉语",
            "在线字典", "维基词典", "字词", "拼音", "部首", "笔顺",
        )
        bad_count = 0
        for r in results:
            title = r.get("title", "")
            if any(m in title for m in bad_markers):
                bad_count += 1
        if bad_count >= max(2, len(results) // 2):
            return True

        snippets = [r.get("snippet", "") for r in results if r.get("snippet")]
        if snippets:
            avg_len = sum(len(s) for s in snippets) / len(snippets)
            if avg_len < 30:
                return True

        try:
            q_kw = _kw(query, top_n=6)
            if q_kw:
                overlap_ratios = []
                for r in results:
                    t_kw = _kw(r.get("title", ""), top_n=6)
                    if t_kw:
                        overlap_ratios.append(len(q_kw & t_kw) / len(q_kw))
                if overlap_ratios:
                    avg_overlap = sum(overlap_ratios) / len(overlap_ratios)
                    if avg_overlap < 0.2:
                        return True
        except Exception:
            pass

        return False

    def _search_bing_cn(self, query: str) -> List[dict]:
        url = "https://cn.bing.com/search"
        params = urllib.parse.urlencode({
            "q": query,
            "setlang": "zh-CN",
            "ensearch": "0",
        })
        req = urllib.request.Request(
            f"{url}?{params}",
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                              "AppleWebKit/537.36 (KHTML, like Gecko) "
                              "Chrome/120.0 Safari/537.36",
                "Accept-Language": "zh-CN,zh;q=0.9",
            },
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            html = resp.read().decode("utf-8", errors="ignore")

        out = []
        blocks = re.findall(
            r'<li class="b_algo"[^>]*>(.*?)</li>',
            html, re.DOTALL,
        )
        for block in blocks[: self.max_results]:
            m_title = re.search(
                r'<h2[^>]*>\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
                block, re.DOTALL,
            )
            if not m_title:
                continue
            url_raw = m_title.group(1)
            title = re.sub(r"<[^>]+>", "", m_title.group(2)).strip()
            m_snip = re.search(r'<p[^>]*>(.*?)</p>', block, re.DOTALL)
            snippet = ""
            if m_snip:
                snippet = re.sub(r"<[^>]+>", "", m_snip.group(1)).strip()
            if title:
                out.append({
                    "title": title,
                    "url": url_raw,
                    "snippet": snippet,
                })
        return out

    def _search_bocha(self, query: str) -> List[dict]:
        if not self.api_key:
            raise RuntimeError("bocha 需要 api_key（环境变量 BOCHA_API_KEY）")
        url = "https://api.bochaai.com/v1/web-search"
        payload = json.dumps({
            "query": query,
            "summary": True,
            "count": self.max_results,
        }).encode("utf-8")
        req = urllib.request.Request(
            url, data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        out = []
        pages = (data.get("data") or {}).get("webPages", {}).get("value", [])
        for r in pages:
            out.append({
                "title": r.get("name", ""),
                "url": r.get("url", ""),
                "snippet": r.get("summary", "") or r.get("snippet", ""),
            })
        return out

    def _search_baidu(self, query: str) -> List[dict]:
        url = "https://www.baidu.com/s"
        params = urllib.parse.urlencode({"wd": query, "rn": self.max_results})
        req = urllib.request.Request(
            f"{url}?{params}",
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                              "AppleWebKit/537.36 (KHTML, like Gecko) "
                              "Chrome/120.0 Safari/537.36",
                "Accept-Language": "zh-CN,zh;q=0.9",
            },
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            html = resp.read().decode("utf-8", errors="ignore")

        out = []
        blocks = re.findall(
            r'<div[^>]*class="result[^"]*c-container[^"]*"[^>]*>(.*?)</div>\s*</div>',
            html, re.DOTALL,
        )
        if not blocks:
            blocks = re.findall(
                r'<h3[^>]*class="t"[^>]*>(.*?)</h3>',
                html, re.DOTALL,
            )
        for block in blocks[: self.max_results]:
            m_title = re.search(
                r'<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
                block, re.DOTALL,
            )
            if not m_title:
                continue
            url_raw = m_title.group(1)
            title = re.sub(r"<[^>]+>", "", m_title.group(2)).strip()
            m_snip = re.search(
                r'<span[^>]*class="content-right_[^"]*"[^>]*>(.*?)</span>',
                block, re.DOTALL,
            ) or re.search(
                r'class="c-abstract"[^>]*>(.*?)</',
                block, re.DOTALL,
            )
            snippet = ""
            if m_snip:
                snippet = re.sub(r"<[^>]+>", "", m_snip.group(1)).strip()
            if title:
                out.append({
                    "title": title,
                    "url": url_raw,
                    "snippet": snippet,
                })
        return out

    def _search_tavily(self, query: str) -> List[dict]:
        if not self.api_key:
            raise RuntimeError("tavily 需要 api_key")
        url = "https://api.tavily.com/search"
        payload = json.dumps({
            "api_key": self.api_key,
            "query": query,
            "max_results": self.max_results,
            "search_depth": "basic",
        }).encode("utf-8")
        req = urllib.request.Request(
            url, data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        out = []
        for r in data.get("results", []):
            out.append({
                "title": r.get("title", ""),
                "url": r.get("url", ""),
                "snippet": r.get("content", ""),
            })
        return out

    def _search_serper(self, query: str) -> List[dict]:
        if not self.api_key:
            raise RuntimeError("serper 需要 api_key")
        url = "https://google.serper.dev/search"
        payload = json.dumps({
            "q": query,
            "num": self.max_results,
        }).encode("utf-8")
        req = urllib.request.Request(
            url, data=payload,
            headers={
                "Content-Type": "application/json",
                "X-API-KEY": self.api_key,
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        out = []
        for r in data.get("organic", []):
            out.append({
                "title": r.get("title", ""),
                "link": r.get("link", ""),
                "url": r.get("link", ""),
                "snippet": r.get("snippet", ""),
            })
        return out

    def _search_duckduckgo(self, query: str) -> List[dict]:
        url = "https://html.duckduckgo.com/html/"
        params = urllib.parse.urlencode({"q": query})
        req = urllib.request.Request(
            f"{url}?{params}",
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                              "AppleWebKit/537.36 (KHTML, like Gecko) "
                              "Chrome/120.0 Safari/537.36",
            },
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            html = resp.read().decode("utf-8", errors="ignore")

        out = []
        blocks = re.findall(
            r'<a[^>]*class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>.*?'
            r'class="result__snippet"[^>]*>(.*?)</a>',
            html, re.DOTALL,
        )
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
    def build_query(original_question: str, seed_text: str) -> str:
        def clean(s: str) -> str:
            s = re.sub(r"【[^】]*】", " ", s)
            s = re.sub(r"\[[^\]]{0,10}\]", " ", s)
            s = re.sub(r"\s+", " ", s).strip()
            s = re.sub(r"^(上一层产物|归问|本层种子|上一层融合产物)[:：]?\s*", "", s)
            return s

        q = clean(original_question)
        if not q:
            q = clean(seed_text)
        if not q:
            q = "什么是意识"
        return q[:40]


# ============================================================
# 归用 · 结晶
# ============================================================

CRYSTAL_LABELS = {
    "plain":   "大白话",
    "steps":   "可操作步骤",
    "code":    "可执行代码",
    "insight": "启发延伸",
}

_CRYSTAL_FORBIDDEN = (
    "虚空、潜能、对偶、阴阳、结晶、涌现、本真、本己、存在性、主体性、"
    "超越、内在、他者、场域、生成、解构、递归、螺旋、张力、悖论、"
    "如其所是、某种程度上、某种意义上、从本质上讲、归根结底"
)


class Crystallizer:
    """归用 · 结晶：把 DGTF 的 all...1 转化为可用之物。"""

    def __init__(self, engine: "DGTFEngine"):
        self.engine = engine
        cfg = engine.config.get("crystal", {})
        self.model = cfg.get("model") or engine.reasoner_model
        self.json_model = cfg.get("json_model") or engine.default_model
        self.max_tokens = int(cfg.get("max_tokens", 4000))

    def run(self, question: str) -> str:
        start = time.time()
        original_question = question

        if self.config["interaction"].get("show_philosophy", True):
            print(PHILOSOPHY)

        interaction_enabled = self.config["interaction"].get("enabled", True)

        # 1. 搜索模式
        search_cfg_from_user = {"enabled": False, "provider": "", "api_key": ""}
        if (interaction_enabled
                and self.config["interaction"].get("ask_mode_search", True)):
            search_cfg_from_user = Interaction.ask_search_mode()
        self.search_enabled = search_cfg_from_user["enabled"]

        if self.search_enabled:
            scfg = dict(self.config.get("search", {}))
            scfg["provider"] = search_cfg_from_user["provider"]
            scfg["api_key"] = search_cfg_from_user["api_key"]
            self.web_search = WebSearch(scfg)

        # 2. 模式
        if interaction_enabled:
            self.mode_cfg = Interaction.ask_mode(self)
        else:
            self.mode_cfg = dict(self.config["modes"]["flow"])

        # 3. 起点
        if (interaction_enabled
                and self.config["interaction"].get("ask_origin", True)):
            origin = Interaction.ask_origin()
        else:
            origin = "zero"

        # 头部打印
        print(f"\n{'=' * 64}")
        print(f"🤔 原始问题（锚点）: {original_question}")
        print(f"{'=' * 64}")
        print(f"   节奏: {self.mode_cfg['label']} | "
              f"软 {self.mode_cfg['soft_max']} | "
              f"硬 {self.mode_cfg['hard_max']} | "
              f"起点: {origin}")
        if self.search_enabled:
            print(f"   模式: 联网辅助（{search_cfg_from_user['provider']}）")
        else:
            print(f"   模式: 纯内部")
        print(f"   ★ 螺旋回归 + 对偶判断 + 归用结晶")

        # 4. 构造交互 callback
        verbose = self.config["output"].get("verbose", True)
        show_dual = self.config["interaction"].get("show_dual_judge", True)

        def on_layer_pause(layer, pool_stats, product, all_check):
            if not interaction_enabled:
                return "continue"
            try:
                return Interaction.ask_stop_or_continue(
                    layer,
                    pool_stats["zeros"], pool_stats["ones"],
                    pool_stats["both"], pool_stats["amp"],
                    pool_stats["threads"], pool_stats["external"],
                    product,
                )
            except Exception as e:
                logger.warning("层间暂停失败：%s", e)
                return "continue"

        def on_soft_max_reached(layer, soft_max, hard_max, prev_products):
            if not interaction_enabled:
                return None
            extend_timeout = self.config["interaction"].get(
                "extend_timeout", 15)
            try:
                return Interaction.ask_extend_or_stop(
                    layer=layer,
                    soft_max=soft_max,
                    hard_max=hard_max,
                    last_products=prev_products,
                    timeout=extend_timeout,
                )
            except Exception as e:
                logger.warning("续跑询问失败：%s", e)
                return None

        # 5. 跑螺旋
        core = self._spiral_core(
            question=original_question,
            mode_cfg=self.mode_cfg,
            origin=origin,
            perspective_cfg=None,
            search_enabled=self.search_enabled,
            web_search=self.web_search,
            verbose=verbose,
            show_dual_judge=show_dual,
            on_layer_pause=on_layer_pause,
            on_soft_max_reached=on_soft_max_reached,
        )

        layers_data = core["layers_data"]
        pool = core["pool"]
        prev_products = core["prev_products"]
        growth_history = core["growth_history"]
        stop_reason = core["stop_reason"]
        stop_kind = core["stop_kind"]

        # 6. 收尾打印
        elapsed = time.time() - start
        print(f"\n{'=' * 64}")
        print(f"✨ 螺旋完成 | 耗时 {elapsed:.1f}s | 共 {len(layers_data)} 层")
        print(f"🌙 安住原因: {stop_reason}")
        print(f"📊 {self.total_calls} 次 LLM | {self.total_tokens} tokens")
        if self.pool_evictions:
            print(f"🗑️  池淘汰: {self.pool_evictions} 条（超上限）")
        print(f"{'=' * 64}")

        if prev_products:
            print("\n🔗 产物链（每层极性与归问）：")
            for i, p in enumerate(prev_products, 1):
                link = p.get("link_to_question", "")
                pol = p.get("polarity", "?")
                pexp = p.get("plain_explain", "")
                print(f"   第 {i} 层 → [{pol}] {p.get('desc','')}")
                if link:
                    print(f"           归问：{link}")
                if pexp:
                    print(f"           大白话：{pexp}")

        print(f"\n📦 此刻池子：")
        print(f"   0（阴）{len(pool['zeros'])} 条 | "
              f"1（阳）{len(pool['ones'])} 条 | "
              f"both {len(pool['both'])} 条 | "
              f"外部 {len(pool['external'])} 条")

        for target, label in [("ones", "1（阳）· 已确立"),
                                ("zeros", "0（阴）· 潜藏"),
                                ("both", "both · 阴阳同具")]:
            if pool[target]:
                print(f"\n   【{label}（最近 8 条）】")
                for i, item in enumerate(pool[target][-8:], 1):
                    k = KINDS.get(item.get("kind", "concept"), "?")
                    d = item.get("desc", "")
                    print(f"     {i}. [{k}] {d}")
                    if show_dual and item.get("why_0"):
                        print(f"          阴视：{item.get('why_0', '')[:60]}")
                    if show_dual and item.get("why_1"):
                        print(f"          阳视：{item.get('why_1', '')[:60]}")

        if pool["amp"]:
            total_amp = len(pool["amp"])
            show_last = 10
            print(f"\n🧘 & 印记（共 {total_amp} 条，"
                  f"显示最近 {min(total_amp, show_last)} 条）：")
            for i, a in enumerate(pool["amp"][-show_last:], 1):
                src = a.get("source", "")
                tag = " [ing]" if src == "ing" else ""
                print(f"     {i}. [{AMP_TYPES.get(a.get('type',''),'?')}]"
                      f"{tag} {a.get('desc','')}")
            if total_amp > show_last:
                print(f"     ... 还有 {total_amp - show_last} 条"
                      f"（详见保存的 Markdown/JSON）")

        both_threads = [t for t in pool["threads"]
                         if t.get("polarity") == "both"]
        if both_threads:
            print(f"\n🌊 both 线头（……）：")
            for i, t in enumerate(both_threads, 1):
                print(f"     {i}. {t.get('desc', '')}")

        if pool["external"]:
            print(f"\n🌐 外部事实（最近 5 条）：")
            for i, r in enumerate(pool["external"][-5:], 1):
                print(f"     {i}. {r.get('title', '')[:70]}")
                print(f"        来源：{r.get('url', '')}")

        # 7. all 生成
        all_view = ""
        cross_view_result: Optional[dict] = None
        if layers_data:
            print("\n🎯 生成 (all) · 对原始问题的回答...")
            all_view = self._render_all_view(
                original_question, layers_data, pool, stop_reason)
            print(f"\n{'=' * 64}\n🎯 对原始问题的回答\n{'=' * 64}")
            print(all_view)
            print(f"{'=' * 64}\n")

            # 7.1 第二视角系统
            last_check = layers_data[-1].get("all_check", {})
            sp_cfg = self.config.get("second_perspective", {})
            sp_enabled = sp_cfg.get("enabled", False)
            sp_trigger = sp_cfg.get("trigger", "after_main_all")
            should_trigger = (
                sp_enabled
                and (sp_trigger == "after_main_end"
                     or last_check.get("is_all"))
            )
            print(f">>> should_trigger={should_trigger} | "
                  f"sp_enabled={sp_enabled} | "
                  f"sp_trigger={sp_trigger!r} | "
                  f"is_all={last_check.get('is_all')} <<<")

            if should_trigger:
                try:
                    cross_view_result = self._run_cross_view_check(
                        original_question, layers_data, all_view
                    )
                    if cross_view_result.get("sp_result"):
                        sp = cross_view_result["sp_result"]
                        align = cross_view_result.get("align")
                        conf_before = cross_view_result.get("conf_before", 0.0)
                        conf_after = cross_view_result.get("conf_after", 0.0)

                        main_is_all_v = cross_view_result.get(
                            "main_is_all", False)
                        sp_is_all_v = sp.get("is_all", False)

                        if align:
                            print(f"\n🔭 [跨视角对齐] {align.get('align', '?')}")
                            if align.get("explain"):
                                print(f"   {align['explain']}")
                            print(f"   置信度：{conf_before:.2f} → "
                                  f"{conf_after:.2f}")

                            stats = self._recycle_cross_view_diff(
                                pool, align, len(layers_data)
                            )
                            cross_view_result["recycle_stats"] = stats
                            print(f"   差异回流：& 增 {stats['amp']} | "
                                  f"悬空线头增 {stats['threads']}")
                        elif main_is_all_v and not sp_is_all_v:
                            print(f"\n🔭 [跨视角] 第二视角未判 all，"
                                  f"标注'单视角收敛'")
                        elif not main_is_all_v and sp_is_all_v:
                            print(f"\n🔭 [跨视角] 第二视角已收敛，"
                                  f"主视角未达 all（不翻转主视角结果）")
                        else:
                            print(f"\n🔭 [跨视角] 双视角均未收敛")

                        all_view = cross_view_result["new_all_view"]

                        print(f"\n{'=' * 64}\n"
                              f"🎯 对原始问题的回答（含跨视角）\n"
                              f"{'=' * 64}")
                        print(all_view)
                        print(f"{'=' * 64}\n")
                except Exception as e:
                    logger.exception("第二视角系统失败：%s", e)
                    print(f"\n⚠️ 第二视角系统失败：{e}")

        # 8. 结晶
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
                ask_crystal = self.config["interaction"].get(
                    "ask_crystallize", True)
                if interaction_enabled and ask_crystal:
                    crystal_modes = Interaction.ask_crystallize()
                else:
                    auto = self.config.get("crystal", {}).get(
                        "auto_modes", []) or []
                    crystal_modes = tuple(
                        m for m in auto if m in CRYSTAL_LABELS)

            if crystal_modes:
                crystallizer = Crystallizer(self)
                crystal = crystallizer.run(
                    original_question, all_view, pool, layers_data,
                    modes=crystal_modes,
                )
                self._print_crystal(crystal)

        # 9. 保存
        self._save(original_question, layers_data, pool, stop_reason,
                    all_view, growth_history,
                    search_cfg_from_user, crystal,
                    cross_view_result=cross_view_result)
        return prev_products[-1].get("desc", "") if prev_products else ""

    def _build_context(self, question: str, all_view: str, pool: dict) -> str:
        amp_text = "\n".join(
            f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}"
            for a in pool.get("amp", [])[-10:]
        ) or "（无 & 印记）"

        both_threads = [t for t in pool.get("threads", [])
                        if t.get("polarity") == "both"]
        threads_text = "\n".join(
            f"- {t.get('desc','')}" for t in both_threads[-8:]
        ) or "（无线头）"

        return (
            f"【原始问题】\n{question}\n\n"
            f"【DGTF · all...1 最终回答】\n{all_view}\n\n"
            f"【其中的 & 印记（不可消解的对立统一）】\n{amp_text}\n\n"
            f"【其中的悬空线头（未闭合的方向）】\n{threads_text}\n"
        )

    def _plain(self, question: str, all_view: str, pool: dict) -> str:
        system = (
            "你是一位『翻译官』——专门把深奥的哲学回答翻译成人人能懂的日常语言。\n"
            "\n"
            "【你的身份】\n"
            "你不是哲学家。你是一个要跟邻居、同事、家人讲清楚这件事的普通人。\n"
            "\n"
            "【硬规则 · 最重要】\n"
            f"1. 以下词汇不要出现：{_CRYSTAL_FORBIDDEN}\n"
            "   如果你不小心用了，用括号立刻换成日常说法。\n"
            "2. 每句话都要能『看到画面』——有具体的人、动作、物体、场景。\n"
            "3. 用短句。一个句子只说一件事。\n"
            "4. 允许举例。举例要具体到人名、时间、地点、数字。\n"
            "5. 不写『这是个好问题』『让我们来看』这类套话。\n"
            "6. 直接说出结论，然后再说理。\n"
            "\n"
            "【输出格式 · 严格】\n"
            "## 一句话版本\n"
            "[≤30字。这句话要能直接说给不懂的人听。]\n"
            "\n"
            "## 展开版本\n"
            "[3-5 段。每段 2-4 句。段与段之间空一行。]\n"
            "\n"
            "## 举个例子\n"
            "[一个具体的、有时间地点人物的场景。]\n"
        )
        user = self._build_context(question, all_view, pool)
        return self.engine._call(
            system=system, user=user,
            temperature=0.5, max_tokens=self.max_tokens,
            model=self.model,
        )

    def _steps(self, question: str, all_view: str, pool: dict,
               layers_data: List[dict]) -> dict:
        chain_text = "\n".join(
            f"- 第 {ld.get('layer','?')} 层 → "
            f"[{ld.get('product',{}).get('polarity','?')}] "
            f"{ld.get('product',{}).get('desc','')}"
            for ld in layers_data
        ) or "（无产物链）"

        system = (
            "你是一位『行动设计师』。任务是把一个思想性的答案，变成可执行的行动方案。\n"
            "\n"
            "【硬规则】\n"
            "1. 每一步必须以动词开头（做/写/问/试/找/改/删/建/联系/记录...）\n"
            "2. 每步必须有『验收标准』——怎么知道做完了（可观测）\n"
            "3. 每步必须有『耗时预估』（用分钟/小时/天/周）\n"
            "4. 步骤之间必须有依赖：前一步不做完，后一步做不了\n"
            "5. 不允许『思考』『反思』『觉察』这类不可验收的动词\n"
            "6. 步骤数控制在 3-8 步。多于 8 步请合并\n"
            "7. 若答案本身不适合转步骤（如纯价值判断），"
            "令 applicable=false，并在 inapplicable_reason 说明\n"
            "\n"
            "【输出格式 · 严格 JSON】\n"
            "{\n"
            '  "applicable": true/false,\n'
            '  "inapplicable_reason": "若 applicable=false 则填写",\n'
            '  "goal": "一句话说清最终目标",\n'
            '  "preconditions": ["开始前需要什么（具体，不是抽象条件）"],\n'
            '  "steps": [\n'
            "    {\n"
            '      "n": 1,\n'
            '      "action": "动词开头的具体动作",\n'
            '      "why": "为什么这一步（≤30字）",\n'
            '      "verify": "怎么知道做完了（可观测）",\n'
            '      "time_estimate": "如 30分钟 / 1天 / 1周",\n'
            '      "risk": "可能出什么问题",\n'
            '      "fallback": "出问题了改怎么做"\n'
            "    }\n"
            "  ],\n"
            '  "success_criteria": "整体成功标准（可观测）",\n'
            '  "kill_criteria": "什么情况下应该放弃",\n'
            '  "review_cycle": "多久复盘一次，怎么复盘"\n'
            "}\n"
        )
        user = (
            self._build_context(question, all_view, pool)
            + f"\n\n【DGTF 产物链（供推导步骤路径）】\n{chain_text}"
        )
        raw = self.engine._call(
            system=system, user=user,
            temperature=0.4, max_tokens=self.max_tokens,
            json_mode=True, model=self.json_model,
        )
        data = self.engine._parse_json_safe(raw) or {
            "applicable": False,
            "inapplicable_reason": "JSON 解析失败",
        }
        return data

    def _code(self, question: str, all_view: str, pool: dict) -> dict:
        system = (
            "你是一位『把想法变成代码』的工程师。\n"
            "\n"
            "【第一步 · 判断适配性】\n"
            "先判断这个答案是否适合转成代码。\n"
            "- 适合：有明确输入输出、有可自动化的流程、有可计算的结构\n"
            "- 不适合：纯价值判断、纯人际互动、纯审美体验\n"
            "\n"
            "【第二步 · 如果适合】\n"
            "用 Python 写一份『最小可运行代码』。\n"
            "- 优先标准库\n"
            "- 用少量第三方库时说明安装命令\n"
            "- 代码要有 docstring，说明它做什么\n"
            "- 要有 if __name__ == \"__main__\" 里的可运行示例\n"
            "- 控制在 80 行以内\n"
            "\n"
            "【第三步 · 如果只适合伪代码】\n"
            "在 code 字段给出流程伪代码（不是真代码），说明每步输入输出。\n"
            "\n"
            "【输出格式 · 严格 JSON】\n"
            "{\n"
            '  "applicable": true/false,\n'
            '  "inapplicable_reason": "...",\n'
            '  "language": "python",\n'
            '  "dependencies": ["..."],\n'
            '  "code": "完整代码字符串（含换行）",\n'
            '  "usage": "怎么运行（命令行示例）",\n'
            '  "key_decisions": ["关键设计决策，每条≤30字"]\n'
            "}\n"
        )
        user = self._build_context(question, all_view, pool)
        raw = self.engine._call(
            system=system, user=user,
            temperature=0.3, max_tokens=self.max_tokens,
            json_mode=True, model=self.json_model,
        )
        data = self.engine._parse_json_safe(raw) or {
            "applicable": False,
            "inapplicable_reason": "JSON 解析失败",
        }
        return data

    def _insight(self, question: str, all_view: str, pool: dict) -> dict:
        system = (
            "你是一位『把具体映射到普遍』的思想者。\n"
            "但你不是哲学家——你是那种能从一个具体案例看出更大图景的资深从业者。\n"
            "\n"
            "【任务】\n"
            "从 DGTF 的这个回答里，给出 5-7 条『启发』。\n"
            "每条启发必须包含三个部分：\n"
            "- 洞察（insight）：一句话，抽象但有骨头\n"
            "- 场景（scenario）：什么时候用得上（具体）\n"
            "- 提醒（caution）：一个反直觉的提醒\n"
            "\n"
            "【硬规则】\n"
            "1. 不要总结回答本身——那是 DGTF 的活。要往外延伸。\n"
            "2. 每条启发都要能独立成立（不依赖其他条目）\n"
            f"3. 避免这些词：{_CRYSTAL_FORBIDDEN}\n"
            "4. 至少 2 条要『反常识』——违反直觉但有道理\n"
            "5. 场景要具体到『做什么事、遇到什么人、什么时刻』\n"
            "\n"
            "【输出格式 · 严格 JSON】\n"
            "{\n"
            '  "insights": [\n'
            "    {\n"
            '      "insight": "...",\n'
            '      "scenario": "...",\n'
            '      "caution": "..."\n'
            "    }\n"
            "  ]\n"
            "}\n"
        )
        user = self._build_context(question, all_view, pool)
        raw = self.engine._call(
            system=system, user=user,
            temperature=0.7, max_tokens=self.max_tokens,
            json_mode=True, model=self.json_model,
        )
        data = self.engine._parse_json_safe(raw) or {"insights": []}
        return data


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
    def ask_search_mode() -> dict:
        timeout = 15
        print("\n" + "=" * 64)
        print("  选择模式")
        print("=" * 64)
        print("  [1] 纯内部 — 哲学伴侣（默认）")
        print("      从此刻思想生成里长出回答，不借外部")
        print("  [2] 联网辅助 — 研究助手")
        print("      阳视角可联网获取事实，适合时效/事实类问题")
        print("=" * 64)
        print(f"  {timeout:.0f}秒未输入将自动选择纯内部")
        print("=" * 64)
        try:
            raw = input_with_timeout("请选择 [1-2，回车=1]> ", timeout=timeout)
        except (EOFError, KeyboardInterrupt):
            raw = None
        choice = (raw.strip() if raw else "1") or "1"
        if choice != "2":
            return {"enabled": False, "provider": "", "api_key": ""}

        print("\n  选择搜索提供商")
        print("=" * 64)
        print("  [1] Bing 中国站（免 key，国内可访问，推荐）")
        print("  [2] 百度（免 key，国内可访问）")
        print("  [3] Bocha（博查，需 key，国内直连，质量最好）")
        print("  [4] DuckDuckGo（免 key，需梯子）")
        print("  [5] Tavily（需 key + 梯子）")
        print("=" * 64)
        try:
            raw2 = input_with_timeout("请选择 [1-5，回车=1]> ", timeout=timeout)
        except (EOFError, KeyboardInterrupt):
            raw2 = None
        p = (raw2.strip() if raw2 else "1") or "1"
        provider_map = {
            "1": "bing_cn",
            "2": "baidu",
            "3": "bocha",
            "4": "duckduckgo",
            "5": "tavily",
        }
        provider = provider_map.get(p, "bing_cn")

        api_key = ""
        if provider == "bocha":
            env_key = os.getenv("BOCHA_API_KEY", "").strip()
            if env_key:
                api_key = env_key
                print(f"   ✓ 已从环境变量读取 BOCHA_API_KEY")
            else:
                try:
                    api_key = input("  请输入 Bocha API key> ").strip()
                except (EOFError, KeyboardInterrupt):
                    api_key = ""
                if not api_key:
                    print("   ⚠️ 未提供 key，回退到 Bing 中国站")
                    provider = "bing_cn"
        elif provider == "tavily":
            env_key = os.getenv("TAVILY_API_KEY", "").strip()
            if env_key:
                api_key = env_key
                print(f"   ✓ 已从环境变量读取 TAVILY_API_KEY")
            else:
                try:
                    api_key = input("  请输入 Tavily API key> ").strip()
                except (EOFError, KeyboardInterrupt):
                    api_key = ""
                if not api_key:
                    print("   ⚠️ 未提供 key，回退到 Bing 中国站")
                    provider = "bing_cn"

        print(f"\n✓ 已选：联网辅助（{provider}）")
        return {"enabled": True, "provider": provider, "api_key": api_key}

    @staticmethod
    def ask_stop_or_continue(layer, pool_z, pool_o, pool_both, amp_count,
                              thread_count, ext_count, last_product, timeout=10.0) -> str:
        print("\n" + "-" * 64)
        print(f"  第 {layer} 层 | 池: 0有{pool_z} 1有{pool_o} both有{pool_both} "
              f"| &{amp_count} | 线头{thread_count} | 外部事实{ext_count}")
        print(f"  上一层产物：[{last_product.get('polarity','?')}] "
              f"{last_product.get('desc','')[:50]}")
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

    @staticmethod
    def ask_crystallize() -> Tuple[str, ...]:
        timeout = 15
        print("\n" + "=" * 64)
        print("  💎 归用 · 结晶")
        print("  —— 把 all...1 从思想态，落到可用态")
        print("=" * 64)
        print("  [1] 大白话     —— 去诗意，去玄学，只剩事")
        print("  [2] 可操作步骤  —— 编号步骤 + 验收标准 + 耗时")
        print("  [3] 可执行代码  —— 若适配则给可运行代码")
        print("  [4] 启发延伸    —— 对现实和未来的映射")
        print("  [5] 全部")
        print("  [回车] 跳过")
        print("=" * 64)
        print(f"  {timeout:.0f}秒未输入将自动生成全部")
        print("=" * 64)
        try:
            raw = input_with_timeout("请选择 [1-5]> ", timeout=timeout)
        except (EOFError, KeyboardInterrupt):
            raw = None

        if raw is None:
            print("  [超时 → 默认全部]")
            return ("plain", "steps", "code", "insight")

        c = (raw.strip() if raw else "") or ""
        if c == "1":
            return ("plain",)
        if c == "2":
            return ("steps",)
        if c == "3":
            return ("code",)
        if c == "4":
            return ("insight",)
        if c == "5":
            return ("plain", "steps", "code", "insight")
        return ()

    @staticmethod
    def ask_extend_or_stop(
        layer: int,
        soft_max: int,
        hard_max: int,
        last_products: List[dict],
        timeout: float = 15.0,
    ) -> Optional[int]:
        """未收敛时的续跑询问。"""
        print("\n" + "=" * 64)
        print(f"  ⚠️  第 {layer} 层停下，未达 all")
        print("=" * 64)
        print(f"  当前：软上限 {soft_max} | 硬上限 {hard_max}")
        if last_products:
            print(f"  产物链（最近 3 层）：")
            for p in last_products[-3:]:
                pol = p.get("polarity", "?")
                desc = p.get("desc", "")[:55]
                print(f"    [{pol}] {desc}")
        print("-" * 64)
        print("  [数字] 设置新的软上限（总层数，如 6 / 8 / 10）")
        print("  [stop] 就此停下，生成当前回答")
        print(f"  {timeout:.0f} 秒未输入将自动 stop")
        print("=" * 64)
        try:
            raw = input_with_timeout("继续到几层？> ", timeout=timeout)
        except (EOFError, KeyboardInterrupt):
            raw = None

        if raw is None:
            print("  [超时 → stop]")
            return None

        s = raw.strip().lower()
        if not s or s in ("stop", "q", "quit", "停", "安住"):
            return None

        try:
            n = int(s)
        except ValueError:
            print(f"  ⚠️ 无法识别「{s}」，视为 stop")
            return None

        if n <= layer:
            print(f"  ⚠️ {n} 不大于当前层 {layer}，视为 stop")
            return None

        return n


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

    def _load_config(self, path: str) -> dict:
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
                        logger.info("空 content，重试 %d/%d", attempt, self.max_retries)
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
        self._enforce_pool_limit(pool)
        return stats

    def _enforce_pool_limit(self, pool: dict):
        limit = int(self.config["pool"].get("max_pool_size", 200))
        if limit <= 0:
            return
        for key in ("zeros", "ones", "both", "threads", "amp", "external", "meta"):
            if key in pool and len(pool[key]) > limit:
                evict = len(pool[key]) - limit
                pool[key] = pool[key][-limit:]
                self.pool_evictions += evict
                logger.debug("池 %s 淘汰 %d 条（上限 %d）", key, evict, limit)

    def _pool_health(self, pool: dict) -> dict:
        return {
            "zeros": len(pool["zeros"]),
            "ones": len(pool["ones"]),
            "both": len(pool["both"]),
            "amp": len(pool["amp"]),
            "threads": len(pool["threads"]),
            "external": len(pool.get("external", [])),
            "total": len(pool["zeros"]) + len(pool["ones"]),
        }

    @staticmethod
    def _is_dup(new: dict, existing: List[dict]) -> bool:
        nd = new.get("desc", "")
        if not nd:
            return True
        for e in existing:
            ed = e.get("desc", "") if isinstance(e, dict) else str(e)
            if not ed:
                continue
            if nd == ed:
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
    # 阴视角展开
    # ========================================================
    def _expand_yin_view(self, original_question: str, seed_text: str,
                          relevant: dict,
                          perspective_cfg: Optional[dict] = None) -> str:
        cfg = self.config["phases"]["yin_view"]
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

        system = '''你处于【0 · 阴视角】。

【核心】0 是"尚未显形"的那一面。

不问它属于哪个领域。
不问用什么语言说它。
它就是"还没出来"本身。

你看到的一切"未定"，不管它穿着什么外衣——
  是"未观测"，还是"未启示"，
  是"未落笔"，还是"未承认"，
  是"未发生"，还是"未成形"，
  是"还没问"，还是"还没答"，
它都是 0。

【对偶原则】你只从阴视角看。
问自己：从种子里看出去，
- 哪些面向还没显形？
- 哪些还没出来？
- 这段对话里，什么是空、缺、待填的位置？

【螺旋原则】所有展开最终都要回到原始问题。

【语言的边界】
不必先选语言。
不必先想"这属于哪个领域"。
让词在你说出的时候自己出现——
如果那个未显形的东西需要科学词，就用科学词；
需要诗，就用诗；
需要日常白话，就用日常白话。
不问出处，只求说出。

【重要】0 可以是：
  概念 / 事件 / 人 / 物品 / 新起点 / 悬空线头 / 探针问题 / 任何未定之物

输出格式：`- [kind] 描述`，每行一条
  kind 从：concept/event/person/object/startpoint/question/thread/other
  描述 20-80 字，必须语义完整

【质量规则】
- 提 4-8 条
- 每条都要和【原始问题】有可追溯的关联
- 与已知 0 重复的跳过
- 禁止乱码、无意义符号
'''
        if perspective_cfg and perspective_cfg.get("language_boundary"):
            system += "\n\n【本视角的语域倾向】\n" + perspective_cfg["language_boundary"]

        return self._call(system, "\n\n".join(parts),
                          cfg["temperature"], cfg["max_tokens"], model=model)
    def _expand_yang_view(self, original_question: str, seed_text: str,
                           relevant: dict,
                           external_facts: Optional[List[dict]] = None,
                           perspective_cfg: Optional[dict] = None) -> str:
        cfg = self.config["phases"]["yang_view"]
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

        if external_facts:
            parts.append("【外部事实（联网获取 · 供参考，不必须采纳）】")
            for i, r in enumerate(external_facts, 1):
                title = r.get("title", "")
                snippet = r.get("snippet", "")
                url = r.get("url", "")
                parts.append(f"[{i}] {title}\n    {snippet}\n    来源：{url}")

        system = '''你处于【1 · 阳视角】。

【核心】1 是"已经显形"的那一面。

不问它属于哪个领域。
不问用什么语言说它。
它就是"已经出来"本身。

你看到的一切"已定"，不管它穿着什么外衣——
  是"已证实"，还是"已应许"，
  是"已落笔"，还是"已承认"，
  是"已发生"，还是"已成形"，
  是"已经问"，还是"已经答"，
它都是 1。

【对偶原则】你只从阳视角看。
问自己：从种子里看出去，
- 哪些面向已经显形？
- 哪些已经出来？
- 这段对话里，什么是实、有、已成形的位置？

【螺旋原则】所有展开最终都要回到原始问题。

【语言的边界】
不必先选语言。
不必先想"这属于哪个领域"。
让词在你说出的时候自己出现——
如果那个已显形的东西需要科学词，就用科学词；
需要诗，就用诗；
需要日常白话，就用日常白话。
不问出处，只求说出。

【重要】1 可以是：
  概念 / 事件 / 人 / 物品 / 新起点 / 已确立的线头 / 探针 / 任何已成型之物

输出格式：`- [kind] 描述`，每行一条
  kind 从：concept/event/person/object/startpoint/question/thread/other
  描述 20-80 字，必须语义完整

【质量规则】
- 提 4-8 条
- 每条都要和【原始问题】有可追溯的关联
- 与已知 1 重复的跳过
- 禁止乱码、无意义符号
- 若有【外部事实】，可以作为"已确立事实"的参考，但不要直接抄，要化为你的表达
'''
        if perspective_cfg and perspective_cfg.get("language_boundary"):
            system += "\n\n【本视角的语域倾向】\n" + perspective_cfg["language_boundary"]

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
    # 对偶判断
    # ========================================================
    def _dual_judge(self, original_question: str, seed_text: str,
                     candidates: List[dict]) -> List[dict]:
        if not candidates:
            return []

        cfg = self.config["phases"]["dual_judge"]
        model = cfg.get("model") or self.default_model

        candidates_text = "\n".join(
            f"{i+1}. [{c.get('kind', 'concept')}] {c.get('desc', '')}"
            for i, c in enumerate(candidates)
        )

        parts = [
            f"【原始问题（锚点）】\n{original_question}",
            f"【本层种子】\n{seed_text}",
            f"【候选列表（共 {len(candidates)} 条）】\n{candidates_text}",
        ]

        system = '''你是【对偶判断】阶段。

【核心原则】
0 和 1 不是事物的属性，是事物在特定问题下的位置。

0 = 尚未显形的那一面。
    不必先问它属于哪个领域，
    不必先问该用什么词。
    任何"还没出来"都是它。

1 = 已经显形的那一面。
    不必先问它属于哪个领域，
    不必先问该用什么词。
    任何"已经出来"都是它。

both = 阴阳同具——它同时是未显形的潜能，又是已显形的存在。

对每个候选，给出：
  - polarity: '0' / '1' / 'both'
  - why_0: 从阴视角看，它为什么是（或不是）0？（30字内）
  - why_1: 从阳视角看，它为什么是（或不是）1？（30字内）

【★ 收紧 both 的判定 · 最重要】
both 不是「两面都有依据」就算，而是——
  该候选**同时**在两面都是**核心特征**，
  且**去掉任何一面都会改变它的本质**。

常见的错误：
  把「未定的成分」和「已定的成分」加在一起就归 both。
  · 例：「一段尚未被命名的情感」——主位置在未定，少量已定（它已存在）
    → 应归 0，不归 both。

正确做法：先问「它的主要位置在哪一端？」
  - 若以未显形为主，只有少量已定成分 → 归 0
  - 若以已显形为主，只有少量未定成分 → 归 1
  - 只有当两端势均力敌且都不可去除时 → both

【★ 比例约束】
一批候选中 both 不应超过 30%。
若发现给 both 超过 30%，说明判断过宽，需重新收紧。
宁可给 0 或 1，不要给 both——除非真的两端对称。

【判断指引】
- 若两面都倾向未显形 → 0
- 若两面都倾向已显形 → 1
- 若两面冲突，以「这个位置在原始问题下更接近哪端」为准，**不归 both**

严格 JSON：
{
  "judgments": [
    {"idx": 1, "polarity": "0", "why_0": "...", "why_1": "..."},
    ...
  ]
}

idx 对应候选列表的编号。
'''
        try:
            raw = self._call(system, "\n\n".join(parts),
                              cfg["temperature"], cfg["max_tokens"],
                              json_mode=True, model=model)
        except Exception as e:
            logger.error("对偶判断失败: %s", e)
            return [{**c, "polarity": "both", "why_0": "判断失败", "why_1": "判断失败"}
                    for c in candidates]

        data = self._parse_json_safe(raw)
        if not isinstance(data, dict):
            return [{**c, "polarity": "both", "why_0": "解析失败", "why_1": "解析失败"}
                    for c in candidates]

        judgments = data.get("judgments", [])
        jmap = {}
        for j in judgments:
            if not isinstance(j, dict):
                continue
            try:
                idx = int(j.get("idx", 0))
            except (ValueError, TypeError):
                continue
            pol = str(j.get("polarity", "both")).lower()
            if pol not in ("0", "1", "both"):
                pol = "both"
            jmap[idx] = {
                "polarity": pol,
                "why_0": str(j.get("why_0", ""))[:200],
                "why_1": str(j.get("why_1", ""))[:200],
            }

        enriched = []
        for i, c in enumerate(candidates, 1):
            j = jmap.get(i, {"polarity": "both", "why_0": "", "why_1": ""})
            enriched.append({
                "desc": c.get("desc", ""),
                "kind": c.get("kind", "concept"),
                "polarity": j["polarity"],
                "why_0": j["why_0"],
                "why_1": j["why_1"],
            })
        return enriched

    def _phase_ing(self, original_question: str, seed_text: str,
                    relevant: dict, full_pool: dict,
                    short: bool = False,
                    perspective_cfg: Optional[dict] = None) -> str:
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

        system = '''你处于【ing · 修行对撞】。
ing 是修行进行态——顿悟发生处。

【螺旋原则】
你正在为回答【原始问题】而对撞。

按六步展开：
一、让 0 和 1 各把话说完：在哪里交错，在哪里错过。
二、各推到极端：纯 0 走向哪里？纯 1 走向哪里？
三、找反转点：什么条件下 0 转 1，1 转 0？
四、让对撞生成新东西：不是折中，是生成。
五、标出撞不动的地方：用 '&' 显式标记。
    用 '...' 标记可继续的方向。用 '/' 标记正在进入的转化。
六、回到原始问题：
    这一步的对撞，对【原始问题】意味着什么？

【重要】必须输出完整的六步。
语气：像修行者，不煽情、不客服、不故作高深。
不必先选语言，不必先想领域。
让词在你说出的时候自己出现——
需要什么词，就用什么词。
'''
        if perspective_cfg and perspective_cfg.get("ing_flavor"):
            system += "\n\n【本视角的对撞气质】\n" + perspective_cfg["ing_flavor"]

        return self._call(system, "\n\n".join(parts), 0.7,
                          cfg["max_tokens"], model=model)
    @staticmethod
    def _is_ing_complete(text: str) -> bool:
        if not text:
            return False
        if len(text.strip()) < 800:
            return False
        markers = (
            "六、", "六.", "六:", "六 ·",
            "【六", "第六步", "第六阶段",
            "回到原始问题", "回到原初", "回到问题",
        )
        return any(m in text for m in markers)

    def _check_and_retry_ing(self, ring, original_question, seed_text,
                              relevant, pool):
        if ring and self._is_ing_complete(ring):
            return ring

        logger.warning("ing 输出疑似截断或过短（长度=%d），用短 context 重试",
                       len(ring or ""))
        print(f"   ⚠️ ing 输出疑似截断（长度={len(ring or '')}），用短 context 重试...")

        ring2 = self._phase_ing(original_question, seed_text, relevant,
                                 pool, short=True)
        if ring2 and self._is_ing_complete(ring2):
            return ring2

        logger.warning("短 context 重试仍不完整（长度=%d）",
                       len(ring2 or ""))
        if len(ring2 or "") > len(ring or ""):
            return ring2
        return ring


    def _spiral_core(self,
                      question: str,
                      mode_cfg: dict,
                      origin: str = "zero",
                      perspective_cfg: Optional[dict] = None,
                      search_enabled: bool = False,
                      web_search: Optional["WebSearch"] = None,
                      verbose: bool = True,
                      show_dual_judge: bool = True,
                      on_layer_pause: Optional[Any] = None,
                      on_soft_max_reached: Optional[Any] = None,
                      ) -> dict:
        """唯一的螺旋实现。所有调用方（主系统 / 第二视角）共用。"""
        soft_max = int(mode_cfg["soft_max"])
        hard_max = int(mode_cfg["hard_max"])

        pool: Dict[str, Any] = {
            "zeros": [], "ones": [], "both": [],
            "amp": [], "threads": [], "meta": [], "external": [],
        }
        layers_data: List[dict] = []
        prev_products: List[dict] = []
        growth_history: List[dict] = []
        saturation_streak = 0
        seed_text = question
        stop_reason = ""
        stop_kind = "max"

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

                top_k = self.config["pool"].get("retrieve_top_k", 15)
                retrieve_seed = f"{question}\n{seed_text}"
                relevant = self._retrieve_relevant(pool, retrieve_seed, top_k)
                pool_stats_before = self._pool_health(pool)

                vp(f"\n🌀 ══════ 第 {layer} 层 · 螺旋 ══════")
                vp(f"   原始问题: {question[:60]}"
                   f"{'...' if len(question) > 60 else ''}")
                vp(f"   本层种子: {seed_text[:80]}"
                   f"{'...' if len(seed_text) > 80 else ''}")
                vp(f"   池: 0有{pool_stats_before['zeros']} "
                   f"1有{pool_stats_before['ones']} "
                   f"both有{pool_stats_before['both']} "
                   f"| &{pool_stats_before['amp']} "
                   f"| 线头{pool_stats_before['threads']} "
                   f"| 外部{pool_stats_before['external']}")

                # 联网
                external_facts: List[dict] = []
                if search_enabled and web_search:
                    query = WebSearch.build_query(question, seed_text)
                    vp(f"\n🌐 [联网] 查询：{query}")
                    external_facts = web_search.search(query)
                    vp(f"   ✓ 获取 {len(external_facts)} 条外部事实")
                    for i, r in enumerate(external_facts[:3], 1):
                        vp(f"   [{i}] {r.get('title', '')[:60]}")
                    for r in external_facts:
                        url = r.get("url", "")
                        if not url:
                            continue
                        if any(x.get("url") == url for x in pool["external"]):
                            continue
                        pool["external"].append({
                            "title": r.get("title", ""),
                            "url": url,
                            "snippet": r.get("snippet", ""),
                            "layer": layer,
                        })

                # 展开
                vp(f"\n🌌 [展开] 阴阳两视角各自看种子...")

                if origin == "one":
                    r_yang = self._expand_yang_view(
                        question, seed_text, relevant,
                        external_facts, perspective_cfg)
                    vp(f"\n☀️ [阳视角]\n{r_yang}\n")
                    candidates_yang = self._extract_items(r_yang)
                    r_yin = self._expand_yin_view(
                        question, seed_text, relevant, perspective_cfg)
                    vp(f"\n💧 [阴视角]\n{r_yin}\n")
                    candidates_yin = self._extract_items(r_yin)
                elif origin == "all":
                    all_seed = f"【all 起点】从全息看：{seed_text}"
                    r_yin = self._expand_yin_view(
                        question, all_seed, relevant, perspective_cfg)
                    vp(f"\n💧 [阴视角]\n{r_yin}\n")
                    candidates_yin = self._extract_items(r_yin)
                    r_yang = self._expand_yang_view(
                        question, all_seed, relevant,
                        external_facts, perspective_cfg)
                    vp(f"\n☀️ [阳视角]\n{r_yang}\n")
                    candidates_yang = self._extract_items(r_yang)
                else:
                    r_yin = self._expand_yin_view(
                        question, seed_text, relevant, perspective_cfg)
                    vp(f"\n💧 [阴视角]\n{r_yin}\n")
                    candidates_yin = self._extract_items(r_yin)
                    r_yang = self._expand_yang_view(
                        question, seed_text, relevant,
                        external_facts, perspective_cfg)
                    vp(f"\n☀️ [阳视角]\n{r_yang}\n")
                    candidates_yang = self._extract_items(r_yang)

                all_candidates = []
                seen_descs: List[str] = []
                for c in candidates_yin + candidates_yang:
                    d = c.get("desc", "")
                    if any(d == s or d in s or s in d for s in seen_descs):
                        continue
                    seen_descs.append(d)
                    all_candidates.append(c)

                vp(f"   📋 两组展开共 {len(all_candidates)} 条候选")

                # 对偶判断
                vp(f"\n🔮 [对偶判断] 从阴阳两面各看一次...")
                judged = self._dual_judge(question, seed_text, all_candidates)

                for i, j in enumerate(judged, 1):
                    pol = j.get("polarity", "both")
                    pol_label = {"0": "0（阴）", "1": "1（阳）",
                                  "both": "both（阴阳同具）"}[pol]
                    k = KINDS.get(j.get("kind", "concept"), "?")
                    d = j.get("desc", "")
                    vp(f"   [{i}] [{k}][{pol_label}] {d}")
                    if show_dual_judge:
                        w0 = j.get("why_0", "")
                        w1 = j.get("why_1", "")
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
                vp(f"   ➕ 对偶判断归入：0 增 {az} | 1 增 {ao} | both 增 {ab}")

                # ing
                vp(f"\n🌀 [ing · 修行对撞]...")
                ring = self._phase_ing(
                    question, seed_text, relevant, pool, short=False,
                    perspective_cfg=perspective_cfg)
                ring = self._check_and_retry_ing(
                    ring, question, seed_text, relevant, pool)
                if not ring or len(ring.strip()) < 100:
                    logger.error("ing 重试仍失败")
                    ring = f"（本层 ing 未生成，种子停留）\n\n{seed_text}"
                    vp(f"   ⚠️ ing 重试仍失败，本层标记未生成")
                vp(f"\n   🔥 [ing·修行]\n{ring}\n")

                # he
                vp(f"🧘 [& · 融合] 融合出「一个」新产物...")
                product = self._phase_he(question, seed_text, ring, relevant)
                pdesc = product.get("desc", "")
                preason = product.get("reason", "")
                plink = product.get("link_to_question", "")
                vp(f"\n   ✨ [融合产物（未定极性）]")
                vp(f"      描述：{pdesc}")
                vp(f"      理由：{preason}")
                vp(f"      归问：{plink}")

                vp(f"\n💬 [产物大白话]...")
                product_plain = self._explain_product(question, product)
                if product_plain:
                    vp(f"   → {product_plain}")
                product["plain_explain"] = product_plain

                # 产物 + 线头对偶判断
                threads_raw = product.get("threads", [])
                thread_candidates = []
                for t in threads_raw:
                    if isinstance(t, dict):
                        td = str(t.get("desc", "")).strip()
                        if td:
                            thread_candidates.append({
                                "desc": td,
                                "kind": str(t.get("kind", "concept")).lower(),
                            })

                combined_candidates = [{"desc": pdesc, "kind": "startpoint"}]
                combined_candidates.extend(thread_candidates)

                vp(f"\n🔮 [对偶判断 · 产物"
                   f"{' + 线头' if thread_candidates else ''}]...")
                combined_judged = self._dual_judge(
                    question, seed_text, combined_candidates)
                product_judgment = (combined_judged[0] if combined_judged
                                     else {"polarity": "both",
                                           "why_0": "", "why_1": ""})
                thread_judged = (combined_judged[1:]
                                  if len(combined_judged) > 1 else [])

                ppol = product_judgment.get("polarity", "both")
                pol_label = {"0": "0（阴）", "1": "1（阳）",
                              "both": "both（阴阳同具）"}[ppol]
                vp(f"   → 产物极性：{pol_label}")
                if show_dual_judge:
                    vp(f"      阴视：{product_judgment.get('why_0','')}")
                    vp(f"      阳视：{product_judgment.get('why_1','')}")

                if thread_candidates:
                    new_threads = []
                    for i, t in enumerate(thread_candidates):
                        if i < len(thread_judged):
                            j = thread_judged[i]
                            new_threads.append({
                                "desc": t["desc"],
                                "kind": t["kind"],
                                "polarity": j.get("polarity", "both"),
                                "why": (f"阴视：{j.get('why_0','')[:40]}；"
                                        f"阳视：{j.get('why_1','')[:40]}"),
                            })
                    product["threads"] = new_threads
                    for i, t in enumerate(new_threads, 1):
                        tpol = t["polarity"]
                        vp(f"   [{i}][{tpol}] {t['desc']}")

                # 回流
                vp(f"\n♻️  [回流]...")
                stats = self._recycle(pool, product, product_judgment, layer)
                vp(f"   → 产物回流：归0 {stats['fusion_to_0']} | "
                   f"归1 {stats['fusion_to_1']} | "
                   f"归both {stats['fusion_to_both']}")
                vp(f"   → & 印记（he 提炼）：{stats['amp_added']}")
                vp(f"   → 线头 归0:{stats['threads_to_0']} "
                   f"归1:{stats['threads_to_1']} "
                   f"暂留:{stats['threads_stay']}")

                ing_stats = self._recycle_ing_materials(pool, ring, layer)
                vp(f"   → ing 原材料：& {ing_stats['amps']} | "
                   f"... {ing_stats['threads']} | "
                   f"/ {ing_stats['transitions']}")

                # 压缩
                compress_every = self.config["pool"].get("compress_every_n", 1)
                if layer % compress_every == 0:
                    before = self._pool_health(pool)
                    self._compress_pool(pool)
                    after = self._pool_health(pool)
                    vp(f"\n🗜️  [压缩] 0: {before['zeros']}→{after['zeros']} | "
                       f"1: {before['ones']}→{after['ones']} | "
                       f"both: {before['both']}→{after['both']}")

                pool_stats_after = self._pool_health(pool)
                growth = {
                    "layer": layer,
                    "total": (pool_stats_after["total"]
                              - pool_stats_before["total"]),
                    "zeros": pool_stats_after["zeros"],
                    "ones": pool_stats_after["ones"],
                    "both": pool_stats_after["both"],
                }
                growth_history.append(growth)

                vp(f"   📊 池累计：0有{pool_stats_after['zeros']} "
                   f"1有{pool_stats_after['ones']} "
                   f"both有{pool_stats_after['both']} "
                   f"| &{pool_stats_after['amp']} "
                   f"| 线头{pool_stats_after['threads']} "
                   f"| 外部{pool_stats_after['external']}")
                vp(f"   📈 本层增长：{growth['total']:+d}")

                # all 判据
                vp(f"\n🔍 [all 判据]...")
                all_check = self._check_all(
                    question, seed_text, product, product_judgment,
                    pool, prev_products, growth_history,
                    soft_max=soft_max,
                )
                vp(f"   → is_all={all_check['is_all']} | "
                   f"conf={all_check['confidence']:.2f} | "
                   f"aq={all_check.get('answer_quality', 0.0):.2f}")
                vp(f"   → {all_check['why']}")

                product_with_pol = dict(product)
                product_with_pol["polarity"] = ppol
                product_with_pol["why_0"] = product_judgment.get("why_0", "")
                product_with_pol["why_1"] = product_judgment.get("why_1", "")

                layers_data.append({
                    "layer": layer,
                    "seed": seed_text,
                    "external_facts_count": len(external_facts),
                    "expand_yin_raw": r_yin,
                    "expand_yang_raw": r_yang,
                    "candidates": all_candidates,
                    "judged": judged,
                    "ing": ring,
                    "product": product_with_pol,
                    "product_judgment": product_judgment,
                    "all_check": all_check,
                    "recycle_stats": stats,
                    "growth": growth,
                    "probes": [],
                })
                prev_products.append(product_with_pol)

                # 收敛
                if all_check["is_all"]:
                    stop_reason = (f"第 {layer} 层：产物已回答原始问题"
                                   f"（conf={all_check['confidence']:.2f}, "
                                   f"aq={all_check.get('answer_quality', 0.0):.2f}）")
                    vp(f"\n🌈 {stop_reason}")
                    vp(f"🌈 收敛为一个确定的 1：{pdesc}")
                    stop_kind = "all"
                    break

                # 饱和
                eps = self.config["pool"].get("growth_epsilon", 5)
                sat_streak = self.config["pool"].get("saturation_streak", 2)
                if growth["total"] < eps:
                    saturation_streak += 1
                    vp(f"\n   💤 池子增长低于 {eps}，"
                       f"饱和 {saturation_streak}/{sat_streak}")
                    if saturation_streak >= sat_streak:
                        stop_reason = (f"第 {layer} 层：连续 {sat_streak} "
                                       f"层池子饱和，自然安住")
                        vp(f"🌙 {stop_reason}")
                        stop_kind = "saturated"
                        break
                else:
                    saturation_streak = 0

                # 层间暂停
                if on_layer_pause is not None:
                    try:
                        decision = on_layer_pause(
                            layer, pool_stats_after,
                            product_with_pol, all_check,
                        )
                    except Exception as e:
                        logger.warning("层间暂停 callback 异常：%s", e)
                        decision = "continue"
                    if decision == "stop":
                        stop_reason = f"第 {layer} 层：用户选择安住"
                        vp(f"\n🌙 {stop_reason}")
                        stop_kind = "user"
                        break

                # 软上限
                if layer >= soft_max:
                    last_all = layers_data[-1].get("all_check", {})
                    last_conf = last_all.get("confidence", 0.0)
                    if last_conf >= 0.5:
                        stop_reason = (f"第 {layer} 层：软上限 {soft_max} 到"
                                       f"（all 置信度 {last_conf:.2f}，接近收敛）")
                    else:
                        stop_reason = (f"第 {layer} 层：软上限 {soft_max} 到"
                                       f"（未达 all）")
                    vp(f"\n🌙 {stop_reason}")
                    stop_kind = "soft_max"
                    break

                # 探针
                vp(f"\n🌱 [探针 · 自问]...")
                relevant_for_probe = self._retrieve_relevant(
                    pool, retrieve_seed, top_k)
                probe_data = self._phase_probe(
                    question, seed_text, relevant_for_probe,
                    product_with_pol, product_judgment,
                )
                probes = probe_data.get("probes", [])
                if not probes:
                    vp("   ⚠️ 探针生成失败，用产物作为种子")
                    seed_text = (f"【上一层产物】[{ppol}] {pdesc}\n"
                                 f"归问：{plink}")
                else:
                    vp(f"   🌱 生发 {len(probes)} 个探针，进入对偶判断...")
                    probe_candidates = [{"desc": p["desc"], "kind": "question"}
                                         for p in probes]
                    probe_judged = self._dual_judge(
                        question, seed_text, probe_candidates)
                    for i, p in enumerate(probes):
                        if i < len(probe_judged):
                            p["polarity"] = probe_judged[i].get(
                                "polarity", "both")
                            p["why_0"] = probe_judged[i].get("why_0", "")
                            p["why_1"] = probe_judged[i].get("why_1", "")

                    for i, pr in enumerate(probes, 1):
                        pol = pr.get("polarity", "both")
                        pol_label = {"0": "0（阴）", "1": "1（阳）",
                                      "both": "both"}[pol]
                        vp(f"      [{i}] [{pol_label}] {pr['desc']}")
                        vp(f"          为何：{pr['why'][:60]}")
                        if pr.get("link"):
                            vp(f"          归问：{pr['link'][:60]}")
                        if show_dual_judge:
                            w0 = pr.get("why_0", "")
                            w1 = pr.get("why_1", "")
                            if w0:
                                vp(f"          阴视：{w0}")
                            if w1:
                                vp(f"          阳视：{w1}")

                    probe_zeros = [p for p in probes
                                    if p.get("polarity") == "0"]
                    probe_ones = [p for p in probes
                                   if p.get("polarity") == "1"]
                    probe_both = [p for p in probes
                                   if p.get("polarity") == "both"]
                    pz = self._merge_into_pool(
                        pool, probe_zeros, "zeros", "probe", layer)
                    po = self._merge_into_pool(
                        pool, probe_ones, "ones", "probe", layer)
                    pb = self._merge_into_pool(
                        pool, probe_both, "both", "probe", layer)
                    vp(f"   ♻️ 探针回流：0增{pz} 1增{po} both增{pb}")

                    first_probe = probes[0]
                    seed_text = (
                        f"【上一层产物】[{ppol}] {pdesc}\n"
                        f"【归问】{plink}\n\n"
                        f"【自问探针 · {first_probe.get('polarity','?')}】\n"
                        f"{first_probe['desc']}\n\n"
                        f"【探针归问】{first_probe.get('link', '')}"
                    )

                layers_data[-1]["probes"] = probes
                vp(f"\n   .. 万物回流 → 产物 + & + 线头 + 探针 已入池")
                vp(f"   ... 螺旋递归 → 第 {layer + 1} 层（仍锚于原始问题）")
                layer += 1

            # 出内层
            if stop_kind in ("all", "user"):
                break

            if on_soft_max_reached is None:
                break

            try:
                new_soft = on_soft_max_reached(
                    layer, soft_max, hard_max, prev_products,
                )
            except Exception as e:
                logger.warning("续跑 callback 异常：%s", e)
                new_soft = None

            if new_soft is None:
                stop_reason = f"第 {layer} 层：用户选择停止（未达 all）"
                vp(f"\n🌙 {stop_reason}")
                stop_kind = "user"
                break

            vp(f"\n📈 用户选择继续：软上限 {soft_max} → {new_soft}")
            soft_max = new_soft
            if new_soft > hard_max:
                vp(f"   ⚠️ 硬上限 {hard_max} → {new_soft}（自动提高）")
                hard_max = new_soft
            saturation_streak = 0
            layer += 1

        return {
            "layers_data": layers_data,
            "pool": pool,
            "prev_products": prev_products,
            "growth_history": growth_history,
            "stop_reason": stop_reason,
            "stop_kind": stop_kind,
        }

    def _run_second_perspective(self, question: str,
                                 main_layers: int) -> Optional[dict]:
        """跑第二视角系统。复用 _spiral_core，无交互、少打印。"""
        sp_cfg = self.config.get("second_perspective", {})
        if not sp_cfg.get("enabled"):
            return None

        perspective_key = sp_cfg.get("perspective", "buddhist")
        perspectives = sp_cfg.get("perspectives", {})
        perspective_cfg = perspectives.get(perspective_key)
        if not perspective_cfg:
            logger.warning("未找到第二视角配置：%s", perspective_key)
            return None

        max_layers = int(sp_cfg.get("max_layers", 3))
        second_max = max(1, min(main_layers, max_layers))

        mode_cfg = {
            "label": f"第二视角 · {perspective_cfg.get('name', perspective_key)}",
            "description": f"跨视角复核（上限 {second_max} 层）",
            "soft_max": second_max,
            "hard_max": second_max,
        }

        print(f"\n🔭 ══════ 第二视角系统 · "
              f"{perspective_cfg.get('name', perspective_key)} ══════")
        print(f"   上限 {second_max} 层 | 判据不变：是否回答了原始问题")
        print(f"   ⚠️ 第二视角没有否决权，只提供置信度调节与差异回流")

        core = self._spiral_core(
            question=question,
            mode_cfg=mode_cfg,
            origin="zero",
            perspective_cfg=perspective_cfg,
            search_enabled=False,
            web_search=None,
            verbose=False,
            show_dual_judge=False,
            on_layer_pause=None,
            on_soft_max_reached=None,
        )

        layers_data = core["layers_data"]
        if not layers_data:
            return None

        last_check = layers_data[-1].get("all_check", {})
        is_all = bool(last_check.get("is_all", False))
        confidence = float(last_check.get("confidence", 0.0))
        aq = float(last_check.get("answer_quality", 0.0))

        all_view = self._render_all_view(
            question, layers_data, core["pool"], core["stop_reason"],
            perspective_cfg=perspective_cfg,
        )

        print(f"\n🔭 第二视角：is_all={is_all} | "
              f"conf={confidence:.2f} | aq={aq:.2f}")
        print(f"   安住：{core['stop_reason']}")

        return {
            "perspective": perspective_key,
            "perspective_name": perspective_cfg.get("name", perspective_key),
            "layers_data": layers_data,
            "pool": core["pool"],
            "stop_reason": core["stop_reason"],
            "stop_kind": core["stop_kind"],
            "is_all": is_all,
            "confidence": confidence,
            "answer_quality": aq,
            "all_view": all_view,
            "prev_products": core["prev_products"],
        }

    def _align_views(self, question: str, all_a: str, all_b: str,
                      name_a: str = "主视角", name_b: str = "第二视角") -> dict:
        """跨视角对齐判定。只问：两个回答是否指向同一方向。"""
        sp_cfg = self.config.get("second_perspective", {})
        model = sp_cfg.get("align_model") or self.reasoner_model
        temperature = float(sp_cfg.get("align_temperature", 0.3))
        max_tokens = int(sp_cfg.get("align_max_tokens", 1500))

        system = f'''你是【跨视角对齐判定】。

【唯一任务】
判断两个回答是否指向同一个方向。
不评价哪个对。不评价谁更好。只判断对齐状态。

【五种对齐状态】
- same：指向同一方向，几乎同义
- subset：一个包含另一个，小的那个是大的子集
- complementary：互相补充，不冲突，各说一面
- divergent：指向不同方向，可能冲突
- orthogonal：不可通约，各说各的，无共同语言

【关键约束】
- 不引入新判据
- 不评价正确性、逻辑、结构、像不像
- 若不确定，优先选 complementary 或 orthogonal，不选 same
- diff_points 要具体到"差异点是什么"

严格 JSON：
{{
  "align": "same|subset|complementary|divergent|orthogonal",
  "explain": "80字内",
  "shared_points": ["两个回答共同指向的点，最多3条"],
  "diff_points": [
    {{
      "point": "差异点",
      "side_a": "{name_a}怎么说（30字内）",
      "side_b": "{name_b}怎么说（30字内）"
    }}
  ]
}}
'''
        user = (
            f"【原始问题】\n{question}\n\n"
            f"【{name_a}的回答】\n{all_a}\n\n"
            f"【{name_b}的回答】\n{all_b}\n"
        )

        try:
            raw = self._call(
                system=system, user=user,
                temperature=temperature, max_tokens=max_tokens,
                json_mode=True, model=model,
            )
        except Exception as e:
            logger.error("跨视角对齐判定失败：%s", e)
            return {
                "align": "unknown",
                "explain": f"判定失败：{e}",
                "shared_points": [],
                "diff_points": [],
            }

        data = self._parse_json_safe(raw)
        if not isinstance(data, dict):
            return {
                "align": "unknown",
                "explain": "JSON 解析失败",
                "shared_points": [],
                "diff_points": [],
            }

        align = str(data.get("align", "unknown")).lower()
        if align not in ("same", "subset", "complementary",
                          "divergent", "orthogonal"):
            align = "unknown"

        shared = data.get("shared_points", [])
        if not isinstance(shared, list):
            shared = []
        diffs = data.get("diff_points", [])
        if not isinstance(diffs, list):
            diffs = []

        return {
            "align": align,
            "explain": str(data.get("explain", ""))[:200],
            "shared_points": [str(s)[:120] for s in shared[:3]],
            "diff_points": [
                {
                    "point": str(d.get("point", ""))[:120],
                    "side_a": str(d.get("side_a", ""))[:120],
                    "side_b": str(d.get("side_b", ""))[:120],
                }
                for d in diffs[:5] if isinstance(d, dict)
            ],
        }

    @staticmethod
    def _adjust_confidence(conf_a: float, align: str) -> float:
        """置信度调节。只调，不翻转 is_all。"""
        if align == "same":
            return min(1.0, conf_a + 0.1)
        if align == "subset":
            return conf_a
        if align == "complementary":
            return conf_a
        if align == "divergent":
            return conf_a * 0.9
        if align == "orthogonal":
            return conf_a * 0.85
        return conf_a * 0.95

    def _recycle_cross_view_diff(self, pool: dict, align_result: dict,
                                   layer: int) -> dict:
        """把跨视角差异回流为 & 印记 / 悬空线头。"""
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

            desc = (f"跨视角差异：{point}｜主视角：{side_a}｜"
                    f"第二视角：{side_b}")

            if align in ("complementary", "orthogonal"):
                if not any(_similar(desc, x.get("desc", ""), 0.8)
                           for x in pool["amp"]):
                    pool["amp"].append({
                        "type": "ontological",
                        "desc": desc,
                        "source": "cross_view",
                        "layer": layer,
                    })
                    stats["amp"] += 1

            if align in ("divergent", "orthogonal"):
                thread_desc = f"跨视角分歧：{point}"
                if not any(_similar(thread_desc, t.get("desc", ""), 0.8)
                           for t in pool["threads"]):
                    pool["threads"].append({
                        "desc": thread_desc,
                        "kind": "thread",
                        "polarity": "both",
                        "why": f"主视角：{side_a}；第二视角：{side_b}",
                        "source": "cross_view",
                        "layer": layer,
                    })
                    stats["threads"] += 1

        return stats

    def _append_cross_view_section(self, all_view: str,
                                     sp_result: Optional[dict],
                                     align_result: Optional[dict],
                                     conf_before: float,
                                     conf_after: float,
                                     main_is_all: bool = True) -> str:
        """在 all_view 末尾追加第四段：跨视角差异。

        四种组合：
          主 all + 第二 all   → 对齐判定
          主 all + 第二 未 all → 单视角收敛
          主 未 all + 第二 all → 第二视角收敛（主不翻转）
          主 未 all + 第二 未 all → 双视角均未收敛
        """
        if not sp_result:
            return all_view

        name = sp_result.get("perspective_name", "第二视角")
        sp_is_all = sp_result.get("is_all", False)

        lines = [all_view, ""]
        lines.append(f"## 四、跨视角差异（第二视角：{name}）")
        lines.append("")

        # 情况 A：双未收敛
        if not main_is_all and not sp_is_all:
            lines.append("- 对齐状态：**双视角均未收敛**")
            lines.append(f"- 第二视角安住原因："
                         f"{sp_result.get('stop_reason', '')}")
            lines.append(f"- 处理：两者都未达 all；all_view 仍按主视角产物生成，"
                         f"不因此降级，也不因此翻转")
            return "\n".join(lines)

        # 情况 B：主 all，第二未 all
        if main_is_all and not sp_is_all:
            lines.append("- 对齐状态：**单视角收敛**（主视角 all，"
                         f"第二视角未达 all）")
            lines.append(f"- 第二视角安住原因："
                         f"{sp_result.get('stop_reason', '')}")
            lines.append(f"- 处理：主视角 all 成立，不因第二视角未达而降级")
            lines.append(f"- 置信度：{conf_before:.2f} → {conf_after:.2f}")
            return "\n".join(lines)

        # 情况 C：主未 all，第二 all
        if not main_is_all and sp_is_all:
            lines.append("- 对齐状态：**第二视角收敛，主视角未达 all**")
            lines.append(f"- 第二视角安住原因："
                         f"{sp_result.get('stop_reason', '')}")
            lines.append(f"- 处理：主视角 all **不因此翻转**"
                         f"（第二视角无否决权），但此差异被记录")
            lines.append(f"- 置信度参考：{conf_before:.2f} → {conf_after:.2f}")
            lines.append("")
            lines.append("### 第二视角的回答")
            lines.append("")
            lines.append(sp_result.get("all_view", ""))
            return "\n".join(lines)

        # 情况 D：双 all → 对齐判定
        if align_result is None:
            lines.append("- 对齐状态：未知（对齐判定失败）")
            return "\n".join(lines)

        align = align_result.get("align", "unknown")
        align_label = {
            "same": "same（指向同一方向）",
            "subset": "subset（一个包含另一个）",
            "complementary": "complementary（互补）",
            "divergent": "divergent（分歧）",
            "orthogonal": "orthogonal（不可通约）",
            "unknown": "unknown",
        }.get(align, align)

        lines.append(f"- 对齐状态：{align_label}")
        if align_result.get("explain"):
            lines.append(f"- 判定说明：{align_result['explain']}")
        lines.append(f"- 置信度：{conf_before:.2f} → {conf_after:.2f}")
        lines.append(f"- 第二视角安住原因：{sp_result.get('stop_reason', '')}")

        shared = align_result.get("shared_points", [])
        if shared:
            lines.append("")
            lines.append("- **共同指向**：")
            for s in shared:
                lines.append(f"  - {s}")

        diffs = align_result.get("diff_points", [])
        if diffs:
            lines.append("")
            lines.append("- **差异点**（不消解，作为 & 或悬空线头保留）：")
            for d in diffs:
                lines.append(f"  - {d.get('point', '')}")
                lines.append(f"    - 主视角：{d.get('side_a', '')}")
                lines.append(f"    - 第二视角：{d.get('side_b', '')}")

        return "\n".join(lines)
    def _run_cross_view_check(self, question: str, main_layers_data: List[dict],
                               main_all_view: str) -> dict:
        """总入口：跑第二视角 + 对齐判定 + 差异回流 + 追加第四段。"""
        main_layer_count = len(main_layers_data)
        last_check = main_layers_data[-1].get("all_check", {})
        conf_before = float(last_check.get("confidence", 0.0))
        main_is_all = bool(last_check.get("is_all", False))

        sp_result = self._run_second_perspective(question, main_layer_count)
        if not sp_result:
            return {
                "sp_result": None, "align": None,
                "conf_before": conf_before, "conf_after": conf_before,
                "new_all_view": main_all_view, "recycle_stats": {},
                "main_is_all": main_is_all,
            }

        align_result = None
        conf_after = conf_before
        recycle_stats = {}

        sp_is_all = bool(sp_result.get("is_all", False))

        if main_is_all and sp_is_all:
            align_result = self._align_views(
                question, main_all_view, sp_result["all_view"],
                name_a="主视角", name_b=sp_result["perspective_name"],
            )
            conf_after = self._adjust_confidence(
                conf_before, align_result.get("align", "unknown")
            )
        elif main_is_all and not sp_is_all:
            conf_after = conf_before * 0.95
        elif not main_is_all and sp_is_all:
            conf_after = min(1.0, conf_before + 0.1)
        else:
            conf_after = conf_before

        new_all_view = self._append_cross_view_section(
            main_all_view, sp_result, align_result,
            conf_before, conf_after,
            main_is_all=main_is_all,
        )

        return {
            "sp_result": sp_result,
            "align": align_result,
            "conf_before": conf_before,
            "conf_after": conf_after,
            "new_all_view": new_all_view,
            "recycle_stats": recycle_stats,
            "main_is_all": main_is_all,
        }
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
            "\n"
            "从 ing 的对撞余烬里，融合出**一个**新产物。\n"
            "它必须是**一个**东西（不能是两者相加、不能是列表）。\n"
            "\n"
            "【★ 关于 & 印记】\n"
            "& 印记是「阴阳结合处」——\n"
            "那些在对撞后**无法消解**的对立统一。\n"
            "\n"
            "本层必须提取 **3-5 条** & 印记：\n"
            "  - 每一条都必须是**本层对撞新产生**的\n"
            "  - 不能重复已有 & 印记（下方「已存在的 & 印记」）\n"
            "  - 若与已有的相似，跳过；只提新的\n"
            "  - 若本层确实无新 & 印记，返回**空数组**，不要编造\n"
            "\n"
            "& 印记的类型：\n"
            "  logical / ontological / structural / axiological / pseudo\n"
            "\n"
            "严格 JSON：\n"
            "{\n"
            '  "desc": "融合产物，50字内，完整",\n'
            '  "reason": "为什么它是这个产物，60字内",\n'
            '  "link_to_question": "此产物如何指向原始问题？40字内",\n'
            '  "amp": [\n'
            '    {"type": "ontological", "desc": "本层新产生的 & 印记"},\n'
            '    {"type": "structural", "desc": "..."},\n'
            '    {"type": "axiological", "desc": "..."}\n'
            "  ],\n"
            '  "threads": [{"desc": "...", "kind": "concept", "why": "..."}],\n'
            '  "meta": ["..."]\n'
            "}\n"
            "\n"
            "【重要】\n"
            "- 不标 type——产物的极性由下一步对偶判断决定\n"
            "- link_to_question 必填\n"
            "- amp 尽量给 3-5 条**新**印记；若已存在相似则不给\n"
            "- 若本层确实未融合出：desc='未定'，link 说明为何未定\n"
        )
        try:
            raw = self._call(system, "\n\n".join(parts),
                              cfg["temperature"], cfg["max_tokens"],
                              json_mode=True, model=model)
        except Exception as e:
            logger.error("& 调用失败: %s", e)
            return {"desc": "未定", "reason": "& 调用失败",
                    "link_to_question": "",
                    "amp": [], "threads": [], "meta": [], "_failed": True}

        data = self._parse_json_safe(raw)
        if not isinstance(data, dict):
            return {"desc": "未定", "reason": "JSON 解析失败",
                    "link_to_question": "",
                    "amp": [], "threads": [], "meta": [], "_failed": True}

        data.setdefault("desc", "未定")
        data.setdefault("reason", "")
        data.setdefault("link_to_question", "")
        data.setdefault("amp", [])
        data.setdefault("threads", [])
        data.setdefault("meta", [])
        return data

    def _explain_product(self, original_question: str, product: dict) -> str:
        """把本层融合产物用大白话解释一遍。"""
        pdesc = str(product.get("desc", "")).strip()
        preason = str(product.get("reason", "")).strip()
        plink = str(product.get("link_to_question", "")).strip()

        if not pdesc or pdesc == "未定":
            return ""

        cfg = self.config["phases"].get("explain", {})
        model = cfg.get("model") or self.default_model
        temperature = float(cfg.get("temperature", 0.5))
        max_tokens = int(cfg.get("max_tokens", 400))

        system = (
            "你是一位『翻译官』。把一句抽象的话翻译成大白话。\n"
            "\n"
            "【硬规则】\n"
            "1. 用日常用语，不用抽象名词\n"
            "2. 每句话都要能『看到画面』——有人、有事、有场景\n"
            "3. 用短句，一个句子只说一件事\n"
            "4. 直接说意思，不写『这句话的意思是……』\n"
            "5. 2-3 句话即可，不要长\n"
            "\n"
            "【避免的词】\n"
            "虚空、潜能、对偶、阴阳、涌现、本真、存在性、主体性、"
            "超越、内在、他者、场域、生成、解构、递归、螺旋、张力、悖论、"
            "如其所是、某种意义上、从本质上讲\n"
            "\n"
            "【输出格式】\n"
            "直接写大白话。不要标题，不要引号，不要解释你在做什么。\n"
        )
        user = (
            f"【原始问题】\n{original_question}\n\n"
            f"【本层融合产物】\n{pdesc}\n\n"
            f"【为什么是它】\n{preason}\n\n"
            f"【它如何指向原始问题】\n{plink}\n\n"
            "请用大白话（2-3 句）解释这个产物，"
            "让一个不懂哲学的朋友也能听懂。"
        )
        try:
            return self._call(
                system=system, user=user,
                temperature=temperature, max_tokens=max_tokens,
                model=model,
            ).strip()
        except Exception as e:
            logger.warning("产物大白话解释失败：%s", e)
            return ""

    # ========================================================
    # ing 原材料提取
    # ========================================================
    @staticmethod
    def _extract_ing_materials(ring: str) -> Dict[str, List[dict]]:
        """从 ing 输出里提取显式标记的原材料。"""
        if not ring:
            return {"amps": [], "threads": [], "transitions": []}

        amps: List[dict] = []
        threads: List[dict] = []
        transitions: List[str] = []

        def clean_line(s: str) -> str:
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
                desc = re.sub(
                    r"^(可继续的方向|可继续追踪|可继续|继续追踪|追踪的方向|追踪)"
                    r"[：:，,、]?\s*",
                    "", desc
                )
                if 5 <= len(desc) <= 200:
                    threads.append({
                        "desc": desc,
                        "kind": "thread",
                        "polarity": "both",
                        "why": "（ing 原始标记）",
                    })
                continue

            if line.startswith("/"):
                desc = line.lstrip("/").strip(" ：:，,、").strip()
                desc = re.sub(
                    r"^(正在进入的转化|正在进入|正从|正转向|正在转向|正)"
                    r"[：:，,、]?\s*",
                    "", desc
                )
                if 5 <= len(desc) <= 200:
                    transitions.append(desc)

        return {
            "amps": amps,
            "threads": threads,
            "transitions": transitions,
        }

    def _recycle_ing_materials(self, pool: dict, ring: str, layer: int) -> dict:
        """把 ing 里的原材料（&/...//）独立回流到池子。"""
        materials = self._extract_ing_materials(ring)
        stats = {"amps": 0, "threads": 0, "transitions": 0}

        for a in materials["amps"]:
            adesc = a["desc"]
            if len(adesc) < 5:
                continue
            if any(_similar(adesc, x.get("desc", ""), 0.9) for x in pool["amp"]):
                continue
            pool["amp"].append({
                "type": a.get("type", "ontological"),
                "desc": adesc,
                "layer": layer,
                "source": "ing",
            })
            stats["amps"] += 1

        for t in materials["threads"]:
            tdesc = t["desc"]
            if len(tdesc) < 5:
                continue
            if any(_similar(tdesc, x.get("desc", ""), 0.9) for x in pool["threads"]):
                continue
            pool["threads"].append({
                "desc": tdesc,
                "kind": "thread",
                "polarity": "both",
                "why": "（ing 原始标记）",
                "layer": layer,
                "source": "ing",
            })
            stats["threads"] += 1

        for t in materials["transitions"]:
            item = f"[ing 转化] {t}"
            if item not in pool["meta"]:
                pool["meta"].append(item)
                stats["transitions"] += 1

        return stats

    def _recycle(self, pool: dict, product: dict, product_judgment: dict,
                  layer: int) -> dict:
        stats = {"fusion_to_0": 0, "fusion_to_1": 0, "fusion_to_both": 0,
                 "amp_added": 0, "threads_to_0": 0, "threads_to_1": 0,
                 "threads_stay": 0}

        pdesc = str(product.get("desc", "")).strip()
        link = str(product.get("link_to_question", "")).strip()
        pol = product_judgment.get("polarity", "both")
        why_0 = product_judgment.get("why_0", "")
        why_1 = product_judgment.get("why_1", "")

        if pdesc and pdesc != "未定" and len(pdesc) >= 5:
            full_desc = pdesc
            if link:
                full_desc = f"{pdesc}【归问：{link}】"
            item = {
                "desc": full_desc, "kind": "startpoint",
                "source": "fusion", "layer": layer,
                "link": link, "why_0": why_0, "why_1": why_1,
            }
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

    def _phase_probe(self, original_question: str, seed_text: str,
                      relevant: dict, last_product: dict,
                      last_judgment: dict) -> dict:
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

        parts = [
            f"【原始问题（锚点 · 必须回归）】\n{original_question}",
            f"【本层种子】\n{seed_text}",
            f"【上一层融合产物】\n"
            f"描述: {last_product.get('desc','')}\n"
            f"归问: {last_product.get('link_to_question','')}\n"
            f"极性: {last_judgment.get('polarity','?')}\n"
            f"  阴视: {last_judgment.get('why_0','')}\n"
            f"  阳视: {last_judgment.get('why_1','')}",
            f"【相关 0 池】\n{zeros_text}",
            f"【相关 1 池】\n{ones_text}",
            f"【相关 & 印记】\n{amp_text}",
        ]

        system = (
            "你是【探针 · 自问】阶段。\n"
            "\n"
            "【螺旋原则 · 最重要】\n"
            "你正在为回答【原始问题】而生发探针。\n"
            "探针从池子生发，但**必须指向原始问题**。\n"
            "\n"
            "【核心要求】\n"
            "1. 探针必须推进，不能重复上一层的内容\n"
            "2. 探针必须能把探索带回原始问题\n"
            "3. 生成 1-3 个探针\n"
            "\n"
            "严格 JSON：\n"
            '{"probes": [{"desc": "...", "kind": "question", "why": "...", "link": "..."}]}\n'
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
            normalized.append({
                "desc": desc,
                "kind": "question",
                "why": str(p.get("why", "")).strip(),
                "link": str(p.get("link", "")).strip(),
            })

        if not normalized:
            logger.warning("探针 JSON 为空或解析失败，尝试正则提取问句")
            normalized = self._probe_fallback_from_raw(raw)
            if normalized:
                print(f"   ⚙️ 探针 fallback 提取到 {len(normalized)} 个问句")

        return {"probes": normalized}

    @staticmethod
    def _probe_fallback_from_raw(raw: str) -> List[dict]:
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
            if q and len(q) >= 5 and len(q) <= 120:
                candidates.append(q)
            if len(candidates) >= 3:
                break

        return [{
            "desc": c,
            "kind": "question",
            "why": "（正则 fallback 提取）",
            "link": "",
        } for c in candidates[:3]]

    # ========================================================
    # all 判据（v6.71：完全自然收敛）
    # ========================================================
    def _quantitative_all_check(self, pool: dict, growth_history: List[dict],
                                  product_chain: List[dict],
                                  soft_max: int = 5) -> Tuple[bool, str]:
        """v6.71：不再有任何结构性前置。

        只检查"产物不为空"这一个形式条件。
        是否收敛完全由 _check_all 里的 LLM 判断。
        """
        if not product_chain:
            return False, "无产物"

        last = product_chain[-1]
        desc = str(last.get("desc", "")).strip()
        if not desc or len(desc) < 5:
            return False, "产物为空"

        return True, "无形式前置，交 LLM 评估"

    def _check_all(self, original_question: str, seed_text: str,
                    product: dict, product_judgment: dict,
                    pool: dict, prev_products: List[dict],
                    growth_history: List[dict],
                    soft_max: int = 5) -> dict:
        full_chain = list(prev_products) + [{
            "desc": product.get("desc", ""),
            "polarity": product_judgment.get("polarity", "?"),
        }]
        passed, why_q = self._quantitative_all_check(
            pool, growth_history, full_chain, soft_max=soft_max
        )
        if not passed:
            return {"is_all": False, "confidence": 0.0,
                    "why": f"形式检查未通过：{why_q}",
                    "answer_quality": 0.0}

        cfg = self.config["phases"]["check_all"]
        model = cfg.get("model") or self.default_model

        recent = []
        for p in prev_products[-3:]:
            link = p.get("link_to_question", "")
            pol = p.get("polarity", "?")
            recent.append(f"- [{pol}] {p.get('desc','')}【归问：{link}】")
        recent_text = "\n".join(recent)

        parts = [
            f"【原始问题（必须回答）】\n{original_question}",
            f"【本层融合产物】\n"
            f"描述: {product.get('desc','')}\n"
            f"理由: {product.get('reason','')}\n"
            f"归问: {product.get('link_to_question','')}\n"
            f"极性: {product_judgment.get('polarity','?')}\n"
            f"  阴视: {product_judgment.get('why_0','')}\n"
            f"  阳视: {product_judgment.get('why_1','')}",
            f"【最近几层产物】\n{recent_text}",
            f"【0 池】{len(pool['zeros'])} | 【1 池】{len(pool['ones'])} "
            f"| 【both 池】{len(pool['both'])}",
            f"【& 印记】{len(pool['amp'])} 条",
        ]

        system = '''你是 all 判据的观察者。

【核心】
all 就是：一个确定的 1，它**能作为对原始问题的回答**。

不检查层数，不检查形式。
唯一的问题：这个产物是不是回答了原始问题？

若它直接回答了 → true
若它在加框架、加限定、加包装，但没回答 → false
若它避开了问题，改用隐喻或另起话题 → false
若它的答案是对的但不完整 → 由 confidence 和 answer_quality 表示程度

严格 JSON：
{
  "is_all": true/false,
  "confidence": 0.0-1.0,
  "answer_quality": 0.0-1.0,
  "why": "80字内"
}

若 confidence < 0.75 或 answer_quality < 0.7 视为 false。
'''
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

    @staticmethod
    def _is_all_view_complete(text: str) -> bool:
        if not text or len(text.strip()) < 200:
            return False
        if "## 一、" not in text:
            return False
        if "## 三、" not in text:
            return False
        return True

    def _render_all_view(self, question, layers_data, pool, stop_reason,
                          perspective_cfg: Optional[dict] = None) -> str:
        products_text = []
        for ld in layers_data:
            n = ld["layer"]
            p = ld.get("product", {})
            j = ld.get("product_judgment", {})
            link = p.get("link_to_question", "")
            pol = j.get("polarity", "?")
            products_text.append(
                f"第 {n} 层 · [{pol}] {p.get('desc','')}"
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

        ext_text = ""
        if pool.get("external"):
            lines = []
            for r in pool["external"][-8:]:
                t = r.get("title", "")
                s = r.get("snippet", "")[:120]
                lines.append(f"- {t}：{s}")
            ext_text = "\n".join(lines)

        extra_section = ""
        if ext_text:
            extra_section = f"\n【外部事实（联网获取 · 供参考）】\n{ext_text}\n"

        prompt = f"""你是 DGTF 的 (all) 生成者。

经过 {len(layers_data)} 层螺旋展开，现在要生成对原始问题的最终回答。

【原始问题（必须正面回答）】
{question}

【安住原因】
{stop_reason}

【每层产物（带极性与归问）】
{chr(10).join(products_text)}

【& 印记】
{amp_text}

【both 线头】
{threads_text}
{extra_section}
════════════════════════════════════════════════════════════
严格三段输出：

## 一、直接回答
3-5 句话，直接回答原始问题。这是一个确定的 1。
若答案本身是分层的，标明每一层。
若答案本身是空集，说明为什么空集。

## 二、从问到答的螺旋轨迹
3-5 条：第N层：[极性] 产物 → 对原始问题推进了什么

## 三、& 张力与悬空线头
- 逐条列出 & 印记：它是什么、为什么不能消解、与之相处
- 3-5 条悬空线头：是什么、可能通向何处

【长度约束】三段必须齐全，总计不超过 1500 字。
每段不超过 300 字。宁可每段短，也不要只有一段超长。

语气：直接、清醒、克制、不煽情。允许以"……"结尾。
════════════════════════════════════════════════════════════
"""

        render_cfg = self.config["phases"].get("render_all", {})
        max_tokens = int(render_cfg.get("max_tokens", 8000))

        system_base = "你是 DGTF 的 (all) 生成者。给出对原始问题的正面回答。"
        if perspective_cfg and perspective_cfg.get("language_boundary"):
            system_base += ("\n\n【本视角的语域倾向】\n"
                             + perspective_cfg["language_boundary"])

        result = ""
        try:
            result = self._call(
                system=system_base,
                user=prompt,
                temperature=0.4,
                max_tokens=max_tokens,
                model=self.reasoner_model,
            )
        except Exception as e:
            logger.warning("(all) reasoner 失败，回退到默认模型：%s", e)
            try:
                result = self._call(
                    system=system_base,
                    user=prompt,
                    temperature=0.4,
                    max_tokens=max_tokens,
                    model=self.default_model,
                )
            except Exception as e2:
                logger.error("(all) 生成失败: %s", e2)
                return "（(all) 生成失败）"

        if not self._is_all_view_complete(result):
            logger.warning("(all) 输出不完整（长度=%d），用紧凑 prompt 重试",
                           len(result or ""))
            print(f"   ⚠️ (all) 输出疑似截断（长度={len(result or '')}），重试...")

            compact_products = []
            for ld in layers_data:
                p = ld.get("product", {})
                j = ld.get("product_judgment", {})
                compact_products.append(
                    f"第{ld['layer']}层 · [{j.get('polarity','?')}] {p.get('desc','')}"
                )

            compact_amp = "\n".join(
                f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}"
                for a in pool.get("amp", [])[-8:]
            ) or "（无 & 印记）"

            compact_prompt = f"""你是 DGTF 的 (all) 生成者。

【原始问题】
{question}

【每层产物】
{chr(10).join(compact_products)}

【& 印记（最近8条）】
{compact_amp}

════════════════════════════════════════════════════════════
【长度约束】三段必须齐全，总计不超过 1000 字。宁可每段短，不可丢段。

## 一、直接回答
3-4 句话。这是一个确定的 1。

## 二、从问到答的螺旋轨迹
每层一行：第N层：[极性] 产物 → 对原始问题的推进。

## 三、& 张力与悬空线头
列出 3-5 条 & 印记，每条一句话。再列 2-3 条悬空线头。
════════════════════════════════════════════════════════════
"""
            try:
                result2 = self._call(
                    system="你是 DGTF 的 (all) 生成者。简洁、完整、不省略任何段落。",
                    user=compact_prompt,
                    temperature=0.4,
                    max_tokens=6000,
                    model=self.reasoner_model,
                )
                if self._is_all_view_complete(result2):
                    return result2
                if len(result2 or "") > len(result or ""):
                    return result2
            except Exception as e3:
                logger.error("(all) 紧凑重试失败：%s", e3)

        return result
    def _print_crystal(self, crystal: dict):
        if not crystal:
            return
        print(f"\n{'=' * 64}")
        print(f"💎 归用 · 结晶 · 落地成果")
        print(f"{'=' * 64}")

        if "plain" in crystal and crystal["plain"]:
            print(f"\n【一、大白话】")
            print("─" * 64)
            print(crystal["plain"])

        if "steps" in crystal:
            s = crystal["steps"]
            print(f"\n【二、可操作步骤】")
            print("─" * 64)
            if not isinstance(s, dict) or not s.get("applicable", False):
                print(f"  ⊘ 本答案不适合转为可操作步骤。")
                if isinstance(s, dict):
                    print(f"    原因：{s.get('inapplicable_reason', '未说明')}")
            else:
                print(f"  目标：{s.get('goal', '')}")
                if s.get("preconditions"):
                    print(f"  前置条件：")
                    for i, p in enumerate(s["preconditions"], 1):
                        print(f"    {i}. {p}")
                print(f"  步骤：")
                for st in s.get("steps", []):
                    n = st.get("n", "?")
                    print(f"    {n}. {st.get('action', '')}")
                    if st.get("why"):
                        print(f"       为什么：{st['why']}")
                    if st.get("verify"):
                        print(f"       验收：{st['verify']}")
                    if st.get("time_estimate"):
                        print(f"       耗时：{st['time_estimate']}")
                    if st.get("risk"):
                        print(f"       风险：{st['risk']}")
                    if st.get("fallback"):
                        print(f"       备用：{st['fallback']}")
                if s.get("success_criteria"):
                    print(f"  成功标准：{s['success_criteria']}")
                if s.get("kill_criteria"):
                    print(f"  放弃标准：{s['kill_criteria']}")
                if s.get("review_cycle"):
                    print(f"  复盘节奏：{s['review_cycle']}")

        if "code" in crystal:
            c = crystal["code"]
            print(f"\n【三、可执行代码】")
            print("─" * 64)
            if not isinstance(c, dict) or not c.get("applicable", False):
                print(f"  ⊘ 本答案不适合转为可执行代码。")
                if isinstance(c, dict):
                    print(f"    原因：{c.get('inapplicable_reason', '未说明')}")
                    if c.get("code"):
                        print(f"\n  【流程伪代码】")
                        print(c["code"])
            else:
                lang = c.get("language", "python")
                print(f"  语言：{lang}")
                if c.get("dependencies"):
                    print(f"  依赖：{', '.join(c['dependencies']) or '无'}")
                print(f"\n  ```{lang}")
                print(c.get("code", ""))
                print(f"  ```")
                if c.get("usage"):
                    print(f"\n  使用：{c['usage']}")
                if c.get("key_decisions"):
                    print(f"\n  关键决策：")
                    for i, d in enumerate(c["key_decisions"], 1):
                        print(f"    {i}. {d}")

        if "insight" in crystal:
            ins = crystal["insight"]
            insights = ins.get("insights", []) if isinstance(ins, dict) else []
            print(f"\n【四、启发延伸】")
            print("─" * 64)
            if not insights:
                print(f"  ⊘ 未生成启发。")
            else:
                for i, item in enumerate(insights, 1):
                    print(f"  {i}. 洞察：{item.get('insight', '')}")
                    print(f"     场景：{item.get('scenario', '')}")
                    print(f"     提醒：{item.get('caution', '')}")
        print(f"\n{'=' * 64}\n")

    def run(self, question: str) -> str:
        start = time.time()
        original_question = question

        if self.config["interaction"].get("show_philosophy", True):
            print(PHILOSOPHY)

        interaction_enabled = self.config["interaction"].get("enabled", True)

        search_cfg_from_user = {"enabled": False, "provider": "", "api_key": ""}
        if interaction_enabled and self.config["interaction"].get("ask_mode_search", True):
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
        if self.search_enabled:
            print(f"   模式: 联网辅助（{search_cfg_from_user['provider']}）")
        else:
            print(f"   模式: 纯内部")
        print(f"   ★ 螺旋回归 + 对偶判断 + 归用结晶")

        pool: Dict[str, Any] = {
            "zeros": [],
            "ones": [],
            "both": [],
            "amp": [],
            "threads": [],
            "meta": [],
            "external": [],
        }

        layers_data: List[dict] = []
        prev_products: List[dict] = []
        prev_judgments: List[dict] = []
        growth_history: List[dict] = []
        saturation_streak = 0
        seed_text = original_question
        stop_reason = ""

        layer = 1
        stop_kind: Optional[str] = None

        while True:  # 外层
            while True:  # 内层：螺旋
                if layer > hard_max:
                    stop_reason = f"已达硬上限 {hard_max} 层"
                    stop_kind = "hard_max"
                    break

                top_k = self.config["pool"].get("retrieve_top_k", 15)
                retrieve_seed = f"{original_question}\n{seed_text}"
                relevant = self._retrieve_relevant(pool, retrieve_seed, top_k)

                pool_stats_before = self._pool_health(pool)
                print(f"\n🌀 ══════ 第 {layer} 层 · 螺旋 ══════")
                print(f"   原始问题: {original_question[:60]}{'...' if len(original_question) > 60 else ''}")
                print(f"   本层种子: {seed_text[:80]}{'...' if len(seed_text) > 80 else ''}")
                print(f"   池: 0有{pool_stats_before['zeros']} 1有{pool_stats_before['ones']} "
                      f"both有{pool_stats_before['both']} | &{pool_stats_before['amp']} "
                      f"| 线头{pool_stats_before['threads']} | 外部{pool_stats_before['external']}")

                # 联网
                external_facts: List[dict] = []
                if self.search_enabled and self.web_search:
                    query = WebSearch.build_query(original_question, seed_text)
                    print(f"\n🌐 [联网] 查询：{query}")
                    external_facts = self.web_search.search(query)
                    print(f"   ✓ 获取 {len(external_facts)} 条外部事实")
                    for i, r in enumerate(external_facts[:3], 1):
                        print(f"   [{i}] {r.get('title', '')[:60]}")
                    for r in external_facts:
                        url = r.get("url", "")
                        if not url:
                            continue
                        if any(x.get("url") == url for x in pool["external"]):
                            continue
                        pool["external"].append({
                            "title": r.get("title", ""),
                            "url": url,
                            "snippet": r.get("snippet", ""),
                            "layer": layer,
                        })

                # 展开
                print(f"\n🌌 [展开] 阴阳两视角各自看种子...")

                if origin == "one":
                    r_yang = self._expand_yang_view(original_question, seed_text,
                                                     relevant, external_facts)
                    print(f"\n☀️ [阳视角]\n{r_yang}\n" if self.config["output"]["verbose"] else "")
                    candidates_yang = self._extract_items(r_yang)
                    r_yin = self._expand_yin_view(original_question, seed_text, relevant)
                    print(f"\n💧 [阴视角]\n{r_yin}\n" if self.config["output"]["verbose"] else "")
                    candidates_yin = self._extract_items(r_yin)
                elif origin == "all":
                    all_seed = f"【all 起点】从全息看：{seed_text}"
                    r_yin = self._expand_yin_view(original_question, all_seed, relevant)
                    candidates_yin = self._extract_items(r_yin)
                    r_yang = self._expand_yang_view(original_question, all_seed,
                                                     relevant, external_facts)
                    candidates_yang = self._extract_items(r_yang)
                    print(f"\n💧 [阴视角]\n{r_yin}\n" if self.config["output"]["verbose"] else "")
                    print(f"\n☀️ [阳视角]\n{r_yang}\n" if self.config["output"]["verbose"] else "")
                else:
                    r_yin = self._expand_yin_view(original_question, seed_text, relevant)
                    print(f"\n💧 [阴视角]\n{r_yin}\n" if self.config["output"]["verbose"] else "")
                    candidates_yin = self._extract_items(r_yin)
                    r_yang = self._expand_yang_view(original_question, seed_text,
                                                     relevant, external_facts)
                    print(f"\n☀️ [阳视角]\n{r_yang}\n" if self.config["output"]["verbose"] else "")
                    candidates_yang = self._extract_items(r_yang)

                all_candidates = []
                seen_descs = []
                for c in candidates_yin + candidates_yang:
                    d = c.get("desc", "")
                    if any(d == s or d in s or s in d for s in seen_descs):
                        continue
                    seen_descs.append(d)
                    all_candidates.append(c)

                print(f"   📋 两组展开共 {len(all_candidates)} 条候选")

                # 对偶判断
                print(f"\n🔮 [对偶判断] 从阴阳两面各看一次...")
                judged = self._dual_judge(original_question, seed_text, all_candidates)

                show_dual = self.config["interaction"].get("show_dual_judge", True)
                for i, j in enumerate(judged, 1):
                    pol = j.get("polarity", "both")
                    pol_label = {"0": "0（阴）", "1": "1（阳）", "both": "both（阴阳同具）"}[pol]
                    k = KINDS.get(j.get("kind", "concept"), "?")
                    d = j.get("desc", "")
                    print(f"   [{i}] [{k}][{pol_label}] {d}")
                    if show_dual:
                        w0 = j.get("why_0", ""); w1 = j.get("why_1", "")
                        if w0:
                            print(f"       阴视：{w0}")
                        if w1:
                            print(f"       阳视：{w1}")

                z_items = [j for j in judged if j.get("polarity") == "0"]
                o_items = [j for j in judged if j.get("polarity") == "1"]
                b_items = [j for j in judged if j.get("polarity") == "both"]

                az = self._merge_into_pool(pool, z_items, "zeros", "expand", layer)
                ao = self._merge_into_pool(pool, o_items, "ones", "expand", layer)
                ab = self._merge_into_pool(pool, b_items, "both", "expand", layer)
                print(f"   ➕ 对偶判断归入：0 增 {az} | 1 增 {ao} | both 增 {ab}")

                # ing
                print(f"\n🌀 [ing · 修行对撞]...")
                ring = self._phase_ing(original_question, seed_text, relevant,
                                        pool, short=False)
                ring = self._check_and_retry_ing(ring, original_question, seed_text,
                                                  relevant, pool)
                if not ring or len(ring.strip()) < 100:
                    logger.error("ing 重试仍失败")
                    ring = f"（本层 ing 未生成，种子停留）\n\n{seed_text}"
                    print(f"   ⚠️ ing 重试仍失败，本层标记未生成")
                print(f"\n   🔥 [ing·修行]\n{ring}\n")

                # he
                print(f"🧘 [& · 融合] 融合出「一个」新产物...")
                product = self._phase_he(original_question, seed_text, ring, relevant)
                pdesc = product.get("desc", "")
                preason = product.get("reason", "")
                plink = product.get("link_to_question", "")
                print(f"\n   ✨ [融合产物（未定极性）]")
                print(f"      描述：{pdesc}")
                print(f"      理由：{preason}")
                print(f"      归问：{plink}")

                # 本层产物大白话解释
                print(f"\n💬 [产物大白话]...")
                product_plain = self._explain_product(original_question, product)
                if product_plain:
                    print(f"   → {product_plain}")
                product["plain_explain"] = product_plain

                # 产物 + 线头对偶判断（合并）
                threads_raw = product.get("threads", [])
                thread_candidates = []
                for t in threads_raw:
                    if isinstance(t, dict):
                        td = str(t.get("desc", "")).strip()
                        if td:
                            thread_candidates.append({
                                "desc": td,
                                "kind": str(t.get("kind", "concept")).lower(),
                            })

                combined_candidates = [{"desc": pdesc, "kind": "startpoint"}]
                combined_candidates.extend(thread_candidates)

                print(f"\n🔮 [对偶判断 · 产物{' + 线头' if thread_candidates else ''}]...")
                combined_judged = self._dual_judge(
                    original_question, seed_text, combined_candidates
                )
                product_judgment = (combined_judged[0] if combined_judged
                                     else {"polarity": "both", "why_0": "", "why_1": ""})
                thread_judged = combined_judged[1:] if len(combined_judged) > 1 else []

                ppol = product_judgment.get("polarity", "both")
                pol_label = {"0": "0（阴）", "1": "1（阳）", "both": "both（阴阳同具）"}[ppol]
                print(f"   → 产物极性：{pol_label}")
                if show_dual:
                    print(f"      阴视：{product_judgment.get('why_0','')}")
                    print(f"      阳视：{product_judgment.get('why_1','')}")

                if thread_candidates:
                    new_threads = []
                    for i, t in enumerate(thread_candidates):
                        if i < len(thread_judged):
                            j = thread_judged[i]
                            new_threads.append({
                                "desc": t["desc"],
                                "kind": t["kind"],
                                "polarity": j.get("polarity", "both"),
                                "why": f"阴视：{j.get('why_0','')[:40]}；阳视：{j.get('why_1','')[:40]}",
                            })
                    product["threads"] = new_threads
                    for i, t in enumerate(new_threads, 1):
                        tpol = t["polarity"]
                        pol_label = {"0": "0", "1": "1", "both": "both"}.get(tpol, tpol)
                        print(f"   [{i}][{pol_label}] {t['desc']}")

                # 回流
                print(f"\n♻️  [回流]...")
                stats = self._recycle(pool, product, product_judgment, layer)
                print(f"   → 产物回流：归0 {stats['fusion_to_0']} | "
                      f"归1 {stats['fusion_to_1']} | 归both {stats['fusion_to_both']}")
                print(f"   → & 印记（he 提炼）：{stats['amp_added']}")
                print(f"   → 线头 归0:{stats['threads_to_0']} 归1:{stats['threads_to_1']} "
                      f"暂留:{stats['threads_stay']}")

                ing_stats = self._recycle_ing_materials(pool, ring, layer)
                print(f"   → ing 原材料：& {ing_stats['amps']} | "
                      f"... {ing_stats['threads']} | / {ing_stats['transitions']}")

                # 压缩
                compress_every = self.config["pool"].get("compress_every_n", 1)
                if layer % compress_every == 0:
                    before = self._pool_health(pool)
                    cstats = self._compress_pool(pool)
                    after = self._pool_health(pool)
                    print(f"\n🗜️  [压缩] 0: {before['zeros']}→{after['zeros']} | "
                          f"1: {before['ones']}→{after['ones']} | "
                          f"both: {before['both']}→{after['both']}")

                pool_stats_after = self._pool_health(pool)
                growth = {
                    "layer": layer,
                    "total": pool_stats_after["total"] - pool_stats_before["total"],
                    "zeros": pool_stats_after["zeros"],
                    "ones": pool_stats_after["ones"],
                    "both": pool_stats_after["both"],
                }
                growth_history.append(growth)

                print(f"   📊 池累计：0有{pool_stats_after['zeros']} "
                      f"1有{pool_stats_after['ones']} both有{pool_stats_after['both']} "
                      f"| &{pool_stats_after['amp']} | 线头{pool_stats_after['threads']} "
                      f"| 外部{pool_stats_after['external']}")
                print(f"   📈 本层增长：{growth['total']:+d}")

                # all 判据
                print(f"\n🔍 [all 判据]...")
                all_check = self._check_all(
                    original_question, seed_text, product, product_judgment,
                    pool, prev_products, growth_history,
                    soft_max=soft_max,
                )
                print(f"   → is_all={all_check['is_all']} | "
                      f"conf={all_check['confidence']:.2f} | "
                      f"aq={all_check.get('answer_quality', 0.0):.2f}")
                print(f"   → {all_check['why']}")

                product_with_pol = dict(product)
                product_with_pol["polarity"] = ppol
                product_with_pol["why_0"] = product_judgment.get("why_0", "")
                product_with_pol["why_1"] = product_judgment.get("why_1", "")

                layers_data.append({
                    "layer": layer,
                    "seed": seed_text,
                    "external_facts_count": len(external_facts),
                    "expand_yin_raw": r_yin,
                    "expand_yang_raw": r_yang,
                    "candidates": all_candidates,
                    "judged": judged,
                    "ing": ring,
                    "product": product_with_pol,
                    "product_judgment": product_judgment,
                    "all_check": all_check,
                    "recycle_stats": stats,
                    "growth": growth,
                })
                prev_products.append(product_with_pol)
                prev_judgments.append(product_judgment)

                # 收敛
                if all_check["is_all"]:
                    stop_reason = (f"第 {layer} 层：产物已回答原始问题"
                                   f"（conf={all_check['confidence']:.2f}, "
                                   f"aq={all_check.get('answer_quality', 0.0):.2f}）")
                    print(f"\n🌈 {stop_reason}")
                    print(f"🌈 收敛为一个确定的 1：{pdesc}")
                    stop_kind = "all"
                    break

                # 饱和
                eps = self.config["pool"].get("growth_epsilon", 5)
                sat_streak = self.config["pool"].get("saturation_streak", 2)
                if growth["total"] < eps:
                    saturation_streak += 1
                    print(f"\n   💤 池子增长低于 {eps}，饱和 {saturation_streak}/{sat_streak}")
                    if saturation_streak >= sat_streak:
                        stop_reason = f"第 {layer} 层：连续 {sat_streak} 层池子饱和，自然安住"
                        print(f"🌙 {stop_reason}")
                        stop_kind = "saturated"
                        break
                else:
                    saturation_streak = 0

                # 用户交互（层间）
                if interaction_enabled:
                    choice = Interaction.ask_stop_or_continue(
                        layer,
                        pool_stats_after["zeros"],
                        pool_stats_after["ones"],
                        pool_stats_after["both"],
                        pool_stats_after["amp"],
                        pool_stats_after["threads"],
                        pool_stats_after["external"],
                        product_with_pol,
                    )
                    if choice == "stop":
                        stop_reason = f"第 {layer} 层：用户选择安住"
                        print(f"\n🌙 {stop_reason}")
                        stop_kind = "user"
                        break

                # 软上限
                if layer >= soft_max:
                    last_all = layers_data[-1].get("all_check", {}) if layers_data else {}
                    last_conf = last_all.get("confidence", 0.0)
                    if last_conf >= 0.5:
                        stop_reason = (f"第 {layer} 层：软上限 {soft_max} 到"
                                       f"（all 置信度 {last_conf:.2f}，接近收敛）")
                    else:
                        stop_reason = (f"第 {layer} 层：软上限 {soft_max} 到"
                                       f"（未达 all）")
                    print(f"\n🌙 {stop_reason}")
                    stop_kind = "soft_max"
                    break

                # 探针
                print(f"\n🌱 [探针 · 自问]...")
                relevant_for_probe = self._retrieve_relevant(pool, retrieve_seed, top_k)
                probe_data = self._phase_probe(
                    original_question, seed_text, relevant_for_probe,
                    product_with_pol, product_judgment
                )
                probes = probe_data.get("probes", [])
                if not probes:
                    print("   ⚠️ 探针生成失败，用产物作为种子")
                    seed_text = (f"【上一层产物】[{ppol}] {pdesc}\n"
                                 f"归问：{plink}")
                else:
                    print(f"   🌱 生发 {len(probes)} 个探针，进入对偶判断...")
                    probe_candidates = [{"desc": p["desc"], "kind": "question"}
                                         for p in probes]
                    probe_judged = self._dual_judge(
                        original_question, seed_text, probe_candidates
                    )
                    for i, p in enumerate(probes):
                        if i < len(probe_judged):
                            p["polarity"] = probe_judged[i].get("polarity", "both")
                            p["why_0"] = probe_judged[i].get("why_0", "")
                            p["why_1"] = probe_judged[i].get("why_1", "")

                    for i, pr in enumerate(probes, 1):
                        pol = pr.get("polarity", "both")
                        pol_label = {"0": "0（阴）", "1": "1（阳）", "both": "both"}[pol]
                        print(f"      [{i}] [{pol_label}] {pr['desc']}")
                        print(f"          为何：{pr['why'][:60]}")
                        if pr.get("link"):
                            print(f"          归问：{pr['link'][:60]}")
                        if show_dual:
                            w0 = pr.get("why_0", ""); w1 = pr.get("why_1", "")
                            if w0:
                                print(f"          阴视：{w0}")
                            if w1:
                                print(f"          阳视：{w1}")

                    probe_zeros = [p for p in probes if p.get("polarity") == "0"]
                    probe_ones = [p for p in probes if p.get("polarity") == "1"]
                    probe_both = [p for p in probes if p.get("polarity") == "both"]
                    pz = self._merge_into_pool(pool, probe_zeros, "zeros", "probe", layer)
                    po = self._merge_into_pool(pool, probe_ones, "ones", "probe", layer)
                    pb = self._merge_into_pool(pool, probe_both, "both", "probe", layer)
                    print(f"   ♻️ 探针回流：0增{pz} 1增{po} both增{pb}")

                    first_probe = probes[0]
                    seed_text = (
                        f"【上一层产物】[{ppol}] {pdesc}\n"
                        f"【归问】{plink}\n\n"
                        f"【自问探针 · {first_probe.get('polarity','?')}】\n"
                        f"{first_probe['desc']}\n\n"
                        f"【探针归问】{first_probe.get('link', '')}"
                    )

                layers_data[-1]["probes"] = probes
                print(f"\n   .. 万物回流 → 产物 + & + 线头 + 探针 已入池")
                print(f"   ... 螺旋递归 → 第 {layer + 1} 层（仍锚于原始问题）")
                layer += 1

            # 出内层：判断是否直接走 all 生成
            if stop_kind in ("all", "user"):
                break

            if not interaction_enabled:
                break

            # 未收敛 → 询问用户
            extend_timeout = self.config["interaction"].get("extend_timeout", 15)
            new_soft = Interaction.ask_extend_or_stop(
                layer=layer,
                soft_max=soft_max,
                hard_max=hard_max,
                last_products=prev_products,
                timeout=extend_timeout,
            )

            if new_soft is None:
                stop_reason = f"第 {layer} 层：用户选择停止（未达 all）"
                print(f"\n🌙 {stop_reason}")
                stop_kind = "user"
                break

            print(f"\n📈 用户选择继续：软上限 {soft_max} → {new_soft}")
            soft_max = new_soft
            if new_soft > hard_max:
                print(f"   ⚠️ 硬上限 {hard_max} → {new_soft}（自动提高）")
                hard_max = new_soft
            saturation_streak = 0
            layer += 1

        # 收束
        elapsed = time.time() - start
        print(f"\n{'=' * 64}")
        print(f"✨ 螺旋完成 | 耗时 {elapsed:.1f}s | 共 {len(layers_data)} 层")
        print(f"🌙 安住原因: {stop_reason}")
        print(f"📊 {self.total_calls} 次 LLM | {self.total_tokens} tokens")
        if self.pool_evictions:
            print(f"🗑️  池淘汰: {self.pool_evictions} 条（超上限）")
        print(f"{'=' * 64}")

        if prev_products:
            print("\n🔗 产物链（每层极性与归问）：")
            for i, p in enumerate(prev_products, 1):
                link = p.get("link_to_question", "")
                pol = p.get("polarity", "?")
                pexp = p.get("plain_explain", "")
                print(f"   第 {i} 层 → [{pol}] {p.get('desc','')}")
                if link:
                    print(f"           归问：{link}")
                if pexp:
                    print(f"           大白话：{pexp}")

        print(f"\n📦 此刻池子：")
        print(f"   0（阴）{len(pool['zeros'])} 条 | 1（阳）{len(pool['ones'])} 条 "
              f"| both {len(pool['both'])} 条 | 外部 {len(pool['external'])} 条")

        show_dual = self.config["interaction"].get("show_dual_judge", True)
        for target, label in [("ones", "1（阳）· 已确立"),
                                ("zeros", "0（阴）· 潜藏"),
                                ("both", "both · 阴阳同具")]:
            if pool[target]:
                print(f"\n   【{label}（最近 8 条）】")
                for i, item in enumerate(pool[target][-8:], 1):
                    k = KINDS.get(item.get("kind", "concept"), "?")
                    d = item.get("desc", "")
                    print(f"     {i}. [{k}] {d}")
                    if show_dual and item.get("why_0"):
                        print(f"          阴视：{item.get('why_0', '')[:60]}")
                    if show_dual and item.get("why_1"):
                        print(f"          阳视：{item.get('why_1', '')[:60]}")

        if pool["amp"]:
            total_amp = len(pool["amp"])
            show_last = 10
            print(f"\n🧘 & 印记（共 {total_amp} 条，显示最近 {min(total_amp, show_last)} 条）：")
            for i, a in enumerate(pool["amp"][-show_last:], 1):
                src = a.get("source", "")
                tag = " [ing]" if src == "ing" else ""
                print(f"     {i}. [{AMP_TYPES.get(a.get('type',''),'?')}]{tag} {a.get('desc','')}")
            if total_amp > show_last:
                print(f"     ... 还有 {total_amp - show_last} 条（详见保存的 Markdown/JSON）")

        both_threads = [t for t in pool["threads"] if t.get("polarity") == "both"]
        if both_threads:
            print(f"\n🌊 both 线头（……）：")
            for i, t in enumerate(both_threads, 1):
                print(f"     {i}. {t.get('desc', '')}")

        if pool["external"]:
            print(f"\n🌐 外部事实（最近 5 条）：")
            for i, r in enumerate(pool["external"][-5:], 1):
                print(f"     {i}. {r.get('title', '')[:70]}")
                print(f"        来源：{r.get('url', '')}")

        all_view = ""
        if layers_data:
            print("\n🎯 生成 (all) · 对原始问题的回答...")
            all_view = self._render_all_view(original_question, layers_data, pool, stop_reason)
            print(f"\n{'=' * 64}\n🎯 对原始问题的回答\n{'=' * 64}")
            print(all_view)
            print(f"{'=' * 64}\n")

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
                    original_question, all_view, pool, layers_data,
                    modes=crystal_modes
                )
                self._print_crystal(crystal)

        self._save(original_question, layers_data, pool, stop_reason,
                    all_view, growth_history,
                    search_cfg_from_user, crystal)
        return prev_products[-1].get("desc", "") if prev_products else ""

    def _save(self, question, layers_data, pool, stop_reason, all_view,
              growth_history, search_cfg, crystal=None,
              cross_view_result: Optional[dict] = None):
        save_dir = Path(self.config["output"]["save_dir"])
        save_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_q = "".join(c for c in question[:20]
                         if c.isalnum() or c in "，。？ ") or "question"
        path = save_dir / f"{ts}_{safe_q}.md"

        with open(path, "w", encoding="utf-8") as f:
            f.write(f"# DGTF v{__version__} · 双模式 · 哲学伴侣 + 研究助手 + 归用结晶\n\n")
            f.write(f"**时间**: {datetime.now().isoformat()}\n\n")
            f.write(f"**原始问题**: {question}\n\n")
            f.write(f"**模式**: "
                    + (f"联网辅助（{search_cfg['provider']}）"
                       if search_cfg["enabled"] else "纯内部")
                    + "\n\n")
            f.write(f"**节奏**: {self.mode_cfg['label']}\n\n")
            f.write(f"**层数**: {len(layers_data)} 层\n\n")
            f.write(f"**安住原因**: {stop_reason}\n\n")
            f.write(f"**资源**: {self.total_calls} 次 LLM | {self.total_tokens} tokens\n\n")
            f.write(f"**池淘汰**: {self.pool_evictions} 条\n\n")
            f.write(f"**池子终态**: 0有{len(pool['zeros'])} 1有{len(pool['ones'])} "
                    f"both有{len(pool['both'])} &{len(pool['amp'])} "
                    f"线头{len(pool['threads'])} 外部{len(pool['external'])}\n\n")
            f.write("---\n\n")

            if all_view:
                f.write(f"## 🎯 对原始问题的回答\n\n{all_view}\n\n---\n\n")

            if crystal:
                f.write("## 💎 归用 · 结晶（落地成果）\n\n")

                if "plain" in crystal and crystal["plain"]:
                    f.write("### 大白话\n\n")
                    f.write(crystal["plain"] + "\n\n")

                if "steps" in crystal:
                    s = crystal["steps"]
                    f.write("### 可操作步骤\n\n")
                    if not isinstance(s, dict) or not s.get("applicable", False):
                        f.write(f"> ⊘ 本答案不适合转为可操作步骤。\n>\n")
                        if isinstance(s, dict):
                            f.write(f"> 原因：{s.get('inapplicable_reason', '未说明')}\n\n")
                        else:
                            f.write("\n")
                    else:
                        f.write(f"**目标**：{s.get('goal', '')}\n\n")
                        if s.get("preconditions"):
                            f.write("**前置条件**：\n\n")
                            for p in s["preconditions"]:
                                f.write(f"- {p}\n")
                            f.write("\n")
                        f.write("**步骤**：\n\n")
                        for st in s.get("steps", []):
                            f.write(f"{st.get('n','?')}. **{st.get('action','')}**\n")
                            if st.get("why"):
                                f.write(f"   - 为什么：{st['why']}\n")
                            if st.get("verify"):
                                f.write(f"   - 验收：{st['verify']}\n")
                            if st.get("time_estimate"):
                                f.write(f"   - 耗时：{st['time_estimate']}\n")
                            if st.get("risk"):
                                f.write(f"   - 风险：{st['risk']}\n")
                            if st.get("fallback"):
                                f.write(f"   - 备用：{st['fallback']}\n")
                            f.write("\n")
                        if s.get("success_criteria"):
                            f.write(f"**成功标准**：{s['success_criteria']}\n\n")
                        if s.get("kill_criteria"):
                            f.write(f"**放弃标准**：{s['kill_criteria']}\n\n")
                        if s.get("review_cycle"):
                            f.write(f"**复盘节奏**：{s['review_cycle']}\n\n")

                if "code" in crystal:
                    c = crystal["code"]
                    f.write("### 可执行代码\n\n")
                    if not isinstance(c, dict) or not c.get("applicable", False):
                        f.write(f"> ⊘ 本答案不适合转为可执行代码。\n>\n")
                        if isinstance(c, dict):
                            f.write(f"> 原因：{c.get('inapplicable_reason', '未说明')}\n\n")
                            if c.get("code"):
                                f.write("**流程伪代码**：\n\n```\n")
                                f.write(c["code"] + "\n```\n\n")
                        else:
                            f.write("\n")
                    else:
                        lang = c.get("language", "python")
                        if c.get("dependencies"):
                            f.write(f"**依赖**：{', '.join(c['dependencies']) or '无'}\n\n")
                        f.write(f"```{lang}\n{c.get('code','')}\n```\n\n")
                        if c.get("usage"):
                            f.write(f"**使用**：{c['usage']}\n\n")
                        if c.get("key_decisions"):
                            f.write("**关键决策**：\n\n")
                            for d in c["key_decisions"]:
                                f.write(f"- {d}\n")
                            f.write("\n")

                if "insight" in crystal:
                    ins = crystal["insight"]
                    insights = ins.get("insights", []) if isinstance(ins, dict) else []
                    f.write("### 启发延伸\n\n")
                    for i, item in enumerate(insights, 1):
                        f.write(f"{i}. **洞察**：{item.get('insight', '')}\n")
                        f.write(f"   - 场景：{item.get('scenario', '')}\n")
                        f.write(f"   - 提醒：{item.get('caution', '')}\n\n")

                f.write("---\n\n")

            f.write("## 产物链（每层极性与归问）\n\n")
            for ld in layers_data:
                p = ld.get("product", {})
                j = ld.get("product_judgment", {})
                n = ld["layer"]
                link = p.get("link_to_question", "")
                pol = j.get("polarity", "?")
                pexp = p.get("plain_explain", "")
                f.write(f"- 第 {n} 层 → [{pol}] {p.get('desc','')}\n")
                if pexp:
                    f.write(f"  - 大白话：{pexp}\n")
                if link:
                    f.write(f"  - 归问：{link}\n")
                f.write(f"  - 阴视：{j.get('why_0','')}\n")
                f.write(f"  - 阳视：{j.get('why_1','')}\n")
            f.write("\n")

            f.write("## 池子增长曲线\n\n")
            for g in growth_history:
                f.write(f"- 第 {g['layer']} 层：增长 {g['total']:+d} | "
                        f"0有{g['zeros']} 1有{g['ones']} both有{g.get('both',0)}\n")
            f.write("\n")

            if pool["external"]:
                f.write("## 外部事实（联网获取）\n\n")
                for i, r in enumerate(pool["external"], 1):
                    f.write(f"{i}. **{r.get('title', '')}**\n")
                    f.write(f"   - {r.get('snippet', '')[:200]}\n")
                    f.write(f"   - 来源：{r.get('url', '')}\n")
                    f.write(f"   - 第 {r.get('layer', '?')} 层\n\n")


            if cross_view_result and cross_view_result.get("sp_result"):
                sp = cross_view_result["sp_result"]
                align = cross_view_result.get("align")
                f.write("## 第二视角系统\n\n")
                f.write(f"**视角**: {sp.get('perspective_name', '')}\n\n")
                f.write(f"**层数**: {len(sp.get('layers_data', []))}\n\n")
                f.write(f"**安住原因**: {sp.get('stop_reason', '')}\n\n")
                f.write(f"**is_all**: {sp.get('is_all')} | "
                        f"conf={sp.get('confidence', 0):.2f} | "
                        f"aq={sp.get('answer_quality', 0):.2f}\n\n")
                f.write(f"**置信度调节**: "
                        f"{cross_view_result.get('conf_before', 0):.2f} → "
                        f"{cross_view_result.get('conf_after', 0):.2f}\n\n")
                if sp.get("all_view"):
                    f.write("### 第二视角 · all\n\n")
                    f.write(sp["all_view"] + "\n\n")
                if align:
                    f.write("### 跨视角对齐判定\n\n")
                    f.write(f"- 对齐状态：{align.get('align', 'unknown')}\n")
                    f.write(f"- 说明：{align.get('explain', '')}\n")
                    if align.get("shared_points"):
                        f.write("- 共同指向：\n")
                        for s in align["shared_points"]:
                            f.write(f"  - {s}\n")
                    if align.get("diff_points"):
                        f.write("- 差异点：\n")
                        for d in align["diff_points"]:
                            f.write(f"  - {d.get('point', '')}\n")
                            f.write(f"    - 主视角：{d.get('side_a', '')}\n")
                            f.write(f"    - 第二视角：{d.get('side_b', '')}\n")
                    f.write("\n")
                f.write("### 第二视角 · 各层详情\n\n")
                for ld in sp.get("layers_data", []):
                    f.write(f"#### 第二视角 · 第 {ld['layer']} 层\n\n")
                    f.write(f"**种子**\n\n{ld['seed']}\n\n")
                    f.write(f"**【阴视角展开】**\n\n{ld.get('expand_yin_raw','')}\n\n")
                    f.write(f"**【阳视角展开】**\n\n{ld.get('expand_yang_raw','')}\n\n")
                    f.write(f"**【对偶判断】**\n\n")
                    for i, j in enumerate(ld.get("judged", []), 1):
                        pol = j.get("polarity", "?")
                        f.write(f"{i}. [{pol}] {j.get('desc','')}\n")
                    f.write("\n")
                    f.write(f"**【ing】**\n\n{ld['ing']}\n\n")
                    p = ld.get("product", {})
                    j = ld.get("product_judgment", {})
                    f.write(f"**【融合产物】**\n\n")
                    f.write(f"- 描述：{p.get('desc','')}\n")
                    f.write(f"- 归问：{p.get('link_to_question','')}\n")
                    f.write(f"- 极性：{j.get('polarity','?')}\n\n")
                    ac = ld["all_check"]
                    f.write(f"**【all 判据】** is_all={ac['is_all']} "
                            f"conf={ac['confidence']} — {ac['why']}\n\n")
                    f.write("---\n\n")

            f.write("## 嵌套层\n\n")
            for ld in layers_data:
                f.write(f"### 第 {ld['layer']} 层\n\n")
                f.write(f"**种子**\n\n{ld['seed']}\n\n")
                f.write(f"**外部事实数**：{ld.get('external_facts_count', 0)}\n\n")
                f.write(f"**【阴视角展开】**\n\n{ld.get('expand_yin_raw','')}\n\n")
                f.write(f"**【阳视角展开】**\n\n{ld.get('expand_yang_raw','')}\n\n")
                f.write(f"**【对偶判断】**\n\n")
                for i, j in enumerate(ld.get("judged", []), 1):
                    pol = j.get("polarity", "?")
                    f.write(f"{i}. [{pol}] {j.get('desc','')}\n")
                    f.write(f"   - 阴视：{j.get('why_0','')}\n")
                    f.write(f"   - 阳视：{j.get('why_1','')}\n")
                f.write("\n")
                f.write(f"**【ing · 修行对撞】**\n\n{ld['ing']}\n\n")
                p = ld["product"]
                j = ld.get("product_judgment", {})
                f.write(f"**【& · 融合产物】**\n\n")
                f.write(f"- 描述：{p.get('desc','')}\n")
                f.write(f"- 理由：{p.get('reason','')}\n")
                f.write(f"- 归问：{p.get('link_to_question','')}\n")
                f.write(f"- 极性：{j.get('polarity','?')}\n")
                f.write(f"  - 阴视：{j.get('why_0','')}\n")
                f.write(f"  - 阳视：{j.get('why_1','')}\n")
                pexp = p.get("plain_explain", "")
                if pexp:
                    f.write(f"- **大白话**：{pexp}\n")
                f.write("\n")
                rs = ld.get("recycle_stats", {})
                f.write(f"**【回流】** 产物归0:{rs.get('fusion_to_0',0)} "
                        f"归1:{rs.get('fusion_to_1',0)} 归both:{rs.get('fusion_to_both',0)} | "
                        f"&:{rs.get('amp_added',0)} | "
                        f"线头归0:{rs.get('threads_to_0',0)} "
                        f"归1:{rs.get('threads_to_1',0)} "
                        f"暂留:{rs.get('threads_stay',0)}\n\n")
                probes = ld.get("probes", [])
                if probes:
                    f.write(f"**【探针】**\n\n")
                    for i, pr in enumerate(probes, 1):
                        pol = pr.get('polarity', '?')
                        f.write(f"{i}. [{pol}] {pr.get('desc','')}\n")
                        f.write(f"   - 为何：{pr.get('why','')}\n")
                        f.write(f"   - 归问：{pr.get('link','')}\n")
                        f.write(f"   - 阴视：{pr.get('why_0','')}\n")
                        f.write(f"   - 阳视：{pr.get('why_1','')}\n")
                    f.write("\n")
                ac = ld["all_check"]
                f.write(f"**【all 判据】** is_all={ac['is_all']} "
                        f"conf={ac['confidence']} "
                        f"aq={ac.get('answer_quality',0)} — {ac['why']}\n\n")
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
                        if item.get("why_0"):
                            f.write(f"   - 阴视：{item.get('why_0', '')}\n")
                        if item.get("why_1"):
                            f.write(f"   - 阳视：{item.get('why_1', '')}\n")
                    f.write("\n")

            if pool["amp"]:
                f.write("## & 印记\n\n")
                for i, a in enumerate(pool["amp"], 1):
                    src = a.get("source", "")
                    src_tag = f" <{src}>" if src else ""
                    f.write(f"{i}. [{AMP_TYPES.get(a.get('type',''),'?')}]{src_tag} {a.get('desc','')}\n")
                f.write("\n")

            if pool["threads"]:
                f.write("## 悬空线头（……）\n\n")
                for i, t in enumerate(pool["threads"], 1):
                    if isinstance(t, dict):
                        src = t.get("source", "")
                        src_tag = f" <{src}>" if src else ""
                        f.write(f"{i}. [{t.get('polarity','both')}]{src_tag} {t.get('desc','')}\n")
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
                        "version": __version__,
                        "time": datetime.now().isoformat(),
                        "question": question,
                        "mode": self.mode_cfg["label"],
                        "search_mode": search_cfg,
                        "layers": len(layers_data),
                        "stop_reason": stop_reason,
                        "total_calls": self.total_calls,
                        "total_tokens": self.total_tokens,
                        "pool_evictions": self.pool_evictions,
                    },
                    "pool": pool,
                    "layers": layers_data,
                    "growth_history": growth_history,
                    "all_view": all_view,
                    "crystal": crystal,
                    "cross_view": cross_view_result,
                }, jf, ensure_ascii=False, indent=2)
            print(f"📁 已导出 JSON: {json_path}")


def main():
    parser = argparse.ArgumentParser(
        description=f"DGTF 道生三阶模型 v{__version__} · 双模式 + 归用结晶"
    )
    parser.add_argument("question", nargs="*", help="问题")
    parser.add_argument("-c", "--config", default="dgtf_config.yaml")
    parser.add_argument("--auto", action="store_true", help="关闭交互")
    parser.add_argument("--quiet", action="store_true", help="关闭 verbose")
    parser.add_argument("--debug", action="store_true", help="调试日志")
    parser.add_argument("--origin", default="zero",
                        choices=["zero", "one", "all"], help="起点")
    parser.add_argument("--search", default="",
                        choices=["", "bing_cn", "baidu", "bocha",
                                 "duckduckgo", "tavily", "serper"],
                        help="联网模式。留空=纯内部")
    parser.add_argument("--crystal", default="",
                        choices=["", "plain", "steps", "code", "insight",
                                 "all", "none"],
                        help="归用 · 结晶模式。空=交互询问；all=全部；none=跳过")
    parser.add_argument("--sp", default="",
                        choices=["", "on", "off", "daoist", "buddhist",
                                 "scientific", "engineering", "poetic", "zen"],
                        help="第二视角系统。空=用配置；on=默认视角；off=关闭")
    args = parser.parse_args()

    setup_logging(args.debug)
    engine = DGTFEngine(args.config)
    if args.auto:
        engine.config["interaction"]["enabled"] = False
    if args.quiet:
        engine.config["output"]["verbose"] = False

    if args.search:
        engine.config["interaction"]["ask_mode_search"] = False
        engine.search_enabled = True
        scfg = dict(engine.config.get("search", {}))
        scfg["provider"] = args.search
        env_key = os.getenv(f"{args.search.upper()}_API_KEY", "").strip()
        scfg["api_key"] = env_key
        engine.web_search = WebSearch(scfg)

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