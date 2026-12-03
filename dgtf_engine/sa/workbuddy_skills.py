# -*- coding: utf-8 -*-
"""WorkBuddy 本机技能 → 执行面可注册工具（只读盘点 + 受控调用）。

统一 tool spec（name/description/inputSchema），审计走 governance_log +
logger；发布/云服务类只登记、不自动执行（requires_user_confirm=True）。
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

TOOLS = [
    {"name": "wb_browser", "description": "本机浏览器打开/读取网页证据（browser-use）",
     "kind": "read", "requires_user_confirm": False,
     "inputSchema": {"type": "object", "properties": {"url": {"type": "string"}},
                     "required": ["url"], "additionalProperties": False}},
    {"name": "wb_markitdown", "description": "本地文档转 Markdown（markitdown）",
     "kind": "read", "requires_user_confirm": False,
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}},
                     "required": ["path"], "additionalProperties": False}},
    {"name": "wb_office", "description": "Office/WPS 文档读取（docx/pptx/sheetagent）",
     "kind": "read", "requires_user_confirm": False,
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}},
                     "required": ["path"], "additionalProperties": False}},
    {"name": "wb_pdf", "description": "PDF 文本与表格抽取（workbuddy-pdf）",
     "kind": "read", "requires_user_confirm": False,
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}},
                     "required": ["path"], "additionalProperties": False}},
    {"name": "wb_export_docx", "description": "导出 Word 产物（同源渲染）",
     "kind": "export", "requires_user_confirm": False,
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}},
                     "required": ["path"], "additionalProperties": False}},
    {"name": "wb_export_xmind", "description": "导出思维导图产物（同源渲染）",
     "kind": "export", "requires_user_confirm": False,
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}},
                     "required": ["path"], "additionalProperties": False}},
    {"name": "wb_library", "description": "知识库沉淀/检索（library）",
     "kind": "read", "requires_user_confirm": False,
     "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}},
                     "required": ["query"], "additionalProperties": False}},
    {"name": "sa_memory_search", "description": "SA 持久记忆检索：按关键词查失败→修复经验与 DNT/引擎读数",
     "kind": "read", "requires_user_confirm": False,
     "inputSchema": {"type": "object", "properties": {"query": {"type": "string"},
                                                     "n": {"type": "integer"}},
                     "required": ["query"], "additionalProperties": False}},
    {"name": "sa_quick_answer", "description": "SA 短答案快车道：算术确定性直答 / 本地 4B 短问答",
     "kind": "read", "requires_user_confirm": False,
     "inputSchema": {"type": "object", "properties": {"question": {"type": "string"}},
                     "required": ["question"], "additionalProperties": False}},
    {"name": "wb_publish", "description": "发布为在线链接（需用户明确授权）",
     "kind": "publish", "requires_user_confirm": True,
     "inputSchema": {"type": "object", "properties": {"project": {"type": "string"}},
                     "required": ["project"], "additionalProperties": False}},
    {"name": "wb_cloud_service", "description": "云服务接入（需用户明确授权）",
     "kind": "publish", "requires_user_confirm": True,
     "inputSchema": {"type": "object", "properties": {"scope": {"type": "string"}},
                     "required": ["scope"], "additionalProperties": False}},
]


def openai_tools() -> list:
    """转成 OpenAI function schema（SA / microAgents 统一工具面）。"""
    out = []
    for t in TOOLS:
        schema = t.get("inputSchema") or {"type": "object", "properties": {}}
        out.append({"type": "function", "function": {
            "name": t["name"], "description": t["description"],
            "parameters": schema}})
    return out


def _roots() -> list:
    roots = [ROOT]
    extra = os.getenv("DGTF_WB_READ_ROOTS", "")
    for p in str(extra).split(os.pathsep):
        if str(p).strip():
            roots.append(Path(str(p).strip()))
    return roots


def _safe_path(raw) -> Path | None:
    p = Path(str(raw or "")).expanduser()
    if not p.is_absolute():
        p = ROOT / p
    try:
        p = p.resolve()
    except OSError:
        return None
    for root in _roots():
        try:
            root = root.resolve()
        except OSError:
            continue
        if p == root or root in p.parents:
            return p
    return None


def _cap(text: str, limit: int = 20000) -> str:
    text = str(text or "")
    return text if len(text) <= limit else text[:limit] + "\n…[truncated]"


def _text_file(p: Path) -> dict:
    return {"ok": True, "path": str(p), "chars": p.stat().st_size,
            "text": _cap(p.read_text(encoding="utf-8", errors="replace"))}


def _docx(p: Path) -> dict:
    from docx import Document
    doc = Document(str(p))
    parts = [x.text for x in doc.paragraphs if str(x.text).strip()]
    for table in doc.tables:
        for row in table.rows:
            parts.append("\t".join(str(c.text) for c in row.cells))
    return _text_file_result(p, "\n".join(parts))


def _xlsx(p: Path) -> dict:
    import openpyxl
    wb = openpyxl.load_workbook(str(p), read_only=True, data_only=True)
    parts = []
    for ws in wb.worksheets:
        parts.append("## " + str(ws.title))
        for row in ws.iter_rows(values_only=True):
            vals = ["" if v is None else str(v) for v in row]
            if any(v.strip() for v in vals):
                parts.append("\t".join(vals))
    try:
        wb.close()
    except Exception:
        pass
    return _text_file_result(p, "\n".join(parts))


def _pptx(p: Path) -> dict:
    from pptx import Presentation
    prs = Presentation(str(p))
    parts = []
    for i, slide in enumerate(prs.slides, 1):
        parts.append("## slide %d" % i)
        for shape in slide.shapes:
            if getattr(shape, "has_text_frame", False):
                txt = str(shape.text or "").strip()
                if txt:
                    parts.append(txt)
    return _text_file_result(p, "\n".join(parts))


def _pdf(p: Path) -> dict:
    from pypdf import PdfReader
    reader = PdfReader(str(p))
    parts = []
    for i, page in enumerate(reader.pages[:30], 1):
        parts.append("## page %d" % i)
        parts.append(page.extract_text() or "")
    return _text_file_result(p, "\n".join(parts))


def _text_file_result(p: Path, text: str) -> dict:
    return {"ok": True, "path": str(p), "text": _cap(text),
            "chars": len(text)}


def _office(p: Path) -> dict:
    suf = p.suffix.lower()
    if suf == ".docx":
        return _docx(p)
    if suf in (".xlsx", ".xlsm"):
        return _xlsx(p)
    if suf == ".pptx":
        return _pptx(p)
    if suf in (".md", ".txt", ".json", ".yaml", ".yml", ".csv", ".log",
               ".py", ".html", ".htm"):
        return _text_file(p)
    return {"ok": False, "error": "unsupported_office_type", "suffix": suf}


def _markitdown(p: Path) -> dict:
    try:
        from markitdown import MarkItDown
        res = MarkItDown().convert(str(p))
        return _text_file_result(p, str(getattr(res, "text_content", "") or ""))
    except Exception:
        exe = shutil.which("markitdown")
        if not exe:
            return {"ok": False, "error": "markitdown_unavailable"}
        proc = subprocess.run([exe, str(p)], capture_output=True, text=True,
                              timeout=120, encoding="utf-8", errors="replace")
        if proc.returncode != 0:
            return {"ok": False, "error": "markitdown_failed",
                    "stderr": proc.stderr[-400:]}
        return _text_file_result(p, proc.stdout)


def _browser(url: str) -> dict:
    if not _flag("DGTF_WB_BROWSER"):
        return {"ok": False, "error": "browser_disabled",
                "hint": "DGTF_WB_BROWSER=1 才开本机浏览器读取"}
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        return {"ok": False, "error": "playwright_unavailable"}
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(str(url), timeout=20000, wait_until="domcontentloaded")
            text = page.inner_text("body")
            title = page.title()
            browser.close()
        return {"ok": True, "url": str(url), "title": title,
                "text": _cap(text)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:200]}


def _library(query: str) -> dict:
    kb = Path(os.getenv("DGTF_HYBRID_LODEDb_PATH",
                        str(ROOT / "dgtf_memory" / "hybrid_knowledge")))
    if not kb.is_absolute():
        kb = ROOT / kb
    if not kb.exists():
        return {"ok": False, "error": "library_not_initialized",
                "path": str(kb)}
    try:
        from lodedb import LodeDB
        with LodeDB(str(kb), model="minilm") as db:
            dev = str(db.embedding_resolution.effective_device)
            hits = db.search(str(query), k=5)
            rows = [{"id": h.id, "score": getattr(h, "score", None),
                     "text": str(db.get(h.id) or "")[:500]} for h in hits]
        return {"ok": True, "query": str(query), "hits": rows,
                "device": dev}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:200]}


def _flag(name: str) -> bool:
    v = str(os.getenv(name, "0")).strip().lower()
    return v not in ("0", "false", "off", "no", "")


def execute(name: str, **kwargs) -> dict:
    """受控执行只读技能；发布/云服务永远拒执行，导出类明确 registered_only。"""
    tool = next((t for t in TOOLS if t["name"] == name), None)
    if tool is None:
        _audit(name, False, "unknown_tool")
        return {"ok": False, "error": "unknown_tool", "tool": name}
    if tool.get("requires_user_confirm"):
        _audit(name, False, "requires_user_confirm")
        return {"ok": False, "error": "requires_user_confirm",
                "tool": name, "status": "registered_only"}
    try:
        if name == "wb_office":
            p = _safe_path(kwargs.get("path"))
            if p is None:
                out = {"ok": False, "error": "path_outside_workspace"}
            elif not p.is_file():
                out = {"ok": False, "error": "file_not_found"}
            else:
                out = _office(p)
        elif name == "wb_pdf":
            p = _safe_path(kwargs.get("path"))
            if p is None:
                out = {"ok": False, "error": "path_outside_workspace"}
            elif not p.is_file():
                out = {"ok": False, "error": "file_not_found"}
            else:
                out = _pdf(p)
        elif name == "wb_markitdown":
            p = _safe_path(kwargs.get("path"))
            if p is None:
                out = {"ok": False, "error": "path_outside_workspace"}
            elif not p.is_file():
                out = {"ok": False, "error": "file_not_found"}
            else:
                out = _markitdown(p)
        elif name == "wb_browser":
            url = str(kwargs.get("url") or "")
            if not url.lower().startswith(("http://", "https://")):
                out = {"ok": False, "error": "url_required"}
            else:
                out = _browser(url)
        elif name == "wb_library":
            out = _library(str(kwargs.get("query") or ""))
        elif name == "sa_quick_answer":
            out = _quick_answer(str(kwargs.get("question") or ""))
        elif name == "sa_memory_search":
            out = _memory_search(str(kwargs.get("query") or ""),
                                 int(kwargs.get("n") or 10))
        else:
            out = {"ok": False, "error": "registered_only",
                   "status": "registered_only",
                   "note": "导出类需同源渲染器；本登记器不伪造产物"}
    except Exception as exc:  # noqa: BLE001
        out = {"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:200]}
    _audit(name, bool(out.get("ok")), str(out.get("error") or out.get("status")
                                          or "ok"))
    return out


def _quick_answer(question: str) -> dict:
    """调用 App 的 /api/quick/answer，让 SA 快速问答走本机控制面。"""
    import ssl as _ssl
    import urllib.request as _u
    q = str(question or "").strip()
    if not q:
        return {"ok": False, "error": "empty_question"}
    try:
        tok = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
    except Exception:
        tok = ""
    try:
        req = _u.Request("https://127.0.0.1:8765/api/quick/answer?t=" + tok,
                         data=json.dumps({"question": q}).encode(),
                         headers={"Content-Type": "application/json"}, method="POST")
        with _u.urlopen(req, context=_ssl._create_unverified_context(), timeout=60) as r:
            return json.loads(r.read().decode())
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:200]}


def _memory_search(query: str, n: int = 10) -> dict:
    import ssl as _ssl
    import urllib.parse as _up
    import urllib.request as _u
    q = str(query or "").strip()
    if not q:
        return {"ok": False, "error": "empty_query"}
    try:
        tok = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
    except Exception:
        tok = ""
    url = ("https://127.0.0.1:8765/api/autonomy/memory/search?q="
           + _up.quote(q) + "&n=" + str(max(1, min(50, int(n or 10))))
           + "&t=" + tok)
    try:
        with _u.urlopen(url, context=_ssl._create_unverified_context(), timeout=20) as r:
            return json.loads(r.read().decode())
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:200]}


def _module_ok(name: str) -> bool:
    try:
        return bool(importlib.util.find_spec(name))
    except Exception:
        return False


def available() -> dict:
    probes = {
        "wb_browser": _module_ok("playwright") or bool(shutil.which("msedge")),
        "wb_markitdown": _module_ok("markitdown") or bool(shutil.which("markitdown")),
        "wb_office": _module_ok("docx") or _module_ok("pptx") or _module_ok("openpyxl"),
        "wb_pdf": _module_ok("pypdf"),
        "wb_export_docx": _module_ok("docx"),
        "wb_export_xmind": bool(shutil.which("xmind")),
        "wb_library": True,
        "sa_quick_answer": True,
        "sa_memory_search": True,
        "wb_publish": True,
        "wb_cloud_service": True,
    }
    return {t["name"]: bool(probes.get(t["name"])) for t in TOOLS}


def _audit(name: str, ok: bool, detail: str) -> None:
    try:
        import sys
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from dgtf_app.governance_log import record
        override = os.environ.get("DGTF_WB_AUDIT_PATH")
        record(session_id="workbuddy_skill_call",
               task=json.dumps({"tool": name, "ok": ok,
                                "detail": detail[:200]}, ensure_ascii=False),
               meta={"governance": "workbuddy_skill_call",
                     "route": "workbuddy_skills"},
               path=override or None)
    except Exception:
        pass
    try:
        import logging
        logging.getLogger("dgtf.workbuddy_skills").info(
            "tool=%s ok=%s detail=%s", name, ok, detail[:200])
    except Exception:
        pass


def call(name: str, **kwargs) -> dict:
    """受控调用：publish 类一律拒绝自动执行；read/export 只登记可用性。"""
    tool = next((t for t in TOOLS if t["name"] == name), None)
    if tool is None:
        _audit(name, False, "unknown_tool")
        return {"ok": False, "error": "unknown_tool"}
    if tool.get("requires_user_confirm"):
        _audit(name, False, "requires_user_confirm")
        return {"ok": False, "error": "requires_user_confirm",
                "tool": name, "status": "registered_only"}
    avail = available().get(name, False)
    out = {"ok": True, "tool": name, "available": avail,
           "status": "ready" if avail else "unavailable",
           "note": "实际执行需由对应 Skill 完成；本登记器只做发现与审计"}
    _audit(name, True, out["status"])
    return out


def status() -> dict:
    return {"ok": True, "tools": TOOLS, "available": available(),
            "publish_registered_only": [
                t["name"] for t in TOOLS if t.get("requires_user_confirm")]}