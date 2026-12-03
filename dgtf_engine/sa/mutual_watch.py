# -*- coding: utf-8 -*-
"""Mutual supervision between the SA backend and the agent/lead.

Both sides write HMAC-signed check-ins under dgtf_memory/mutual/:
  - backend_checkin.json : guard/daemon attests backend health + audit state
  - agent_checkin.json   : lead/agent attests it independently verified backend

This detects stale, missing, corrupted or contradictory supervision records.
Boundary: local HMAC prevents accidental/foreign-file forgery, not a malicious
same-user process that can read the local key.
"""
from __future__ import annotations
import hashlib
import hmac
import json
import os
import secrets
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MUTUAL_DIR = ROOT / "dgtf_memory" / "mutual"
KEY_FILE = ROOT / "dgtf_memory" / "mutual.key"
SCHEMA = "meta_dgtf.mutual_checkin.v1"


def _key() -> bytes:
    try:
        KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
        if not KEY_FILE.is_file():
            KEY_FILE.write_text(secrets.token_hex(32), encoding="utf-8")
        return KEY_FILE.read_text(encoding="utf-8").strip().encode("utf-8")
    except Exception:  # noqa: BLE001
        return b"meta-dgtf-mutual-fallback"


def _canon(data: dict) -> bytes:
    return json.dumps(data, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def sign(data: dict) -> str:
    body = {k: v for k, v in data.items() if k != "sig"}
    return hmac.new(_key(), _canon(body), hashlib.sha256).hexdigest()


def write_signed(kind: str, data: dict) -> Path:
    MUTUAL_DIR.mkdir(parents=True, exist_ok=True)
    rec = dict(data or {})
    rec.setdefault("schema", SCHEMA)
    rec["role"] = kind
    rec.setdefault("ts", time.time())
    rec.setdefault("nonce", secrets.token_hex(8))
    rec["sig"] = sign(rec)
    p = MUTUAL_DIR / ("%s_checkin.json" % kind)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(rec, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    tmp.replace(p)
    return p


def read_verified(kind: str):
    p = MUTUAL_DIR / ("%s_checkin.json" % kind)
    if not p.is_file():
        return False, {}, "missing:%s" % kind
    try:
        rec = json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return False, {}, "unreadable:%s" % type(exc).__name__
    got = str(rec.pop("sig", ""))
    if not got or not hmac.compare_digest(got, sign(rec)):
        return False, rec, "bad_signature:%s" % kind
    return True, rec, ""


def verify_agent_checkin(max_age: float = 900.0) -> dict:
    ok, rec, err = read_verified("agent")
    age = (time.time() - float(rec.get("ts") or 0)) if rec else None
    if ok and age is not None and age > max_age:
        return {"ok": False, "error": "stale_agent_checkin",
                "age_s": round(age, 1), "record": rec}
    return {"ok": bool(ok), "error": err,
            "age_s": (round(age, 1) if age is not None else None),
            "agent_id": rec.get("agent_id"),
            "backend_ok": (rec.get("backend") or {}).get("ok"),
            "checks": (rec.get("backend") or {}).get("checks")}


def backend_checkin(health: dict = None, extra: dict = None) -> dict:
    h = health or {}
    rec = {"backend": {"ok": bool(h.get("ok")),
                       "warnings": h.get("warnings"),
                       "checks": h.get("checks")},
           "extra": dict(extra or {})}
    p = write_signed("backend", rec)
    return {"ok": True, "path": str(p), "ts": rec["ts"]}

