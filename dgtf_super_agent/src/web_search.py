# -*- coding: utf-8 -*-
"""Super Agent 联网搜索：Bing HTML 抓取（免费、无需 key）。

实测（2026-11-17）：cn.bing.com 可访问；duckduckgo / searx 公共实例在本网络不通。

契约（对齐 autonomous.WorkspaceTools.search_fn）：
    search(query) -> (rows, status)
    rows = [{"title","url","claim","date"}, ...]
任何异常返回 ([], "error:...")，不抛。
"""
from __future__ import annotations

import html
import re
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
_ALGO = re.compile(r'<li class="b_algo".*?</li>', re.S)
_H2 = re.compile(r"<h2[^>]*>(.*?)</h2>", re.S)
_URL = re.compile(r'<a[^>]+href="(https?://[^"]+)"', re.I)
_SNIP = re.compile(r'<p[^>]*>(.*?)</p>', re.S)
_TAG = re.compile(r"<[^>]+>")


def _clean(s: str) -> str:
    return html.unescape(_TAG.sub("", s or "")).strip()


def search(query: str, max_results: int = 5, timeout: float = 12.0):
    """Bing 搜索。返回 (rows, status)。"""
    q = str(query or "").strip()
    if not q:
        return [], "empty_query"
    try:
        url = "https://cn.bing.com/search?q=" + urllib.parse.quote(q) + \
              "&count=%d" % max(1, min(20, int(max_results or 5)))
        req = urllib.request.Request(url, headers={"User-Agent": UA,
                                                   "Accept-Language": "zh-CN,zh;q=0.9"})
        raw = urllib.request.urlopen(req, timeout=timeout).read()
        page = raw.decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        return [], "error:%s" % type(exc).__name__

    rows = []
    for block in _ALGO.findall(page):
        m2 = _H2.search(block)
        if not m2:
            continue
        title = _clean(m2.group(1))
        mu = _URL.search(block)
        link = mu.group(1) if mu else ""
        ms = _SNIP.search(block)
        claim = _clean(ms.group(1)) if ms else ""
        if not title:
            continue
        rows.append({"title": title[:200], "url": link[:400],
                     "claim": claim[:1200], "date": ""})
        if len(rows) >= max_results:
            break
    return rows, ("ok" if rows else "no_result")


if __name__ == "__main__":
    import json
    import sys
    rows, st = search(sys.argv[1] if len(sys.argv) > 1 else "Meta-DGTF 道生三阶模型")
    print("status=%s n=%d" % (st, len(rows)))
    print(json.dumps(rows[:3], ensure_ascii=False, indent=1)[:800])
