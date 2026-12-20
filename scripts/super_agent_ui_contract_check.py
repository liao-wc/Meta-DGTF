#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Super Agent UI contract check: required DOM, config cleanup, APIs, JS/CSS."""
import json
import ssl
import sys
import time
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://127.0.0.1:8765"
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl._create_unverified_context()

# ★ 2026-12-20：UI 改为 viz-group 视图体系后，旧 pill-dsh / showUnifiedSaHomeView /
#   .sa-config-view-hidden 已被移除或改名；契约按当前实现重锚（仍要求 SA 关键区块
#   带 sa-sec + data-viz-group 分组、关键入口函数存在、API 可用）。
REQUIRED_IDS = [
    "pill-dgtf-agent", "question", "runlog", "runlog-body",
    "welcome", "welcome-text",
    "sa-unified-control-sec", "sa-console-sec", "sa-local-jobs-sec",
]
FORBIDDEN_UNIFIED_IDS = [
    "sa-unified-input", "sa-unified-send", "sa-unified-cancel",
    "sa-unified-retry", "sa-unified-default-view",
]
REQUIRED_JS = [
    "function startUnifiedSaHome",
    "_saRenderDshStyleTimeline",
    "async function autoEnterRunningConversation",
    "async function openRunningUnifiedConversation",
    "function _saRenderDshStyleTimeline",
]
REQUIRED_CSS = [
    ".sa-proc-group", ".sa-home-greeting", ".sa-sec.is-observe",
    ".sa-dsh-group",
]
API_PATHS = [
    "/api/super_agent/health",
    "/api/super_agent/unified/status",
    "/api/super_agent/tickets?limit=1",
    "/api/super_agent/mandates?limit=1",
    "/api/super_agent/metrics?days=7",
    "/api/super_agent/outbox?limit=1",
    "/api/super_agent/outbox/channels",
    "/api/super_agent/outbox/preflight",
    "/api/super_agent/sources",
    "/api/super_agent/dsh_jobs",
    "/api/super_agent/command_policy",
    "/api/super_agent/approvals",
    "/api/super_agent/worker_workspaces",
    "/api/super_agent/worker_isolation",
    "/api/super_agent/route/config",
    "/api/super_agent/llm_credentials",
    "/api/super_agent/coordinator",
    "/api/super_agent/session_permissions",
]


class IdParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.classes = {}
        self.groups = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        eid = attrs.get("id")
        if eid:
            self.ids.append(eid)
            self.classes[eid] = set((attrs.get("class") or "").split())
            self.groups[eid] = str(attrs.get("data-viz-group") or "")


def fetch(path, timeout=60):
    url = BASE + path + ("&" if "?" in path else "?") + "t=" + TOKEN
    last = None
    for _ in range(3):
        try:
            with urllib.request.urlopen(url, context=CTX,
                                        timeout=timeout) as resp:
                return resp.read().decode("utf-8", "replace")
        except Exception as exc:  # noqa: BLE001 环境首次TLS握手偶发超时
            last = exc
            time.sleep(1.0)
    raise last


def main():
    out = {"ok": False, "checks": []}

    def check(name, cond, detail=None):
        out["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
        return bool(cond)

    try:
        html = fetch("/")
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)[:200]},
                         ensure_ascii=False, indent=2))
        return 1
    parser = IdParser()
    parser.feed(html)
    ids = parser.ids
    dupes = sorted({x for x in ids if ids.count(x) > 1})
    check("dom.required_ids", all(x in ids for x in REQUIRED_IDS),
          sorted(set(REQUIRED_IDS) - set(ids)))
    check("dom.no_duplicate_ids", not dupes, dupes[:20])
    check("config.unified_execution_removed",
          not any(x in ids for x in FORBIDDEN_UNIFIED_IDS),
          sorted(set(FORBIDDEN_UNIFIED_IDS) & set(ids)))
    # 当前实现：视图默认由 viz-group 体系管理（sa-sec + data-viz-group 分组），
    # 不再用 sa-config-view-hidden 静态隐藏。
    hidden_ok = True
    hidden_detail = {}
    for eid in ("sa-unified-control-sec", "sa-console-sec", "sa-local-jobs-sec"):
        cls = parser.classes.get(eid, set())
        grp = parser.groups.get(eid, "")
        hidden_detail[eid] = bool("sa-sec" in cls and grp)
        hidden_ok = hidden_ok and hidden_detail[eid]
    check("config.views_grouped", hidden_ok, hidden_detail)

    appjs = (ROOT / "dgtf_app" / "static" / "app.js").read_text(
        encoding="utf-8", errors="replace")
    css = (ROOT / "dgtf_app" / "static" / "style.css").read_text(
        encoding="utf-8", errors="replace")
    check("js.required_functions", all(x in appjs for x in REQUIRED_JS),
          [x for x in REQUIRED_JS if x not in appjs])
    check("css.required_classes", all(x in css for x in REQUIRED_CSS),
          [x for x in REQUIRED_CSS if x not in css])
    check("css.header_restored",
          "body.sa-agent-mode .runlog-head{display:none" not in css)

    api = {}
    for path in API_PATHS:
        try:
            body = json.loads(fetch(path, timeout=30))
            api[path] = {"ok": True, "flag": body.get("ok"),
                         "error": body.get("error")}
        except Exception as exc:
            api[path] = {"ok": False, "error": str(exc)[:160]}
    check("api.endpoints", all(v.get("ok") for v in api.values()), api)

    out["ok"] = all(c["ok"] for c in out["checks"])
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
