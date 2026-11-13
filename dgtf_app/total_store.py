# -*- coding: utf-8 -*-
"""总存储：把 Super Agent、DSH Agent 和 App 数据汇总到一个 SQLite。

只做只读汇总/索引，不替换各子系统自己的持久化：
- sa_sessions:  Super Agent 本地会话历史（来自 sessions_unified.sqlite3）
- dsh_conversations: DSH 对话记录（来自 dgtf_memory/dsh_conversations/*.json）
- app_records:  App 配置/会话状态/统一调度/绑定等（来自 agent_console 与 app_conversation_state.json）
"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE_DIR = ROOT / "dgtf_memory"
DB_PATH = STATE_DIR / "total_store.sqlite3"
SA_DB = STATE_DIR / "agent_console" / "sessions_unified.sqlite3"
DSH_CONV_DIR = STATE_DIR / "dsh_conversations"
AGENT_DIR = STATE_DIR / "agent_console"
APP_STATE = STATE_DIR / "app_conversation_state.json"
_LOCK = threading.RLock()
_LAST_SYNC = 0.0
_SYNCING = False


def _db():
    import sqlite3
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("CREATE TABLE IF NOT EXISTS meta ("
                 "k TEXT PRIMARY KEY, v TEXT NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS sa_sessions ("
                 "sid TEXT PRIMARY KEY, updated_at REAL, n INTEGER, "
                 "history TEXT NOT NULL, synced_at REAL NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS dsh_conversations ("
                 "cid TEXT PRIMARY KEY, session_id TEXT, title TEXT, "
                 "running INTEGER, updated_at REAL, data TEXT NOT NULL, "
                 "synced_at REAL NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS app_records ("
                 "key TEXT PRIMARY KEY, updated_at REAL, data TEXT NOT NULL, "
                 "synced_at REAL NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS tickets ("
                 "ticket_id TEXT PRIMARY KEY, task TEXT, mode TEXT, kind TEXT, "
                 "status TEXT, stage TEXT, attempt INTEGER, max_attempts INTEGER, "
                 "owner TEXT, local_session_id TEXT, dsh_session_id TEXT, "
                 "created REAL, updated REAL, final TEXT, last_error TEXT, "
                 "started_at REAL, finished_at REAL, duration_s REAL, "
                 "data TEXT NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS approvals ("
                 "approval_id TEXT PRIMARY KEY, kind TEXT, ticket_id TEXT, "
                 "job_id TEXT, session_id TEXT, command TEXT, reason TEXT, "
                 "status TEXT, created REAL, decided_at REAL, decided_by TEXT, "
                 "data TEXT NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS mandates ("
                 "mandate_id TEXT PRIMARY KEY, ticket_id TEXT, actor TEXT, "
                 "source TEXT, scope TEXT, reason TEXT, created REAL, "
                 "expires_at REAL, status TEXT, data TEXT NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS outbox ("
                 "id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_id TEXT, "
                 "kind TEXT, payload TEXT NOT NULL, status TEXT NOT NULL, "
                 "attempts INTEGER NOT NULL DEFAULT 0, created REAL, "
                 "updated REAL, next_at REAL, dedupe_key TEXT UNIQUE, "
                 "delivered_at REAL, last_error TEXT, "
                 "channel TEXT NOT NULL DEFAULT 'app', "
                 "delivery_result TEXT)")
    conn.commit()
    try:
        _cols = {str(r[1]) for r in conn.execute(
            "PRAGMA table_info(outbox)").fetchall()}
        if "delivered_at" not in _cols:
            conn.execute("ALTER TABLE outbox ADD COLUMN delivered_at REAL")
        if "last_error" not in _cols:
            conn.execute("ALTER TABLE outbox ADD COLUMN last_error TEXT")
        if "channel" not in _cols:
            conn.execute("ALTER TABLE outbox ADD COLUMN "
                         "channel TEXT NOT NULL DEFAULT 'app'")
        if "delivery_result" not in _cols:
            conn.execute("ALTER TABLE outbox ADD COLUMN delivery_result TEXT")
        _tcols = {str(r[1]) for r in conn.execute(
            "PRAGMA table_info(tickets)").fetchall()}
        for _c in ("started_at", "finished_at", "duration_s"):
            if _c not in _tcols:
                conn.execute("ALTER TABLE tickets ADD COLUMN " + _c + " REAL")
        conn.commit()
    except Exception:  # noqa: BLE001
        pass
    return conn


def _read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def _sync_sa(conn, now):
    count = 0
    if not SA_DB.is_file():
        return count
    try:
        import sqlite3
        src = sqlite3.connect("file:" + str(SA_DB) + "?mode=ro", uri=True,
                              timeout=15)
        rows = src.execute(
            "SELECT sid, updated_at, n, history FROM sessions").fetchall()
        src.close()
        for sid, updated_at, n, history in rows:
            conn.execute(
                "INSERT OR REPLACE INTO sa_sessions("
                "sid, updated_at, n, history, synced_at) VALUES(?,?,?,?,?)",
                (str(sid), float(updated_at or 0), int(n or 0),
                 str(history or "[]"), now))
            count += 1
    except Exception:  # noqa: BLE001
        pass
    return count


def _sync_dsh(conn, now):
    count = 0
    if not DSH_CONV_DIR.is_dir():
        return count
    for p in DSH_CONV_DIR.glob("*.json"):
        try:
            data = _read_json(p)
            if not isinstance(data, dict):
                continue
            cid = str(data.get("id") or p.stem)
            session_id = str(data.get("session_id") or "")
            title = str(data.get("title") or data.get("name") or "")[:300]
            conn.execute(
                "INSERT OR REPLACE INTO dsh_conversations("
                "cid, session_id, title, running, updated_at, data, synced_at) "
                "VALUES(?,?,?,?,?,?,?)",
                (cid, session_id, title,
                 1 if data.get("running") else 0,
                 float(data.get("updated_at") or p.stat().st_mtime),
                 json.dumps(data, ensure_ascii=False), now))
            count += 1
        except Exception:  # noqa: BLE001
            continue
    return count


def _sync_app(conn, now):
    records = {
        "app_conversation_state": APP_STATE,
        "agent_console_config": AGENT_DIR / "config.json",
        "agent_console_session_bindings": AGENT_DIR / "session_bindings.json",
        "agent_console_unified_control": AGENT_DIR / "super_agent_unified_control.json",
        "agent_console_unified_timeline_cache": AGENT_DIR / "unified_timeline_cache.json",
    }
    count = 0
    for key, path in records.items():
        p = Path(path)
        if not p.is_file():
            continue
        try:
            data = _read_json(p)
            if data is None:
                continue
            conn.execute(
                "INSERT OR REPLACE INTO app_records("
                "key, updated_at, data, synced_at) VALUES(?,?,?,?)",
                (key, float(p.stat().st_mtime),
                 json.dumps(data, ensure_ascii=False), now))
            count += 1
        except Exception:  # noqa: BLE001
            continue
    return count


_TERMINAL = ("done", "error", "timeout", "interrupted", "canceled")


def approval_create(record: dict) -> bool:
    """Persist one pending command/task approval."""
    if not isinstance(record, dict) or not record.get("approval_id"):
        return False
    try:
        conn = _db()
        conn.execute(
            "INSERT OR REPLACE INTO approvals("
            "approval_id, kind, ticket_id, job_id, session_id, command, "
            "reason, status, created, decided_at, decided_by, data) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (str(record.get("approval_id") or ""),
             str(record.get("kind") or ""),
             str(record.get("ticket_id") or ""),
             str(record.get("job_id") or ""),
             str(record.get("session_id") or ""),
             str(record.get("command") or "")[:2000],
             str(record.get("reason") or "")[:500],
             str(record.get("status") or "pending"),
             float(record.get("created") or time.time()),
             float(record.get("decided_at") or 0),
             str(record.get("decided_by") or ""),
             json.dumps(record, ensure_ascii=False)))
        conn.commit()
        conn.close()
        return True
    except Exception:  # noqa: BLE001
        return False


def approval_get(approval_id: str) -> dict:
    conn = _db()
    try:
        row = conn.execute(
            "SELECT approval_id, kind, ticket_id, job_id, session_id, command, "
            "reason, status, created, decided_at, decided_by FROM approvals "
            "WHERE approval_id=?", (str(approval_id or ""),)).fetchone()
        if not row:
            return {}
        keys = ("approval_id", "kind", "ticket_id", "job_id", "session_id",
                "command", "reason", "status", "created", "decided_at",
                "decided_by")
        return dict(zip(keys, row))
    finally:
        conn.close()


def approvals_list(limit: int = 20, status: str = "") -> list:
    limit = max(1, min(200, int(limit or 20)))
    conn = _db()
    try:
        if status:
            rows = conn.execute(
                "SELECT approval_id, kind, ticket_id, job_id, session_id, "
                "command, reason, status, created, decided_at, decided_by "
                "FROM approvals WHERE status=? ORDER BY created DESC LIMIT ?",
                (str(status), limit)).fetchall()
        else:
            rows = conn.execute(
                "SELECT approval_id, kind, ticket_id, job_id, session_id, "
                "command, reason, status, created, decided_at, decided_by "
                "FROM approvals ORDER BY created DESC LIMIT ?",
                (limit,)).fetchall()
        keys = ("approval_id", "kind", "ticket_id", "job_id", "session_id",
                "command", "reason", "status", "created", "decided_at",
                "decided_by")
        return [dict(zip(keys, r)) for r in rows]
    finally:
        conn.close()


def approval_decide(approval_id: str, approve: bool,
                    decided_by: str = "app-operator") -> dict:
    conn = _db()
    try:
        now = time.time()
        status = "approved" if approve else "rejected"
        conn.execute(
            "UPDATE approvals SET status=?, decided_at=?, decided_by=? "
            "WHERE approval_id=? AND status='pending'",
            (status, now, str(decided_by or "")[:120],
             str(approval_id or "")))
        conn.commit()
        row = conn.execute(
            "SELECT approval_id, kind, ticket_id, job_id, session_id, "
            "command, reason, status, created, decided_at, decided_by "
            "FROM approvals WHERE approval_id=?",
            (str(approval_id or ""),)).fetchone()
        keys = ("approval_id", "kind", "ticket_id", "job_id", "session_id",
                "command", "reason", "status", "created", "decided_at",
                "decided_by")
        return dict(zip(keys, row)) if row else {}
    finally:
        conn.close()


def mandate_create(mandate: dict) -> bool:
    """Persist one authorization mandate for a ticket."""
    if not isinstance(mandate, dict) or not mandate.get("mandate_id"):
        return False
    try:
        conn = _db()
        conn.execute(
            "INSERT OR REPLACE INTO mandates("
            "mandate_id, ticket_id, actor, source, scope, reason, created, "
            "expires_at, status, data) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (str(mandate.get("mandate_id") or ""),
             str(mandate.get("ticket_id") or ""),
             str(mandate.get("actor") or ""),
             str(mandate.get("source") or ""),
             str(mandate.get("scope") or ""),
             str(mandate.get("reason") or ""),
             float(mandate.get("created") or time.time()),
             float(mandate.get("expires_at") or 0),
             str(mandate.get("status") or "active"),
             json.dumps(mandate, ensure_ascii=False)))
        conn.commit()
        conn.close()
        return True
    except Exception:  # noqa: BLE001
        return False


def mandates_list(limit: int = 20) -> list:
    limit = max(1, min(200, int(limit or 20)))
    conn = _db()
    try:
        rows = conn.execute(
            "SELECT mandate_id, ticket_id, actor, source, scope, reason, "
            "created, expires_at, status FROM mandates "
            "ORDER BY created DESC LIMIT ?", (limit,)).fetchall()
        keys = ("mandate_id", "ticket_id", "actor", "source", "scope",
                "reason", "created", "expires_at", "status")
        return [dict(zip(keys, r)) for r in rows]
    finally:
        conn.close()


def ticket_upsert(run: dict) -> bool:
    """Persist/update one unified run as a durable ticket with timing metrics."""
    if not isinstance(run, dict) or not run.get("id"):
        return False
    now = time.time()
    try:
        conn = _db()
        tid = str(run.get("id") or "")
        status = str(run.get("status") or "")
        created = float(run.get("created") or now)
        prev = conn.execute(
            "SELECT started_at, finished_at FROM tickets WHERE ticket_id=?",
            (tid,)).fetchone()
        started = float(prev[0]) if prev and prev[0] else 0.0
        finished = float(prev[1]) if prev and prev[1] else 0.0
        if not started and status in ("running", "recovering", "working"):
            started = now
        if not finished and status in _TERMINAL:
            finished = now
        if not started and finished:
            started = created
        duration = max(0.0, finished - started) if (started and finished) else 0.0
        conn.execute(
            "INSERT OR REPLACE INTO tickets("
            "ticket_id, task, mode, kind, status, stage, attempt, max_attempts, "
            "owner, local_session_id, dsh_session_id, created, updated, final, "
            "last_error, started_at, finished_at, duration_s, data) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (tid, str(run.get("task") or ""),
             str(run.get("mode") or ""), str(run.get("kind") or ""),
             status,
             str(run.get("ticket_stage") or status or ""),
             int(run.get("attempt") or 1),
             int(run.get("max_attempts") or 2),
             str(run.get("owner") or "router"),
             str(run.get("local_session_id") or ""),
             str(run.get("dsh_session_id") or ""),
             created, now,
             str(run.get("final") or ""),
             str(run.get("last_error") or ""),
             started or None, finished or None, duration,
             json.dumps(run, ensure_ascii=False)))
        conn.commit()
        conn.close()
        return True
    except Exception:  # noqa: BLE001
        return False


def ticket_get(ticket_id: str) -> dict:
    conn = _db()
    try:
        row = conn.execute(
            "SELECT ticket_id, task, mode, kind, status, stage, attempt, "
            "max_attempts, owner, local_session_id, dsh_session_id, created, "
            "updated, final, last_error, started_at, finished_at, duration_s "
            "FROM tickets WHERE ticket_id=?",
            (str(ticket_id or ""),)).fetchone()
        if not row:
            return {}
        keys = ("ticket_id", "task", "mode", "kind", "status", "stage",
                "attempt", "max_attempts", "owner", "local_session_id",
                "dsh_session_id", "created", "updated", "final", "last_error",
                "started_at", "finished_at", "duration_s")
        return dict(zip(keys, row))
    finally:
        conn.close()


def tickets_list(limit: int = 20) -> list:
    limit = max(1, min(200, int(limit or 20)))
    conn = _db()
    try:
        rows = conn.execute(
            "SELECT ticket_id, task, mode, kind, status, stage, attempt, "
            "max_attempts, owner, local_session_id, dsh_session_id, created, "
            "updated, final, last_error, started_at, finished_at, duration_s "
            "FROM tickets ORDER BY updated DESC LIMIT ?", (limit,)).fetchall()
        keys = ("ticket_id", "task", "mode", "kind", "status", "stage",
                "attempt", "max_attempts", "owner", "local_session_id",
                "dsh_session_id", "created", "updated", "final", "last_error",
                "started_at", "finished_at", "duration_s")
        return [dict(zip(keys, r)) for r in rows]
    finally:
        conn.close()


def _pct(values, p):
    if not values:
        return 0.0
    vals = sorted(float(v) for v in values if v is not None)
    if not vals:
        return 0.0
    import math
    idx = int(math.ceil(p * len(vals))) - 1
    idx = max(0, min(len(vals) - 1, idx))
    return round(vals[idx], 3)


def ticket_metrics(days: int = 7) -> dict:
    """Aggregate ticket latency/attempt/status metrics from the total store."""
    try:
        days = max(1, min(90, int(days or 7)))
    except (TypeError, ValueError):
        days = 7
    cutoff = time.time() - days * 86400
    conn = _db()
    try:
        rows = conn.execute(
            "SELECT status, stage, attempt, duration_s FROM tickets "
            "WHERE created>=?", (cutoff,)).fetchall()
    finally:
        conn.close()
    durations = [float(r[3] or 0) for r in rows if float(r[3] or 0) > 0]
    status_counts = {}
    stage_counts = {}
    attempts = []
    for status, stage, attempt, _duration in rows:
        status_counts[str(status or "")] = int(status_counts.get(
            str(status or "")) or 0) + 1
        stage_counts[str(stage or "")] = int(stage_counts.get(
            str(stage or "")) or 0) + 1
        attempts.append(int(attempt or 1))
    total = len(rows)
    done = int(status_counts.get("done") or 0)
    return {
        "ok": True,
        "window_days": days,
        "total": total,
        "completed": done,
        "success_rate": round(done / total, 4) if total else 0.0,
        "p50_s": _pct(durations, 0.50),
        "p95_s": _pct(durations, 0.95),
        "avg_s": round(sum(durations) / len(durations), 3) if durations else 0.0,
        "avg_attempts": round(sum(attempts) / len(attempts), 2) if attempts else 0.0,
        "status_counts": status_counts,
        "stage_counts": stage_counts,
    }


def outbox_enqueue(ticket_id: str, kind: str, payload: dict,
                   dedupe_key: str = "", channel: str = "app") -> bool:
    """Enqueue one durable delivery/effect record (at-least-once index)."""
    ticket_id = str(ticket_id or "")
    kind = str(kind or "result")
    if not ticket_id:
        return False
    key = dedupe_key or (ticket_id + ":" + kind)
    now = time.time()
    try:
        conn = _db()
        conn.execute(
            "INSERT OR IGNORE INTO outbox("
            "ticket_id, kind, payload, status, attempts, created, updated, "
            "next_at, dedupe_key, channel) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (ticket_id, kind, json.dumps(payload or {}, ensure_ascii=False),
             "pending", 0, now, now, now, key,
             str(channel or "app")))
        conn.commit()
        conn.close()
        return True
    except Exception:  # noqa: BLE001
        return False


def outbox_list(limit: int = 50) -> list:
    limit = max(1, min(200, int(limit or 50)))
    conn = _db()
    try:
        rows = conn.execute(
            "SELECT id, ticket_id, kind, payload, status, attempts, created, "
            "updated, next_at, dedupe_key, delivered_at, last_error, "
            "channel, delivery_result "
            "FROM outbox ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        keys = ("id", "ticket_id", "kind", "payload", "status", "attempts",
                "created", "updated", "next_at", "dedupe_key",
                "delivered_at", "last_error", "channel", "delivery_result")
        out = []
        for r in rows:
            d = dict(zip(keys, r))
            try:
                d["payload"] = json.loads(d.get("payload") or "{}")
            except Exception:  # noqa: BLE001
                pass
            out.append(d)
        return out
    finally:
        conn.close()


def outbox_mark_sent(ticket_id: str, kind: str = "result") -> int:
    conn = _db()
    try:
        now = time.time()
        cur = conn.execute(
            "UPDATE outbox SET status='sent', updated=?, delivered_at=?, "
            "attempts=attempts+1 "
            "WHERE ticket_id=? AND kind=? AND status='pending'",
            (now, now, str(ticket_id or ""), str(kind or "result")))
        conn.commit()
        return int(cur.rowcount or 0)
    finally:
        conn.close()


def outbox_mark_sent_by_id(row_id: int,
                           delivery_result: dict | None = None) -> int:
    conn = _db()
    try:
        now = time.time()
        cur = conn.execute(
            "UPDATE outbox SET status='sent', updated=?, delivered_at=?, "
            "attempts=attempts+1, delivery_result=? "
            "WHERE id=? AND status='pending'",
            (now, now, json.dumps(delivery_result or {}, ensure_ascii=False),
             int(row_id)))
        conn.commit()
        return int(cur.rowcount or 0)
    finally:
        conn.close()


def outbox_mark_retry(row_id: int, error: str = "",
                      max_attempts: int = 5) -> dict:
    conn = _db()
    try:
        row = conn.execute(
            "SELECT attempts FROM outbox WHERE id=?", (int(row_id),)).fetchone()
        attempts = int((row or [0])[0] or 0)
        if attempts + 1 >= max_attempts:
            conn.execute(
                "UPDATE outbox SET status='failed', updated=?, attempts=?, "
                "last_error=? WHERE id=?",
                (time.time(), attempts + 1, str(error or "")[:500],
                 int(row_id)))
            conn.commit()
            return {"status": "failed", "attempts": attempts + 1}
        delay = min(60.0, float(2 ** (attempts + 1)))
        conn.execute(
            "UPDATE outbox SET status='pending', updated=?, attempts=?, "
            "next_at=?, last_error=? WHERE id=?",
            (time.time(), attempts + 1, time.time() + delay,
             str(error or "")[:500], int(row_id)))
        conn.commit()
        return {"status": "retry", "attempts": attempts + 1,
                "next_at": time.time() + delay}
    finally:
        conn.close()


def outbox_due(limit: int = 20) -> list:
    limit = max(1, min(100, int(limit or 20)))
    conn = _db()
    try:
        rows = conn.execute(
            "SELECT id, ticket_id, kind, payload, attempts, channel "
            "FROM outbox WHERE status='pending' AND next_at<=? "
            "ORDER BY id LIMIT ?", (time.time(), limit)).fetchall()
        out = []
        for r in rows:
            item = {"id": r[0], "ticket_id": r[1], "kind": r[2],
                    "attempts": r[4], "channel": r[5], "payload": {}}
            try:
                item["payload"] = json.loads(r[3] or "{}")
            except Exception:  # noqa: BLE001
                pass
            out.append(item)
        return out
    finally:
        conn.close()


def app_record_upsert(key: str, data: dict, updated_at: float | None = None) -> bool:
    """Durable App-level receipt/record in the total store."""
    key = str(key or "")
    if not key:
        return False
    try:
        conn = _db()
        conn.execute(
            "INSERT OR REPLACE INTO app_records(key, updated_at, data, synced_at) "
            "VALUES(?,?,?,?)",
            (key, float(updated_at or time.time()),
             json.dumps(data or {}, ensure_ascii=False), time.time()))
        conn.commit()
        conn.close()
        return True
    except Exception:  # noqa: BLE001
        return False


def sync_all(force: bool = False) -> dict:
    """同步三个来源到总存储；默认 120 秒内复用上次结果。"""
    global _LAST_SYNC
    now = time.time()
    with _LOCK:
        if not force and _LAST_SYNC and now - _LAST_SYNC < 120:
            return status(auto=False)
        conn = _db()
        try:
            n_sa = _sync_sa(conn, now)
            n_dsh = _sync_dsh(conn, now)
            n_app = _sync_app(conn, now)
            conn.execute("INSERT OR REPLACE INTO meta(k,v) VALUES("
                         "'last_sync', ?)", (str(now),))
            conn.commit()
            _LAST_SYNC = now
            return {
                "ok": True,
                "db": str(DB_PATH),
                "db_bytes": DB_PATH.stat().st_size if DB_PATH.exists() else 0,
                "sa_sessions": n_sa,
                "dsh_conversations": n_dsh,
                "app_records": n_app,
                "last_sync": now,
            }
        finally:
            conn.close()


def status(auto: bool = True) -> dict:
    """返回总存储状态；首次/过期时后台触发同步，避免阻塞接口。"""
    global _SYNCING
    if auto and (not _LAST_SYNC or time.time() - _LAST_SYNC > 120):
        if not _SYNCING:
            _SYNCING = True
            def _run():
                global _SYNCING
                try:
                    sync_all(force=True)
                finally:
                    _SYNCING = False
            threading.Thread(target=_run, daemon=True).start()
    conn = None
    counts = {"sa_sessions": 0, "dsh_conversations": 0, "app_records": 0,
              "tickets": 0, "mandates": 0, "approvals": 0,
              "outbox_pending": 0}
    try:
        conn = _db()
        for table in ("sa_sessions", "dsh_conversations", "app_records",
                      "tickets", "mandates", "approvals"):
            try:
                counts[table] = int(conn.execute(
                    "SELECT COUNT(*) FROM " + table).fetchone()[0])
            except Exception:  # noqa: BLE001
                pass
        try:
            counts["outbox_pending"] = int(conn.execute(
                "SELECT COUNT(*) FROM outbox WHERE status='pending'").fetchone()[0])
        except Exception:  # noqa: BLE001
            pass
        row = conn.execute(
            "SELECT v FROM meta WHERE k='last_sync'").fetchone()
        last = float(row[0]) if row else 0.0
    except Exception:  # noqa: BLE001
        last = 0.0
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:  # noqa: BLE001
                pass
    return {
        "ok": True,
        "db": str(DB_PATH),
        "db_bytes": DB_PATH.stat().st_size if DB_PATH.exists() else 0,
        "syncing": bool(_SYNCING),
        "last_sync": last,
        "counts": counts,
        "sources": {
            "super_agent": str(SA_DB),
            "dsh_agent": str(DSH_CONV_DIR),
            "app": str(APP_STATE),
        },
    }


def query(kind: str, limit: int = 20) -> dict:
    """从总存储读取索引记录；kind=sa|dsh|app。"""
    kind = str(kind or "").lower()
    limit = max(1, min(200, int(limit or 20)))
    conn = _db()
    try:
        if kind == "sa":
            rows = conn.execute(
                "SELECT sid, updated_at, n FROM sa_sessions "
                "ORDER BY updated_at DESC LIMIT ?", (limit,)).fetchall()
            return {"ok": True, "kind": "sa", "items": [
                {"id": r[0], "updated_at": r[1], "n": r[2]} for r in rows]}
        if kind == "dsh":
            rows = conn.execute(
                "SELECT cid, session_id, title, running, updated_at "
                "FROM dsh_conversations ORDER BY updated_at DESC LIMIT ?",
                (limit,)).fetchall()
            return {"ok": True, "kind": "dsh", "items": [
                {"id": r[0], "session_id": r[1], "title": r[2],
                 "running": bool(r[3]), "updated_at": r[4]} for r in rows]}
        if kind == "app":
            rows = conn.execute(
                "SELECT key, updated_at FROM app_records "
                "ORDER BY updated_at DESC LIMIT ?", (limit,)).fetchall()
            return {"ok": True, "kind": "app", "items": [
                {"id": r[0], "updated_at": r[1]} for r in rows]}
        return {"ok": False, "error": "unknown_kind"}
    finally:
        conn.close()
