# -*- coding: utf-8 -*-
"""外部通道框架：邮件/Webhook/CI 的可配置、安全、默认 dry-run 通知。

不内置凭据；只从环境变量或 dgtf_memory/integrations.json 读取。
默认 enabled=false / dry_run=true，不会发外网。
"""
from __future__ import annotations

import json
import os
import time
import urllib.request
from pathlib import Path

CONFIG = Path("dgtf_memory/integrations.json")
CHANNELS = ("email", "webhook", "ci")


def load_config(root=".") -> dict:
    p = Path(root) / CONFIG
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        d = {}
    out = {"enabled": False, "dry_run": True, "channels": {}}
    out.update(d if isinstance(d, dict) else {})
    for c in CHANNELS:
        row = dict((out.get("channels") or {}).get(c) or {})
        row.setdefault("enabled", False)
        row.setdefault("dry_run", out.get("dry_run", True))
        out["channels"][c] = row
    return out


def _deliver_webhook(row: dict, event: str, payload: dict) -> dict:
    url = str(row.get("url") or os.getenv(str(row.get("url_env") or ""), "") or "")
    if not url:
        return {"ok": False, "error": "url_missing"}
    body = json.dumps({"event": event, "payload": payload,
                       "ts": round(time.time(), 3)}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=body,
                                 headers={"Content-Type": "application/json"},
                                 method="POST")
    try:
        with urllib.request.urlopen(req, timeout=float(row.get("timeout_s") or 8)) as r:
            return {"ok": 200 <= int(r.status) < 300, "status": int(r.status)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:200]}


def notify(event: str, payload: dict, *, channel: str = "",
           root=".") -> dict:
    cfg = load_config(root)
    if not cfg.get("enabled"):
        return {"ok": True, "skipped": "integrations_disabled", "dry_run": True}
    name = str(channel or cfg.get("default_channel") or "webhook")
    row = dict((cfg.get("channels") or {}).get(name) or {})
    if not row.get("enabled"):
        return {"ok": True, "skipped": "channel_disabled", "channel": name}
    if bool(row.get("dry_run", True)):
        return {"ok": True, "dry_run": True, "channel": name,
                "event": str(event), "payload": payload}
    if name == "webhook":
        return {"channel": name, **_deliver_webhook(row, event, payload)}
    return {"ok": True, "dry_run": True, "channel": name,
            "note": "adapter_not_configured"}


def write_default_config(root=".") -> Path:
    p = Path(root) / CONFIG
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        p.write_text(json.dumps({
            "enabled": False, "dry_run": True, "default_channel": "webhook",
            "channels": {
                "webhook": {"enabled": False, "dry_run": True,
                            "url": "", "timeout_s": 8},
                "email": {"enabled": False, "dry_run": True,
                          "smtp_env": "DGTF_SMTP_URL"},
                "ci": {"enabled": False, "dry_run": True,
                       "url_env": "DGTF_CI_WEBHOOK"},
            }}, ensure_ascii=False, indent=1), encoding="utf-8")
    return p
