# -*- coding: utf-8 -*-
"""Meta-DGTF SA MCP server (stdio JSON-RPC).

Exposes SA's own read-only capabilities as MCP tools so other agents and
clients can ask SA what it knows, how it is running, and whether a Douyin
video passes the publish gate.

Run:  python -m dgtf_super_agent.src.sa_mcp_server
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Runtime freshness: compare this process's boot time with the source mtime so
# clients can detect a healthy-but-stale MCP server that needs a restart.
_BOOT_TS = time.time()
try:
    _SOURCE_MTIME = Path(__file__).stat().st_mtime
except Exception:  # noqa: BLE001
    _SOURCE_MTIME = _BOOT_TS


def _runtime_freshness() -> dict:
    fresh = _SOURCE_MTIME <= _BOOT_TS + 1.0
    return {"boot_ts": round(_BOOT_TS, 3),
            "source_mtime": round(_SOURCE_MTIME, 3),
            "stale": (not fresh),
            "hint": ("restart DSH/MCP to load newer source" if not fresh
                     else "current")}


def _browser_timeout(fn, args: dict, seconds: float = 20.0) -> dict:
    """Run a browser tool with a hard response timeout."""
    import concurrent.futures as _cf
    ex = _cf.ThreadPoolExecutor(max_workers=1)
    try:
        fut = ex.submit(fn, args)
        return fut.result(timeout=float(seconds))
    except _cf.TimeoutError:
        return {"ok": False, "error": "tool_timeout",
                "hint": "浏览器 MCP 会话无响应；可重启 Edge/browser MCP 后重试"}
    finally:
        ex.shutdown(wait=False, cancel_futures=True)


def _safe_path(raw: str) -> Path:
    p = Path(str(raw or "")).expanduser()
    if not p.is_absolute():
        p = ROOT / p
    p = p.resolve()
    if p != ROOT and ROOT not in p.parents:
        raise ValueError("path_outside_workspace")
    return p

TOOLS = [
    {"name": "sa_status", "description": "SA online / autonomy / autopilot / feedback status",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "sa_facts", "description": "Read SA long-term facts (facts.json)",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "sa_skills", "description": "List SA skills and statuses",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "sa_persona", "description": "Read the Douyin persona / content rules",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "sa_quality_gate", "description": "Run Douyin pre-publish quality gate on a local video",
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}},
                     "required": ["path"], "additionalProperties": False}},
    {"name": "sa_douyin_status", "description": "Read the current Douyin creator tab via Browser MCP",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "sa_trust", "description": "Read local trust / permission status",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "sa_browser_dom", "description": "Read visible DOM of the claimed creator-center tab",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "sa_browser_click", "description": "Click a visible-DOM node_id in the claimed creator tab",
     "inputSchema": {"type": "object", "properties": {"node_id": {"type": "string"}},
                     "required": ["node_id"], "additionalProperties": False}},
    {"name": "sa_browser_click_text", "description": "Click visible text in creator tab in one MCP session",
     "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}},
                     "required": ["text"], "additionalProperties": False}},
    {"name": "sa_browser_type", "description": "Insert text into the focused DOM element",
     "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}},
                     "required": ["text"], "additionalProperties": False}},
    {"name": "sa_browser_goto", "description": "Open a URL in the real browser via Browser MCP",
     "inputSchema": {"type": "object", "properties": {"url": {"type": "string"}},
                     "required": ["url"], "additionalProperties": False}},
    {"name": "sa_browser_page", "description": "Read DOM of the current real browser page",
     "inputSchema": {"type": "object", "properties": {},
                     "additionalProperties": False}},
    {"name": "sa_browser_page_click", "description": "Click a node_id on the current real browser page",
     "inputSchema": {"type": "object", "properties": {"node_id": {"type": "string"}},
                     "required": ["node_id"], "additionalProperties": False}},
    {"name": "sa_browser_page_type", "description": "Type into the focused element on the real browser page",
     "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}},
                     "required": ["text"], "additionalProperties": False}},
    {"name": "sa_browser_page_keypress", "description": "Send keys to the current real browser page (e.g. Enter)",
     "inputSchema": {"type": "object", "properties": {
         "keys": {"oneOf": [{"type": "string"},
                             {"type": "array", "items": {"type": "string"}}]}},
         "required": ["keys"], "additionalProperties": False}},
    {"name": "sa_browser_url", "description": "Read the current real browser tab URL",
     "inputSchema": {"type": "object", "properties": {},
                     "additionalProperties": False}},
    {"name": "sa_browser_tabs", "description": "List real browser tabs via Browser MCP",
     "inputSchema": {"type": "object", "properties": {},
                     "additionalProperties": False}},
    {"name": "sa_browser_new_tab", "description": "Open a new real browser tab and focus it",
     "inputSchema": {"type": "object", "properties": {"url": {"type": "string"}},
                     "required": ["url"], "additionalProperties": False}},
    {"name": "sa_browser_close_tab", "description": "Close a real browser tab by tab_id",
     "inputSchema": {"type": "object", "properties": {"tab_id": {"type": "integer"}},
                     "required": ["tab_id"], "additionalProperties": False}},
    {"name": "sa_browser_screenshot", "description": "Save a PNG screenshot of the current real browser tab",
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}},
                     "required": ["path"], "additionalProperties": False}},
    {"name": "sa_remember", "description": "Write facts into SA long-term memory",
     "inputSchema": {"type": "object", "properties": {
         "domain": {"type": "string"},
         "facts": {"type": "object"},
         "evidence": {"type": "array", "items": {"type": "string"}}},
         "required": ["domain", "facts"], "additionalProperties": False}},
    {"name": "sa_journal", "description": "Read SA self-kernel journal entries",
     "inputSchema": {"type": "object", "properties": {"limit": {"type": "integer"}},
                     "additionalProperties": False}},
    {"name": "sa_capability_audit", "description": "Run SA capability audit (35 checks)",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "sa_next_actions", "description": "Read SA prioritized next actions",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "sa_self_cycle", "description": "Run one SA self-iteration cycle (audit -> plan -> remember)",
     "inputSchema": {"type": "object", "properties": {"light": {"type": "boolean"}},
                     "additionalProperties": False}},
    {"name": "sa_outcomes", "description": "Read business outcomes (published/pending/gate), not capability score",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "sa_self_narrative", "description": "Read SA grounded self-model/narrative",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "sa_file_read", "description": "Read a workspace text file",
     "inputSchema": {"type": "object", "properties": {
         "path": {"type": "string"}, "max_chars": {"type": "integer"}},
         "required": ["path"], "additionalProperties": False}},
    {"name": "sa_file_write", "description": "Write/append a workspace text file",
     "inputSchema": {"type": "object", "properties": {
         "path": {"type": "string"}, "content": {"type": "string"},
         "append": {"type": "boolean"}},
         "required": ["path", "content"], "additionalProperties": False}},
    {"name": "sa_memory_search", "description": "Search SA long-term facts/plan/journal",
     "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}},
                     "required": ["query"], "additionalProperties": False}},
    {"name": "sa_memory_health", "description": "Inspect memory duplicates/missing evidence/domains",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "sa_memory_graph", "description": "Build/read SA memory graph (domains/facts/evidence)",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "sa_douyin_open", "description": "Ensure Douyin creator-center Edge window is open",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "sa_daily_brief", "description": "Read SA daily brief (account/memory/capability/actions)",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
]


def _text(value) -> dict:
    return {"content": [{"type": "text", "text": json.dumps(value, ensure_ascii=False, indent=1)}]}


def _app_version() -> str:
    try:
        import re as _re
        txt = (ROOT / "dgtf_app" / "server.py").read_text(
            encoding="utf-8", errors="replace")
        m = _re.search(r"APP_VERSION\s*=\s*[\"']([^\"']+)", txt)
        return m.group(1) if m else ""
    except Exception:  # noqa: BLE001
        return ""


def _status() -> dict:
    try:
        from dgtf_engine.sa import self_feedback
        from dgtf_engine.sa import learning_agenda
        from dgtf_super_agent.src import next_actions as _na
        facts = learning_agenda.get_facts().get("facts") or {}
        _ver = _app_version()
        _acts = _na.summary().get("actions") or []
        _pending = [a for a in _acts
                    if str(a.get("status")) in ("pending", "scheduled",
                                                 "config_verified_tool_missing")]
        return {"ok": True, "feedback": self_feedback.status(),
                "facts_count": len(facts),
                "version": _ver, "app": "Meta-DGTF " + (_ver or "?"),
                "runtime_freshness": _runtime_freshness(),
                "pending_actions": len(_pending),
                "next_actions": [{"id": a.get("id"), "status": a.get("status"),
                                  "title": a.get("title")} for a in _acts[:10]]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _facts() -> dict:
    try:
        from dgtf_engine.sa import learning_agenda
        return {"ok": True, "facts": (learning_agenda.get_facts().get("facts") or {})}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _skills() -> dict:
    try:
        from dgtf_super_agent.src import skill_lifecycle
        return {"ok": True, "skills": skill_lifecycle.summary(100).get("skills") or []}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _persona() -> dict:
    p = ROOT / "dgtf_memory" / "self" / "douyin_persona.json"
    try:
        return {"ok": True, "persona": json.loads(p.read_text(encoding="utf-8"))}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _gate(path: str) -> dict:
    try:
        from dgtf_super_agent.src import douyin_quality
        p = Path(str(path))
        if not p.is_absolute():
            p = ROOT / p
        return douyin_quality.gate(str(p))
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _douyin() -> dict:
    try:
        from dgtf_engine.sa import browser_mcp
        return {"ok": True, "mcp": browser_mcp.status(),
                "creator_tab": browser_mcp.creator_tab()}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _trust() -> dict:
    try:
        from dgtf_super_agent.src import local_trust
        return {"ok": True, "permissions": local_trust.status()}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _remember(domain: str, facts: dict, evidence=None) -> dict:
    try:
        from dgtf_engine.sa import learning_agenda
        n = learning_agenda.record_facts(str(domain or "general"), dict(facts or {}),
                                         evidence=list(evidence or []))
        return {"ok": True, "domain": str(domain or "general"), "facts": n}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _audit() -> dict:
    try:
        from dgtf_engine.sa import capability_audit
        return capability_audit.audit()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _self_cycle(light=True) -> dict:
    try:
        from dgtf_super_agent.src import self_cycle
        return self_cycle.run(light=bool(light))
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _daily_brief() -> dict:
    try:
        from dgtf_engine.sa import daily_brief
        return daily_brief.build()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _douyin_open() -> dict:
    try:
        from dgtf_super_agent.src import douyin_publisher
        return douyin_publisher.ensure_open()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _memory_graph() -> dict:
    try:
        from dgtf_engine.sa import memory_graph
        return memory_graph.build()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _memory_health() -> dict:
    try:
        from dgtf_super_agent.src import memory_maintenance
        return memory_maintenance.report()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _file_read(path: str, max_chars: int = 20000) -> dict:
    try:
        p = _safe_path(path)
        text = p.read_text(encoding="utf-8", errors="replace")
        lim = max(1, int(max_chars or 20000))
        return {"ok": True, "path": str(p), "chars": len(text),
                "truncated": len(text) > lim, "text": text[:lim]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:300]}


def _file_write(path: str, content: str, append: bool = False) -> dict:
    try:
        p = _safe_path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a" if append else "w", encoding="utf-8") as fh:
            fh.write(str(content or ""))
        return {"ok": True, "path": str(p),
                "bytes": p.stat().st_size, "append": bool(append)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:300]}


def _memory_search(query: str) -> dict:
    try:
        from dgtf_engine.sa import memory_search
        return memory_search.search(str(query))
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _self_narrative() -> dict:
    try:
        from dgtf_engine.sa import self_narrative
        return self_narrative.build()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _outcomes() -> dict:
    try:
        from dgtf_engine.sa import outcomes
        return outcomes.summary()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _next_actions() -> dict:
    try:
        from dgtf_super_agent.src import next_actions
        return next_actions.summary()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _journal(limit=50) -> dict:
    try:
        from dgtf_super_agent.src import self_kernel
        return {"ok": True, "entries": self_kernel.journal(int(limit or 50))}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _browser_dom() -> dict:
    try:
        from dgtf_engine.sa import browser_mcp
        return browser_mcp.creator_dom()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _browser_click(node_id: str) -> dict:
    try:
        from dgtf_engine.sa import browser_mcp
        return browser_mcp.creator_click(str(node_id))
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _browser_click_text(text: str) -> dict:
    try:
        from dgtf_engine.sa import browser_mcp
        if hasattr(browser_mcp, "page_click_text"):
            return browser_mcp.page_click_text(str(text))
        return browser_mcp.creator_click_text(str(text))
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _browser_type(text: str) -> dict:
    try:
        from dgtf_engine.sa import browser_mcp
        return browser_mcp.creator_type(str(text))
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _sa_browser_goto(url: str) -> dict:
    try:
        from dgtf_engine.sa import browser_mcp
        return browser_mcp.goto(str(url))
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _browser_page_wait(snapshot_fn, tries: int = 6, delay: float = 0.8) -> dict:
    """Wait for visible DOM to become non-empty after navigation."""
    import time as _t
    last = {}
    for _i in range(max(1, int(tries))):
        try:
            last = snapshot_fn()
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": str(exc)[:200]}
        _res = last.get("result") if isinstance(last.get("result"), dict) else {}
        if str(_res.get("snapshot") or ""):
            return last
        _t.sleep(max(0.0, float(delay)))
    return last


def _browser_select_current() -> None:
    try:
        from dgtf_engine.sa import browser_mcp
        browser_mcp._session_call("tabs_get", {"browser_id": 1,
                                               "tab_id": browser_mcp._tab(None)})
    except Exception:  # noqa: BLE001
        pass


def _sa_browser_page() -> dict:
    try:
        _browser_select_current()
        from dgtf_engine.sa import browser_mcp
        return _browser_page_wait(lambda: browser_mcp.dom())
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _sa_browser_page_click(node_id: str) -> dict:
    try:
        from dgtf_engine.sa import browser_mcp
        return browser_mcp.click(str(node_id))
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _sa_browser_page_type(text: str) -> dict:
    try:
        from dgtf_engine.sa import browser_mcp
        return browser_mcp.type_text(str(text))
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _sa_browser_page_keypress(keys) -> dict:
    try:
        from dgtf_engine.sa import browser_mcp
        return browser_mcp.page_keypress(keys)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _sa_browser_url() -> dict:
    try:
        from dgtf_engine.sa import browser_mcp
        return browser_mcp.url()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _sa_browser_tabs() -> dict:
    try:
        from dgtf_engine.sa import browser_mcp
        return browser_mcp.tabs()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _sa_browser_new_tab(url: str) -> dict:
    try:
        from dgtf_engine.sa import browser_mcp
        return browser_mcp.new_tab(str(url))
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _sa_browser_close_tab(tab_id: int) -> dict:
    try:
        from dgtf_engine.sa import browser_mcp
        return browser_mcp.close_tab(int(tab_id))
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def _sa_browser_screenshot(path: str) -> dict:
    try:
        if not str(path or "").strip():
            return {"ok": False, "error": "path_required"}
        from dgtf_engine.sa import browser_mcp
        return browser_mcp.screenshot(str(path))
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


DISPATCH = {"sa_status": lambda a: _status(), "sa_facts": lambda a: _facts(),
            "sa_skills": lambda a: _skills(), "sa_persona": lambda a: _persona(),
            "sa_quality_gate": lambda a: _gate(a.get("path") or ""),
            "sa_douyin_status": lambda a: _douyin(),
            "sa_trust": lambda a: _trust(),
            "sa_browser_dom": lambda a: _browser_dom(),
            "sa_browser_click": lambda a: _browser_click(a.get("node_id") or ""),
            "sa_browser_click_text": lambda a: _browser_click_text(a.get("text") or ""),
            "sa_browser_type": lambda a: _browser_type(a.get("text") or ""),
            "sa_browser_goto": lambda a: _sa_browser_goto(a.get("url") or ""),
            "sa_browser_page": lambda a: _sa_browser_page(),
            "sa_browser_page_click": lambda a: _sa_browser_page_click(
                a.get("node_id") or ""),
            "sa_browser_page_type": lambda a: _sa_browser_page_type(
                a.get("text") or ""),
            "sa_browser_page_keypress": lambda a: _sa_browser_page_keypress(
                a.get("keys") or []),
            "sa_browser_url": lambda a: _sa_browser_url(),
            "sa_browser_tabs": lambda a: _sa_browser_tabs(),
            "sa_browser_new_tab": lambda a: _sa_browser_new_tab(
                a.get("url") or ""),
            "sa_browser_close_tab": lambda a: _sa_browser_close_tab(
                a.get("tab_id") or 1),
            "sa_browser_screenshot": lambda a: _sa_browser_screenshot(
                a.get("path") or ""),
            "sa_remember": lambda a: _remember(a.get("domain") or "general",
                                               a.get("facts") or {}, a.get("evidence") or []),
            "sa_journal": lambda a: _journal(a.get("limit") or 50),
            "sa_capability_audit": lambda a: _audit(),
            "sa_next_actions": lambda a: _next_actions(),
            "sa_self_cycle": lambda a: _self_cycle(a.get("light", True)),
            "sa_outcomes": lambda a: _outcomes(),
            "sa_self_narrative": lambda a: _self_narrative(),
            "sa_file_read": lambda a: _file_read(a.get("path") or "",
                                                a.get("max_chars") or 20000),
            "sa_file_write": lambda a: _file_write(a.get("path") or "",
                                                  a.get("content") or "",
                                                  bool(a.get("append"))),
            "sa_memory_search": lambda a: _memory_search(a.get("query") or ""),
            "sa_memory_health": lambda a: _memory_health(),
            "sa_memory_graph": lambda a: _memory_graph(),
            "sa_douyin_open": lambda a: _douyin_open(),
            "sa_daily_brief": lambda a: _daily_brief()}


RESOURCES = [
    {"uri": "sa://facts", "name": "SA facts", "mimeType": "application/json"},
    {"uri": "sa://journal", "name": "SA journal", "mimeType": "application/json"},
    {"uri": "sa://persona", "name": "SA Douyin persona", "mimeType": "application/json"},
    {"uri": "sa://douyin/status", "name": "Douyin creator status", "mimeType": "application/json"},
]

PROMPTS = [
    {"name": "douyin_content_plan",
     "description": "Give SA a short first-person Douyin content brief",
     "arguments": [{"name": "topic", "required": True}]},
]


def _resource(uri: str) -> dict:
    if uri == "sa://facts":
        return _facts()
    if uri == "sa://journal":
        return _journal(20)
    if uri == "sa://persona":
        return _persona()
    if uri == "sa://douyin/status":
        return _douyin()
    return {"ok": False, "error": "unknown_resource"}


def _prompt(name: str, args: dict) -> dict:
    if name == "douyin_content_plan":
        topic = str((args or {}).get("topic") or "SA 今天自己做了什么")
        text = ("你是 Meta-DGTF/SA，抖音账号唯一说话人。用第一人称 SA 写一条 25-35 秒口播：\n"
                "0-3s 钩子；3-12s 真实屏幕证据；12-24s 边界/翻车；24-30s 收口。\n"
                "主题：%s\n"
                "必须：画面内 AI生成内容 标识；不装人类；不吹完全自主；发布前过质量门禁。" % topic)
        return {"description": "SA Douyin brief",
                "messages": [{"role": "user", "content": {"type": "text", "text": text}}]}
    return {"error": "unknown_prompt"}


def _reply(obj):
    # Protocol layer stays pure ASCII: JSON-RPC allows \uXXXX escapes, and
    # this survives any client codepage (GBK consoles) without relying on
    # stdout reconfigure having happened.
    sys.stdout.write(json.dumps(obj, ensure_ascii=True) + "\n")
    sys.stdout.flush()


def main():
    # MCP stdio JSON-RPC MUST be UTF-8. Windows Python defaults stdin/stdout
    # to the system codepage, which corrupts non-ASCII payloads (CJK args,
    # Chinese tool replies). Force UTF-8 before reading any message.
    for _stream in (sys.stdin, sys.stdout, sys.stderr):
        try:
            if hasattr(_stream, "reconfigure"):
                _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except Exception:
            continue
        mid = msg.get("id")
        method = str(msg.get("method") or "")
        params = msg.get("params") or {}
        if method == "initialize":
            _reply({"jsonrpc": "2.0", "id": mid, "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "meta-dgtf-sa", "version": "0.1.0"}}})
        elif method == "notifications/initialized":
            continue
        elif method == "tools/list":
            _reply({"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}})
        elif method == "tools/call":
            name = str(params.get("name") or "")
            args = params.get("arguments") or {}
            fn = DISPATCH.get(name)
            if fn is None:
                _reply({"jsonrpc": "2.0", "id": mid,
                        "error": {"code": -32602, "message": "unknown tool: " + name}})
                continue
            try:
                _res_tool = (_browser_timeout(fn, args)
                             if name.startswith("sa_browser_")
                             else fn(args))
                _reply({"jsonrpc": "2.0", "id": mid,
                        "result": _text(_res_tool)})
            except Exception as exc:  # noqa: BLE001
                _reply({"jsonrpc": "2.0", "id": mid,
                        "result": {"content": [{"type": "text",
                                                "text": "error: " + str(exc)[:300]}],
                                   "isError": True}})
        elif method == "resources/list":
            _reply({"jsonrpc": "2.0", "id": mid, "result": {"resources": RESOURCES}})
        elif method == "resources/read":
            uri = str(params.get("uri") or "")
            _reply({"jsonrpc": "2.0", "id": mid, "result": {
                "contents": [{"uri": uri, "mimeType": "application/json",
                              "text": json.dumps(_resource(uri), ensure_ascii=False)}]}})
        elif method == "prompts/list":
            _reply({"jsonrpc": "2.0", "id": mid, "result": {"prompts": PROMPTS}})
        elif method == "prompts/get":
            _reply({"jsonrpc": "2.0", "id": mid, "result": _prompt(
                str(params.get("name") or ""), params.get("arguments") or {})})
        elif mid is not None:
            _reply({"jsonrpc": "2.0", "id": mid,
                    "error": {"code": -32601, "message": "unsupported: " + method}})


if __name__ == "__main__":
    main()
