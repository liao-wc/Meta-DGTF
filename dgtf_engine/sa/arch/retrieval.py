# -*- coding: utf-8 -*-
"""Retrieval + workspace evidence extracted from old route_kernel/agent_console.

This is L5/L6 input material, not an answer generator:
- layer retrieval: local knowledge / optional HTTP refresh / web search fallback
- workspace context: top-level files + README/PROJECT_LAYOUT excerpts
- grounding predicates: workspace task / answer-grounded
"""
from __future__ import annotations

import os
import re
import time
from pathlib import Path

RETRIEVAL_CUES = ("最新", "检索", "搜索", "资料", "研究", "新闻", "官网",
                  "论文", "爬取", "联网", "外部", "参考", "来源", "查一下",
                  "查找")
WORKSPACE_CUES = ("项目", "工作区", "README", "代码", "架构", "目录", "文件",
                  "分析", "总结", "仓库", "模块", "实现", "入口")
GROUNDED_MARKERS = ("Meta-DGTF", "DGTF", "Super Agent", "README", "dgtf_app",
                    "引擎", "V2.", "工作台", "推理")
_CACHE = {}


def _cache_get(key, ttl_s):
    rec = _CACHE.get(key)
    if not rec:
        return None
    ts, val = rec
    if time.time() - ts > float(ttl_s or 0):
        _CACHE.pop(key, None)
        return None
    return val


def _cache_put(key, val, ttl_s):
    if float(ttl_s or 0) <= 0:
        return
    if len(_CACHE) > 128:
        for k in list(_CACHE)[:32]:
            _CACHE.pop(k, None)
    _CACHE[key] = (time.time(), val)


def is_workspace_task(task: str) -> bool:
    q = str(task or "")
    return any(k in q for k in (
        "工作区", "文件", "目录", "项目", "仓库", "README", "CHANGELOG",
        "列出", "检查", "扫描", "整理", "目录结构", "顶层文件"))


def answer_grounded(answer: str) -> bool:
    text = str(answer or "")
    return bool(text.strip()) and any(k in text for k in GROUNDED_MARKERS)


def workspace_context(task: str, root=".", max_chars: int = 9000) -> str:
    """Small read-only workspace evidence; never executes tools."""
    q = str(task or "")
    if not any(k in q for k in WORKSPACE_CUES):
        return ""
    base = Path(root or ".")
    parts = []
    try:
        top = sorted([p.name + ("/" if p.is_dir() else "")
                      for p in base.iterdir()
                      if not p.name.startswith(".") and p.name not in (
                          "archive", "outputs", "runs", "dgtf_memory")])[:60]
        if top:
            parts.append("工作区顶层：" + "、".join(top))
    except Exception:
        pass
    try:
        readme = base / "README.md"
        if readme.is_file():
            txt = readme.read_text(encoding="utf-8", errors="replace")
            parts.append("README 摘录：\n" + txt[:5000])
    except Exception:
        pass
    try:
        layout = base / "PROJECT_LAYOUT.md"
        if layout.is_file():
            txt = layout.read_text(encoding="utf-8", errors="replace")
            parts.append("项目布局摘录：\n" + txt[:2200])
    except Exception:
        pass
    return "\n\n".join(parts)[:max(200, int(max_chars or 9000))]


def _local_knowledge(query: str, limit: int = 3) -> list:
    try:
        from dgtf_engine.sa.v2_port.agent_bridge import read_knowledge
        from dgtf_engine.sa.knowledge_governance import govern as _govern_knowledge
        rows = _govern_knowledge(read_knowledge(limit=300), limit=300)
    except Exception:
        # 治理层不可用时退回原检索口径，绝不因辅助层打断主链路。
        try:
            from dgtf_engine.sa.v2_port.agent_bridge import read_knowledge as _rk
            rows = _rk(limit=300)
        except Exception:
            return []
    terms = [x for x in re.split(r"\s+", str(query or "").lower()) if len(x) >= 2]
    out = []
    for it in rows or []:
        blob = (str(it.get("title") or "") + " "
                + str(it.get("claim") or it.get("summary") or "") + " "
                + str(it.get("content") or "")).lower()
        if any(t[:24] in blob for t in terms):
            out.append(dict(it))
        if len(out) >= max(1, int(limit or 3)):
            break
    return out


def _lodedb_bridge(query: str, limit: int = 3) -> list:
    """LodeDB sidecar 客户端（App 的 stdlib 进程没有 torch/lodedb 时用）。

    只接受 gpu_ok=True 的结果；sidecar 503 / 不可达一律返回空，绝不拿 CPU
    结果冒充 GPU 语义。返回形状与 _lodedb_knowledge 一致。
    """
    import json
    import os
    import urllib.request
    url = str(os.getenv("DGTF_HYBRID_RETRIEVAL_URL",
                        "http://127.0.0.1:8774")).rstrip("/")
    payload = json.dumps({"query": str(query or "")[:500],
                          "k": max(1, int(limit or 3))}).encode("utf-8")
    try:
        req = urllib.request.Request(url + "/search", data=payload,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.loads(r.read().decode("utf-8", "replace") or "{}")
        if not data.get("ok") or not data.get("gpu_ok"):
            return []
        out = []
        for h in data.get("hits") or []:
            text = str(h.get("text") or "").strip()
            if not text:
                continue
            out.append({"title": "LodeDB", "claim": text[:600],
                        "content": text[:600], "score": h.get("score"),
                        "source": "lodedb_bridge"})
        return out
    except Exception:
        return []


def _lodedb_knowledge(query: str, limit: int = 3) -> list:
    """hybrid 链路的 GPU 嵌入检索（LodeDB）。

    ★ 只在 DGTF_LOCAL_CHAIN=hybrid 时启用；嵌入设备不是 cuda 就直接返回空，
      绝不静默用 CPU 结果冒充（链接部署里最容易失败的环节）。
    返回形状与 _local_knowledge 一致，调用方无需改动。

    两种入口：
      - 进程内有 lodedb/torch（LLM 环境）⇒ 直接查；
      - App 的 stdlib 进程 ⇒ 走 127.0.0.1:8774 sidecar（_lodedb_bridge）。
    """
    import os
    if str(os.getenv("DGTF_LOCAL_CHAIN", "legacy")).strip().lower() != "hybrid":
        return []
    if str(os.getenv("DGTF_HYBRID_RETRIEVAL_REMOTE", "0")).strip().lower() \
            not in ("0", "false", "off", "no", ""):
        return _lodedb_bridge(query, limit)
    try:
        # ★ 不 import dgtf_app：架构内核顶层禁止依赖 App（判据红线）。
        #   这里只读环境变量与 lodedb，路径规则与 hybrid_chain.kb_path() 保持一致。
        from lodedb import LodeDB
        kb = Path(os.getenv("DGTF_HYBRID_LODEDb_PATH", "dgtf_memory/hybrid_knowledge"))
        if not kb.is_absolute():
            kb = Path(__file__).resolve().parents[3] / kb
        out = []
        with LodeDB(str(kb), model="minilm") as db:
            if db.embedding_resolution.effective_device != "cuda":
                return _lodedb_bridge(query, limit)  # 本进程不是 GPU ⇒ 交给 sidecar
            # ★ search 只返回 (score, id, metadata)，**不含原文**；
            #   必须用 db.get(id) 取回内容，且要在 with 块内。
            for h in db.search(str(query or "")[:500], k=max(1, int(limit or 3))) or []:
                try:
                    doc = db.get(getattr(h, "id", "")) or ""
                except Exception:
                    doc = ""
                doc = str(doc).strip()
                if not doc:
                    continue  # 空内容不算证据
                out.append({"title": "LodeDB", "claim": doc[:600],
                            "content": doc[:600],
                            "score": getattr(h, "score", None),
                            "source": "lodedb"})
        return out
    except Exception:
        return _lodedb_bridge(query, limit)


def _refresh_http(query: str, limit: int = 3) -> list:
    try:
        from dgtf_engine.sa.v2_port.agent_bridge import refresh_knowledge_http
        res = refresh_knowledge_http([str(query or "")[:500]], return_stats=True,
                                     limit=max(1, int(limit or 3)))
        return list((res or {}).get("items") or [])
    except Exception:
        return []


def layer_retrieval(task: str, mode: str = "auto", root=".", limit: int = 3,
                    ttl_hours: float = 24) -> dict:
    """Return {items, mode, query, source}; never raises."""
    q = str(task or "").strip()
    mode = str(mode or "auto").lower()
    if mode == "off" or not q:
        return {"items": [], "mode": mode, "query": q, "source": "off"}
    if mode == "auto" and not any(k in q for k in RETRIEVAL_CUES):
        return {"items": [], "mode": mode, "query": q, "source": "no_cue"}
    ttl_s = max(1.0, float(ttl_hours or 24)) * 3600.0
    key = (str(root), mode, q[:800], int(limit or 3))
    hit = _cache_get(key, ttl_s)
    if hit is not None:
        return dict(hit)
    items, source = [], "local"
    # ★ hybrid 模式优先走 LodeDB(cuda 嵌入)；legacy 下 _lodedb_knowledge 立即返回 []
    items = _lodedb_knowledge(q, limit)
    if items:
        source = "lodedb"
    if not items and mode in ("auto", "web"):
        items = _refresh_http(q, limit)
        source = "http" if items else "local"
    if not items:
        items = _local_knowledge(q, limit)
    if not items and mode == "web":
        try:
            from dgtf_engine.sa import web_search
            rows, _st = web_search.search(q, max_results=max(1, int(limit or 3)))
            items = list(rows or [])
            source = "web"
        except Exception:
            items = []
    out = {"items": items[:max(1, int(limit or 3))], "mode": mode,
           "query": q, "source": source}
    _cache_put(key, out, ttl_s)
    return out


def clear_cache() -> None:
    _CACHE.clear()
