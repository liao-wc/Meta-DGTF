# -*- coding: utf-8 -*-
"""本地多用户/角色注册表；默认不强制，可在 users.json 打开 enforce。"""
from __future__ import annotations
import json, os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
PATH = Path(os.environ.get("DGTF_USERS_PATH") or ROOT / "docs" / "users.json")


def _default():
    return {"schema": "dgtf.users.v1", "enforce": False,
            "users": [{"id": "aL", "display": "aL", "roles": ["admin", "reviewer"], "active": True}]}


def load():
    try:
        d = json.loads(PATH.read_text(encoding="utf-8"))
    except Exception:
        d = _default()
    d.setdefault("users", [])
    d.setdefault("enforce", False)
    return d


def save(d):
    PATH.parent.mkdir(parents=True, exist_ok=True)
    PATH.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def list_users():
    return load().get("users") or []


def add_user(uid: str, display: str = "", roles=None, active: bool = True):
    uid = str(uid or "").strip()
    if not uid:
        raise ValueError("id_required")
    d = load()
    for u in d["users"]:
        if u.get("id") == uid:
            raise ValueError("user_exists")
    d["users"].append({"id": uid, "display": display or uid,
                       "roles": roles or ["reviewer"], "active": bool(active)})
    save(d)
    return d["users"][-1]


def set_enforce(value: bool):
    d = load(); d["enforce"] = bool(value); save(d); return d["enforce"]


def is_active_reviewer(uid: str) -> bool:
    for u in list_users():
        if u.get("id") == str(uid) and u.get("active") and "reviewer" in (u.get("roles") or []):
            return True
    return False


def enforcement_enabled() -> bool:
    return bool(load().get("enforce"))


def update_user(uid: str, display=None, roles=None, active=None):
    uid = str(uid or "").strip()
    d = load()
    for u in d["users"]:
        if u.get("id") == uid:
            if display is not None:
                u["display"] = str(display)
            if roles is not None:
                u["roles"] = [str(x) for x in roles]
            if active is not None:
                u["active"] = bool(active)
            save(d)
            return u
    raise ValueError("user_not_found")


def delete_user(uid: str):
    uid = str(uid or "").strip()
    d = load()
    before = len(d["users"])
    d["users"] = [u for u in d["users"] if u.get("id") != uid]
    if len(d["users"]) == before:
        raise ValueError("user_not_found")
    save(d)
    return {"ok": True, "deleted": uid}
