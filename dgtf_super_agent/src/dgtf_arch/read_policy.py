# -*- coding: utf-8 -*-
"""只读 App API 的结构化权限模型：低风险 / 中风险 / 禁止。

app_read 不再用简单关键词 denylist，而是先分类再执行：
- low: 状态/健康/指标等，可直接读
- medium: 会话/日志/知识等，可读但 trace 标 medium
- deny: 用户/凭据/Shell/文件系统/CSRF 等，禁止读
"""
from __future__ import annotations

LOW_PREFIXES = (
    "/api/status", "/api/health", "/api/dashboard", "/api/metrics",
    "/api/agent/status", "/api/agent/capabilities", "/api/agent/config",
    "/api/agent/backends", "/api/agent/skills", "/api/agent/stats",
    "/api/agent/schedules", "/api/agent/queue", "/api/agent/route",
    "/api/agent/model_health", "/api/agent/tasks",
    "/api/backup/list", "/api/outputs", "/api/outputs/facets",
    "/api/llm/cache_stats", "/api/llm/cost_dashboard",
    "/api/signoff/pending", "/api/app/version",
    "/api/sa/cache", "/api/super_agent/health",
    "/api/super_agent/metrics", "/api/super_agent/tickets",
    "/api/super_agent/sources", "/api/super_agent/sessions",
    "/api/super_agent/outbox", "/api/dsh/current/status",
    "/api/dsh/health", "/api/readout", "/api/dashboard",
    "/api/project/context",
)

MEDIUM_PREFIXES = (
    "/api/logs", "/api/agent/sessions", "/api/agent/knowledge",
    "/api/super_agent/audit", "/api/super_agent/experience",
    "/api/agent/v2main/detail", "/api/agent/v2main/history",
    "/api/agent/v2main/cost", "/api/agent/v2main/stats",
)

DENY_PREFIXES = (
    "/api/users", "/api/webauthn", "/api/csrf",
    "/api/super_agent/llm_credentials",
    "/api/super_agent/outbox/credentials",
    "/api/agent/shell", "/api/agent/shell-exec", "/api/agent/file",
    "/api/fs/", "/api/security/", "/api/screenshot",
    "/api/dsh/commands", "/api/dsh/reset", "/api/dsh/restart",
    "/api/app/shutdown", "/api/app/restart", "/api/app/beacon-shutdown",
)

DENY_TOKENS = (
    "shutdown", "restart", "delete", "remove", "kill", "exec",
    "apply", "sign", "approve", "cancel", "reset", "clear",
    "write", "import", "create", "restore", "download", "upload",
    "password", "token", "secret", "key",
)


def classify(path: str) -> dict:
    p = str(path or "").strip()
    if not p.startswith("/api/") or ".." in p or "//" in p or len(p) > 240:
        return {"ok": False, "error": "bad_path", "risk": "deny"}
    import re as _re
    if _re.search(r"[?&](token|password|secret|api_key|key)=", p, _re.I):
        return {"ok": False, "error": "deny_query_secret", "risk": "deny"}
    base = p.split("?", 1)[0].rstrip("/")
    low = base.lower()
    if any(low.startswith(x.lower()) for x in DENY_PREFIXES):
        return {"ok": False, "error": "deny_prefix", "risk": "deny"}
    if any(t in low for t in DENY_TOKENS):
        return {"ok": False, "error": "deny_token", "risk": "deny"}
    if any(low.startswith(x.lower()) for x in MEDIUM_PREFIXES):
        return {"ok": True, "risk": "medium", "path": base}
    if any(low.startswith(x.lower()) for x in LOW_PREFIXES):
        return {"ok": True, "risk": "low", "path": base}
    return {"ok": False, "error": "not_allowlisted", "risk": "deny"}
