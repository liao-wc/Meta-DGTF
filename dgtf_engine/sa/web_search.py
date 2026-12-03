# -*- coding: utf-8 -*-
"""Super Agent 联网与爬取：DeepSeek 官方 Search / Fetch API。

官方文档 https://api-docs.deepseek.com/zh-cn/guides/search
    POST https://api.deepseek.com/v1/tools/search   {query,count,need_content,...}
    POST https://api.deepseek.com/v1/tools/fetch    {url}
鉴权与模型同 key（Bearer）；计费 ¥5/1000 次成功请求；QPS search=100 / fetch=25。

对外契约保持不变（对齐 autonomous.WorkspaceTools.search_fn）：
    search(query) -> (rows, status)
    rows = [{"title","url","claim","date"}, ...]
    fetch(url)    -> (text, status)   # text 为 Markdown 正文

任何异常返回 ([], "error:...") / ("", "error:...")，不抛。
"""
from __future__ import annotations

import json
from pathlib import Path
import os
import urllib.request

BASE = "https://api.deepseek.com"
TIMEOUT = 20.0
# 与 llm.OpenAICompatibleClient._key() 同一条回退链，避免 key 配置分裂
_KEY_ENVS = ("Super_Agent_API_KEY", "Super-Agent_API_KEY", "DGTF_API_KEY",
             "DEEPSEEK_API_KEY", "OPENAI_API_KEY")


def _key() -> str:
    """取 DeepSeek key：环境变量 → 项目 .env → llm_credentials。

    直跑本文件时 sys.path 不含项目根，import dgtf_app 会失败，
    所以这里自带 .env 兜底，保证任何入口都能取到 key。
    """
    for n in _KEY_ENVS:
        v = os.getenv(n, "").strip()
        if v:
            return v
    try:
        from dgtf_app import llm_credentials as _lc
        v = str(_lc.api_key() or "").strip()
        if v:
            return v
    except Exception:
        pass
    # 自带 .env 兜底（不依赖 sys.path）
    try:
        env_path = Path(__file__).resolve().parents[2] / ".env"
        for line in env_path.read_text(encoding="utf-8",
                                       errors="replace").splitlines():
            s = line.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            if k.strip() in _KEY_ENVS:
                v = v.strip().strip('"').strip("'")
                if v:
                    return v
    except Exception:
        pass
    return ""


def _post(path: str, body: dict, timeout: float = TIMEOUT):
    key = _key()
    if not key:
        return None, "error:no_api_key"
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": "Bearer " + key,
                 "Content-Type": "application/json"},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", "replace")), ""
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", "replace")[:200]
        except Exception:
            pass
        # 402=余额不足 403=安全策略 404=抓不到 429=限速 5xx=服务端
        return None, "error:http_%d%s" % (exc.code, ("_" + detail) if detail else "")
    except Exception as exc:  # noqa: BLE001
        return None, "error:%s" % type(exc).__name__


def search(query: str, max_results: int = 5, need_content: bool = False,
           ori_question: str = "", timeout: float = TIMEOUT):
    """DeepSeek 官方搜索。返回 (rows, status)。"""
    q = str(query or "").strip()
    if not q:
        return [], "empty_query"
    body = {"query": q[:128],
            "count": max(1, min(50, int(max_results or 5))),
            "need_content": bool(need_content)}
    if ori_question:
        body["ori_question"] = str(ori_question)[:128]
    data, err = _post("/v1/tools/search", body, timeout=timeout)
    if err:
        return [], err
    rows = []
    for r in (data or {}).get("results") or []:
        if not isinstance(r, dict):
            continue
        title = str(r.get("title") or "").strip()
        url = str(r.get("url") or "").strip()
        if not title or not url:      # 空标题/空链接对上层无用，直接丢
            continue
        rows.append({
            "title": title[:200],
            "url": url[:400],
            # summary 600-800 字给模型读；没有则退 snippet
            "claim": str(r.get("summary") or r.get("snippet") or "")[:1200],
            "date": str(r.get("date") or ""),
            # 官方富信息：权威度/排序分/站点名（供上层做可信度门控）
            "authority": r.get("authority"),
            "rerank_score": r.get("rerank_score"),
            "site_name": r.get("site_name"),
        })
    return rows, ("ok" if rows else "no_result")


def fetch(url: str, timeout: float = TIMEOUT):
    """DeepSeek 官方抓取（返回 Markdown 正文）。返回 (text, status)。"""
    u = str(url or "").strip()
    if not u.lower().startswith(("http://", "https://")):
        return "", "error:not_http"
    data, err = _post("/v1/tools/fetch", {"url": u[:8192]}, timeout=timeout)
    if err:
        return "", err
    title = str((data or {}).get("title") or "")
    content = str((data or {}).get("content") or "")
    if not content:
        return "", "error:empty_content"
    return (("# " + title + "\n\n" if title else "") + content), "ok"


if __name__ == "__main__":
    import sys
    q = sys.argv[1] if len(sys.argv) > 1 else "DeepSeek 官方搜索 API"
    rows, st = search(q, max_results=3)
    print("search status=%s n=%d" % (st, len(rows)))
    for r in rows:
        print("  -", r["title"][:70], "| 权威", r.get("authority"))
    if rows:
        txt, fs = fetch(rows[0]["url"])
        print("fetch status=%s chars=%d" % (fs, len(txt)))
        print("  头:", txt[:120].replace("\n", " "))
