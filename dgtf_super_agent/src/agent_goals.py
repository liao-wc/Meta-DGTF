# -*- coding: utf-8 -*-
"""Durable agent goal board (SQLite)."""
import hashlib
import json
import sqlite3
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
DB = ROOT / "dgtf_memory" / "agent_goals.sqlite3"
AUDIT_LOG = ROOT / "dgtf_memory" / "agent_goal_audit.jsonl"
AUDIT_CHECKPOINT = ROOT / "dgtf_memory" / "agent_goal_audit_checkpoint.json"




def verify_step(answer, spec):
    if not spec:
        return True
    a = str(answer or "")
    sp = str(spec)
    lower = a.lower()
    try:
        from dgtf_super_agent.src import agent_loop as _al
        if sp.startswith("file_exists:"):
            p = _al._safe_work_path(sp[len("file_exists:"):].strip())
            return bool(p and p.is_file())
        if sp.startswith("file_contains:"):
            body = sp[len("file_contains:"):]
            path, _, text = body.partition("::")
            p = _al._safe_work_path(path.strip())
            if p is None or not p.is_file():
                return False
            return text.strip().lower() in p.read_text(
                encoding="utf-8", errors="replace").lower()
        if sp.startswith("test_pass:"):
            path = sp[len("test_pass:"):].strip()
            r = _al._exec_tool("run_tests", {"path": path})
            return bool(r.get("ok"))
        if sp.startswith("not_contains:"):
            return sp[len("not_contains:"):].lower() not in lower
        if sp.startswith("contains:"):
            return sp[len("contains:"):].lower() in lower
        if sp.startswith("equals:"):
            return a.strip() == sp[len("equals:"):].strip()
        if sp.startswith("regex:"):
            import re
            return bool(re.search(sp[len("regex:"):], a, re.S))
        return sp.lower() in lower
    except Exception:
        return False




def _last_hash():
    try:
        lines = AUDIT_LOG.read_text(encoding="utf-8").splitlines()
    except Exception:
        return ""
    for ln in reversed(lines):
        try:
            return str(json.loads(ln).get("hash") or "")
        except Exception:
            continue
    return ""


def _audit(event, **fields):
    try:
        row = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "event": event}
        row.update(fields)
        prev = _last_hash()
        payload = json.dumps(row, ensure_ascii=False, sort_keys=True)
        row["prev"] = prev
        row["hash"] = hashlib.sha256(
            (prev + payload).encode("utf-8")).hexdigest()
        AUDIT_LOG.parent.mkdir(parents=True, exist_ok=True)
        with AUDIT_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        _checkpoint_refresh()
    except Exception:
        pass


def _checkpoint_refresh():
    try:
        lines = AUDIT_LOG.read_text(encoding="utf-8").splitlines()
    except Exception:
        lines = []
    count = 0
    last = ""
    for ln in lines:
        try:
            row = json.loads(ln)
        except Exception:
            continue
        if row.get("hash"):
            count += 1
            last = str(row.get("hash"))
    info = {"count": count, "last_hash": last,
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}
    try:
        AUDIT_CHECKPOINT.parent.mkdir(parents=True, exist_ok=True)
        AUDIT_CHECKPOINT.write_text(
            json.dumps(info, ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8")
    except Exception:
        pass
    return info


def checkpoint_audit():
    return _checkpoint_refresh()


def verify_audit():
    """Verify the append-only audit hash chain."""
    try:
        lines = AUDIT_LOG.read_text(encoding="utf-8").splitlines()
    except Exception:
        return {"ok": True, "checked": 0, "legacy": 0, "broken": []}
    prev = ""
    checked = 0
    legacy = 0
    broken = []
    for idx, ln in enumerate(lines):
        try:
            row = json.loads(ln)
        except Exception:
            broken.append({"line": idx + 1, "error": "invalid_json"})
            continue
        h = row.get("hash")
        if not h:
            legacy += 1
            continue
        payload = {k: v for k, v in row.items() if k not in ("hash", "prev")}
        payload_text = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        expect = hashlib.sha256(
            (str(row.get("prev") or "") + payload_text).encode(
                "utf-8")).hexdigest()
        if row.get("prev") != prev or h != expect:
            broken.append({"line": idx + 1, "event": row.get("event"),
                           "error": "hash_mismatch"})
        prev = str(h)
        checked += 1
    try:
        cp = json.loads(AUDIT_CHECKPOINT.read_text(encoding="utf-8"))
    except Exception:
        cp = None
    if cp:
        try:
            cp_count = int(cp.get("count") or 0)
        except Exception:
            cp_count = 0
        if checked < cp_count:
            broken.append({"error": "truncated", "expected_count": cp_count,
                           "actual": checked})
        elif checked == cp_count and prev and prev != str(cp.get("last_hash")):
            broken.append({"error": "last_hash_mismatch",
                           "expected": cp.get("last_hash"),
                           "actual": prev})
    return {"ok": not broken, "checked": checked, "legacy": legacy,
            "broken": broken}


def list_audit(limit=100, goal_id="", event=""):
    rows = []
    cap = max(1, int(limit or 100))
    try:
        lines = AUDIT_LOG.read_text(encoding="utf-8").splitlines()
    except Exception:
        return []
    for ln in lines[-max(cap * 20, cap):]:
        try:
            row = json.loads(ln)
        except Exception:
            continue
        if goal_id and str(row.get("goal_id") or "") != str(goal_id):
            continue
        if event and str(row.get("event") or "") != str(event):
            continue
        rows.append(row)
    return rows[-cap:]


def _conn():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(str(DB), timeout=10)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("CREATE TABLE IF NOT EXISTS goals("
              "id TEXT PRIMARY KEY,title TEXT,status TEXT,"
              "notes TEXT,created TEXT,updated TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS steps("
              "goal_id TEXT,idx INTEGER,text TEXT,done INTEGER,"
              "verify TEXT DEFAULT '',"
              "PRIMARY KEY(goal_id,idx))")
    try:
        c.execute("ALTER TABLE steps ADD COLUMN verify TEXT DEFAULT ''")
    except Exception:
        pass
    try:
        c.execute("ALTER TABLE steps ADD COLUMN approved INTEGER DEFAULT 0")
    except Exception:
        pass
    try:
        c.execute("ALTER TABLE steps ADD COLUMN approval_required "
                  "INTEGER DEFAULT 0")
    except Exception:
        pass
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
            if isinstance(s, dict):
                text = str(s.get("text") or "")[:300]
                verify = str(s.get("verify") or "")[:300]
                need = 1 if (s.get("approval") or s.get("risk") == "high") else 0
            else:
                text = str(s)[:300]
                verify = ""
                need = 0
            import re as _re
            if not need and _re.search(
                    r"(发布|回滚|删除|付款|转账|生产环境|部署|安装|sudo|rm\s+-rf)",
                    text):
                need = 1
            c.execute("INSERT INTO steps(goal_id,idx,text,done,verify,"
                      "approval_required) VALUES(?,?,?,?,?,?)",
                      (gid, i, text, 0, verify, need))
        c.commit()
    finally:
        c.close()
    _audit("create", goal_id=gid, title=title[:200],
           steps=len(steps or []))
    return {"ok": True, "goal": get_goal(gid)["goal"]}


def get_goal(gid):
    c = _conn()
    try:
        row = c.execute("SELECT id,title,status,notes,created,updated "
                        "FROM goals WHERE id=?", (str(gid),)).fetchone()
        if not row:
            return {"ok": False, "error": "goal_not_found"}
        steps = [{"idx": r[0], "text": r[1], "done": bool(r[2]),
                  "verify": r[3] or "",
                  "approval_required": bool(r[4]),
                  "approved": bool(r[5])}
                 for r in c.execute(
                     "SELECT idx,text,done,verify,approval_required,approved "
                     "FROM steps WHERE goal_id=? ORDER BY idx",
                     (str(gid),)).fetchall()]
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




def approve_step(gid, idx=None):
    g = get_goal(gid)
    if not g.get("ok"):
        return g
    c = _conn()
    try:
        if idx is None:
            c.execute("UPDATE steps SET approved=1 WHERE goal_id=?",
                      (str(gid),))
        else:
            c.execute("UPDATE steps SET approved=1 WHERE goal_id=? AND idx=?",
                      (str(gid), int(idx)))
        c.execute("UPDATE goals SET status='active',updated=? WHERE id=?",
                  (time.strftime("%Y-%m-%dT%H:%M:%S"), str(gid)))
        c.commit()
    finally:
        c.close()
    _audit("approve", goal_id=str(gid),
           step=(None if idx is None else int(idx)))
    return get_goal(gid)


def update_step(gid, idx, text="", verify="", reset_done=True):
    gid = str(gid or "")
    g = get_goal(gid)
    if not g.get("ok"):
        return g
    idx = int(idx)
    if idx < 0 or idx >= len(g["goal"]["steps"]):
        return {"ok": False, "error": "step_not_found"}
    c = _conn()
    try:
        sets = []
        args = []
        if str(text or "").strip():
            sets.append("text=?")
            args.append(str(text).strip()[:300])
        if str(verify or "").strip():
            sets.append("verify=?")
            args.append(str(verify).strip()[:300])
        if reset_done:
            sets.append("done=0")
        if not sets:
            return {"ok": False, "error": "nothing_to_update"}
        args.extend([gid, idx])
        c.execute("UPDATE steps SET " + ",".join(sets) +
                  " WHERE goal_id=? AND idx=?", tuple(args))
        c.commit()
    finally:
        c.close()
    _audit("step_updated", goal_id=gid, step=idx)
    return get_goal(gid)


def claim_goal(gid):
    gid = str(gid or "")
    c = _conn()
    try:
        row = c.execute("SELECT id FROM goals WHERE id=?", (gid,)).fetchone()
        if not row:
            return {"ok": False, "error": "goal_not_found"}
        c.execute("UPDATE goals SET status='in_progress',updated=? WHERE id=?",
                  (time.strftime("%Y-%m-%dT%H:%M:%S"), gid))
        c.commit()
    finally:
        c.close()
    return get_goal(gid)


def run_goal_loop(gid="", max_steps=5, retry=1):
    """Claim a goal and execute unfinished steps with the agent loop."""
    from dgtf_super_agent.src import agent_loop as al
    if not gid:
        n = next_goal()
        if not n.get("goal"):
            return {"ok": False, "error": "no_active_goal"}
        gid = n["goal"]["id"]
    g = get_goal(gid)
    if not g.get("ok"):
        return g
    if g["goal"]["status"] == "done":
        return {"ok": True, "goal": g["goal"], "runs": [],
                "detail": "already_done"}
    claim_goal(gid)
    runs = []
    steps = [s for s in g["goal"]["steps"] if not s["done"]]
    for st in steps[:max(1, int(max_steps))]:
        if st.get("approval_required") and not st.get("approved"):
            update_goal(gid, status="awaiting_approval",
                        note="step %s requires human approval" % st["idx"])
            _audit("awaiting_approval", goal_id=str(gid), step=st["idx"])
            return {"ok": False, "error": "awaiting_approval",
                    "goal": get_goal(gid)["goal"], "runs": [],
                    "detail": "human_approval_required"}
        attempts = 0
        r = {"ok": False, "error": "not_run"}
        q = st["text"]
        while attempts <= max(0, int(retry)):
            attempts += 1
            try:
                r = al.run(q, max_steps=5, deadline_s=180)
            except Exception as exc:
                r = {"ok": False, "error": "%s: %s" % (
                    type(exc).__name__, str(exc)[:200])}
            _ans = str(r.get("answer") or "")
            if r.get("ok") and verify_step(_ans, st.get("verify") or ""):
                break
            q = ("重试（上次结果未通过验收：%s）：请重新完成任务，"
                 "必须真正满足任务要求。%s" % (
                     str(r.get("error") or _ans or "")[:200], st["text"]))
        ok = bool(r.get("ok")) and verify_step(
            str(r.get("answer") or ""), st.get("verify") or "")
        runs.append({"idx": st["idx"], "step": st["text"], "ok": ok,
                     "attempts": attempts,
                     "answer": str(r.get("answer") or r.get("error") or "")[:1000]})
        if ok:
            update_goal(gid, step=st["idx"])
            _audit("step_done", goal_id=str(gid), step=st["idx"],
                   attempts=attempts)
        else:
            update_goal(gid, status="blocked",
                        note="step %s failed after %s attempts: %s" % (
                            st["idx"], attempts,
                            str(r.get("error") or "")[:300]))
            _audit("blocked", goal_id=str(gid), step=st["idx"],
                   attempts=attempts)
            return {"ok": False, "goal": get_goal(gid)["goal"], "runs": runs,
                    "error": "step_failed", "blocked": True}
    cur = get_goal(gid)["goal"]
    if cur["steps"] and all(x["done"] for x in cur["steps"]):
        update_goal(gid, status="done")
        _audit("done", goal_id=str(gid))
    cur = get_goal(gid)["goal"]
    return {"ok": True, "goal": cur, "runs": runs,
            "detail": "goal_loop_completed"}




def resume_goal(gid):
    g = get_goal(gid)
    if not g.get("ok"):
        return g
    if g["goal"]["status"] != "blocked":
        return {"ok": False, "error": "goal_not_blocked",
                "status": g["goal"]["status"]}
    update_goal(gid, status="active", note="resumed by operator")
    _audit("resume", goal_id=str(gid))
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
