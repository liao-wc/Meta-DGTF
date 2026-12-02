# -*- coding: utf-8 -*-
"""Durable agent goal board (SQLite)."""
import json
import sqlite3
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
DB = ROOT / "dgtf_memory" / "agent_goals.sqlite3"


def _conn():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(str(DB), timeout=10)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("CREATE TABLE IF NOT EXISTS goals("
              "id TEXT PRIMARY KEY,title TEXT,status TEXT,"
              "notes TEXT,created TEXT,updated TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS steps("
              "goal_id TEXT,idx INTEGER,text TEXT,done INTEGER,"
              "PRIMARY KEY(goal_id,idx))")
    return c


def create_goal(title, steps=None, notes=""):
    title = str(title or "").strip()
    if not title:
        return {"ok": False, "error": "title_required"}
    gid = "g-" + time.strftime("%Y%m%d_%H%M%S") + "-%03d" % (
        int(time.time() * 1000) % 1000)
    now = time.strftime("%Y-%m-%dT%H:%M:%S")
    c = _conn()
    try:
        c.execute("INSERT INTO goals VALUES(?,?,?,?,?,?)",
                  (gid, title[:300], "active", str(notes or "")[:1000],
                   now, now))
        for i, s in enumerate((steps or [])[:20]):
            c.execute("INSERT INTO steps VALUES(?,?,?,?)",
                      (gid, i, str(s)[:300], 0))
        c.commit()
    finally:
        c.close()
    return {"ok": True, "goal": get_goal(gid)["goal"]}


def get_goal(gid):
    c = _conn()
    try:
        row = c.execute("SELECT id,title,status,notes,created,updated "
                        "FROM goals WHERE id=?", (str(gid),)).fetchone()
        if not row:
            return {"ok": False, "error": "goal_not_found"}
        steps = [{"idx": r[0], "text": r[1], "done": bool(r[2])}
                 for r in c.execute(
                     "SELECT idx,text,done FROM steps WHERE goal_id=? "
                     "ORDER BY idx", (str(gid),)).fetchall()]
    finally:
        c.close()
    return {"ok": True, "goal": {"id": row[0], "title": row[1],
                                 "status": row[2], "notes": row[3],
                                 "created": row[4], "updated": row[5],
                                 "steps": steps}}


def list_goals(status="", limit=50):
    c = _conn()
    try:
        q = "SELECT id,title,status,updated FROM goals"
        args = []
        if status:
            q += " WHERE status=?"
            args.append(status)
        q += " ORDER BY updated DESC LIMIT ?"
        args.append(int(limit))
        rows = c.execute(q, args).fetchall()
    finally:
        c.close()
    return {"ok": True, "goals": [
        {"id": r[0], "title": r[1], "status": r[2], "updated": r[3]}
        for r in rows]}


def update_goal(gid, status="", step=None, note=""):
    gid = str(gid or "")
    c = _conn()
    try:
        row = c.execute("SELECT id FROM goals WHERE id=?", (gid,)).fetchone()
        if not row:
            return {"ok": False, "error": "goal_not_found"}
        now = time.strftime("%Y-%m-%dT%H:%M:%S")
        if status:
            c.execute("UPDATE goals SET status=?,updated=? WHERE id=?",
                      (str(status)[:30], now, gid))
        if step is not None:
            c.execute("UPDATE steps SET done=1 WHERE goal_id=? AND idx=?",
                      (gid, int(step)))
        if note:
            c.execute("UPDATE goals SET notes=?,updated=? WHERE id=?",
                      (str(note)[:1000], now, gid))
        c.commit()
    finally:
        c.close()
    return get_goal(gid)


def next_goal():
    c = _conn()
    try:
        row = c.execute("SELECT id FROM goals WHERE status='active' "
                        "ORDER BY created LIMIT 1").fetchone()
    finally:
        c.close()
    if not row:
        return {"ok": True, "goal": None}
    return get_goal(row[0])
