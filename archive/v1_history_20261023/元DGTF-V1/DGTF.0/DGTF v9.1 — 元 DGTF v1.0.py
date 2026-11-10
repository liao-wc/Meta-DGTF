#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DGTF v9.1 — 元 DGTF · 修行 / 研究 / 对撞 / 全息

v9.1 修复（基于 v9.0 首次实战）：
    [P0-1] BaseDGTF 补齐 _print_crystal
    [P0-2] main 里先保存再结晶，避免崩溃丢失对话
    [P1]   _practice_ready_to_stop 加入相似度检测
    [P2]   对撞层让 LLM 判断产物极性（产物可为 0/1/both）
    [P3]   duel 开始时打印成本预估

v9.0 架构：
    MetaDGTF       意图解析 + 调度
      ├── PracticeDGTF   修行显化 (0)
      ├── ResearchDGTF   研究显化 (1)
      └── DuelDGTF       对撞显化 (both，默认)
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


__version__ = "9.1"

logger = logging.getLogger("dgtf")


PHILOSOPHY = f"""
════════════════════════════════════════════════════════════
  道生三阶模型 (DGTF) · v{__version__} · 元 DGTF
  修行 / 研究 / 对撞 / 全息
════════════════════════════════════════════════════════════

    1/ing...0.1.1...10&...0
    0/ing...1.1.1...10&...1
    1/ing...0/ing...1/ing...1...(all)

  0 = 尚未显形的那一面
  1 = 已经显形的那一面

  DGTF 不是引擎，是一个家族：
    修行显化 (0)：不追求 all，允许悬置
    研究显化 (1)：双通道，覆盖率驱动
    对撞显化 (both，默认)：
        同时跑修行和研究，让两个 view 对撞生成新产物

  对撞过程是 both，但对撞产物自身的极性
  由 LLM 判断——可能是 0 / 1 / both。

  0/1/both/all 是彼此，可以相互转化。
  取决于我们想要的是什么。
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
            f"- 第 {ld.get('layer','?')} 层 → {ld.get('product',{}).get('desc','')}"
            for ld in layers_data) or "（无产物链）"
        system = (
            "你是一位『行动设计师』。\n"
            "【硬规则】\n"
            "1. 每步以动词开头\n"
            "2. 每步有『验收标准』\n"
            "3. 每步有『耗时预估』\n"
            "4. 步骤之间有依赖\n"
            "5. 3-8 步\n"
            "6. 若不适合转步骤，applicable=false\n"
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
    def ask_meta_mode():
        timeout = 20
        print("\n" + "=" * 64)
        print("  选择显化模式")
        print("=" * 64)
        print("  [1] 对撞（默认）— 修行 + 研究 同时跑，对撞生成")
        print("  [2] 修行       — 不追求 all，跑满层数，允许悬置")
        print("  [3] 研究       — 双通道，覆盖率驱动，明确收敛")
        print("  [4] 自动       — 由元 DGTF 根据问题类型判断")
        print("=" * 64)
        print(f"  {timeout}秒未输入将自动选择对撞")
        print("=" * 64)
        try:
            raw = input_with_timeout("请选择 [1-4，回车=1]> ", timeout=timeout)
        except (EOFError, KeyboardInterrupt):
            raw = None
        choice = (raw.strip() if raw else "1") or "1"
        mode_map = {"1": "duel", "2": "practice", "3": "research", "4": "auto"}
        return mode_map.get(choice, "duel")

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
        print("  [1] 纯内部 — 默认")
        print("  [2] 联网辅助")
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
            api_key = os.getenv("BOCHA_API_KEY", "").strip()
            if not api_key:
                try:
                    api_key = input("  请输入 Bocha API key> ").strip()
                except (EOFError, KeyboardInterrupt):
                    api_key = ""
                if not api_key:
                    provider = "bing_cn"
        elif provider == "tavily":
            api_key = os.getenv("TAVILY_API_KEY", "").strip()
            if not api_key:
                try:
                    api_key = input("  请输入 Tavily API key> ").strip()
                except (EOFError, KeyboardInterrupt):
                    api_key = ""
                if not api_key:
                    provider = "bing_cn"
        return {"enabled": True, "provider": provider, "api_key": api_key}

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


# ============================================================
# 共享底座 BaseDGTF
# ============================================================
class BaseDGTF:
    def __init__(self, config):
        self.config = config
        api_cfg = config["api"]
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

    # ---------------- LLM ----------------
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

    # ---------------- 池管理 ----------------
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

        def compress(items):
            if len(items) <= 1:
                return items
            kept = []
            for item in items:
                desc = item.get("desc", "") if isinstance(item, dict) else str(item)
                dup = False
                for existing in kept:
                    edesc = existing.get("desc", "") if isinstance(existing, dict) else str(existing)
                    if _similar(desc, edesc, threshold):
                        dup = True
                        break
                if not dup:
                    kept.append(item)
            return kept

        for key in ("zeros", "ones", "threads", "amp", "both"):
            pool[key] = compress(pool[key])
        self._enforce_pool_limit(pool)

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

    # ---------------- 阴阳展开 ----------------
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

    # ---------------- 对偶判断 ----------------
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

    # ---------------- ing ----------------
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

    # ---------------- 锚点重述 ----------------
    def _re_anchor_question(self, original_question, seed_text, pool,
                              prev_products, layer):
        cfg = self.config["phases"].get("re_anchor", {})
        model = cfg.get("model") or self.default_model
        recent = "\n".join(
            f"- [{p.get('polarity','?')}] {p.get('desc','')}"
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

    # ---------------- 探针 ----------------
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
            f"【上一层融合产物】\n描述: {last_product.get('desc','')}",
            f"【★ 强制目标 · 探针必须直接针对这些】\n{forced_text}",
            f"【尚未触及的方面】\n{untouched_text}",
            f"【★ 问题关键词 · 至少有一个探针涉及】\n{keywords_text}",
            f"【相关 0 池】\n{zeros_text}",
            f"【相关 1 池】\n{ones_text}",
            f"【相关 & 印记】\n{amp_text}",
        ]
        system = (
            "你是【探针 · 自问】阶段。\n"
            "生成 1-3 个探针，每个给出 expected_gain（0.0-1.0）。\n"
            "严格 JSON：\n"
            '{"probes": [{"desc": "...", "kind": "question", "why": "...", '
            '"link": "...", "expected_gain": 0.0-1.0}]}\n'
        )
        try:
            raw = self._call(system, "\n\n".join(parts),
                              cfg["temperature"], cfg["max_tokens"],
                              json_mode=True, model=model)
        except Exception:
            return {"probes": []}
        data = self._parse_json_safe(raw)
        if not isinstance(data, dict):
            return {"probes": []}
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
        return {"probes": normalized}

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

    # ---------------- ing 原材料 / 回流 ----------------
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
                    "layer": layer, "link": link, "why_0": why_0, "why_1": why_1}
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

    # ---------------- 极性重估 ----------------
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
            return {"moved": 0, "evaluated": 0, "details": []}
        candidates = []
        for key, cur in [("zeros", "0"), ("ones", "1"), ("both", "both")]:
            for it in pool[key][-recent_k:]:
                candidates.append({"desc": it.get("desc", ""),
                                     "kind": it.get("kind", "concept"),
                                     "current": cur})
        candidates = [c for c in candidates if c["desc"]]
        if not candidates:
            return {"moved": 0, "evaluated": 0, "details": []}
        cfg = self.config["phases"].get("re_eval", {})
        model = cfg.get("model") or self.default_model
        candidates_text = "\n".join(
            f"{i+1}. [{c['current']}] {c['desc']}" for i, c in enumerate(candidates))
        system = """你是【极性重估者】。
默认保持原极性。只在有明确理由时才改。
严格 JSON：{"judgments": [{"idx": 1, "new_polarity": "0|1|both", "reason": "30字内"}]}
"""
        try:
            raw = self._call(system, system + "\n\n" + f"【原始问题】\n{original_question}\n\n【候选】\n{candidates_text}",
                              0.3, 2200, json_mode=True, model=model)
        except Exception:
            return {"moved": 0, "evaluated": len(candidates), "details": []}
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
        moved = 0
        details = []
        for i, c in enumerate(candidates, 1):
            j = jmap.get(i)
            if not j:
                continue
            new_pol = str(j.get("new_polarity", c["current"])).lower()
            if new_pol not in ("0", "1", "both") or new_pol == c["current"]:
                continue
            if self._move_pool_item(pool, c["desc"], c["current"], new_pol):
                moved += 1
                details.append({"desc": c["desc"][:80], "from": c["current"],
                                 "to": new_pol,
                                 "reason": str(j.get("reason", ""))[:60]})
        return {"moved": moved, "evaluated": len(candidates), "details": details}

    # ---------------- [P0-1] 补上 _print_crystal ----------------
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
                    if st.get("time_estimate"):
                        print(f"       耗时：{st['time_estimate']}")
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


# ============================================================
# 修行 DGTF（Practice）
# ============================================================
class PracticeDGTF(BaseDGTF):
    """修行显化：不追求 all，跑满层数，允许悬置。"""

    def run(self, question, mode_cfg=None, verbose=True, interaction_enabled=False):
        start = time.time()
        mode_cfg = mode_cfg or dict(self.config["modes"]["flow"])
        print(f"\n{'=' * 64}")
        print(f"🧘 修行显化 (0) | {question[:50]}")
        print(f"   节奏: {mode_cfg['label']} | 软 {mode_cfg['soft_max']} | 硬 {mode_cfg['hard_max']}")
        print(f"   不问层数，不追求 all，允许悬置")
        print(f"{'=' * 64}")

        result = self._spiral_practice(question, mode_cfg, verbose=verbose)
        elapsed = time.time() - start

        layers_data = result["layers_data"]
        pool = result["pool"]

        print(f"\n{'=' * 64}")
        print(f"✨ 修行完成 | 耗时 {elapsed:.1f}s | 共 {len(layers_data)} 层")
        print(f"🌙 安住原因: {result['stop_reason']}")
        print(f"📊 {self.total_calls} 次 LLM | {self.total_tokens} tokens")
        print(f"{'=' * 64}")

        practice_view = self._render_practice_view(question, layers_data, pool,
                                                     result["stop_reason"])
        print(f"\n{'=' * 64}\n🎯 修行视图\n{'=' * 64}")
        print(practice_view)
        print(f"{'=' * 64}\n")

        result["practice_view"] = practice_view
        return result

    def _spiral_practice(self, question, mode_cfg, verbose=True):
        soft_max = int(mode_cfg["soft_max"])
        hard_max = int(mode_cfg["hard_max"])
        pool = {"zeros": [], "ones": [], "both": [],
                "amp": [], "threads": [], "meta": [], "external": []}
        layers_data = []
        prev_products = []
        seed_text = question
        stop_reason = ""
        stop_kind = "max"

        def vp(*args, **kwargs):
            if verbose:
                print(*args, **kwargs)

        layer = 1
        while layer <= hard_max:
            vp(f"\n🪞 [问题锚点重述]...")
            anchor = self._re_anchor_question(question, seed_text, pool,
                                                prev_products, layer)
            anchor_text = anchor.get("restated", question)
            vp(f"   重述：{anchor_text}")

            top_k = self.config["pool"].get("retrieve_top_k", 15)
            retrieve_seed = f"{question}\n{anchor_text}\n{seed_text}"
            relevant = self._retrieve_relevant(pool, retrieve_seed, top_k)

            vp(f"\n🌀 ══════ 第 {layer} 层 · 修行 ══════")
            vp(f"   原始问题: {question[:60]}")
            vp(f"   池: 0有{len(pool['zeros'])} 1有{len(pool['ones'])} both有{len(pool['both'])} "
               f"| &{len(pool['amp'])} | 线头{len(pool['threads'])}")

            vp(f"\n🌌 [展开]...")
            r_yin = self._expand_yin_view(anchor_text, question, seed_text,
                                            relevant, None)
            vp(f"\n💧 [阴视角]\n{r_yin}\n")
            candidates_yin = self._extract_items(r_yin)
            r_yang = self._expand_yang_view(anchor_text, question, seed_text,
                                              relevant, None, None)
            vp(f"\n☀️ [阳视角]\n{r_yang}\n")
            candidates_yang = self._extract_items(r_yang)

            all_candidates = []
            seen = []
            for c in candidates_yin + candidates_yang:
                d = c.get("desc", "")
                if any(d == s or d in s or s in d for s in seen):
                    continue
                seen.append(d)
                all_candidates.append(c)

            vp(f"\n🔮 [对偶判断]...")
            judged = self._dual_judge(anchor_text, question, seed_text, all_candidates)
            for i, j in enumerate(judged, 1):
                pol = j.get("polarity", "both")
                vp(f"   [{i}] [{pol}] {j.get('desc','')}")

            z_items = [j for j in judged if j.get("polarity") == "0"]
            o_items = [j for j in judged if j.get("polarity") == "1"]
            b_items = [j for j in judged if j.get("polarity") == "both"]
            self._merge_into_pool(pool, z_items, "zeros", "expand", layer)
            self._merge_into_pool(pool, o_items, "ones", "expand", layer)
            self._merge_into_pool(pool, b_items, "both", "expand", layer)

            vp(f"\n🌀 [ing]...")
            ring = self._phase_ing(anchor_text, question, seed_text, relevant, pool)
            ring = self._check_and_retry_ing(ring, anchor_text, question,
                                               seed_text, relevant, pool)
            vp(f"\n   🔥 [ing]\n{ring}\n")

            vp(f"🧘 [& · 融合]...")
            product = self._phase_he_simple(anchor_text, question, seed_text,
                                              ring, relevant)
            pdesc = product.get("desc", "")
            plink = product.get("link_to_question", "")
            vp(f"   ✨ [产物] {pdesc}")
            vp(f"      归问：{plink}")

            product_plain = self._explain_simple(question, product)
            if product_plain:
                vp(f"      大白话：{product_plain}")
            product["plain_explain"] = product_plain

            combined_judged = self._dual_judge(anchor_text, question, seed_text,
                                                 [{"desc": pdesc, "kind": "startpoint"}])
            product_judgment = combined_judged[0] if combined_judged else \
                {"polarity": "both", "why_0": "", "why_1": ""}
            ppol = product_judgment.get("polarity", "both")
            vp(f"   → 极性：{ppol}")

            stats = self._recycle(pool, product, product_judgment, layer)
            self._recycle_ing_materials(pool, ring, layer)
            self._re_evaluate_pool(question, pool, layer)
            self._compress_pool(pool)

            product_with_pol = dict(product)
            product_with_pol["polarity"] = ppol
            product_with_pol["why_0"] = product_judgment.get("why_0", "")
            product_with_pol["why_1"] = product_judgment.get("why_1", "")

            layers_data.append({
                "layer": layer, "anchor": anchor, "seed": seed_text,
                "expand_yin_raw": r_yin, "expand_yang_raw": r_yang,
                "judged": judged, "ing": ring,
                "product": product_with_pol, "product_judgment": product_judgment,
                "probes": [],
            })
            prev_products.append(product_with_pol)

            # [P1] 修行停下的判断：软上限到了 + 相似度检测
            if layer >= soft_max:
                if self._practice_ready_to_stop(question, layers_data):
                    stop_reason = f"第 {layer} 层：修行自然安住（软上限 {soft_max}）"
                    stop_kind = "practice_ready"
                    vp(f"\n🌙 {stop_reason}")
                    break
                else:
                    vp(f"   .. 继续深入（上一层产物与上一层未高度相似）")

            vp(f"\n🌱 [探针]...")
            probe_data = self._phase_probe(anchor_text, question, seed_text, relevant,
                                             product_with_pol, product_judgment)
            probes = probe_data.get("probes", [])
            if not probes:
                seed_text = f"【上一层产物】[{ppol}] {pdesc}\n归问：{plink}"
            else:
                for i, p in enumerate(probes, 1):
                    vp(f"      [{i}] {p['desc']}")
                first_probe = probes[0]
                seed_text = (f"【上一层产物】[{ppol}] {pdesc}\n"
                             f"【归问】{plink}\n\n"
                             f"【自问探针】{first_probe['desc']}")
            layers_data[-1]["probes"] = probes

            vp(f"\n   ... 螺旋递归 → 第 {layer + 1} 层")
            layer += 1

        if not stop_reason:
            stop_reason = f"已达硬上限 {hard_max} 层"
            stop_kind = "hard_max"

        return {
            "mode": "practice",
            "layers_data": layers_data, "pool": pool,
            "prev_products": prev_products,
            "stop_reason": stop_reason, "stop_kind": stop_kind,
        }

    # [P1] 修行停下的判断：软上限到 + 相似度检测
    def _practice_ready_to_stop(self, question, layers_data):
        """修行停下判据：
        1. 不足 2 层 → 不停
        2. 本层产物与上一层高度相似 → 停（自然安住）
        3. 本层 & 印记比上一层少 → 停
        4. 否则继续（最多到 hard_max）
        """
        if len(layers_data) < 2:
            return False
        prev = layers_data[-2].get("product", {}).get("desc", "")
        curr = layers_data[-1].get("product", {}).get("desc", "")
        if prev and curr and _similar(prev, curr, 0.8):
            logger.info("修行：产物相似度过高，自然安住")
            return True
        return False

    def _phase_he_simple(self, anchor_text, original_question, seed_text, ring, relevant):
        cfg = self.config["phases"].get("he_dual", {})
        model = cfg.get("model") or self.default_model
        existing_amp = "\n".join(
            f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}"
            for a in relevant["amp"][:10]) or "（无）"
        system = (
            "你处于【& · 阴阳结合】。\n"
            "从 ing 的对撞余烬里，融合出**一个**新产物。\n"
            "【要求】\n"
            "  - desc：产物描述，50字内，完整\n"
            "  - reason：为什么是它，60字内\n"
            "  - link_to_question：如何指向原始问题，40字内\n"
            "  - amp：本层新产生的 & 印记（2-4 条）\n"
            "  - threads：悬空线头（可选）\n"
            "严格 JSON：\n"
            "{\n"
            '  "desc": "...", "reason": "...", "link_to_question": "...",\n'
            '  "amp": [{"type": "ontological", "desc": "..."}],\n'
            '  "threads": [{"desc": "...", "kind": "thread", "why": "..."}]\n'
            "}\n"
        )
        user = (f"【原始问题】\n{original_question}\n\n"
                f"【锚点重述】\n{anchor_text}\n\n"
                f"【种子】\n{seed_text}\n\n"
                f"【ing 输出】\n{ring}\n\n"
                f"【已有 & 印记】\n{existing_amp}")
        try:
            raw = self._call(system, user, 0.4, 3500, json_mode=True, model=model)
        except Exception:
            return {"desc": "未定", "reason": "调用失败", "link_to_question": "",
                    "amp": [], "threads": [], "meta": []}
        data = self._parse_json_safe(raw) or {}
        data.setdefault("desc", "未定")
        data.setdefault("reason", "")
        data.setdefault("link_to_question", "")
        data.setdefault("amp", [])
        data.setdefault("threads", [])
        data.setdefault("meta", [])
        return data

    def _explain_simple(self, question, product):
        pdesc = str(product.get("desc", "")).strip()
        if not pdesc or pdesc == "未定":
            return ""
        try:
            return self._call(
                system="你是一位翻译官。用大白话（2-3句）解释这个产物。",
                user=f"【原始问题】\n{question}\n\n【产物】\n{pdesc}",
                temperature=0.5, max_tokens=400, model=self.default_model).strip()
        except Exception:
            return ""

    def _render_practice_view(self, question, layers_data, pool, stop_reason):
        products_text = []
        for ld in layers_data:
            n = ld["layer"]
            p = ld.get("product", {})
            pol = ld.get("product_judgment", {}).get("polarity", "?")
            products_text.append(f"第 {n} 层 · [{pol}] {p.get('desc','')}")
        amp_text = "\n".join(
            f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}"
            for a in pool["amp"][-15:]) or "（无 & 印记）"
        both_threads = [t for t in pool["threads"] if t.get("polarity") == "both"]
        threads_text = "\n".join(f"- {t.get('desc','')}" for t in both_threads[-8:]) or "（无）"

        prompt = f"""你是 DGTF 的【修行视图生成者】。

【背景】
这是一次修行显化的结果。
修行不追求 all，不追求回答，只追求与问题共处。

【原始问题】
{question}

【安住原因】
{stop_reason}

【每层产物】
{chr(10).join(products_text)}

【& 印记】
{amp_text}

【悬空线头】
{threads_text}

════════════════════════════════════════════════════════════
三段式输出：

## 一、这一路看到了什么
3-5 句话，说你在这几层里看见了什么。
不追求回答原始问题，只说看到了什么。

## 二、哪些还没看清
3-5 条：什么还没显形？什么还悬置？

## 三、与问题相处的姿态
一段话：与这个问题相处，应该持什么姿态？
不是答案，是姿态。

【长度约束】三段齐全，总计不超过 1200 字。
语气：像修行者，不煽情，不客服，不故作高深。
════════════════════════════════════════════════════════════
"""
        try:
            return self._call(system="你是 DGTF 的修行视图生成者。",
                              user=prompt, temperature=0.5,
                              max_tokens=4000, model=self.reasoner_model)
        except Exception:
            try:
                return self._call(system="你是 DGTF 的修行视图生成者。",
                                  user=prompt, temperature=0.5,
                                  max_tokens=4000, model=self.default_model)
            except Exception:
                return "（修行视图生成失败）"


# ============================================================
# 研究 DGTF（Research）
# ============================================================
class ChannelTracker:
    def __init__(self, name, min_stall_limit=2, min_distance_improvement=0.03):
        self.name = name
        self.min_stall_limit = min_stall_limit
        self.min_improvement = min_distance_improvement
        self.stall_streak = 0
        self.last_qdist = 1.0
        self.converged = False
        self.converged_layer: Optional[int] = None
        self.confirmation_layer: Optional[int] = None
        self.qdist_history: List[float] = []

    def update_decidable(self, coverage_ratio, answered_count):
        qdist = max(0.0, min(1.0, 1.0 - coverage_ratio))
        improvement = self.last_qdist - qdist
        if improvement < self.min_improvement and len(self.qdist_history) >= 1:
            self.stall_streak += 1
        else:
            self.stall_streak = 0
        self.last_qdist = qdist
        self.qdist_history.append(qdist)
        return {"qdist": qdist, "stall_streak": self.stall_streak}

    def update_undecidable(self, structural_amps, clarity):
        qdist = max(0.0, min(1.0, 1.0 - clarity))
        improvement = self.last_qdist - qdist
        if improvement < self.min_improvement and len(self.qdist_history) >= 1:
            self.stall_streak += 1
        else:
            self.stall_streak = 0
        self.last_qdist = qdist
        self.qdist_history.append(qdist)
        return {"qdist": qdist, "stall_streak": self.stall_streak}

    def is_stalled(self):
        return self.stall_streak >= self.min_stall_limit

    def mark_converged(self, layer):
        self.converged = True
        self.converged_layer = layer

    def reset_convergence_for_confirmation(self):
        self.converged = False
        self.confirmation_layer = self.converged_layer

    def get_state(self):
        return {"name": self.name, "stall_streak": self.stall_streak,
                "last_qdist": self.last_qdist, "converged": self.converged,
                "converged_layer": self.converged_layer,
                "confirmation_layer": self.confirmation_layer,
                "qdist_history": list(self.qdist_history)}


class ResearchDGTF(BaseDGTF):
    """研究显化：双通道，覆盖率驱动，明确收敛。"""

    def run(self, question, mode_cfg=None, verbose=True, interaction_enabled=False):
        start = time.time()
        mode_cfg = mode_cfg or dict(self.config["modes"]["flow"])
        print(f"\n{'=' * 64}")
        print(f"🔬 研究显化 (1) | {question[:50]}")
        print(f"   节奏: {mode_cfg['label']} | 软 {mode_cfg['soft_max']} | 硬 {mode_cfg['hard_max']}")
        print(f"   双通道，覆盖率驱动，明确收敛")
        print(f"{'=' * 64}")

        print(f"\n🔎 [可判定性评估]...")
        self.decidability_result = self._assess_decidability(question)
        status = self.decidability_result.get("decidability", "decidable")
        print(f"   状态：{status}")
        print(f"   理由：{self.decidability_result.get('reason', '')}")
        for a in self.decidability_result.get("decidable_aspects", []):
            print(f"   📗 可判定：{a}")
        for a in self.decidability_result.get("undecidable_aspects", []):
            print(f"   📘 不可判定：{a}")

        result = self._spiral_research(question, mode_cfg, verbose=verbose)
        elapsed = time.time() - start

        layers_data = result["layers_data"]
        pool = result["pool"]
        dec_tracker = result["dec_tracker"]
        und_tracker = result["und_tracker"]
        dec_subs = result["decidable_subs"]
        und_subs = result["undecidable_subs"]

        print(f"\n{'=' * 64}")
        print(f"✨ 研究完成 | 耗时 {elapsed:.1f}s | 共 {len(layers_data)} 层")
        print(f"🌙 安住原因: {result['stop_reason']}")
        print(f"📗 可判定通道：converged={dec_tracker.converged} | 距离={dec_tracker.last_qdist:.2f}")
        print(f"📘 不可判定通道：converged={und_tracker.converged} | 距离={und_tracker.last_qdist:.2f}")
        print(f"📊 {self.total_calls} 次 LLM | {self.total_tokens} tokens")
        print(f"{'=' * 64}")

        research_view = self._render_research_view(question, layers_data, pool,
                                                     result["stop_reason"],
                                                     dec_tracker, und_tracker,
                                                     dec_subs, und_subs)
        print(f"\n{'=' * 64}\n🎯 研究视图\n{'=' * 64}")
        print(research_view)
        print(f"{'=' * 64}\n")

        result["research_view"] = research_view
        return result

    def _assess_decidability(self, original_question):
        cfg = self.config["phases"].get("decidability", {})
        model = cfg.get("model") or self.default_model
        system = """你是【问题可判定性评估者】。
三态：decidable / partial / undecidable。
严格 JSON：
{
  "decidability": "decidable|partial|undecidable",
  "reason": "80字内",
  "decidable_aspects": ["可判定的方面，最多5条"],
  "undecidable_aspects": ["不可判定的方面，最多5条"]
}
"""
        try:
            raw = self._call(system, f"【问题】\n{original_question}",
                              0.2, 1100, json_mode=True, model=model)
        except Exception:
            return {"decidability": "decidable", "reason": "评估失败",
                    "decidable_aspects": [], "undecidable_aspects": []}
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

        if status == "decidable" and und_aspects:
            status = "partial"
        if status == "undecidable" and dec_aspects:
            status = "partial"
        if dec_aspects and und_aspects:
            status = "partial"

        return {"decidability": status,
                "reason": str(data.get("reason", ""))[:200],
                "decidable_aspects": dec_aspects,
                "undecidable_aspects": und_aspects}

    def _decompose_question(self, original_question):
        model = self.default_model
        dec_aspects = self.decidability_result.get("decidable_aspects", [])
        und_aspects = self.decidability_result.get("undecidable_aspects", [])
        dec_hint = "\n".join(f"- {a}" for a in dec_aspects) or "（无）"
        und_hint = "\n".join(f"- {a}" for a in und_aspects) or "（无）"
        system = """你是【问题拆解者】。
拆解成 3-7 个子问题，必须同时含 decidable 和 undecidable。
严格 JSON：
{"sub_questions": [{"id": 1, "question": "...", "weight": 0.5, "decidability": "decidable|undecidable"}]}
"""
        user = (f"【原始问题】\n{original_question}\n\n"
                f"【可判定方面】\n{dec_hint}\n\n"
                f"【不可判定方面】\n{und_hint}")
        try:
            raw = self._call(system, user, 0.3, 1300, json_mode=True, model=model)
        except Exception:
            return []
        subs = self._parse_subs(raw)
        has_und = any(sq.get("decidability") == "undecidable" for sq in subs)
        if not has_und and und_aspects:
            for a in und_aspects[:3]:
                subs.append({"id": len(subs) + 1, "question": a,
                             "weight": 0.5, "decidability": "undecidable"})
        return subs

    @staticmethod
    def _parse_subs(raw):
        data = BaseDGTF._parse_json_safe(raw) or {}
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
            dec = str(sq.get("decidability", "decidable")).lower()
            if dec not in ("decidable", "undecidable"):
                dec = "decidable"
            out.append({"id": sid, "question": q[:200],
                         "weight": w, "decidability": dec})
            if len(out) >= 7:
                break
        return out

    def _phase_he_dual(self, anchor_text, original_question, seed_text,
                        ring, relevant, decidable_subs, undecidable_subs):
        cfg = self.config["phases"].get("he_dual", {})
        model = cfg.get("model") or self.default_model
        dec_text = ""
        if decidable_subs:
            dec_text = "\n".join(f"- {sq['id']}. {sq['question']}" for sq in decidable_subs)
        und_text = ""
        if undecidable_subs:
            und_text = "\n".join(f"- {sq['id']}. {sq['question']}" for sq in undecidable_subs)

        parts = [
            f"【原始问题】\n{original_question}",
            f"【锚点重述】\n{anchor_text}",
            f"【种子】\n{seed_text}",
            f"【ing 输出】\n{ring}",
        ]
        if dec_text:
            parts.append(f"【★ 必须回答的可判定子问题（至少 1 个）】\n{dec_text}")
        if und_text:
            parts.append(f"【★ 必须揭示的不可判定子问题（至少 1 个）】\n{und_text}")

        system = (
            "你处于【& · 双通道融合】。\n"
            "同时生成两个产物：\n"
            "  A. decidable_product：回答可判定子问题\n"
            "  B. undecidable_product：揭示不可判定结构\n"
            "严格 JSON：\n"
            "{\n"
            '  "desc": "综合产物，≤60字",\n'
            '  "reason": "≤80字",\n'
            '  "link_to_question": "≤50字",\n'
            '  "decidable_product": {\n'
            '    "answer": "具体回答",\n'
            '    "answered_sub_ids": [1],\n'
            '    "evidence": ["..."],\n'
            '    "distance": 0.0-1.0\n'
            "  },\n"
            '  "undecidable_product": {\n'
            '    "why_undecidable": "...",\n'
            '    "structural_amps": ["&1", "&2"],\n'
            '    "clarity": 0.0-1.0,\n'
            '    "distance": 0.0-1.0\n'
            "  },\n"
            '  "amp": [{"type": "ontological", "desc": "..."}],\n'
            '  "threads": [{"desc": "...", "kind": "thread", "why": "..."}]\n'
            "}\n"
        )
        try:
            raw = self._call(system, "\n\n".join(parts),
                              cfg.get("temperature", 0.4),
                              cfg.get("max_tokens", 4500),
                              json_mode=True, model=model)
        except Exception as e:
            logger.error("双通道 he 失败：%s", e)
            return self._empty_dual()
        data = self._parse_json_safe(raw)
        if not isinstance(data, dict):
            return self._empty_dual()
        data.setdefault("desc", "未定")
        data.setdefault("reason", "")
        data.setdefault("link_to_question", "")
        data.setdefault("amp", [])
        data.setdefault("threads", [])
        dec = data.get("decidable_product") or {}
        if not isinstance(dec, dict):
            dec = {}
        dec.setdefault("answer", "")
        dec.setdefault("answered_sub_ids", [])
        dec.setdefault("evidence", [])
        dec.setdefault("distance", 1.0)
        if not isinstance(dec["answered_sub_ids"], list):
            dec["answered_sub_ids"] = []
        if not isinstance(dec["evidence"], list):
            dec["evidence"] = []
        data["decidable_product"] = dec
        und = data.get("undecidable_product") or {}
        if not isinstance(und, dict):
            und = {}
        und.setdefault("why_undecidable", "")
        und.setdefault("structural_amps", [])
        und.setdefault("clarity", 0.0)
        und.setdefault("distance", 1.0)
        if not isinstance(und["structural_amps"], list):
            und["structural_amps"] = []
        try:
            und["clarity"] = max(0.0, min(1.0, float(und.get("clarity", 0.0))))
        except (ValueError, TypeError):
            und["clarity"] = 0.0
        data["undecidable_product"] = und
        return data

    @staticmethod
    def _empty_dual():
        return {
            "desc": "未定", "reason": "he 失败", "link_to_question": "",
            "decidable_product": {"answer": "", "answered_sub_ids": [],
                                    "evidence": [], "distance": 1.0},
            "undecidable_product": {"why_undecidable": "",
                                      "structural_amps": [],
                                      "clarity": 0.0, "distance": 1.0},
            "amp": [], "threads": [],
        }

    def _check_coverage(self, original_question, product, decidable_subs):
        if not decidable_subs:
            return {"coverage_ratio": 1.0, "coverage_details": []}
        cfg = self.config["phases"].get("coverage", {})
        model = cfg.get("model") or self.default_model
        sub_text = "\n".join(
            f"{sq['id']}. {sq['question']}" for sq in decidable_subs)
        system = """你是【子问题覆盖检查者】。
covered: 0.0-1.0
严格 JSON：{"coverage": [{"id": 1, "covered": 0.0-1.0, "evidence": "..."}]}
"""
        user = (f"【原始问题】\n{original_question}\n\n"
                f"【子问题】\n{sub_text}\n\n"
                f"【产物】\n{product.get('desc','')}")
        try:
            raw = self._call(system, user, 0.3, 2200, json_mode=True, model=model)
        except Exception:
            return {"coverage_ratio": 0.0, "coverage_details": []}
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
        total = sum(sq.get("weight", 0.5) for sq in decidable_subs) or 1.0
        covered_w = 0.0
        details = []
        for sq in decidable_subs:
            c = cmap.get(sq["id"], {})
            try:
                cov = float(c.get("covered", 0.0))
            except (ValueError, TypeError):
                cov = 0.0
            cov = max(0.0, min(1.0, cov))
            covered_w += sq.get("weight", 0.5) * cov
            details.append({"id": sq["id"], "question": sq["question"][:80],
                             "covered": cov})
        return {"coverage_ratio": covered_w / total, "coverage_details": details}

    def _check_decidable_channel(self, original_question, product, decidable_subs):
        if not decidable_subs:
            return {"converged": True, "coverage_ratio": 1.0,
                    "answered": 0, "required_answered": 0,
                    "details": [], "why": "无可判定子问题"}
        dec_prod = product.get("decidable_product", {}) or {}
        answer = str(dec_prod.get("answer", "")).strip()
        coverage_result = self._check_coverage(original_question, product, decidable_subs)
        cov_ratio = coverage_result["coverage_ratio"]
        details = coverage_result["coverage_details"]
        answered_threshold = float(self.config["pool"].get(
            "decidable_answered_threshold", 0.6))
        answered_count = sum(1 for d in details
                             if d["covered"] >= answered_threshold)
        min_answered = int(self.config["pool"].get("decidable_min_answered", 1))
        cov_threshold = float(self.config["pool"].get("decidable_converge_coverage", 0.7))
        min_cov_partial = float(self.config["pool"].get("decidable_min_coverage_partial", 0.4))
        required_answered = max(min_answered, math.ceil(len(decidable_subs) * 0.5))
        if cov_ratio >= cov_threshold:
            converged = True
        elif answered_count >= required_answered and cov_ratio >= min_cov_partial:
            converged = True
        else:
            converged = False
        if not answer or len(answer) < 20:
            converged = False
        return {"converged": converged, "coverage_ratio": cov_ratio,
                "answered": answered_count, "required_answered": required_answered,
                "details": details,
                "why": f"覆盖率 {cov_ratio:.2f}，已答 {answered_count}/{len(decidable_subs)}"}

    def _check_undecidable_channel(self, product, undecidable_subs):
        if not undecidable_subs:
            und_aspects = self.decidability_result.get("undecidable_aspects", [])
            if und_aspects:
                undecidable_subs = [{"id": i + 1, "question": a,
                                       "decidability": "undecidable"}
                                      for i, a in enumerate(und_aspects[:5])]
            else:
                return {"converged": True, "clarity": 1.0,
                        "structural_amps": [], "why": "无不可判定子问题"}
        und_prod = product.get("undecidable_product", {}) or {}
        structural_amps = und_prod.get("structural_amps", []) or []
        try:
            clarity = float(und_prod.get("clarity", 0.0))
        except (ValueError, TypeError):
            clarity = 0.0
        clarity = max(0.0, min(1.0, clarity))
        min_struct = int(self.config["pool"].get("undecidable_min_structural_amps", 2))
        min_clarity = float(self.config["pool"].get("undecidable_min_clarity", 0.6))
        converged = (len(structural_amps) >= min_struct and clarity >= min_clarity)
        return {"converged": converged, "clarity": clarity,
                "structural_amps": structural_amps,
                "subs": undecidable_subs,
                "why": f"结构性 & {len(structural_amps)} 条，清晰度 {clarity:.2f}"}

    def _spiral_research(self, question, mode_cfg, verbose=True):
        soft_max = int(mode_cfg["soft_max"])
        hard_max = int(mode_cfg["hard_max"])
        self.sub_questions = self._decompose_question(question)
        decidable_subs = [sq for sq in self.sub_questions
                          if sq.get("decidability") == "decidable"]
        undecidable_subs = [sq for sq in self.sub_questions
                            if sq.get("decidability") == "undecidable"]
        if verbose:
            print(f"\n🔎 [问题拆解]")
            for sq in self.sub_questions:
                print(f"   {sq['id']}. [{sq.get('decidability','?')}] {sq['question']}")

        stall_limit = int(self.config["pool"].get("stall_streak_limit", 2))
        dec_tracker = ChannelTracker("decidable", stall_limit, 0.03)
        und_tracker = ChannelTracker("undecidable", stall_limit, 0.03)

        pool = {"zeros": [], "ones": [], "both": [],
                "amp": [], "threads": [], "meta": [], "external": []}
        layers_data = []
        prev_products = []
        seed_text = question
        stop_reason = ""
        stop_kind = "max"

        def vp(*args, **kwargs):
            if verbose:
                print(*args, **kwargs)

        layer = 1
        while layer <= hard_max:
            vp(f"\n🪞 [问题锚点重述]...")
            anchor = self._re_anchor_question(question, seed_text, pool,
                                                prev_products, layer)
            anchor_text = anchor.get("restated", question)
            vp(f"   重述：{anchor_text}")

            top_k = self.config["pool"].get("retrieve_top_k", 15)
            retrieve_seed = f"{question}\n{anchor_text}\n{seed_text}"
            relevant = self._retrieve_relevant(pool, retrieve_seed, top_k)

            vp(f"\n🌀 ══════ 第 {layer} 层 · 研究 ══════")
            vp(f"   双通道：可判定 {len(decidable_subs)} | 不可判定 {len(undecidable_subs)}")

            r_yin = self._expand_yin_view(anchor_text, question, seed_text,
                                            relevant, None)
            candidates_yin = self._extract_items(r_yin)
            r_yang = self._expand_yang_view(anchor_text, question, seed_text,
                                              relevant, None, None)
            candidates_yang = self._extract_items(r_yang)
            all_candidates = []
            seen = []
            for c in candidates_yin + candidates_yang:
                d = c.get("desc", "")
                if any(d == s or d in s or s in d for s in seen):
                    continue
                seen.append(d)
                all_candidates.append(c)
            vp(f"   📋 候选共 {len(all_candidates)} 条")

            judged = self._dual_judge(anchor_text, question, seed_text, all_candidates)
            z_items = [j for j in judged if j.get("polarity") == "0"]
            o_items = [j for j in judged if j.get("polarity") == "1"]
            b_items = [j for j in judged if j.get("polarity") == "both"]
            self._merge_into_pool(pool, z_items, "zeros", "expand", layer)
            self._merge_into_pool(pool, o_items, "ones", "expand", layer)
            self._merge_into_pool(pool, b_items, "both", "expand", layer)

            ring = self._phase_ing(anchor_text, question, seed_text, relevant, pool)
            ring = self._check_and_retry_ing(ring, anchor_text, question,
                                               seed_text, relevant, pool)
            vp(f"\n   🔥 [ing 长度 {len(ring)}]")

            product = self._phase_he_dual(anchor_text, question, seed_text,
                                            ring, relevant,
                                            decidable_subs, undecidable_subs)
            pdesc = product.get("desc", "")
            dec_prod = product.get("decidable_product", {}) or {}
            und_prod = product.get("undecidable_product", {}) or {}
            vp(f"   ✨ [产物] {pdesc}")
            if dec_prod.get("answer"):
                vp(f"   📗 [可判定] {dec_prod['answer'][:80]}...")
            if und_prod.get("structural_amps"):
                vp(f"   📘 [不可判定] {len(und_prod['structural_amps'])} 条结构性 &")

            combined = self._dual_judge(anchor_text, question, seed_text,
                                          [{"desc": pdesc, "kind": "startpoint"}])
            product_judgment = combined[0] if combined else \
                {"polarity": "both", "why_0": "", "why_1": ""}
            ppol = product_judgment.get("polarity", "both")
            vp(f"   → 极性：{ppol}")

            self._recycle(pool, product, product_judgment, layer)
            self._recycle_ing_materials(pool, ring, layer)
            self._re_evaluate_pool(question, pool, layer)
            self._compress_pool(pool)

            dec_check = self._check_decidable_channel(question, product, decidable_subs)
            und_check = self._check_undecidable_channel(product, undecidable_subs)
            vp(f"   📗 [可判定通道] {dec_check['why']} | conv={dec_check['converged']}")
            vp(f"   📘 [不可判定通道] {und_check['why']} | conv={und_check['converged']}")

            if und_check.get("subs") and not undecidable_subs:
                undecidable_subs = und_check["subs"]

            dec_update = dec_tracker.update_decidable(
                dec_check["coverage_ratio"], dec_check["answered"])
            und_update = und_tracker.update_undecidable(
                und_check["structural_amps"], und_check["clarity"])
            vp(f"   📏 dec dist={dec_update['qdist']:.2f} | und dist={und_update['qdist']:.2f}")

            product_with_pol = dict(product)
            product_with_pol["polarity"] = ppol
            product_with_pol["why_0"] = product_judgment.get("why_0", "")
            product_with_pol["why_1"] = product_judgment.get("why_1", "")

            layers_data.append({
                "layer": layer, "anchor": anchor, "seed": seed_text,
                "expand_yin_raw": r_yin, "expand_yang_raw": r_yang,
                "judged": judged, "ing": ring,
                "product": product_with_pol, "product_judgment": product_judgment,
                "dec_check": dec_check, "und_check": und_check,
                "dec_qdist": dec_update["qdist"],
                "und_qdist": und_update["qdist"],
                "probes": [],
            })
            prev_products.append(product_with_pol)

            if dec_check["converged"] and not dec_tracker.converged:
                dec_tracker.mark_converged(layer)
                vp(f"   ✅ 可判定通道收敛")
            if und_check["converged"] and not und_tracker.converged:
                und_tracker.mark_converged(layer)
                vp(f"   ✅ 不可判定通道收敛")

            min_dual = int(self.config["pool"].get("min_dual_converge_layers", 2))
            if dec_tracker.converged and und_tracker.converged:
                if dec_tracker.confirmation_layer is None and layer < min_dual:
                    dec_tracker.reset_convergence_for_confirmation()
                    und_tracker.reset_convergence_for_confirmation()
                    vp(f"   ⚠️ 双收敛但层数 < {min_dual}，再跑一层确认")
                else:
                    stop_reason = f"第 {layer} 层：双通道均收敛"
                    stop_kind = "dual_converged"
                    vp(f"\n🌈 {stop_reason}")
                    break

            if dec_tracker.is_stalled() and und_tracker.is_stalled():
                stop_reason = f"第 {layer} 层：双通道均停滞"
                stop_kind = "dual_stalled"
                vp(f"\n🌙 {stop_reason}")
                break

            if layer >= soft_max:
                stop_reason = f"第 {layer} 层：软上限 {soft_max}"
                stop_kind = "soft_max"
                vp(f"\n🌙 {stop_reason}")
                break

            probe_data = self._phase_probe(anchor_text, question, seed_text, relevant,
                                             product_with_pol, product_judgment)
            probes = probe_data.get("probes", [])
            if not probes:
                seed_text = f"【上一层产物】[{ppol}] {pdesc}\n归问：{product.get('link_to_question','')}"
            else:
                for i, p in enumerate(probes, 1):
                    vp(f"      [{i}] gain={p.get('expected_gain',0):.2f} {p['desc']}")
                first_probe = probes[0]
                seed_text = (f"【上一层产物】[{ppol}] {pdesc}\n"
                             f"【归问】{product.get('link_to_question','')}\n\n"
                             f"【自问探针】{first_probe['desc']}")
            layers_data[-1]["probes"] = probes

            vp(f"\n   ... 螺旋递归 → 第 {layer + 1} 层")
            layer += 1

        if not stop_reason:
            stop_reason = f"已达硬上限 {hard_max} 层"
            stop_kind = "hard_max"

        return {
            "mode": "research",
            "layers_data": layers_data, "pool": pool,
            "prev_products": prev_products,
            "stop_reason": stop_reason, "stop_kind": stop_kind,
            "dec_tracker": dec_tracker, "und_tracker": und_tracker,
            "decidable_subs": decidable_subs, "undecidable_subs": undecidable_subs,
        }

    def _render_research_view(self, question, layers_data, pool, stop_reason,
                                dec_tracker, und_tracker,
                                decidable_subs, undecidable_subs):
        actual = len(layers_data)
        products_text = []
        for ld in layers_data:
            n = ld["layer"]
            p = ld.get("product", {})
            dec_q = ld.get("dec_qdist", None)
            und_q = ld.get("und_qdist", None)
            dist_str = ""
            if isinstance(dec_q, (int, float)):
                dist_str += f" dec={dec_q:.2f}"
            if isinstance(und_q, (int, float)):
                dist_str += f" und={und_q:.2f}"
            products_text.append(f"第 {n} 层 ·{dist_str} {p.get('desc','')}")

        dec_answers = []
        for ld in layers_data:
            dp = ld.get("product", {}).get("decidable_product", {}) or {}
            ans = dp.get("answer", "")
            if ans and len(ans) > 20:
                dec_answers.append({"layer": ld["layer"], "answer": ans,
                                     "evidence": dp.get("evidence", [])})

        und_structs = []
        for ld in layers_data:
            up = ld.get("product", {}).get("undecidable_product", {}) or {}
            for sa in up.get("structural_amps", []):
                und_structs.append(sa)

        amp_text = "\n".join(
            f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}"
            for a in pool["amp"][-15:]) or "（无 &）"

        dec_subs_text = "\n".join(f"{sq['id']}. {sq['question']}" for sq in decidable_subs) or "（无）"
        und_subs_text = "\n".join(f"{sq['id']}. {sq['question']}" for sq in undecidable_subs) or "（无）"

        dec_ans_text = ""
        for da in dec_answers:
            dec_ans_text += f"\n【第 {da['layer']} 层】\n{da['answer']}\n"
            for ev in da.get("evidence", [])[:2]:
                dec_ans_text += f"  - {ev}\n"

        und_structs_text = ""
        seen = []
        for s in und_structs:
            if any(_similar(s, x, 0.8) for x in seen):
                continue
            seen.append(s)
            und_structs_text += f"- {s}\n"

        if actual == 1:
            trace_hint = f"本次探索**只有 1 层**。只写 1 条。不要编造更多层。"
        else:
            trace_hint = f"本次探索**共 {actual} 层**。写 {actual} 条。"

        prompt = f"""你是 DGTF 的【研究视图生成者】。

【★ 事实约束】本次探索**实际只有 {actual} 层**。

【原始问题】
{question}

【安住原因】
{stop_reason}

【可判定通道】conv={dec_tracker.converged} | 距离={dec_tracker.last_qdist:.2f}
【不可判定通道】conv={und_tracker.converged} | 距离={und_tracker.last_qdist:.2f}

【可判定子问题】
{dec_subs_text}

【不可判定子问题】
{und_subs_text}

【各层产物】
{chr(10).join(products_text)}

【可判定答案汇总】
{dec_ans_text or "（无）"}

【结构性 & 汇总】
{und_structs_text or "（无）"}

【& 印记】
{amp_text}

════════════════════════════════════════════════════════════
四段式输出：

## 一、可判定部分 · 直接回答
逐条回答可判定子问题。

## 二、不可判定部分 · 结构揭示
逐条揭示不可判定结构。

## 三、螺旋轨迹
{trace_hint}

## 四、& 张力与悬空线头

【长度约束】不超过 2000 字。
════════════════════════════════════════════════════════════
"""
        try:
            return self._call(system="你是 DGTF 的研究视图生成者。",
                              user=prompt, temperature=0.5,
                              max_tokens=8000, model=self.reasoner_model)
        except Exception:
            try:
                return self._call(system="你是 DGTF 的研究视图生成者。",
                                  user=prompt, temperature=0.5,
                                  max_tokens=8000, model=self.default_model)
            except Exception:
                return "（研究视图生成失败）"


# ============================================================
# 对撞 DGTF（Duel）—— 默认
# ============================================================
class DuelDGTF(BaseDGTF):
    """对撞显化：同时跑修行和研究，让两个 view 对撞生成新产物。"""

    def __init__(self, config):
        super().__init__(config)
        self.practice = PracticeDGTF(config)
        self.research = ResearchDGTF(config)

    def run(self, question, mode_cfg=None, verbose=True, interaction_enabled=False):
        start = time.time()
        mode_cfg = mode_cfg or dict(self.config["modes"]["flow"])

        # [P3] 成本预估
        soft = mode_cfg.get("soft_max", 3)
        hard = mode_cfg.get("hard_max", 5)
        print(f"\n{'=' * 64}")
        print(f"⚔️ 对撞显化 (both) | 修行 × 研究")
        print(f"   成本预估：修行最多 {hard} 层 + 研究最多 {hard} 层 + 对撞 1 次")
        print(f"   预估 LLM 调用：约 30-60 次（视收敛而定）")
        print(f"{'=' * 64}")

        # 1. 修行跑一遍
        print(f"\n>>> 阶段 1/3：修行显化 <<<")
        practice_result = self.practice.run(
            question, mode_cfg=mode_cfg, verbose=verbose)
        practice_view = practice_result["practice_view"]

        # 2. 研究跑一遍
        print(f"\n>>> 阶段 2/3：研究显化 <<<")
        research_result = self.research.run(
            question, mode_cfg=mode_cfg, verbose=verbose)
        research_view = research_result["research_view"]

        # 同步总 token 计数
        self.total_calls = self.practice.total_calls + self.research.total_calls
        self.total_tokens = self.practice.total_tokens + self.research.total_tokens

        # 3. 对撞
        print(f"\n>>> 阶段 3/3：对撞 <<<")
        duel_result = self._duel_views(question, practice_view, research_view,
                                         practice_result, research_result)
        duel_view = duel_result["duel_view"]

        # 同步对撞阶段的调用
        self.total_calls = (self.practice.total_calls
                            + self.research.total_calls
                            + (duel_result.get("llm_calls", 0)))
        self.total_tokens = (self.practice.total_tokens
                             + self.research.total_tokens
                             + (duel_result.get("llm_tokens", 0)))

        print(f"\n{'=' * 64}")
        print(f"⚔️ 对撞完成 | 总耗时 {time.time() - start:.1f}s")
        print(f"📊 {self.total_calls} 次 LLM | {self.total_tokens} tokens")
        print(f"   对撞产物极性：{duel_result.get('polarity', '?')}")
        print(f"{'=' * 64}")
        print(f"\n{'=' * 64}\n🎯 对撞视图\n{'=' * 64}")
        print(duel_view)
        print(f"{'=' * 64}\n")

        return {
            "mode": "duel",
            "practice_result": practice_result,
            "research_result": research_result,
            "duel_result": duel_result,
            "practice_view": practice_view,
            "research_view": research_view,
            "duel_view": duel_view,
            "pool": research_result["pool"],
            "layers_data": research_result["layers_data"],
            "duel_polarity": duel_result.get("polarity", "?"),
        }

    # [P2] 对撞层：LLM 判断产物极性（0/1/both），不硬编码
    def _duel_views(self, question, practice_view, research_view,
                     practice_result, research_result):
        cfg = self.config["phases"].get("render_dual", {})
        model = self.reasoner_model
        max_tokens = 6000

        pool = research_result["pool"]
        amp_text = "\n".join(
            f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}"
            for a in pool["amp"][-15:]) or "（无）"
        both_threads = [t for t in pool["threads"] if t.get("polarity") == "both"]
        threads_text = "\n".join(f"- {t.get('desc','')}" for t in both_threads[-8:]) or "（无）"

        calls_before = self.research.total_calls + self.practice.total_calls
        tokens_before = self.research.total_tokens + self.practice.total_tokens

        system = """你是【对撞生成者】。

【核心任务】
两个视角对同一问题给出了各自的回答：
- 修行视角（0）：偏"不追求回答，与问题共处"
- 研究视角（1）：偏"双通道，明确收敛，可检验"

你的任务**不是折中**，不是"两者都对"。
你的任务：从两者的张力（&）里，生成第三种东西。

【★ 关键 · 对撞产物的极性判断】
- 对撞**过程**是 both（修行 × 研究）
- 对撞**产物**自身的极性由你判断，可以是 0 / 1 / both：
  - 若对撞产物主要指向"未显形、悬置、待追问" → polarity = "0"
  - 若对撞产物主要指向"已显形、可操作、明确" → polarity = "1"
  - 若对撞产物两端对称、不可去除 → polarity = "both"
- 在 polarity_reason 里说清为什么

【生成原则】
1. 先找两者共同指向的部分（shared）
2. 再找两者分歧的部分（tensions）—— 它们在何处相撞
3. 生成一个新的回答：从相撞处长出来的
4. 保留 & 张力 —— 不消解它
5. 新的回答必须是"一个"，不能是列表

【严格 JSON 输出】
{
  "polarity": "0|1|both",
  "polarity_reason": "为什么对撞产物是这个极性，≤60字",
  "generated_name": "对撞产物的名字（若可能，≤10字；否则为空字符串）",
  "generated": "对撞生成的新东西（一段话，≤300字）",
  "shared": ["共同指向1", "共同指向2", "..."],
  "tensions": [
    {
      "name": "张力名称（≤10字）",
      "practice_side": "修行怎么说，≤40字",
      "research_side": "研究怎么说，≤40字",
      "why_irreducible": "为什么不能消解，≤40字"
    }
  ],
  "new_posture": "新的姿态（一段话，≤200字）"
}
"""
        user = (f"【原始问题】\n{question}\n\n"
                f"【修行视角】\n{practice_view}\n\n"
                f"【研究视角】\n{research_view}\n\n"
                f"【& 印记】\n{amp_text}\n\n"
                f"【悬空线头】\n{threads_text}")

        try:
            raw = self._call(system=system, user=user,
                              temperature=0.5, max_tokens=max_tokens,
                              json_mode=True, model=model)
        except Exception as e:
            try:
                raw = self._call(system=system, user=user,
                                  temperature=0.5, max_tokens=max_tokens,
                                  json_mode=True, model=self.default_model)
            except Exception as e2:
                return {"duel_view": f"（对撞生成失败：{e2}）",
                        "polarity": "?", "llm_calls": 0, "llm_tokens": 0}

        data = self._parse_json_safe(raw)
        if not isinstance(data, dict):
            return {"duel_view": "（对撞生成 JSON 解析失败）",
                    "polarity": "?", "llm_calls": 0, "llm_tokens": 0}

        # 规范化
        polarity = str(data.get("polarity", "both")).lower()
        if polarity not in ("0", "1", "both"):
            polarity = "both"
        polarity_reason = str(data.get("polarity_reason", ""))[:200]
        generated_name = str(data.get("generated_name", "")).strip()[:30]
        generated = str(data.get("generated", ""))[:800]
        new_posture = str(data.get("new_posture", ""))[:500]
        shared = data.get("shared", [])
        if not isinstance(shared, list):
            shared = []
        shared = [str(s)[:150] for s in shared[:6]]
        tensions = data.get("tensions", [])
        if not isinstance(tensions, list):
            tensions = []

        norm_tensions = []
        for t in tensions:
            if not isinstance(t, dict):
                continue
            norm_tensions.append({
                "name": str(t.get("name", ""))[:30],
                "practice_side": str(t.get("practice_side", ""))[:150],
                "research_side": str(t.get("research_side", ""))[:150],
                "why_irreducible": str(t.get("why_irreducible", ""))[:150],
            })
            if len(norm_tensions) >= 6:
                break

        # 渲染成对撞视图 Markdown
        polarity_label = {"0": "0（阴）", "1": "1（阳）", "both": "both（阴阳同具）"}[polarity]
        lines = []
        lines.append(f"**对撞产物极性：{polarity_label}**")
        if polarity_reason:
            lines.append(f"**极性理由：** {polarity_reason}")
        lines.append("")
        lines.append("## 一、共同指向")
        lines.append("")
        if shared:
            for s in shared:
                lines.append(f"- {s}")
        else:
            lines.append("（未提取到共同指向）")
        lines.append("")
        lines.append("## 二、相撞之处（& 张力）")
        lines.append("")
        if norm_tensions:
            for i, t in enumerate(norm_tensions, 1):
                lines.append(f"### {i}. {t['name']}")
                lines.append("")
                lines.append(f"- **修行：** {t['practice_side']}")
                lines.append(f"- **研究：** {t['research_side']}")
                lines.append(f"- **不可消解：** {t['why_irreducible']}")
                lines.append("")
        else:
            lines.append("（未提取到 & 张力）")
            lines.append("")
        lines.append("## 三、对撞生成")
        lines.append("")
        if generated_name:
            lines.append(f"**{generated_name}**")
            lines.append("")
        lines.append(generated or "（未生成）")
        lines.append("")
        lines.append("## 四、新的姿态")
        lines.append("")
        lines.append(new_posture or "（未生成）")

        duel_view = "\n".join(lines)

        calls_after = self.research.total_calls + self.practice.total_calls
        tokens_after = self.research.total_tokens + self.practice.total_tokens

        return {
            "duel_view": duel_view,
            "polarity": polarity,
            "polarity_reason": polarity_reason,
            "generated_name": generated_name,
            "generated": generated,
            "shared": shared,
            "tensions": norm_tensions,
            "new_posture": new_posture,
            "practice_view": practice_view,
            "research_view": research_view,
            "llm_calls": 1,
            "llm_tokens": 0,
        }


# ============================================================
# 元 DGTF（Meta）
# ============================================================
class MetaDGTF:
    """元 DGTF：不跑，只决定跑什么。"""

    def __init__(self, config):
        self.config = config
        self.base = BaseDGTF(config)
        self.practice = PracticeDGTF(config)
        self.research = ResearchDGTF(config)
        self.duel = DuelDGTF(config)

    def run(self, question, mode_hint="duel", mode_cfg=None,
            verbose=True, interaction_enabled=False):
        if mode_hint == "auto":
            mode_hint = self._parse_intent(question)

        print(f"\n{'=' * 64}")
        print(f"🌐 元 DGTF | 调度模式：{mode_hint}")
        print(f"{'=' * 64}")

        if mode_hint == "practice":
            result = self.practice.run(question, mode_cfg=mode_cfg, verbose=verbose)
            result["meta_mode"] = "practice"
            return result
        elif mode_hint == "research":
            result = self.research.run(question, mode_cfg=mode_cfg, verbose=verbose)
            result["meta_mode"] = "research"
            return result
        else:
            result = self.duel.run(question, mode_cfg=mode_cfg, verbose=verbose)
            result["meta_mode"] = "duel"
            return result

    def _parse_intent(self, question):
        system = """你是【元 DGTF 意图解析者】。

用户问了一个问题。你要判断 DGTF 应该以哪个模式显化：

- practice（修行）：问题偏"个人处境""该怎么办""我该怎么看"，
  或用户似乎更需要"与问题共处"而不是"得到答案"
- research（研究）：问题偏"是什么""有没有证据""能否检验"，
  用户需要明确的可验证回答
- duel（对撞，默认）：问题模糊，或两种需求都有
- 若不确定，选 duel

严格 JSON：
{"mode": "practice|research|duel", "reason": "60字内"}
"""
        try:
            raw = self.base._call(system, f"【问题】\n{question}",
                                    0.2, 500, json_mode=True,
                                    model=self.base.default_model)
        except Exception:
            return "duel"
        data = self.base._parse_json_safe(raw) or {}
        mode = str(data.get("mode", "duel")).lower()
        if mode not in ("practice", "research", "duel"):
            mode = "duel"
        logger.info("元 DGTF 判断：%s（%s）", mode, data.get("reason", ""))
        return mode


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
        "stall_similarity_threshold": 0.7,
        "decidable_min_answered": 1,
        "undecidable_min_structural_amps": 2,
        "undecidable_min_clarity": 0.6,
        "decidable_converge_coverage": 0.7,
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
        "coverage":   {"model": "", "temperature": 0.3, "max_tokens": 2200},
        "decidability": {"model": "", "temperature": 0.2, "max_tokens": 1100},
        "re_anchor":  {"model": "", "temperature": 0.4, "max_tokens": 900},
        "re_eval":    {"model": "", "temperature": 0.3, "max_tokens": 2200},
        "explain":    {"model": "", "temperature": 0.5, "max_tokens": 400},
        "render_dual": {"max_tokens": 9000},
    },
    "crystal": {
        "model": "", "json_model": "", "max_tokens": 4000, "auto_modes": [],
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
# 保存
# ============================================================
def save_result(meta_result, question, config, search_cfg, crystal=None):
    save_dir = Path(config["output"]["save_dir"])
    save_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_q = "".join(c for c in question[:20]
                     if c.isalnum() or c in "，。？ ") or "question"
    path = save_dir / f"{ts}_{safe_q}.md"

    mode = meta_result.get("meta_mode", "?")
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"# DGTF v{__version__} · 元 DGTF · {mode}\n\n")
        f.write(f"**时间**: {datetime.now().isoformat()}\n\n")
        f.write(f"**原始问题**: {question}\n\n")
        f.write(f"**显化模式**: {mode}\n\n")
        f.write(f"**搜索模式**: " +
                (f"联网（{search_cfg['provider']}）" if search_cfg["enabled"]
                 else "纯内部") + "\n\n")

        if mode == "duel":
            f.write(f"**对撞产物极性**: {meta_result.get('duel_polarity', '?')}\n\n")

        f.write("---\n\n")

        if mode == "practice":
            f.write("## 🧘 修行视图\n\n")
            f.write(meta_result.get("practice_view", "") + "\n\n")
        elif mode == "research":
            f.write("## 🔬 研究视图\n\n")
            f.write(meta_result.get("research_view", "") + "\n\n")
        else:
            f.write("## ⚔️ 对撞视图\n\n")
            f.write(meta_result.get("duel_view", "") + "\n\n")
            f.write("---\n\n")
            f.write("## 🧘 修行视图（原始）\n\n")
            f.write(meta_result.get("practice_view", "") + "\n\n")
            f.write("---\n\n")
            f.write("## 🔬 研究视图（原始）\n\n")
            f.write(meta_result.get("research_view", "") + "\n\n")

        if crystal:
            f.write("\n---\n\n## 💎 归用 · 结晶\n\n")
            if "plain" in crystal and crystal["plain"]:
                f.write("### 大白话\n\n" + crystal["plain"] + "\n\n")
            if "insight" in crystal:
                ins = crystal["insight"]
                insights = ins.get("insights", []) if isinstance(ins, dict) else []
                f.write("### 启发延伸\n\n")
                for i, item in enumerate(insights, 1):
                    f.write(f"{i}. **洞察**：{item.get('insight', '')}\n")
                    f.write(f"   - 场景：{item.get('scenario', '')}\n")
                    f.write(f"   - 提醒：{item.get('caution', '')}\n\n")

    print(f"📁 已保存: {path}")
    return path


# ============================================================
# 主入口
# ============================================================
def main():
    parser = argparse.ArgumentParser(
        description=f"DGTF 道生三阶模型 v{__version__} · 元 DGTF")
    parser.add_argument("question", nargs="*", help="问题")
    parser.add_argument("-c", "--config", default="dgtf_config.yaml")
    parser.add_argument("--auto", action="store_true", help="关闭交互")
    parser.add_argument("--quiet", action="store_true", help="关闭 verbose")
    parser.add_argument("--debug", action="store_true", help="调试日志")
    parser.add_argument("--mode", default="",
                        choices=["", "practice", "research", "duel", "auto"],
                        help="显化模式。空=交互询问；duel=默认")
    parser.add_argument("--crystal", default="",
                        choices=["", "plain", "steps", "code", "insight",
                                 "all", "none"], help="结晶模式")
    args = parser.parse_args()

    setup_logging(args.debug)

    config = json.loads(json.dumps(DEFAULT_CONFIG))
    if HAS_YAML and Path(args.config).exists():
        with open(args.config, "r", encoding="utf-8") as f:
            user_cfg = yaml.safe_load(f) or {}
        config = _deep_merge(config, user_cfg)

    if args.auto:
        config["interaction"]["enabled"] = False
    if args.quiet:
        config["output"]["verbose"] = False

    meta = MetaDGTF(config)

    if args.question:
        question = " ".join(args.question)
        mode = args.mode or "duel"
        mode_cfg = dict(config["modes"]["flow"])
        search_cfg = {"enabled": False, "provider": "", "api_key": ""}

        if config["interaction"]["enabled"]:
            search_cfg = Interaction.ask_search_mode()
            if not args.mode:
                mode = Interaction.ask_meta_mode()
            mode_cfg = Interaction.ask_mode(meta.base)

        result = meta.run(question, mode_hint=mode, mode_cfg=mode_cfg,
                            verbose=config["output"]["verbose"])

        # [P0-2] 先保存，再结晶
        all_view = (result.get("duel_view")
                    or result.get("practice_view")
                    or result.get("research_view") or "")
        save_result(result, question, config, search_cfg, crystal=None)

        if args.crystal and args.crystal != "none":
            crystal_modes = (("plain", "steps", "code", "insight")
                             if args.crystal == "all" else (args.crystal,))
            pool = result.get("pool", {"zeros": [], "ones": [], "both": [],
                                         "amp": [], "threads": [], "meta": [],
                                         "external": []})
            layers_data = result.get("layers_data", [])
            crystallizer = Crystallizer(meta.base)
            crystal = crystallizer.run(question, all_view, pool,
                                         layers_data, modes=crystal_modes)
            meta.base._print_crystal(crystal)
            # 结晶后再存一次（含结晶）
            save_result(result, question, config, search_cfg, crystal=crystal)
        return

    # 交互模式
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
            config["interaction"]["show_philosophy"] = False
            first_run = False

        try:
            mode = Interaction.ask_meta_mode()
            search_cfg = Interaction.ask_search_mode()
            mode_cfg = Interaction.ask_mode(meta.base)

            result = meta.run(q, mode_hint=mode, mode_cfg=mode_cfg,
                                verbose=config["output"]["verbose"])

            all_view = (result.get("duel_view")
                        or result.get("practice_view")
                        or result.get("research_view") or "")

            # [P0-2] 先保存
            save_result(result, q, config, search_cfg, crystal=None)

            # 再结晶
            crystal_modes = Interaction.ask_crystallize()
            if crystal_modes:
                pool = result.get("pool", {"zeros": [], "ones": [], "both": [],
                                             "amp": [], "threads": [], "meta": [],
                                             "external": []})
                layers_data = result.get("layers_data", [])
                crystallizer = Crystallizer(meta.base)
                crystal = crystallizer.run(q, all_view, pool,
                                             layers_data, modes=crystal_modes)
                meta.base._print_crystal(crystal)
                save_result(result, q, config, search_cfg, crystal=crystal)
        except Exception as e:
            logger.exception("运行失败：%s", e)
            print(f"❌ 运行失败：{e}")


if __name__ == "__main__":
    main()