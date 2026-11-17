# -*- coding: utf-8 -*-
"""Agent 控制台 ⇄ App 的受控桥接层。

只做三件事：
1. 懒加载 dgtf_super_agent.src（dry / v2main 两种后端）；
2. 跑 V1 式团队状态机（四子 Agent + 总 Agent）；
3. 返回可直接 JSON 序列化的报告。

不触碰 App 的任务链、引擎配置和 V1 主链。
"""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE_DIR = ROOT / "dgtf_memory" / "agent_console"
CONFIG_PATH = STATE_DIR / "config.json"
SESSION_DIR = STATE_DIR / "sessions"
SESSION_DB = STATE_DIR / "sessions_unified.sqlite3"
_SESSION_CACHE = {}
_SESSION_LOCK = threading.RLock()
_SESSION_DB_READY = False
_SESSION_MIGRATED = False
_SESSION_MIGRATING = False
BACKUP_DIR = STATE_DIR / "backups"
CHECKPOINT_DIR = STATE_DIR / "checkpoints"
_LOCK = threading.Lock()
_AUTO_ACTIVE = {}
_AUTO_LOCK = threading.Lock()
DEFAULT_CONFIG = {
    "mode": "super",
    "model": "deepseek-flash",
    "mcp_config": "",
    "backend": "dgtf_super_agent",
    "permission": "workspace-write",
    "rounds": 1,
    "outer_rounds": 0,
    "layer_spiral_rounds": 0,
    "layer_retrieval": "auto",
    "advanced_auto": True,
    "advanced_params_bridge": True,
    "dgtf_engine_bridge": True,
    "all_on_profile": True,
    "production_engine_enabled": True,
    "long_term_memory": True,
    "self_feedback": True,
    "answer_llm": True,
    "autonomy_enabled": True,
    "llm_base_url": "http://127.0.0.1:8773/v1",
    "llm_model": "local",
    "remote_base_url": "https://api.deepseek.com/v1",
    "remote_model": "deepseek-chat",
    "remote_key_env": "Super_Agent_API_KEY",
    "remote_api_enabled": True,
    "max_steps": 8,
    "max_tool_steps": 6,
    "thinking": "off",
    "self_review": True,
    "max_tokens": 80000,
    "max_wall_seconds": 300,
    "price_cny_per_m": 0.0,
    "v2main_migrated": True,
    "remote_api_enabled": False,
    "dsh_takeover": False,
    # 20261112：DSH 侧 agent-preset 工具重复注册（tool "read" is already
    # registered），session/create 与 session/prompt 全部失败，DSH 通道
    # 不可用。默认回落到本地 Super Agent 保证可用性；DSH 修好后在
    # 「Super Agent 配置」里勾回「DSH 接管」即可切回。
    "dsh_super_agent_takeover": False,
    "quality_threshold": 50,
}


def _ensure_path():
    import sys
    for p in (str(ROOT), str(ROOT / "dgtf_engine"), str(ROOT / "dgtf_super_agent")):
        if p not in sys.path:
            sys.path.insert(0, p)


def _version() -> str:
    _ensure_path()
    try:
        from dgtf_super_agent.src.version import VERSION
        return str(VERSION)
    except Exception:  # noqa: BLE001
        return "unknown"


def _v2_configured() -> bool:
    if not (ROOT / "meta_dgtf_agent" / "v2_team_runner.py").is_file():
        return False
    if os.getenv("Super_Agent_API_KEY") or os.getenv("DGTF_API_KEY") \
            or os.getenv("OPENAI_API_KEY"):
        return True
    env = ROOT / ".env"
    if not env.is_file():
        return False
    try:
        text = env.read_text(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        return False
    return ("API_KEY" in text) and ("=" in text)


def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    try:
        import json
        if CONFIG_PATH.is_file():
            raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                if str(raw.get("backend") or "") not in ("dry", "dgtf_super_agent", "dsh_current"):
                    raw["backend"] = "dgtf_super_agent"
                raw["unified_migrated"] = True
                if not raw.get("spiral_auto_migrated"):
                    raw["outer_rounds"] = 0
                    raw["layer_spiral_rounds"] = 0
                    raw["spiral_auto_migrated"] = True
                try:
                    CONFIG_PATH.write_text(json.dumps(raw, ensure_ascii=False, indent=2),
                                           encoding="utf-8")
                except Exception:
                    pass
                cfg.update(raw)
    except Exception:  # noqa: BLE001
        pass
    cfg["mode"] = "super"
    cfg["model"] = str(cfg.get("model") or "deepseek-flash")[:80]
    cfg["mcp_config"] = str(cfg.get("mcp_config") or "")[:500]
    cfg["backend"] = str({"v2main":"dgtf_super_agent","team":"dgtf_super_agent","unified":"dgtf_super_agent","dgtf_super_agent":"dgtf_super_agent","dry":"dry"}.get(str(cfg.get("backend")), "dgtf_super_agent"))
    cfg["permission"] = str(cfg.get("permission") if cfg.get("permission") in
                            ("read-only", "workspace-write", "danger-full-access", "approval")
                            else "workspace-write")
    cfg["rounds"] = max(1, min(6, int(cfg.get("rounds") or 1)))
    cfg["max_steps"] = max(1, min(32, int(cfg.get("max_steps") or 8)))
    cfg["max_tool_steps"] = max(1, min(20, int(cfg.get("max_tool_steps") or 6)))
    cfg["self_review"] = bool(cfg.get("self_review", True))
    cfg["thinking"] = ("on" if (str(cfg.get("thinking") or "off") == "on"
                                 and str(cfg.get("model") or "") == "deepseek-reasoner")
                       else "off")
    cfg["max_tokens"] = max(0, min(400000, int(cfg.get("max_tokens") or 0)))
    cfg["max_wall_seconds"] = max(0.0, min(3600.0, float(cfg.get("max_wall_seconds") or 0)))
    cfg["price_cny_per_m"] = max(0.0, min(10000.0, float(cfg.get("price_cny_per_m") or 0)))
    cfg["remote_api_enabled"] = bool(cfg.get("remote_api_enabled", False))
    # ★ 20261129：这个键原来没有规范化。两个坑一起补：
    #   ① 缺键时按「不接管」（与 DEFAULT_CONFIG、前端 === true 一致）；
    #   ② JSON 里若写成字符串 "false"，bool("false") 是 True —— 会被误判成「接管开」。
    #      字符串一律按字面量解析，别交给 bool()。
    _dst_v = cfg.get("dsh_super_agent_takeover", False)
    if isinstance(_dst_v, str):
        _dst_v = _dst_v.strip().lower() in ("1", "true", "yes", "on")
    cfg["dsh_super_agent_takeover"] = bool(_dst_v)
    cfg["quality_threshold"] = max(0, min(100, int(cfg.get("quality_threshold") or 50)))
    cfg["outer_rounds"] = max(0, min(4, int(cfg.get("outer_rounds") or 0)))
    cfg["layer_spiral_rounds"] = max(0, min(4, int(cfg.get("layer_spiral_rounds") or 0)))
    _ret = str(cfg.get("layer_retrieval") or "auto").lower()
    cfg["layer_retrieval"] = _ret if _ret in ("off", "local", "auto") else "auto"
    cfg["advanced_auto"] = bool(cfg.get("advanced_auto", True))
    cfg["advanced_params_bridge"] = bool(cfg.get("advanced_params_bridge", True))
    cfg["dgtf_engine_bridge"] = bool(cfg.get("dgtf_engine_bridge", True))
    cfg["all_on_profile"] = bool(cfg.get("all_on_profile", True))
    cfg["production_engine_enabled"] = bool(cfg.get("production_engine_enabled", True))
    cfg["long_term_memory"] = bool(cfg.get("long_term_memory", True))
    cfg["self_feedback"] = bool(cfg.get("self_feedback", True))
    cfg["answer_llm"] = bool(cfg.get("answer_llm", True))
    cfg["autonomy_enabled"] = bool(cfg.get("autonomy_enabled", True))
    cfg["llm_base_url"] = str(cfg.get("llm_base_url") or "http://127.0.0.1:8773/v1")
    cfg["llm_model"] = str(cfg.get("llm_model") or "local")
    cfg["remote_base_url"] = str(cfg.get("remote_base_url") or "https://api.deepseek.com/v1")
    cfg["remote_model"] = str(cfg.get("remote_model") or "deepseek-chat")
    cfg["remote_key_env"] = str(cfg.get("remote_key_env") or "Super_Agent_API_KEY")
    return cfg


def save_config(updates: dict) -> dict:
    cfg = load_config()
    updates = updates or {}
    if "backend" in updates:
        _b = {"v2main":"dgtf_super_agent","team":"dgtf_super_agent","unified":"dgtf_super_agent","dgtf_super_agent":"dgtf_super_agent","dry":"dry"}.get(str(updates.get("backend")), "dgtf_super_agent")
        cfg["backend"] = _b
    if "model" in updates:
        cfg["model"] = str(updates.get("model") or "deepseek-flash")[:80]
    if "mcp_config" in updates:
        cfg["mcp_config"] = str(updates.get("mcp_config") or "")[:500]
    if "permission" in updates and updates.get("permission") in (
            "read-only", "workspace-write", "danger-full-access", "approval"):
        cfg["permission"] = updates["permission"]
    if "max_tool_steps" in updates:
        try:
            cfg["max_tool_steps"] = max(1, min(20, int(updates.get("max_tool_steps") or 6)))
        except (TypeError, ValueError):
            pass
    if "self_review" in updates:
        cfg["self_review"] = bool(updates.get("self_review"))
    if "remote_api_enabled" in updates:
        cfg["remote_api_enabled"] = bool(updates.get("remote_api_enabled"))
    if "dsh_takeover" in updates:
        cfg["dsh_takeover"] = bool(updates.get("dsh_takeover"))
    if "dsh_super_agent_takeover" in updates:
        cfg["dsh_super_agent_takeover"] = bool(
            updates.get("dsh_super_agent_takeover"))
    if "quality_threshold" in updates:
        try:
            cfg["quality_threshold"] = max(0, min(100, int(updates.get("quality_threshold") or 50)))
        except (TypeError, ValueError):
            pass
    if "thinking" in updates:
        cfg["thinking"] = ("on" if (str(updates.get("thinking") or "off") == "on"
                                     and str(cfg.get("model") or "") == "deepseek-reasoner")
                           else "off")
    if "long_term_memory" in updates:
        cfg["long_term_memory"] = bool(updates.get("long_term_memory"))
    if "llm_base_url" in updates:
        cfg["llm_base_url"] = str(updates.get("llm_base_url") or "http://127.0.0.1:8773/v1")
    if "remote_base_url" in updates:
        cfg["remote_base_url"] = str(updates.get("remote_base_url") or "https://api.deepseek.com/v1")
    if "remote_model" in updates:
        cfg["remote_model"] = str(updates.get("remote_model") or "deepseek-chat")
    if "remote_key_env" in updates:
        cfg["remote_key_env"] = str(updates.get("remote_key_env") or "Super_Agent_API_KEY")
    if "llm_model" in updates:
        cfg["llm_model"] = str(updates.get("llm_model") or "local")
    if "autonomy_enabled" in updates:
        cfg["autonomy_enabled"] = bool(updates.get("autonomy_enabled"))
    if "answer_llm" in updates:
        cfg["answer_llm"] = bool(updates.get("answer_llm"))
    if "self_feedback" in updates:
        cfg["self_feedback"] = bool(updates.get("self_feedback"))
    if "production_engine_enabled" in updates:
        cfg["production_engine_enabled"] = bool(updates.get("production_engine_enabled"))
    if "all_on_profile" in updates:
        cfg["all_on_profile"] = bool(updates.get("all_on_profile"))
    if "dgtf_engine_bridge" in updates:
        cfg["dgtf_engine_bridge"] = bool(updates.get("dgtf_engine_bridge"))
    if "advanced_params_bridge" in updates:
        cfg["advanced_params_bridge"] = bool(updates.get("advanced_params_bridge"))
    if "advanced_auto" in updates:
        cfg["advanced_auto"] = bool(updates.get("advanced_auto"))
    if "layer_retrieval" in updates:
        _ret = str(updates.get("layer_retrieval") or "auto").lower()
        cfg["layer_retrieval"] = _ret if _ret in ("off", "local", "auto") else "auto"
    if "instructions" in updates:
        cfg["instructions"] = str(updates.get("instructions") or "")[:4000]
    for key, lo, hi, cast in (("rounds", 1, 6, int),
                              ("outer_rounds", 0, 4, int),
                              ("layer_spiral_rounds", 0, 4, int),
                              ("max_steps", 1, 32, int),
                              ("max_tokens", 0, 400000, int),
                              ("max_wall_seconds", 0.0, 3600.0, float),
                              ("price_cny_per_m", 0.0, 10000.0, float)):
        if key in updates:
            try:
                cfg[key] = max(lo, min(hi, cast(updates[key])))
            except (TypeError, ValueError):
                pass
    try:
        import json
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2),
                               encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    return cfg


def health() -> dict:
    return {
        "ok": True,
        "service": "meta-dgtf-agent",
        "version": _version(),
        "backends": {"dry": True, "dgtf_super_agent": True},
        "modes": ["team"],
        "config": load_config(),
        "state_dir": str(STATE_DIR.relative_to(ROOT).as_posix()),
        "note": "DGTF-Agent 后端服务；由 App 输入框按钮触发，结果显示在对话展开页内；不接管 V1 生产链。",
    }


def _build_team(backend: str, rounds: int, max_tokens: int = 0,
                max_wall_seconds: float = 0.0):
    _ensure_path()
    from dgtf_super_agent.src.team import StatefulChainTeam
    backend = (backend or "dry").strip().lower()
    if backend == "v2":
        from dgtf_super_agent.src.runtime_factory import build_v2_step_executor
        adapter, _llm = build_v2_step_executor(
            project_root=ROOT, env_root=ROOT, use_v1_prompts=False)
        execs = {p: adapter for p in ("0", "1", "both", "all")}
    else:
        from dgtf_super_agent.src.runtime import DryRunExecutor
        execs = {p: DryRunExecutor() for p in ("0", "1", "both", "all")}
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    return StatefulChainTeam(
        execs,
        rounds=max(1, min(6, int(rounds or 1))),
        max_tokens=max(0, int(max_tokens or 0)),
        max_wall_seconds=max(0.0, float(max_wall_seconds or 0)),
        checkpoint_path=STATE_DIR / ("team_" + backend + ".json"),
    )


def _run_v2_subprocess(question: str, rounds: int, max_tokens: int,
                         max_wall_seconds: float) -> dict:
    import json
    import subprocess
    import sys
    runner = ROOT / "meta_dgtf_agent" / "v2_team_runner.py"
    if not runner.is_file():
        raise RuntimeError("agent_v2_runner_missing")
    cmd = [sys.executable, str(runner),
           "--question", question,
           "--rounds", str(max(1, min(6, int(rounds or 1)))),
           "--max-tokens", str(max(0, int(max_tokens or 0))),
           "--max-wall", str(max(0.0, float(max_wall_seconds or 0)))]
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["DGTF_ELICIT_INTERACTIVE"] = "1"
    try:
        proc = subprocess.run(cmd, cwd=str(ROOT), env=env,
                              capture_output=True, text=True,
                              encoding="utf-8", errors="replace",
                              timeout=max(120.0, float(max_wall_seconds or 0) + 180.0))
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("agent_v2_timeout") from exc
    out = (proc.stdout or "").strip()
    if proc.returncode != 0 or not out:
        tail = (proc.stderr or proc.stdout or "")[-1200:]
        raise RuntimeError("agent_v2_failed: " + tail.replace("\n", " | "))
    try:
        data = json.loads(out.splitlines()[-1])
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError("agent_v2_bad_json: " + out[-500:]) from exc
    if not data.get("ok"):
        raise RuntimeError("agent_v2_failed: " + str(data.get("error") or ""))
    return data


def _clean_session_id(sid: str) -> str:
    import re
    import time
    sid = str(sid or "").strip()
    if re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", sid or ""):
        return sid
    return "auto-" + str(int(time.time() * 1000))


def _session_path(sid: str):
    """Legacy per-session file path (migration source / backups only)."""
    return SESSION_DIR / (sid + ".json")


def _session_db():
    """Open the unified session store and run one-time legacy migration."""
    global _SESSION_DB_READY, _SESSION_MIGRATED, _SESSION_MIGRATING
    import sqlite3
    SESSION_DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(SESSION_DB), timeout=15)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("CREATE TABLE IF NOT EXISTS sessions ("
                 "sid TEXT PRIMARY KEY, updated_at REAL NOT NULL, "
                 "n INTEGER NOT NULL, history TEXT NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS meta ("
                 "k TEXT PRIMARY KEY, v TEXT NOT NULL)")
    conn.commit()
    with _SESSION_LOCK:
        if not _SESSION_DB_READY:
            row = conn.execute(
                "SELECT v FROM meta WHERE k='legacy_migrated'").fetchone()
            _SESSION_MIGRATED = bool(row)
            _SESSION_DB_READY = True
        if not _SESSION_MIGRATED and not _SESSION_MIGRATING:
            _SESSION_MIGRATING = True
            threading.Thread(target=_session_migrate_background,
                             daemon=True).start()
    return conn


def _session_migrate_background() -> None:
    """Background one-time legacy import; never blocks the first UI read."""
    global _SESSION_MIGRATING, _SESSION_MIGRATED
    import sqlite3
    try:
        conn = sqlite3.connect(str(SESSION_DB), timeout=60)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("CREATE TABLE IF NOT EXISTS sessions ("
                     "sid TEXT PRIMARY KEY, updated_at REAL NOT NULL, "
                     "n INTEGER NOT NULL, history TEXT NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS meta ("
                     "k TEXT PRIMARY KEY, v TEXT NOT NULL)")
        _session_migrate_legacy(conn)
        conn.execute("INSERT OR REPLACE INTO meta(k,v) VALUES("
                     "'legacy_migrated', '1')")
        conn.commit()
        conn.close()
        _SESSION_MIGRATED = True
    except Exception:  # noqa: BLE001
        pass
    finally:
        _SESSION_MIGRATING = False


def _session_migrate_legacy(conn) -> None:
    """Import legacy <sid>.json session files into the unified DB once."""
    import time as _t
    if not SESSION_DIR.is_dir():
        return
    count = 0
    for p in SESSION_DIR.glob("*.json"):
        name = p.name
        if name.endswith(".unified.json") or ".trace." in name:
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if not isinstance(data, list) or not data:
                continue
            hist = list(data)[-30:]
            sid = p.stem
            conn.execute(
                "INSERT OR IGNORE INTO sessions(sid, updated_at, n, history) "
                "VALUES(?,?,?,?)",
                (sid, float(p.stat().st_mtime), len(hist),
                 json.dumps(hist, ensure_ascii=False)))
            with _SESSION_LOCK:
                _SESSION_CACHE[sid] = hist
            count += 1
        except Exception:  # noqa: BLE001
            continue
    try:
        conn.commit()
    except Exception:  # noqa: BLE001
        pass


def load_session(sid: str) -> list:
    sid = str(sid or "")
    if not sid:
        return []
    with _SESSION_LOCK:
        cached = _SESSION_CACHE.get(sid)
        if cached is not None:
            return list(cached)
    try:
        conn = _session_db()
        row = conn.execute(
            "SELECT history FROM sessions WHERE sid=?", (sid,)).fetchone()
        hist = []
        if row:
            hist = json.loads(row[0]) if row[0] else []
        elif SESSION_DIR.is_dir():
            p = _session_path(sid)
            if p.is_file():
                data = json.loads(p.read_text(encoding="utf-8"))
                hist = list(data if isinstance(data, list) else [])
                if hist:
                    conn.execute(
                        "INSERT OR REPLACE INTO sessions("
                        "sid, updated_at, n, history) VALUES(?,?,?,?)",
                        (sid, float(p.stat().st_mtime), len(hist[-30:]),
                         json.dumps(hist[-30:], ensure_ascii=False)))
                    conn.commit()
        conn.close()
        hist = list(hist or [])[-30:]
        with _SESSION_LOCK:
            _SESSION_CACHE[sid] = hist
        return list(hist)
    except Exception:  # noqa: BLE001
        pass
    return []


def save_session(sid: str, history: list) -> None:
    import time as _t
    sid = str(sid or "")
    if not sid:
        return
    hist = list(history or [])[-30:]
    now = _t.time()
    try:
        conn = _session_db()
        conn.execute(
            "INSERT OR REPLACE INTO sessions(sid, updated_at, n, history) "
            "VALUES(?,?,?,?)",
            (sid, now, len(hist), json.dumps(hist, ensure_ascii=False)))
        conn.commit()
        conn.close()
    except Exception:  # noqa: BLE001
        return
    with _SESSION_LOCK:
        _SESSION_CACHE[sid] = hist


def _list_sessions_legacy(limit: int) -> list:
    """Fallback while the one-time unified migration runs in the background."""
    rows = []
    limit = max(1, min(100, int(limit or 20)))
    try:
        if not SESSION_DIR.is_dir():
            return []
        files = sorted(SESSION_DIR.glob("*.json"),
                       key=lambda x: x.stat().st_mtime, reverse=True)
        for p in files[:max(40, limit * 5)]:
            if len(rows) >= limit:
                break
            try:
                hist = json.loads(p.read_text(encoding="utf-8"))
                if not isinstance(hist, list) or not hist:
                    continue
                last = hist[-1] if isinstance(hist[-1], dict) else {}
                rows.append({"id": p.stem,
                             "updated_at": p.stat().st_mtime,
                             "n": len(hist),
                             "last_task": str(last.get("task") or "")[:200],
                             "last_final": str(last.get("final") or "")[:300]})
            except Exception:  # noqa: BLE001
                continue
    except Exception:  # noqa: BLE001
        return []
    rows.sort(key=lambda x: x.get("updated_at") or 0, reverse=True)
    return rows[:limit]


def _ensure_sess_meta(conn) -> None:
    """幂等建 session_meta 表（重命名 / 置顶 / 软删除）。"""
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS session_meta ("
                     "sid TEXT PRIMARY KEY, title TEXT, "
                     "pinned INTEGER DEFAULT 0, deleted INTEGER DEFAULT 0)")
        conn.commit()
    except Exception:  # noqa: BLE001
        pass


def _ensure_run_status_column(conn) -> None:
    """幂等新增 `last_run_status` 列（running / done / error）。

    为什么需要：会话列表原本想按"活跃在前"排序，但 running 是运行时向 DSH
    查询得出的，**不是数据库字段**，SQL 层排不了 —— 只能保证已加载那一页内有序。
    把状态落库后，排序和分页才真正一致。
    """
    try:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(sessions)").fetchall()]
        if "last_run_status" not in cols:
            conn.execute("ALTER TABLE sessions ADD COLUMN last_run_status TEXT")
            conn.commit()
    except Exception:  # noqa: BLE001
        pass


def set_run_status(sid: str, status: str) -> bool:
    """回写某会话最近一次 run 的状态。失败静默 —— 状态是辅助信息，
    不能因为它写不进去就影响主链路。"""
    sid = str(sid or "").strip()
    if not sid:
        return False
    try:
        conn = _session_db()
        _ensure_run_status_column(conn)
        conn.execute("UPDATE sessions SET last_run_status = ? WHERE sid = ?",
                     (str(status or "")[:24], sid))
        conn.commit()
        return True
    except Exception:  # noqa: BLE001
        return False


def list_sessions_paged(offset: int = 0, limit: int = 30, q: str = "") -> dict:
    """会话库分页列表：搜索 + 置顶优先 + 过滤软删除。"""
    # ★ 上限 100 会让 list_sessions(200) 被静默截断（下拉实际只有 100 条）。
    #   放宽到 500；前端正常分页仍用 50，不受影响。
    limit = max(1, min(500, int(limit or 30)))
    offset = max(0, int(offset or 0))
    q = str(q or "").strip()
    conn = _session_db()
    _ensure_sess_meta(conn)
    _ensure_run_status_column(conn)
    where = ["s.n > 0", "COALESCE(m.deleted, 0) = 0"]
    args = []
    if q:
        where.append("(s.history LIKE ? OR COALESCE(m.title,'') LIKE ?)")
        like = "%" + q + "%"
        args += [like, like]
    base = ("FROM sessions s LEFT JOIN session_meta m ON s.sid = m.sid "
            "WHERE " + " AND ".join(where))
    try:
        total = conn.execute("SELECT COUNT(*) " + base, args).fetchone()[0]
        rows = conn.execute(
            "SELECT s.sid, s.updated_at, s.n, s.history, "
            "COALESCE(m.title,''), COALESCE(m.pinned,0), "
            "COALESCE(s.last_run_status,'') " + base +
            # ★ 活跃在前：running 优先 → 置顶 → 最近更新
            " ORDER BY (CASE WHEN s.last_run_status = 'running' THEN 1 ELSE 0 END) DESC, "
            "COALESCE(m.pinned,0) DESC, s.updated_at DESC "
            "LIMIT ? OFFSET ?", args + [limit, offset]).fetchall()
    finally:
        conn.close()
    items = []
    for sid, updated_at, n, raw, title, pinned, run_status in rows:
        last_task, preview = "", ""
        try:
            hist = json.loads(raw) if raw else []
            if hist:
                last_task = str(hist[-1].get("task") or "")[:120]
                preview = str(hist[-1].get("final") or "")[:160]
        except Exception:  # noqa: BLE001
            pass
        items.append({"sid": sid, "n": int(n or 0),
                      "updated_at": float(updated_at or 0),
                      "title": title or last_task or sid,
                      "last_task": last_task, "preview": preview,
                      "pinned": int(pinned or 0),
                      "status": str(run_status or "") or "done"})
    return {"items": items, "total": int(total or 0),
            "has_more": offset + len(items) < int(total or 0)}


_TEST_SID_PREFIXES = (
    "local-", "auto-", "sa-batch-", "sa-priority-", "worktree-check-",
    "local-fulltest", "probe-", "cot-probe", "sa-eval-", "dgtf-test",
    "recover-", "restart-",
)


def is_test_sid(sid: str) -> bool:
    """判断会话是否为自检/压测产生。

    会话库现有 9821 个会话，其中约 14% 是 `local-*` / `auto-*` / `probe-*`
    这类自检与压测留下的。它们混在真实对话里，是"会话库看起来乱"的主因。
    这里只做**标记**，不删除、不隐藏数据本身。
    """
    s = str(sid or "").strip()
    if not s:
        return False
    return any(s.startswith(p) for p in _TEST_SID_PREFIXES)


def set_session_meta(sid: str, title=None, pinned=None, deleted=None) -> dict:
    """更新会话元数据（重命名 / 置顶 / 软删除）。None = 不改该字段。"""
    sid = str(sid or "").strip()
    if not sid:
        return {"ok": False, "error": "sid 不能为空"}
    conn = _session_db()
    _ensure_sess_meta(conn)
    try:
        conn.execute("INSERT OR IGNORE INTO session_meta(sid) VALUES(?)", (sid,))
        sets, args = [], []
        if title is not None:
            sets.append("title = ?"); args.append(str(title)[:200])
        if pinned is not None:
            sets.append("pinned = ?"); args.append(1 if pinned else 0)
        if deleted is not None:
            sets.append("deleted = ?"); args.append(1 if deleted else 0)
        if sets:
            conn.execute("UPDATE session_meta SET " + ", ".join(sets) +
                         " WHERE sid = ?", args + [sid])
        conn.commit()
        row = conn.execute("SELECT title, pinned, deleted FROM session_meta "
                           "WHERE sid = ?", (sid,)).fetchone()
    finally:
        conn.close()
    return {"ok": True, "sid": sid,
            "title": (row[0] if row else ""),
            "pinned": int(row[1] or 0) if row else 0,
            "deleted": int(row[2] or 0) if row else 0}


def list_sessions(limit: int = 20) -> list:
    # ★ 上限原为 100，而调用方一直传 200 → 被静默截断，
    #   所以「载入历史会话」实际只有 100 条 SA，不是 200。
    limit = max(1, min(300, int(limit or 20)))
    try:
        _session_db().close()
    except Exception:  # noqa: BLE001
        pass
    # ★ 2026-11-17：`_SESSION_MIGRATED` 实际为 False，于是这个函数一直走
    #   `_list_sessions_legacy` —— **读 JSON 文件目录**，而 `list_sessions_paged`
    #   读的是 SQLite。两个数据源并存（9516 个 JSON / 9821 条 SQLite），
    #   导致「载入历史会话」既拿不到状态、上限还被 legacy 卡在 100 条。
    #   改为：SQLite 有数据就用它（含 status / 活跃排序），为空才退回 JSON。
    try:
        _pg = list_sessions_paged(0, limit, "")
        _items = _pg.get("items") or []
        if _items:
            return [{"id": x.get("sid"),
                     "updated_at": float(x.get("updated_at") or 0),
                     "n": int(x.get("n") or 0),
                     "last_task": str(x.get("last_task") or "")[:200],
                     "last_final": str(x.get("preview") or "")[:300],
                     "status": str(x.get("status") or "") or "done"}
                    for x in _items]
    except Exception:  # noqa: BLE001
        pass
    if not _SESSION_MIGRATED:
        return _list_sessions_legacy(limit)
    rows = []
    try:
        conn = _session_db()
        for sid, updated_at, n, raw, run_status in conn.execute(
                # ★ 与 list_sessions_paged 对齐：置顶优先，再按更新时间倒序。
                #   原来只按时间排，导致「载入历史会话」里置顶项不在最前。
                # ★ 与 list_sessions_paged 完全对齐：运行中 > 置顶 > 最近更新
                "SELECT s.sid, s.updated_at, s.n, s.history, "
                "COALESCE(s.last_run_status,'') FROM sessions s "
                "LEFT JOIN session_meta m ON s.sid = m.sid "
                "WHERE s.n > 0 "
                "ORDER BY (CASE WHEN s.last_run_status = 'running' THEN 1 ELSE 0 END) DESC, "
                "COALESCE(m.pinned,0) DESC, s.updated_at DESC LIMIT ?",
                (limit,)).fetchall():
            try:
                hist = json.loads(raw) if raw else []
                if not hist:
                    continue
                last = hist[-1] if isinstance(hist[-1], dict) else {}
                rows.append({"id": sid,
                             "updated_at": float(updated_at or 0),
                             "n": int(n or len(hist)),
                             "last_task": str(last.get("task") or "")[:200],
                             "last_final": str(last.get("final") or "")[:300]})
            except Exception:  # noqa: BLE001
                continue
        conn.close()
    except Exception:  # noqa: BLE001
        return []
    return rows[:limit]


def approve_autonomous(key: str, approval_id: str, approve: bool) -> bool:
    import json as _json
    key = str(key or "")
    with _AUTO_LOCK:
        proc = _AUTO_ACTIVE.get(key)
    if proc is None or proc.stdin is None:
        return False
    try:
        proc.stdin.write(_json.dumps({"approval_id": str(approval_id or ""),
                                      "approve": bool(approve)},
                                     ensure_ascii=False) + "\n")
        proc.stdin.flush()
        return True
    except Exception:  # noqa: BLE001
        return False


def elicitate_autonomous(key: str, elicit_id: str, action: str,
                         content=None) -> bool:
    import json as _json
    key = str(key or "")
    with _AUTO_LOCK:
        proc = _AUTO_ACTIVE.get(key)
    if proc is None or proc.stdin is None:
        return False
    try:
        proc.stdin.write(_json.dumps({"elicit_id": str(elicit_id or ""),
                                      "action": str(action or "decline"),
                                      "content": content or {}},
                                     ensure_ascii=False) + "\n")
        proc.stdin.flush()
        return True
    except Exception:  # noqa: BLE001
        return False


def load_agent_skill(name: str) -> dict:
    name = str(name or "").strip()
    if not name or "/" in name or "\\" in name or name.startswith("."):
        return {"ok": False, "error": "invalid_skill_name"}
    root = ROOT / "dgtf_memory" / "agent_skills" / name
    f = root / "SKILL.md"
    if not f.is_file():
        return {"ok": False, "error": "skill_not_found"}
    text = f.read_text(encoding="utf-8", errors="replace")
    title = ""
    for line in text.splitlines():
        if line.strip().startswith("#"):
            title = line.strip("# ").strip()
            break
    return {"ok": True, "name": name, "title": title[:200], "content": text[:30000]}


def test_mcp_config(path: str) -> dict:
    _ensure_path()
    from dgtf_super_agent.src.mcp_client import build_external_tools, load_mcp_servers
    p = Path(str(path or "")).resolve()
    root = ROOT.resolve()
    if not str(p).startswith(str(root)) or not p.is_file():
        return {"ok": False, "error": "mcp_config_not_allowed"}
    servers = load_mcp_servers(p)
    clients = []
    try:
        external, clients = build_external_tools(servers, timeout=10)
        return {"ok": True, "servers": list(servers), "tools": list(external),
                "count": len(external)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
    finally:
        for c in clients:
            try:
                c.close()
            except Exception:
                pass


def list_agent_skills() -> list:
    root = ROOT / "dgtf_memory" / "agent_skills"
    rows = []
    try:
        if root.is_dir():
            for d in sorted(root.iterdir()):
                f = d / "SKILL.md"
                if d.is_dir() and f.is_file():
                    title = ""
                    for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
                        if line.strip().startswith("#"):
                            title = line.strip("# ").strip()
                            break
                    rows.append({"name": d.name, "title": title[:200]})
    except Exception:
        return []
    return rows


def build_history_payload(history: list) -> dict:
    hist = list(history or [])
    older = hist[:-8]
    memory = ""
    for h in older[-20:]:
        if not isinstance(h, dict):
            continue
        memory += "- 任务：%s → 结论：%s\n" % (
            str(h.get("task") or "")[:200], str(h.get("final") or "")[:500])
    return {"history": hist[-8:], "memory": memory[-4000:]}


def rollback_backups(paths: list) -> dict:
    base = BACKUP_DIR.resolve()
    done = []
    failed = []
    for raw in reversed(list(paths or [])):
        try:
            p = Path(str(raw)).resolve()
            if not str(p).startswith(str(base)) or not p.is_file():
                failed.append({"path": str(raw), "error": "not_allowed"})
                continue
            rec = json.loads(p.read_text(encoding="utf-8"))
            target = (ROOT / str(rec.get("path") or "")).resolve()
            if not str(target).startswith(str(ROOT.resolve())):
                failed.append({"path": str(raw), "error": "bad_target"})
                continue
            if rec.get("existed"):
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(str(rec.get("content") or ""), encoding="utf-8")
            elif target.exists():
                target.unlink()
            p.unlink(missing_ok=True)
            done.append(str(rec.get("path") or ""))
        except Exception as exc:  # noqa: BLE001
            failed.append({"path": str(raw), "error": str(exc)})
    return {"ok": not failed, "restored": done, "failed": failed}


def trace_path(sid: str):
    return SESSION_DIR / (_clean_session_id(sid) + ".trace.ndjson")


def git_overview() -> dict:
    import subprocess
    try:
        st = subprocess.run(["git", "status", "--porcelain"], cwd=str(ROOT),
                            capture_output=True, text=True, encoding="utf-8",
                            errors="replace", timeout=15)
        lg = subprocess.run(["git", "log", "--oneline", "-5"], cwd=str(ROOT),
                            capture_output=True, text=True, encoding="utf-8",
                            errors="replace", timeout=15)
        return {"ok": st.returncode == 0,
                "status": (st.stdout or "").strip().splitlines()[:200],
                "log": (lg.stdout or "").strip().splitlines()[:20]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}


def production_latest() -> dict:
    """Adapt the latest real production packed artifact into unified V2 state."""
    import json
    import sys
    engine_dir = str(ROOT / "dgtf_engine")
    if engine_dir not in sys.path:
        sys.path.insert(0, engine_dir)
    try:
        from dgtf_v2.production_adapter import build_from_packed, find_latest_packed
        f = find_latest_packed(ROOT / "outputs")
        if f is None:
            return {"ok": False, "error": "no_packed_artifact"}
        packed = json.loads(f.read_text(encoding="utf-8", errors="replace"))
        out = build_from_packed(packed, run_id="production-" + f.stem[:60])
        stored = ""
        try:
            p = SESSION_DIR / (out["run_id"] + ".unified.json")
            p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
            stored = str(p)
        except Exception:
            stored = ""
        ex = out.get("execution") or {}
        return {"ok": True, "source": f.name, "stored": stored,
                "question": out.get("question"), "answer": out.get("answer"),
                "layers": (ex.get("mainchain") or {}).get("layers") or [],
                "schema": out.get("schema"), "review": out.get("review") or {}}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}


def unified_history(limit: int = 30) -> dict:
    """List persisted unified state snapshots."""
    import json
    rows = []
    try:
        files = sorted(SESSION_DIR.glob("*.unified.json"),
                       key=lambda x: x.stat().st_mtime, reverse=True)[:max(1, int(limit))]
        for f in files:
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
                ex = d.get("execution") or {}
                rows.append({
                    "session_id": f.name[:-len(".unified.json")],
                    "final_status": d.get("final_status") or "",
                    "single_state_machine": bool(d.get("single_state_machine")),
                    "phases": len((ex.get("agent") or {}).get("phases") or []),
                    "layers": list((ex.get("mainchain") or {}).get("layers") or []),
                    "review_repairs": int((ex.get("agent") or {}).get("review", {}).get("review_repairs") or 0),
                    "ts": f.stat().st_mtime})
            except Exception:
                continue
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
    return {"ok": True, "rows": rows}


def mainchain_unified_run(question: str) -> dict:
    """Run the V2 main-chain reference orchestrator under one unified state machine."""
    import sys
    q = str(question or "").strip()
    if not q:
        return {"ok": False, "error": "empty_question"}
    engine_dir = str(ROOT / "dgtf_engine")
    if engine_dir not in sys.path:
        sys.path.insert(0, engine_dir)
    try:
        from dgtf_v2.unified_runner import UnifiedMainchainRunner
        out = UnifiedMainchainRunner().run(q)
        snap = out.get("snapshot") or {}
        rep = out.get("report")
        stored = ""
        try:
            import json as _json
            import uuid as _uuid
            sid = "mainchain-" + _uuid.uuid4().hex[:10]
            snap["run_id"] = sid
            p = SESSION_DIR / (sid + ".unified.json")
            p.write_text(_json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")
            stored = str(p)
        except Exception:
            stored = ""
        return {"ok": True, "question": q,
                "unified": snap, "stored": stored,
                "quality": getattr(getattr(rep, "trace", None), "quality", 0.0),
                "stop_reason": getattr(getattr(rep, "trace", None), "stop_reason", "")}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}


def unified_state_machine(sid: str) -> dict:
    """Return one Super Agent state machine (Agent + main-chain layers)."""
    import json
    import sys
    raw = str(sid or "").strip()
    if not raw:
        return {"ok": False, "error": "empty_session_id"}
    p = trace_path(raw)
    if not p.is_file():
        return {"ok": False, "error": "not_found"}
    upath = SESSION_DIR / (raw + ".unified.json")
    try:
        if upath.is_file() and p.stat().st_mtime <= upath.stat().st_mtime:
            snap = json.loads(upath.read_text(encoding="utf-8"))
            return {"ok": True, "session_id": raw, "unified": snap,
                    "stored": str(upath), "playback": True}
    except Exception:
        pass
    engine_dir = str(ROOT / "dgtf_engine")
    if engine_dir not in sys.path:
        sys.path.insert(0, engine_dir)
    try:
        from dgtf_v2.agent_state_bridge import build_execution
        from dgtf_v2.unified_state_machine import UnifiedSuperAgentStateMachine
        ex = build_execution(p, raw)
        sm = UnifiedSuperAgentStateMachine(raw, "")
        sm.execution = ex
        sm.layers.attach_execution(ex)
        phases = [str(x.get("phase") or "") for x in ((ex.get("agent") or {}).get("phases") or [])]
        ordered = []
        for x in phases:
            if x and x not in ordered:
                ordered.append(x)
        if ordered:
            sm.layers.ingest_agent_execution(ex, max_phases=200)
            sm.mainchain_layers(ordered, {"source": "agent_phases"})
        if (ex.get("agent") or {}).get("review"):
            sm.review(ex["agent"]["review"])
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                ev = json.loads(line)
            except Exception:
                continue
            if ev.get("type") == "done":
                sm.agent_closed = True
                sm.final_status_override = str(ev.get("status") or "done")
        snap = sm.snapshot()
        stored = ""
        try:
            out = SESSION_DIR / (raw + ".unified.json")
            out.write_text(json.dumps(snap, ensure_ascii=False, indent=1),
                           encoding="utf-8")
            stored = str(out)
        except Exception:
            stored = ""
        return {"ok": True, "session_id": raw, "unified": snap,
                "stored": stored, "playback": False}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}


def unified_execution(sid: str) -> dict:
    """Build the shared V2 execution state from a Super Agent session trace."""
    import sys
    raw = str(sid or "").strip()
    if not raw:
        return {"ok": False, "error": "empty_session_id"}
    p = trace_path(raw)
    if not p.is_file():
        return {"ok": False, "error": "not_found"}
    engine_dir = str(ROOT / "dgtf_engine")
    if engine_dir not in sys.path:
        sys.path.insert(0, engine_dir)
    try:
        from dgtf_v2.agent_state_bridge import build_execution
        from dgtf_v2.layer_state_machine import LayerScheduler
        ex = build_execution(p, raw)
        sm = LayerScheduler("agent:" + raw)
        sm.attach_execution(ex)
        ingested = sm.ingest_agent_execution(ex)
        if (ex.get("agent") or {}).get("review"):
            sm.note_review(ex["agent"]["review"])
        sm.record_to_execution(ex)
        ex.setdefault("mainchain", {})["scheduler"] = sm.snapshot()
        return {"ok": True, "session_id": raw, "execution": ex,
                "mainchain": {"ingested_phases": ingested,
                              "layers": (ex.get("mainchain") or {}).get("layers") or [],
                              "review": (ex.get("mainchain") or {}).get("review") or {}}}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}


def fullchain_status(app_version: str = "") -> dict:
    """Aggregate App + Agent + V2 engine + state machine + review status."""
    import sys
    engine_dir = str(ROOT / "dgtf_engine")
    for _p in (str(ROOT), engine_dir):
        if _p not in sys.path:
            sys.path.insert(0, _p)
    components = {}
    ok = True
    try:
        from dgtf_v2.final_review import review_and_repair, is_negative
        from dgtf_v2.layer_state_machine import LayerScheduler
        from dgtf_v2.orchestrator import Orchestrator
        from dgtf_v2.review_hook import mainchain_review_enabled
        sm = LayerScheduler("fullchain")
        sm.note_review({"ok": True, "source": "fullchain"})
        snap = sm.snapshot()
        components["v2_engine"] = {
            "ok": True, "version": "V2.4.1", "path": "dgtf_engine/dgtf_v2",
            "final_review": callable(review_and_repair),
            "state_machine_review": bool(snap.get("review")),
            "orchestrator_review": hasattr(Orchestrator().run, "__call__"),
            "review_gray": bool(mainchain_review_enabled()),
        }
    except Exception as exc:  # noqa: BLE001
        ok = False
        components["v2_engine"] = {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
    try:
        from dgtf_super_agent.src.version import SEMVER as _agent_ver
        components["agent"] = {"ok": True, "version": "V" + str(_agent_ver)}
    except Exception as exc:  # noqa: BLE001
        ok = False
        components["agent"] = {"ok": False, "error": str(exc)}
    try:
        st = agent_stats(limit=50)
        components["review"] = {
            "ok": True, "review_repairs": st.get("review_repairs"),
            "runs_with_repair": st.get("runs_with_repair"),
            "repair_success_runs": st.get("repair_success_runs"),
            "repair_failed_runs": st.get("repair_failed_runs"),
            "repair_success_rate": st.get("repair_success_rate"),
        }
    except Exception as exc:  # noqa: BLE001
        ok = False
        components["review"] = {"ok": False, "error": str(exc)}
    components["app"] = {"ok": bool(app_version), "version": str(app_version or "")}
    score = 0
    alerts = []
    if components["app"].get("ok"):
        score += 20
    else:
        alerts.append("app_down")
    if components["agent"].get("ok"):
        score += 20
    else:
        alerts.append("agent_down")
    if components["v2_engine"].get("ok"):
        score += 30
    else:
        alerts.append("v2_engine_down")
    rate = float((components.get("review") or {}).get("repair_success_rate") or 0)
    score += int(round(30 * max(0.0, min(1.0, rate))))
    if rate < 0.5:
        alerts.append("repair_success_low")
    failed = int((components.get("review") or {}).get("repair_failed_runs") or 0)
    if failed > 0:
        alerts.append("repair_failed_runs")
    grade = "good" if score >= 85 else ("warn" if score >= 60 else "bad")
    return {"ok": ok, "schema": "meta_dgtf.fullchain.v1",
            "components": components,
            "health": {"score": score, "grade": grade, "alerts": alerts},
            "chain": ["app", "agent", "v2_engine", "review"]}


def _load_v2main_env() -> dict:
    """Load credentials through the single Super-Agent key policy."""
    import os
    p = ROOT / ".env"
    loaded = {}
    if p.is_file():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            s = line.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k and v and k not in os.environ:
                os.environ[k] = v
                loaded[k] = True
    try:
        from dgtf_app import llm_credentials as _lc
        _meta = _lc.apply_env()
        _key = _lc.api_key()
        _src = _lc.key_source()
    except Exception:
        _key, _src = "", ""
    if _key:
        os.environ["DEEPSEEK_API_KEY"] = _key
        os.environ["DGTF_API_KEY"] = _key
        os.environ["OPENAI_API_KEY"] = _key
        loaded["DEEPSEEK_API_KEY"] = _src
        loaded["DGTF_API_KEY"] = _src
        loaded["Super_Agent_API_KEY"] = _src
    return loaded


def _local_llm_available() -> bool:
    try:
        import json as _json
        import urllib.request as _ur
        d = _json.loads(_ur.urlopen("http://127.0.0.1:8773/v1/models",
                                    timeout=1.5).read().decode("utf-8", "replace"))
        return bool(d.get("data"))
    except Exception:
        return False


def _needs_remote_llm(task: str) -> bool:
    q = str(task or "")
    if len(q) >= 300:
        return True
    keys = ("深度", "研究", "论证", "报告", "方案", "代码", "调试", "证明",
            "数学", "分析", "对比", "规划", "为什么", "设计", "架构", "多步")
    return any(k in q for k in keys)


def _remote_daily_cap() -> int:
    import os as _os
    try:
        return max(0, int(_os.getenv("DGTF_V2MAIN_REMOTE_DAILY_CAP", "10") or 0))
    except Exception:
        return 10


def _remote_runs_24h() -> int:
    import json as _json
    import time as _time
    ledger = ROOT / "runs" / "v2main" / "cost_ledger.jsonl"
    now = _time.time()
    n = 0
    try:
        for line in (ledger.read_text(encoding="utf-8").splitlines() if ledger.is_file() else []):
            try:
                rec = _json.loads(line)
            except Exception:
                continue
            src = str(rec.get("source") or "")
            if "deepseek" in src and now - float(rec.get("ts") or 0) < 86400:
                n += 1
    except Exception:
        pass
    return n


def _remote_hourly_cap() -> int:
    import os as _os
    try:
        return max(0, int(_os.getenv("DGTF_V2MAIN_REMOTE_HOURLY_CAP", "3") or 0))
    except Exception:
        return 3


def _remote_runs_1h() -> int:
    import json as _json
    import time as _time
    ledger = ROOT / "runs" / "v2main" / "cost_ledger.jsonl"
    now = _time.time()
    n = 0
    try:
        for line in (ledger.read_text(encoding="utf-8").splitlines() if ledger.is_file() else []):
            try:
                rec = _json.loads(line)
            except Exception:
                continue
            src = str(rec.get("source") or "")
            if "deepseek" in src and now - float(rec.get("ts") or 0) < 3600:
                n += 1
    except Exception:
        pass
    return n


def _remote_token_budget() -> int:
    import os as _os
    try:
        return max(0, int(_os.getenv("DGTF_V2MAIN_REMOTE_TOKEN_BUDGET", "120000") or 0))
    except Exception:
        return 120000


def _remote_tokens_24h() -> int:
    import json as _json
    import time as _time
    ledger = ROOT / "runs" / "v2main" / "cost_ledger.jsonl"
    now = _time.time()
    n = 0
    try:
        for line in (ledger.read_text(encoding="utf-8").splitlines() if ledger.is_file() else []):
            try:
                rec = _json.loads(line)
            except Exception:
                continue
            src = str(rec.get("source") or "")
            if "deepseek" in src and now - float(rec.get("ts") or 0) < 86400:
                n += int((rec.get("cost") or {}).get("estimated_tokens") or 0)
    except Exception:
        pass
    return n


def _remote_allowed() -> bool:
    cap = _remote_daily_cap()
    hcap = _remote_hourly_cap()
    if cap and _remote_runs_24h() >= cap:
        return False
    if hcap and _remote_runs_1h() >= hcap:
        return False
    budget = _remote_token_budget()
    if budget and _remote_tokens_24h() >= budget:
        return False
    return True


def _deterministic_answer(task: str) -> str:
    import datetime as _dt
    import re as _re
    q = str(task or "").strip()
    if not q:
        return ""
    if "时间戳" in q and ("现在" in q or "当前" in q):
        return str(int(_dt.datetime.now().timestamp()))
    if "本月" in q or "这个月" in q:
        return _dt.datetime.now().strftime("%Y-%m")
    if "星期几" in q or "周几" in q:
        return "星期" + "一二三四五六日"[_dt.datetime.now().weekday()]
    if "今年" in q and ("哪一年" in q or "年份" in q):
        return str(_dt.datetime.now().year)
    if any(k in q for k in ("现在几点", "当前时间", "今天日期", "今天几号")):
        now = _dt.datetime.now()
        if "时间" in q or "几点" in q:
            return now.strftime("%Y-%m-%d %H:%M:%S")
        return now.strftime("%Y-%m-%d")
    m = _re.search(r"(?<![0-9.])([0-9][0-9+\-*/().%\s]{0,40})", q)
    if not m:
        return ""
    expr = m.group(1).strip()
    if not _re.search(r"[+\-*/%]", expr) or not _re.fullmatch(r"[0-9+\-*/().%\s]+", expr):
        return ""
    try:
        val = eval(expr, {"__builtins__": {}}, {})  # digits/operators only, guarded above
        if isinstance(val, float) and val.is_integer():
            val = int(val)
        return str(val)
    except Exception:
        return ""


def _is_workspace_task(task: str) -> bool:
    q = str(task or "").strip()
    if not q or len(q) > 200:
        return False
    keys = ("检查工作区", "查看工作区", "列出", "读取", "搜索", "查找", "检索",
            "文件", "目录", "README", "CHANGELOG", "统计", "数量", "多少个",
            "有多少", "顶层", "文件列表")
    return any(k in q for k in keys) and not any(
        k in q for k in ("深度", "研究", "论证", "代码", "调试", "证明", "架构"))


def _v2main_workspace_context(task: str) -> str:
    """Small read-only workspace context so V2 LLM answers are grounded."""
    q = str(task or "")
    if not any(k in q for k in (
            "项目", "工作区", "README", "代码", "架构", "目录", "文件",
            "分析", "总结", "仓库", "模块", "实现", "入口")):
        return ""
    root = ROOT
    parts = []
    try:
        top = sorted([p.name + ("/" if p.is_dir() else "")
                      for p in root.iterdir()
                      if not p.name.startswith(".") and p.name not in (
                          "archive", "outputs", "runs", "dgtf_memory")])[:60]
        if top:
            parts.append("工作区顶层：" + "、".join(top))
    except Exception:
        pass
    try:
        readme = (root / "README.md")
        if readme.is_file():
            txt = readme.read_text(encoding="utf-8", errors="replace")
            parts.append("README 摘录：\n" + txt[:5000])
    except Exception:
        pass
    try:
        layout = (root / "PROJECT_LAYOUT.md")
        if layout.is_file():
            txt = layout.read_text(encoding="utf-8", errors="replace")
            parts.append("项目布局摘录：\n" + txt[:2200])
    except Exception:
        pass
    return "\n\n".join(parts)[:9000]


def _v2main_answer_grounded(answer: str) -> bool:
    text = str(answer or "")
    if not text.strip():
        return False
    return any(k in text for k in (
        "Meta-DGTF", "DGTF", "Super Agent", "README", "dgtf_app",
        "引擎", "V2.4", "工作台", "推理"))


def _v2main_evidence_answer(task: str, context: str) -> str:
    try:
        from dgtf_app import llm_credentials as _lc_ev
        _lc_ev.apply_env()
        from dgtf_super_agent.src.llm import OpenAICompatibleClient as _LLM_EV
        _client = _LLM_EV(base_url=_lc_ev.base_url(),
                          model=_lc_ev.model(), timeout=60.0)
        system = (
            "你是 Super Agent 的证据型回答器。只依据用户提供的工作区证据作答，"
            "不要声称未读取，不要编造。回答要先给结论，再列 2-4 条带文件出处的依据。")
        user = ("【工作区证据】\n" + str(context or "")[:8000] +
                "\n\n【用户问题】\n" + str(task or ""))
        return str(_client.complete(system, user) or "").strip()
    except Exception:
        return ""


def _v2main_llm_target(task: str = "") -> tuple[str, str, str]:
    import os as _os
    base = _os.getenv("DGTF_V2MAIN_LLM_BASE_URL") or ""
    model = _os.getenv("DGTF_V2MAIN_LLM_MODEL") or ""
    if base and model:
        return base, model, "env"
    try:
        from dgtf_app import llm_credentials as _lc
        _lc.apply_env()
        _key = _lc.api_key()
        _base = _lc.base_url()
        _model = _lc.model()
    except Exception:
        _key, _base, _model = "", "", ""
    _remote = bool(_key) and bool(_remote_allowed()) and bool(
        load_config().get("remote_api_enabled"))
    prefer_local = str(_os.getenv("DGTF_V2MAIN_LOCAL_FIRST", "1")) != "0"
    if prefer_local and _local_llm_available() and not _needs_remote_llm(task):
        return "http://127.0.0.1:8773/v1", "local", "local_simple"
    if prefer_local and _local_llm_available() and _needs_remote_llm(task):
        if _remote:
            return _base, _model, "super_agent_remote"
        return "http://127.0.0.1:8773/v1", "local", "local_complex"
    if _remote:
        return _base, _model, "super_agent_remote"
    base = _os.getenv("DGTF_BASE_URL") or "https://api.deepseek.com/v1"
    model = _model if _key else "local"
    return base, model, "super_agent_remote" if _key else "fallback"


def _v2main_local_retry(task: str):
    if not _local_llm_available():
        return None
    try:
        from dgtf_super_agent.src.llm import OpenAICompatibleClient as _LLM
        from dgtf_super_agent.src.v2_chain_runner import run_auto_chain
        snap, path = run_auto_chain(task, ROOT, ROOT / "runs" / "v2main",
                                    llm=_LLM(base_url="http://127.0.0.1:8773/v1",
                                             model="local", timeout=30.0))
        return snap, path, "local_fallback"
    except Exception:
        return None


def _local_result_weak(snap: dict) -> bool:
    if not isinstance(snap, dict):
        return True
    if snap.get("status") != "done":
        return True
    review = snap.get("review") or {}
    if isinstance(review, dict) and review.get("negative"):
        return True
    return len(str(snap.get("answer") or "").strip()) < 20


def _v2main_quality(snap: dict) -> int:
    if not isinstance(snap, dict):
        return 0
    lanes = snap.get("lanes") or []
    if lanes and str((lanes[0] or {}).get("lane") or "") in ("deterministic", "workspace_auto"):
        return 100
    score = 0
    if snap.get("status") == "done":
        score += 50
    answer = str(snap.get("answer") or "").strip()
    score += min(25, len(answer) // 40)
    review = snap.get("review") or {}
    if isinstance(review, dict) and not review.get("negative"):
        score += 15
    if len(snap.get("lanes") or []) >= 4:
        score += 10
    if not (snap.get("errors") or []):
        score += 5
    return min(100, score)


def _quality_threshold() -> int:
    import os as _os
    raw = _os.getenv("DGTF_V2MAIN_QUALITY_THRESHOLD")
    if raw:
        try:
            return max(0, min(100, int(raw)))
        except Exception:
            pass
    try:
        return max(0, min(100, int(load_config().get("quality_threshold") or 50)))
    except Exception:
        return 50


def _v2main_remote_retry(task: str):
    import os as _os
    if not bool(load_config().get("remote_api_enabled")) or not _remote_allowed():
        return None
    try:
        from dgtf_app import llm_credentials as _lc
        _lc.apply_env()
        _key = _lc.api_key()
        _base = _lc.base_url()
        _model = _lc.model()
    except Exception:
        _key, _base, _model = "", "", ""
    if not _key:
        return None
    try:
        from dgtf_super_agent.src.llm import OpenAICompatibleClient as _LLM
        from dgtf_super_agent.src.v2_chain_runner import run_auto_chain
        snap, path = run_auto_chain(task, ROOT, ROOT / "runs" / "v2main",
                                    llm=_LLM(base_url=_base, model=_model,
                                             timeout=60.0),
                                    budget_tokens=int(_os.getenv("DGTF_V2MAIN_BUDGET_TOKENS", "20000") or 0))
        return snap, path, "super_agent_quality"
    except Exception:
        return None


def v2main_run(task: str, mode: str = "auto") -> dict:
    """Run the standalone Super Agent V2 main chain on the workspace.

    Uses only dgtf_super_agent.src (A). No DGTF-V2 production engine imports.
    """
    q = str(task or "").strip()
    if not q:
        return {"ok": False, "error": "task_required"}
    try:
        import sys
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        _load_v2main_env()
        mm = str(mode or "auto")
        _det = _deterministic_answer(q) if mm in ("auto", "llm") else ""
        if _det:
            import json as _json
            import time as _time
            import uuid as _uuid
            rid = "det-" + _uuid.uuid4().hex[:10]
            snap = {"schema": "meta_dgtf.super_agent.v2_mainchain.v1",
                    "run_id": rid, "task": q, "status": "done",
                    "lanes": [{"lane": "deterministic", "status": "done",
                               "chars": len(_det), "output": _det}],
                    "answer": _det, "review": {"negative": False,
                                              "text": "确定性任务，零模型"},
                    "errors": [], "cached": False,
                    "cost": {"calls": 0, "hits": 0, "estimated_tokens": 0,
                             "estimated_saved_tokens": 0}}
            path = ROOT / "runs" / "v2main" / (rid + ".json")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(_json.dumps(snap, ensure_ascii=False, indent=1),
                            encoding="utf-8")
            _llm_source = "deterministic"
        elif mm == "auto" and _is_workspace_task(q):
            from dgtf_super_agent.src.v2_chain_runner import run_workspace_chain
            snap, path = run_workspace_chain(q, ROOT, ROOT / "runs" / "v2main")
            _llm_source = "workspace_auto"
        elif mm == "auto":
            import os as _os
            from dgtf_super_agent.src.llm import OpenAICompatibleClient as _LLM
            from dgtf_super_agent.src.v2_chain_runner import run_auto_chain
            _base, _model, _llm_source = _v2main_llm_target(q)
            _ctx = _v2main_workspace_context(q)
            _llm_task = (("【系统已读取的工作区证据，请直接作为事实引用，"
                          "不要声称尚未读取】\n" + _ctx +
                          "\n\n【用户任务】\n" + q) if _ctx else q)
            _budget = int(_os.getenv("DGTF_V2MAIN_BUDGET_TOKENS", "20000") or 0)
            _timeout = 30.0 if "127.0.0.1" in _base or "localhost" in _base else 60.0
            snap, path = run_auto_chain(_llm_task, ROOT, ROOT / "runs" / "v2main",
                                        llm=_LLM(base_url=_base, model=_model,
                                                 timeout=_timeout),
                                        budget_tokens=_budget)
            snap["workspace_context"] = bool(_ctx)
            if _llm_source in ("super_agent_remote", "deepseek_complex") and (snap.get("status") != "done"
                                                       or snap.get("mode") == "workspace"):
                _retry = _v2main_local_retry(q)
                if _retry and _retry[0].get("status") == "done":
                    snap, path, _llm_source = _retry
        elif mm == "llm":
            import os as _os
            from dgtf_super_agent.src.llm import OpenAICompatibleClient
            from dgtf_super_agent.src.v2_chain_runner import run_llm_chain
            _base, _model, _llm_source = _v2main_llm_target(q)
            _ctx = _v2main_workspace_context(q)
            _llm_task = (("【系统已读取的工作区证据，请直接作为事实引用，"
                          "不要声称尚未读取】\n" + _ctx +
                          "\n\n【用户任务】\n" + q) if _ctx else q)
            _timeout = 30.0 if "127.0.0.1" in _base or "localhost" in _base else 60.0
            _llm = OpenAICompatibleClient(base_url=_base, model=_model,
                                          timeout=_timeout)
            _budget = int(_os.getenv("DGTF_V2MAIN_BUDGET_TOKENS", "20000") or 0)
            try:
                snap, path = run_llm_chain(_llm_task, ROOT, ROOT / "runs" / "v2main",
                                           llm=_llm, max_tool_steps=2,
                                           budget_tokens=_budget)
                snap["workspace_context"] = bool(_ctx)
            except Exception:
                _retry = _v2main_local_retry(q)
                if not _retry:
                    raise
                snap, path, _llm_source = _retry
            if _llm_source not in ("local_simple", "local_complex", "local_fallback") and snap.get("status") != "done":
                _retry = _v2main_local_retry(q)
                if _retry and _retry[0].get("status") == "done":
                    snap, path, _llm_source = _retry
        else:
            from dgtf_super_agent.src.v2_chain_runner import run_workspace_chain
            snap, path = run_workspace_chain(q, ROOT, ROOT / "runs" / "v2main")
        try:
            _ctx_used = str(locals().get("_ctx") or "")
            if (_ctx_used and mm in ("auto", "llm")
                    and str(snap.get("answer") or "").strip()
                    and not _v2main_answer_grounded(snap.get("answer") or "")):
                from dgtf_super_agent.src.v2_chain_runner import (
                    run_workspace_chain as _ws_chain)
                _ws_snap, _ws_path = _ws_chain(q, ROOT, ROOT / "runs" / "v2main")
                if _ws_snap.get("answer"):
                    _ev_answer = _v2main_evidence_answer(q, _ctx_used)
                    snap = _ws_snap
                    path = _ws_path
                    if _ev_answer:
                        snap["answer"] = _ev_answer
                        _llm_source = "workspace_evidence"
                        snap["fallback_reason"] = "workspace_evidence"
                    else:
                        _llm_source = "workspace_grounded"
                        snap["fallback_reason"] = "workspace_grounded"
                    snap["workspace_context"] = True
        except Exception:
            pass
        if str(locals().get("_llm_source", "")).startswith("local") and _local_result_weak(snap):
            _retry = _v2main_local_retry(q)
            if _retry and _retry[0].get("status") == "done":
                snap, path, _llm_source = _retry
                _llm_source = "local_retry"
        if (str(locals().get("_llm_source", "")).startswith("local")
                and _v2main_quality(snap) < _quality_threshold()):
            _remote = _v2main_remote_retry(q)
            if _remote and _v2main_quality(_remote[0]) > _v2main_quality(snap):
                snap, path, _llm_source = _remote
        try:
            import json as _json
            import time as _time
            ledger = ROOT / "runs" / "v2main" / "cost_ledger.jsonl"
            ledger.parent.mkdir(parents=True, exist_ok=True)
            rec = {"ts": _time.time(), "run_id": snap.get("run_id"),
                   "source": locals().get("_llm_source", "workspace"),
                   "cached": bool(snap.get("cached")),
                "quality": _v2main_quality(snap),
                   "cost": snap.get("cost") or {}}
            with ledger.open("a", encoding="utf-8") as f:
                f.write(_json.dumps(rec, ensure_ascii=False) + "\n")
        except Exception:
            pass
        errs = snap.get("errors") or []
        err_text = "; ".join(str(x.get("error") or "") for x in errs if x.get("error"))
        return {"ok": snap.get("status") == "done",
                "run_id": snap.get("run_id"),
                "status": snap.get("status"),
                "lanes": [x.get("lane") for x in (snap.get("lanes") or [])],
                "answer": str(snap.get("answer") or "")[:4000],
                "review": snap.get("review") or {},
                "errors": errs,
                "error": err_text,
                "saved": str(path),
                "llm_source": locals().get("_llm_source", ""),
                "cached": bool(snap.get("cached")),
                "quality": _v2main_quality(snap),
                "schema": snap.get("schema"),
                "mode": snap.get("mode") or mm,
                "fallback_reason": snap.get("fallback_reason") or "",
                "workspace_context": bool(locals().get("_ctx"))}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}


def v2main_history(limit: int = 30) -> dict:
    """List standalone V2 main-chain run snapshots (no DGTF engine)."""
    import json
    rows = []
    try:
        root = ROOT / "runs" / "v2main"
        files = sorted(root.glob("*.json"), key=lambda x: x.stat().st_mtime,
                       reverse=True) if root.is_dir() else []
        for f in files[:max(1, int(limit))]:
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
                rows.append({
                    "run_id": d.get("run_id") or f.stem,
                    "status": d.get("status") or "",
                    "lanes": [x.get("lane") for x in (d.get("lanes") or [])],
                    "answer_chars": len(str(d.get("answer") or "")),
                    "mode": d.get("mode") or "",
                    "fallback_reason": d.get("fallback_reason") or "",
                    "review_repairs": int((d.get("review") or {}).get("review_repairs") or 0),
                    "ts": f.stat().st_mtime})
            except Exception:
                continue
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
    return {"ok": True, "rows": rows}


def v2main_llm_status() -> dict:
    """Report whether the standalone V2 chain can use a real LLM."""
    import sys
    _load_v2main_env()
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    try:
        from dgtf_app import llm_credentials as _lc
        _lc.apply_env()
        key = _lc.api_key()
        key_source = _lc.key_source()
        base = _lc.base_url()
        model = _lc.model()
    except Exception:
        key, key_source, base, model = "", "", "", ""
    local = ""
    try:
        import urllib.request as _u
        with _u.urlopen("http://127.0.0.1:8773/v1/models", timeout=3) as _r:
            local = "http://127.0.0.1:8773/v1" if _r.status == 200 else ""
    except Exception:
        local = ""
    configured = bool(key) or bool(local)
    return {"ok": True, "configured": configured,
            "api_key_env": key_source or "Super_Agent_API_KEY",
            "credential_policy": "super_agent_key_only",
            "base_url": (base if key else (local or base)),
            "model": (model if key else ("local" if local else model)),
            "local_endpoint": local,
            "remote_api_enabled": bool(load_config().get("remote_api_enabled")),
            "hint": ("" if configured else
                     "设置 Super_Agent_API_KEY 或启动 127.0.0.1:8773 本地模型")}


def v2main_export(limit: int = 20) -> dict:
    import json as _json
    import time as _time
    root = ROOT / "runs" / "v2main"
    files = sorted(root.glob("*.json"), key=lambda x: x.stat().st_mtime,
                   reverse=True)[:max(1, min(100, int(limit or 20)))] if root.is_dir() else []
    runs = []
    for f in files:
        try:
            runs.append(_json.loads(f.read_text(encoding="utf-8")))
        except Exception:
            continue
    return {"ok": True, "generated_at": _time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "runs": runs, "cost": v2main_cost()}


def v2main_cost_report() -> dict:
    import json as _json
    import time as _time
    d = v2main_cost()
    d["report"] = True
    d["generated_at"] = _time.strftime("%Y-%m-%dT%H:%M:%S%z")
    d["app_version"] = VERSION if "VERSION" in globals() else ""
    report_dir = ROOT / "runs" / "v2main" / "cost_reports"
    report_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(report_dir.glob("*.json"), key=lambda x: x.stat().st_mtime)
    previous = {}
    try:
        previous = _json.loads(files[-1].read_text(encoding="utf-8")) if files else {}
    except Exception:
        previous = {}
    keys = ("calls", "hits", "estimated_saved_tokens", "cache_entries",
            "run_cache_entries", "remote_runs_24h", "remote_tokens_24h")
    d["previous"] = {k: previous.get(k) for k in keys if k in previous}
    d["delta"] = {k: int(d.get(k) or 0) - int(previous.get(k) or 0) for k in keys}
    path = report_dir / (_time.strftime("%Y%m%d_%H%M%S") + ".json")
    try:
        path.write_text(_json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        d["saved_report"] = str(path)
    except Exception:
        pass
    return d


def v2main_health() -> dict:
    """Health for the standalone V2 main chain."""
    s = v2main_stats()
    if not s.get("ok"):
        return s
    total = int(s.get("total") or 0)
    done = int(s.get("done") or 0)
    errors = int(s.get("error") or 0)
    avg = float(s.get("avg_chars") or 0)
    done_rate = done / max(1, total)
    score = int(round(done_rate * 70 + min(1.0, avg / 500.0) * 30))
    alerts = []
    if errors:
        alerts.append("runs_error")
    if total and done_rate < 0.8:
        alerts.append("done_rate_low")
    if total and avg < 40:
        alerts.append("avg_answer_short")
    grade = "good" if score >= 85 else ("warn" if score >= 60 else "bad")
    return {"ok": True, "score": score, "grade": grade, "alerts": alerts,
            "done_rate": round(done_rate, 3), "avg_chars": avg,
            "total": total, "done": done, "error": errors}


def _log_cost_alerts(alerts) -> int:
    import json as _json
    import time as _time
    items = [str(x) for x in (alerts or []) if str(x)]
    if not items:
        return 0
    path = ROOT / "runs" / "v2main" / "cost_alerts.jsonl"
    key = ",".join(sorted(items))
    try:
        last = ""
        if path.is_file():
            lines = path.read_text(encoding="utf-8").splitlines()
            if lines:
                last = ",".join(sorted(_json.loads(lines[-1]).get("alerts") or []))
        if key != last:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as f:
                f.write(_json.dumps({"ts": _time.time(), "alerts": items},
                                    ensure_ascii=False) + "\n")
    except Exception:
        pass
    try:
        return sum(1 for _ in path.open(encoding="utf-8"))
    except Exception:
        return 0


def _quality_from_record(rec: dict) -> int:
    try:
        q = int(rec.get("quality") or 0)
    except Exception:
        q = 0
    if q > 0:
        return q
    rid = str(rec.get("run_id") or "")
    if not rid:
        return 0
    path = ROOT / "runs" / "v2main" / (rid + ".json")
    try:
        snap = json.loads(path.read_text(encoding="utf-8"))
        return _v2main_quality(snap)
    except Exception:
        return 0


def v2main_cost() -> dict:
    """Estimate API cost savings from the persistent LLM cache."""
    import json
    cache = ROOT / "runs" / "v2main" / "cache" / "llm_cache.json"
    entries = {}
    try:
        entries = json.loads(cache.read_text(encoding="utf-8")) if cache.is_file() else {}
    except Exception:
        entries = {}
    calls = hits = saved = 0
    run_dir = ROOT / "runs" / "v2main"
    for f in (sorted(run_dir.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True)[:200]
              if run_dir.is_dir() else []):
        try:
            snap = json.loads(f.read_text(encoding="utf-8"))
            c = snap.get("cost") or {}
            calls += int(c.get("calls") or 0)
            hits += int(c.get("hits") or 0)
            saved += int(c.get("estimated_saved_tokens") or 0)
        except Exception:
            continue
    total = calls + hits
    ledger = ROOT / "runs" / "v2main" / "cost_ledger.jsonl"
    by_source = {}
    recent = []
    qualities = []
    quality_recent = []
    cached_runs = 0
    try:
        for line in (ledger.read_text(encoding="utf-8").splitlines() if ledger.is_file() else []):
            try:
                rec = json.loads(line)
            except Exception:
                continue
            src = str(rec.get("source") or "unknown")
            c = rec.get("cost") or {}
            slot = by_source.setdefault(src, {"runs": 0, "calls": 0, "hits": 0,
                                              "saved_tokens": 0})
            slot["runs"] += 1
            if rec.get("cached"):
                slot["cached"] = int(slot.get("cached") or 0) + 1
                cached_runs += 1
            slot["calls"] += int(c.get("calls") or 0)
            slot["hits"] += int(c.get("hits") or 0)
            slot["saved_tokens"] += int(c.get("estimated_saved_tokens") or 0)
            recent.append({"source": src, "cached": bool(rec.get("cached")),
                           "saved_tokens": int(c.get("estimated_saved_tokens") or 0)})
            _q = _quality_from_record(rec)
            qualities.append(_q)
            quality_recent.append(_q)
    except Exception:
        pass
    last_alert = {}
    try:
        alert_path = ROOT / "runs" / "v2main" / "cost_alerts.jsonl"
        if alert_path.is_file():
            lines = alert_path.read_text(encoding="utf-8").splitlines()
            if lines:
                last_alert = json.loads(lines[-1])
    except Exception:
        last_alert = {}
    run_cache = ROOT / "runs" / "v2main" / "cache" / "run_results.json"
    run_entries = {}
    try:
        run_entries = json.loads(run_cache.read_text(encoding="utf-8")) if run_cache.is_file() else {}
    except Exception:
        run_entries = {}
    result = {"ok": True, "cache_entries": len(entries),
            "cache_bytes": cache.stat().st_size if cache.is_file() else 0,
            "run_cache_entries": len(run_entries),
            "run_cache_bytes": run_cache.stat().st_size if run_cache.is_file() else 0,
            "calls": calls, "hits": hits,
            "hit_rate": round(hits / total, 4) if total else 0.0,
            "estimated_saved_tokens": saved,
            "local_available": _local_llm_available(),
            "local_first": str(__import__("os").getenv("DGTF_V2MAIN_LOCAL_FIRST", "1")) != "0",
            "remote_runs_1h": _remote_runs_1h(),
            "remote_hourly_cap": _remote_hourly_cap(),
            "remote_runs_24h": _remote_runs_24h(),
            "remote_daily_cap": _remote_daily_cap(),
            "remote_tokens_24h": _remote_tokens_24h(),
            "remote_token_budget": _remote_token_budget(),
            "remote_api_enabled": bool(load_config().get("remote_api_enabled")),
            "remote_remaining": max(0, _remote_daily_cap() - _remote_runs_24h()) if _remote_daily_cap() else -1,
            "avg_quality": round(sum(qualities) / len(qualities), 1) if qualities else 0.0,
            "quality_recent": quality_recent[-10:],
            "quality_distribution": {"low": sum(1 for q in qualities if q < 60),
                                     "mid": sum(1 for q in qualities if 60 <= q < 80),
                                     "high": sum(1 for q in qualities if q >= 80)},
            "cached_runs": cached_runs,
            "zero_model_runs": (int((by_source.get("workspace_auto") or {}).get("runs") or 0)
                                + int((by_source.get("deterministic") or {}).get("runs") or 0)),
            "zero_model_rate": round(((int((by_source.get("workspace_auto") or {}).get("runs") or 0)
                                      + int((by_source.get("deterministic") or {}).get("runs") or 0))
                                      / max(1, sum(int(v.get("runs") or 0) for v in by_source.values()))), 4),
            "fallback_count": int((by_source.get("local_fallback") or {}).get("runs") or 0),
            "retry_count": int((by_source.get("local_retry") or {}).get("runs") or 0),
            "quality_threshold": _quality_threshold(),
            "by_source": by_source,
            "recent": recent[-10:],
            "alerts": (["remote_disabled"] if not bool(load_config().get("remote_api_enabled")) else []) +
                      (["remote_hourly_near_cap"] if _remote_hourly_cap() and _remote_runs_1h() >= max(1, _remote_hourly_cap() - 1) else []) +
                      (["remote_daily_near_cap"] if _remote_daily_cap() and _remote_runs_24h() >= max(1, _remote_daily_cap() - 2) else []) +
                      (["remote_token_near_budget"] if _remote_token_budget() and _remote_tokens_24h() >= int(_remote_token_budget() * 0.8) else []),
            "cache_path": str(cache)}
    result["alert_log_count"] = _log_cost_alerts(result.get("alerts") or [])
    return result


def v2main_stats() -> dict:
    """Aggregate standalone V2 main-chain runs."""
    import json
    rows = []
    try:
        root = ROOT / "runs" / "v2main"
        files = list(root.glob("*.json")) if root.is_dir() else []
        for f in files:
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                continue
            rows.append({"status": d.get("status") or "",
                         "mode": d.get("mode") or "",
                         "chars": len(str(d.get("answer") or "")),
                         "repairs": int((d.get("review") or {}).get("review_repairs") or 0),
                         "fallback": d.get("fallback_reason") or ""})
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
    modes = {}
    for r in rows:
        modes[r["mode"] or "unknown"] = modes.get(r["mode"] or "unknown", 0) + 1
    return {"ok": True, "total": len(rows),
            "done": sum(1 for r in rows if r["status"] == "done"),
            "error": sum(1 for r in rows if r["status"] == "error"),
            "avg_chars": round(sum(r["chars"] for r in rows) / max(1, len(rows)), 1),
            "review_repairs": sum(r["repairs"] for r in rows),
            "modes": modes,
            "fallbacks": sum(1 for r in rows if r["fallback"])}


def v2main_detail(run_id: str) -> dict:
    """Read one standalone V2 main-chain snapshot."""
    import json
    import re
    rid = str(run_id or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", rid):
        return {"ok": False, "error": "invalid_run_id"}
    p = ROOT / "runs" / "v2main" / (rid + ".json")
    if not p.is_file():
        return {"ok": False, "error": "not_found"}
    try:
        snap = json.loads(p.read_text(encoding="utf-8"))
        return {"ok": True, "run_id": rid, "snapshot": snap,
                "answer_chars": len(str(snap.get("answer") or "")),
                "trace": len(snap.get("trace") or [])}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}


def capabilities() -> dict:
    return {"ok": True, "mode": "super",
            "subagents": ["0", "1", "both", "all"],
            "features": [
                "v2_state_machine", "parallel_delegate", "delegate_task",
                "parallel_research", "mcp_tools_resources_prompts",
                "skills", "long_term_memory", "cross_session_memory",
                "checkpoint_resume", "approval", "self_review",
                "browser", "web_search", "http_request", "sqlite",
                "office_pdf_csv_json", "archive", "image_audio_metadata",
                "screenshot", "clipboard", "system_info", "shell_background",
                "python", "run_skill", "tool_details", "stats",
                "notifications", "image_preview", "active_runs", "process_list",
                "video_metadata", "yaml_config", "interactive_shell", "git_readonly", "git_write",
                "browser_forms", "browser_download", "download_tracking", "download_mime",
                "write_auto_retry", "review_verdict", "review_negative_gate",
                "mcp_sampling", "mcp_elicitation", "mcp_elicitation_interactive",
                "readonly_spec_pruning", "idempotent_edit", "browser_pdf", "image_ocr", "audio_transcription",
                "strict_output", "write_early_stop", "review_gate",
                "write_cache_invalidation", "mainchain_final_review",
                "mainchain_review_gray", "v2main_llm",
            ],
            "tools": [
                "read_file", "write_file", "edit_file", "copy_file", "move_file",
                "make_dir", "list_files", "find_files", "search_text", "diff_files",
                "read_json", "write_json", "read_csv", "write_csv",
                "read_yaml", "write_yaml",
                "list_archive", "extract_archive", "create_archive",
                "read_image", "ocr_image", "transcribe_audio", "read_audio", "read_video", "screenshot", "read_pdf",
                "read_docx", "read_xlsx", "read_pptx", "read_text",
                "run_shell", "shell_output", "shell_stop", "list_shell_jobs",
                "git_status", "git_diff", "git_log", "git_branches", "git_show",
                "git_add", "git_commit",
                "shell_open", "shell_send", "shell_read", "shell_close",
                "list_interactive_shells",
                "run_python", "run_skill", "list_skills", "read_skill",
                "fetch_url", "http_request", "web_search",
                "browser_navigate", "browser_click", "browser_type",
                "browser_read", "browser_screenshot", "browser_press",
                "browser_select", "browser_wait", "browser_upload", "browser_html",
                "browser_pdf",
                "browser_download",
                "browser_scroll", "sqlite_query", "system_info", "process_list",
                "clipboard_read", "clipboard_write", "remember", "recall",
                "forget", "search_memory", "read_memory", "update_plan",
                "revert_file", "delegate_task", "parallel_delegate",
                "parallel_research",
            ]}


def active_autonomous() -> dict:
    rows = []
    seen = set()
    try:
        with _AUTO_LOCK:
            for key, proc in list(_AUTO_ACTIVE.items()):
                if proc is None:
                    continue
                pid = id(proc)
                if pid in seen:
                    continue
                seen.add(pid)
                rows.append({"key": str(key), "pid": getattr(proc, "pid", 0),
                             "running": proc.poll() is None})
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
    return {"ok": True, "active": sum(1 for x in rows if x["running"]),
            "runs": rows}


def agent_stats(limit: int = 50) -> dict:
    import json
    rows = []
    cache_tools = {}
    try:
        files = sorted(SESSION_DIR.glob("*.trace.ndjson"),
                       key=lambda x: x.stat().st_mtime, reverse=True)[:max(1, int(limit))]
        for f in files:
            sid = f.name[:-len(".trace.ndjson")]
            run = {"session_id": sid, "task": "", "status": "", "tokens": 0,
                   "calls": 0, "cache_hits": 0, "review_repairs": 0,
                   "repair_deltas": [], "repair_delta_sum": 0,
                   "ts": f.stat().st_mtime}
            try:
                for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
                    if not line.strip():
                        continue
                    try:
                        ev = json.loads(line)
                    except Exception:
                        continue
                    typ = ev.get("type")
                    if typ == "start":
                        run["task"] = str(ev.get("task") or "")[:200]
                    elif typ == "tool_result" and ev.get("cached"):
                        _tool = str(ev.get("tool") or "unknown")
                        cache_tools[_tool] = cache_tools.get(_tool, 0) + 1
                    elif typ == "done":
                        run["status"] = str(ev.get("status") or "")
                        run["tokens"] = int(ev.get("tokens") or 0)
                        run["calls"] = int(ev.get("calls") or 0)
                        run["cache_hits"] = int(ev.get("cache_hits") or 0)
                        run["review_repairs"] = int(ev.get("review_repairs") or 0)
                        run["repair_deltas"] = [int(x) for x in (ev.get("repair_deltas") or [])]
                        run["repair_delta_sum"] = int(ev.get("repair_delta_sum") or 0)
                        run["changed"] = len(ev.get("changed") or [])
            except Exception:
                pass
            rows.append(run)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
    done = [r for r in rows if r["status"] == "done"]
    tokens = sum(r["tokens"] for r in rows)
    cache = sum(r["cache_hits"] for r in rows)
    calls = sum(r["calls"] for r in rows)
    repairs = sum(r.get("review_repairs") or 0 for r in rows)
    _repair_deltas = [int(x) for r in rows for x in (r.get("repair_deltas") or [])]
    repair_delta_sum = sum(_repair_deltas)
    _repair_runs = [r for r in rows if int(r.get("review_repairs") or 0) > 0]
    repair_success_runs = sum(1 for r in _repair_runs if str(r.get("status") or "") == "done")
    repair_failed_runs = len(_repair_runs) - repair_success_runs
    repair_success_rate = round(repair_success_runs / max(1, len(_repair_runs)), 3)
    try:
        _price = float((load_config() or {}).get("price_cny_per_m") or 0)
    except Exception:
        _price = 0.0
    import datetime as _dt
    _trend = {}
    _cache_trend = {}
    _review_trend = {}
    _done_rate = len(done) / max(1, len(rows))
    _blocked_rate = sum(1 for r in rows if r["status"] == "blocked") / max(1, len(rows))
    _error_rate = sum(1 for r in rows if r["status"] == "error") / max(1, len(rows))
    _cache_rate = cache / max(1, calls)
    _health = int(round(100 * max(0.0, min(1.0, 0.7 * _done_rate + 0.2 * min(1.0, _cache_rate * 5)
                                            - 0.1 * (_blocked_rate + _error_rate)))))
    for r in rows:
        r["cost_cny"] = round(r["tokens"] / 1000000.0 * _price, 4)
        try:
            _day = _dt.datetime.fromtimestamp(float(r.get("ts") or 0)).strftime("%m-%d")
        except Exception:
            _day = "?"
        r["day"] = _day
        _trend[_day] = round(_trend.get(_day, 0.0) + r["cost_cny"], 4)
        _ct = _cache_trend.setdefault(_day, {"hits": 0, "calls": 0})
        _ct["hits"] += int(r.get("cache_hits") or 0)
        _ct["calls"] += int(r.get("calls") or 0)
        _review_trend[_day] = _review_trend.get(_day, 0) + int(r.get("review_repairs") or 0)
    return {"ok": True, "runs": len(rows), "done": len(done),
            "blocked": sum(1 for r in rows if r["status"] == "blocked"),
            "tokens": tokens, "calls": calls, "cache_hits": cache,
            "cache_rate": round(cache / max(1, calls), 3),
            "review_repairs": repairs,
            "runs_with_repair": sum(1 for r in rows if int(r.get("review_repairs") or 0) > 0),
            "repair_delta_sum": repair_delta_sum,
            "repair_improved": sum(1 for x in _repair_deltas if x > 0),
            "repair_worsened": sum(1 for x in _repair_deltas if x < 0),
            "repair_success_runs": repair_success_runs,
            "repair_failed_runs": repair_failed_runs,
            "repair_success_rate": repair_success_rate,
            "done_rate": round(len(done) / max(1, len(rows)), 3),
            "blocked_rate": round(sum(1 for r in rows if r["status"] == "blocked") / max(1, len(rows)), 3),
            "error_rate": round(sum(1 for r in rows if r["status"] == "error") / max(1, len(rows)), 3),
            "health_score": _health,
            "health_label": ("good" if _health >= 80 else "warn" if _health >= 60 else "risk"),
            "avg_tokens": round(tokens / max(1, len(rows)), 1),
            "avg_calls": round(calls / max(1, len(rows)), 2),
            "top_cache_tool": (max(cache_tools.items(), key=lambda kv: kv[1])[0]
                               if cache_tools else ""),
            "price_cny_per_m": _price,
            "cost_cny": round(tokens / 1000000.0 * _price, 4),
            "cost_trend": [{"day": k, "cost_cny": v}
                           for k, v in sorted(_trend.items())],
            "cache_trend": [{"day": k, "hits": v["hits"], "calls": v["calls"],
                             "rate": round(v["hits"] / max(1, v["calls"]), 3)}
                            for k, v in sorted(_cache_trend.items())],
            "review_trend": [{"day": k, "review_repairs": v}
                             for k, v in sorted(_review_trend.items())],
            "active_days": len(_trend),
            "best_day": (max(_trend.items(), key=lambda kv: kv[1])[0]
                         if _trend else ""),
            "cost_per_done": round((tokens / 1000000.0 * _price) / max(1, len(done)), 4),
            "cache_by_tool": cache_tools,
            "recent": rows[:20]}


def agent_stats_csv(limit: int = 50) -> str:
    import csv
    import io
    d = agent_stats(limit=limit)
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["day", "session_id", "status", "tokens", "calls", "cache_hits",
                "review_repairs", "cost_cny", "task"])
    for r in (d.get("recent") or []):
        w.writerow([r.get("day") or "", r.get("session_id") or "", r.get("status") or "",
                    r.get("tokens") or 0, r.get("calls") or 0, r.get("cache_hits") or 0,
                    r.get("review_repairs") or 0, r.get("cost_cny") or 0,
                    str(r.get("task") or "")])
    return out.getvalue()


def delete_session(sid: str) -> dict:
    import re
    raw = str(sid or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", raw):
        return {"ok": False, "error": "invalid_session_id"}
    removed = []
    for p in (_session_path(raw), trace_path(raw),
              SESSION_DIR / (raw + ".unified.json"),
              CHECKPOINT_DIR / (raw + ".json")):
        try:
            if p.is_file():
                p.unlink()
                removed.append(p.name)
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
    try:
        conn = _session_db()
        conn.execute("DELETE FROM sessions WHERE sid=?", (raw,))
        conn.commit()
        conn.close()
        removed.append("sessions_unified:" + raw)
    except Exception:  # noqa: BLE001
        pass
    with _SESSION_LOCK:
        _SESSION_CACHE.pop(raw, None)
    return {"ok": True, "removed": removed, "session_id": raw}


def review_events(sid: str, limit: int = 100) -> dict:
    import json
    raw = str(sid or "").strip()
    if not raw:
        return {"ok": False, "error": "empty_session_id"}
    p = trace_path(raw)
    if not p.is_file():
        return {"ok": False, "error": "not_found"}
    rows = []
    try:
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except Exception:
                continue
            typ = ev.get("type")
            if typ in ("review", "repair", "final", "done"):
                rows.append({"type": typ, "text": str(ev.get("text") or "")[:2000],
                             "phase": str(ev.get("phase") or ""),
                             "status": str(ev.get("status") or ""),
                             "review_repairs": int(ev.get("review_repairs") or 0),
                             "negative": bool(ev.get("negative")) if "negative" in ev else None,
                             "attempt": int(ev.get("attempt") or 0),
                             "before_chars": int(ev.get("before_chars") or 0),
                             "chars": int(ev.get("chars") or 0),
                             "delta": int(ev.get("delta") or 0)})
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
    return {"ok": True, "session_id": raw, "events": rows[-max(1, int(limit)):]}


def load_trace(sid: str, limit: int = 500) -> list:
    import json
    rows = []
    try:
        p = trace_path(sid)
        if not p.is_file():
            return []
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:  # noqa: BLE001
                continue
    except Exception:  # noqa: BLE001
        return []
    return rows[-max(1, min(2000, int(limit or 500))):]


def cancel_autonomous(key: str) -> bool:
    key = str(key or "")
    with _AUTO_LOCK:
        proc = _AUTO_ACTIVE.get(key)
    if proc is None:
        return False
    try:
        proc.kill()
    except Exception:  # noqa: BLE001
        return False
    return True


_ADV_PARAM_CACHE = {"t": 0.0, "val": None}


def ensure_mission_worker(slot=0) -> dict:
    """Start one autonomous mission worker slot (0/1)."""
    import os
    import subprocess
    import sys
    root = ROOT
    script = root / "scripts" / "mission_worker.py"
    _slot = max(0, int(slot or 0))
    _pidname = "mission_worker.pid" if _slot == 0 else ("mission_worker.%d.pid" % _slot)
    pid_file = root / "dgtf_memory" / _pidname
    version_file = root / "dgtf_memory" / (_pidname.replace(
        ".pid", ".version"))
    expected_ver = str(script.stat().st_mtime_ns)
    try:
        if pid_file.is_file():
            pid = int(pid_file.read_text(encoding="utf-8").strip() or 0)
            if pid:
                try:
                    os.kill(pid, 0)
                    _ver = ""
                    try:
                        _ver = version_file.read_text(encoding="utf-8").strip()
                    except Exception:
                        pass
                    if _ver == expected_ver:
                        return {"ok": True, "running": True, "pid": pid}
                    # Source changed: replace the stale worker with current code.
                    try:
                        os.kill(pid, 9)
                    except Exception:
                        pass
                except Exception:
                    pass
    except Exception:
        pass
    log = root / "dgtf_memory" / (("mission_worker.log" if _slot == 0
                                    else ("mission_worker.%d.log" % _slot)))
    try:
        kw = {}
        if sys.platform.startswith("win"):
            kw["creationflags"] = 0x08000000
            _si = subprocess.STARTUPINFO()
            _si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            _si.wShowWindow = subprocess.SW_HIDE
            kw["startupinfo"] = _si
        proc = subprocess.Popen(
            [sys.executable, str(script), "--interval", "2",
             "--slot", str(_slot)],
            cwd=str(root), stdout=open(log, "ab"), stderr=subprocess.STDOUT,
            **kw)
        pid_file.write_text(str(proc.pid), encoding="utf-8")
        try:
            version_file.write_text(expected_ver, encoding="utf-8")
        except Exception:
            pass
        try:
            from dgtf_super_agent.src.worker_audit import log as _wa_log
            _wa_log(root, "mission_worker_start", slot=_slot, pid=proc.pid)
        except Exception:
            pass
        return {"ok": True, "running": True, "pid": proc.pid, "started": True}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def ensure_queue_worker() -> dict:
    """Start the queue worker once if it is not already alive."""
    import os
    import subprocess
    import sys
    root = ROOT
    script = root / "scripts" / "agent_queue_worker.py"
    pid_file = root / "dgtf_memory" / "super_agent_worker.pid"
    version_file = root / "dgtf_memory" / "super_agent_worker.version"
    expected_ver = str(script.stat().st_mtime_ns)
    try:
        if pid_file.is_file():
            pid = int(pid_file.read_text(encoding="utf-8").strip() or 0)
            if pid:
                try:
                    os.kill(pid, 0)
                    _ver = ""
                    try:
                        _ver = version_file.read_text(encoding="utf-8").strip()
                    except Exception:
                        pass
                    if _ver == expected_ver:
                        return {"ok": True, "running": True, "pid": pid}
                    try:
                        os.kill(pid, 9)
                    except Exception:
                        pass
                except Exception:
                    pass
    except Exception:
        pass
    log = root / "dgtf_memory" / "super_agent_worker.log"
    try:
        kw = {}
        if sys.platform.startswith("win"):
            kw["creationflags"] = 0x08000000
            _si = subprocess.STARTUPINFO()
            _si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            _si.wShowWindow = subprocess.SW_HIDE
            kw["startupinfo"] = _si
        proc = subprocess.Popen(
            [sys.executable, str(script), "--interval", "1.5"],
            cwd=str(root), stdout=open(log, "ab"), stderr=subprocess.STDOUT,
            **kw)
        pid_file.write_text(str(proc.pid), encoding="utf-8")
        try:
            version_file.write_text(expected_ver, encoding="utf-8")
        except Exception:
            pass
        return {"ok": True, "running": True, "pid": proc.pid, "started": True}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _advanced_param_bridge() -> dict:
    """Read selected advanced params for Super Agent, without exposing secrets."""
    import time as _t
    now = _t.time()
    if _ADV_PARAM_CACHE["val"] is not None and now - float(_ADV_PARAM_CACHE["t"] or 0) < 30:
        return dict(_ADV_PARAM_CACHE["val"])
    out = {"enabled": True, "auto_max_rounds": 4,
           "retrieval": "auto", "retrieval_items": 3,
           "retrieval_ttl_hours": 24, "retrieval_retries": 2,
           "advanced_auto": True,
           "memory_items": 10, "memory_chars": 1200,
           "memory_channels": "content,context,self",
           "actions_decompose": True, "actions_early_solve": True,
           "convergence_window": 2, "web_domain_tiers": ""}
    try:
        try:
            import params as _params
        except Exception:
            import sys as _sys
            _sys.path.insert(0, str(Path(__file__).resolve().parent))
            import params as _params
        data = _params.load_params()
        vals = {}
        for g in (data.get("groups") or []):
            for it in (g.get("items") or []):
                vals[str(it.get("key") or "")] = it.get("value")
        if vals.get("auto.enabled") is False:
            out["auto_max_rounds"] = 1
        try:
            _rounds = int(vals.get("auto.fact_flow.rounds_max") or out["auto_max_rounds"])
            _extra = int(vals.get("spiral.all_extra_rounds") or 0)
            _cap = int(vals.get("spiral.budget_per_round_cap") or 12)
            _cap = max(1, min(4, _cap if _cap <= 4 else 4))
            out["auto_max_rounds"] = max(1, min(4, _rounds + max(0, _extra), _cap))
        except (TypeError, ValueError):
            pass
        if vals.get("web_search.enabled") is False:
            out["retrieval"] = "off"
        try:
            out["retrieval_ttl_hours"] = max(1, min(168, int(
                vals.get("web_search.cache_ttl_hours") or 24)))
            out["retrieval_retries"] = max(0, min(5, int(
                vals.get("web_search.max_retries") or 2)))
        except (TypeError, ValueError):
            pass
        if vals.get("all_on") is True:
            out["advanced_auto"] = True
            out["retrieval"] = "auto"
        try:
            out["memory_items"] = max(1, min(50, int(
                vals.get("memory.shape_items") or 10)))
            out["memory_chars"] = max(200, min(8000, int(
                vals.get("memory.shape_chars") or 1200)))
            _ch = vals.get("memory.channels")
            if isinstance(_ch, str) and _ch.strip():
                out["memory_channels"] = _ch.strip()
            out["actions_decompose"] = bool(
                vals.get("actions.decompose_question", True))
            out["actions_early_solve"] = bool(
                vals.get("actions.early_solve.enabled", True))
            out["convergence_window"] = max(1, min(6, int(
                vals.get("spiral.convergence_window") or 2)))
            _tiers = vals.get("web_search.domain_tier_rules")
            if isinstance(_tiers, (list, dict)):
                out["web_domain_tiers"] = str(_tiers)
        except (TypeError, ValueError):
            pass
        try:
            out["retrieval_items"] = max(1, min(3, int(
                vals.get("web_search.quota.per_run_total") or 3)))
        except (TypeError, ValueError):
            pass
    except Exception:
        pass
    _ADV_PARAM_CACHE["t"] = now
    _ADV_PARAM_CACHE["val"] = dict(out)
    return out


def stream_autonomous(task: str, cfg: dict | None = None, session_id: str = "", resume: bool = False):
    """启动自主 Agent 子进程，逐条 yield NDJSON 事件；支持多轮会话与取消。"""
    import json
    import subprocess
    import sys
    import tempfile
    import time
    cfg = cfg or load_config()
    task = str(task or "").strip()
    if not task:
        yield {"type": "error", "error": "task_required"}
        return
    runner = ROOT / "dgtf_super_agent" / "src" / "autonomous_runner.py"
    if not runner.is_file():
        yield {"type": "error", "error": "agent_autonomous_runner_missing"}
        return
    sid = _clean_session_id(session_id)
    history = load_session(sid)
    SESSION_DIR.mkdir(parents=True, exist_ok=True)
    import secrets
    rid = "run-" + secrets.token_hex(5)
    hist_file = Path(tempfile.gettempdir()) / ("dgtf_auto_hist_" + rid + ".json")
    hist_file.write_text(json.dumps(build_history_payload(history), ensure_ascii=False),
                        encoding="utf-8")
    backend = str(cfg.get("backend") or "dry")
    _bridge = _advanced_param_bridge() if cfg.get("advanced_params_bridge", True) else {}
    cmd = [sys.executable, str(runner), "--task", task[:4000],
           "--backend", backend,
           "--model", str(cfg.get("model") or "deepseek-flash"),
           "--mcp-config", str(cfg.get("mcp_config") or ""),
           "--backup-dir", str(BACKUP_DIR / ("run-" + str(int(time.time() * 1000)))),
           "--permission", str(cfg.get("permission") or "workspace-write"),
           "--max-steps", str(max(1, int(cfg.get("max_steps") or 8))),
           "--max-tool-steps", str(max(1, int(cfg.get("max_tool_steps") or 6))),
           "--outer-rounds", str(max(0, int(cfg.get("outer_rounds") or 0))),
           "--layer-spiral-rounds", str(max(0, int(cfg.get("layer_spiral_rounds") or 0))),
           "--layer-retrieval", str(_bridge.get("retrieval") or cfg.get("layer_retrieval") or "auto"),
           "--auto-max-rounds", str(int(_bridge.get("auto_max_rounds") or 4)),
           "--retrieval-items", str(int(_bridge.get("retrieval_items") or 3)),
           "--retrieval-ttl-hours", str(int(_bridge.get("retrieval_ttl_hours") or 24)),
           "--retrieval-retries", str(int(_bridge.get("retrieval_retries") or 2)),
           "--session-id", sid,
           "--memory-items", str(int(_bridge.get("memory_items") or 10)),
           "--memory-chars", str(int(_bridge.get("memory_chars") or 1200)),
           "--memory-channels", str(_bridge.get("memory_channels") or "content,context,self"),
           "--actions-decompose" if _bridge.get("actions_decompose", True) else "--no-actions-decompose",
           "--actions-early-solve" if _bridge.get("actions_early_solve", True) else "--no-actions-early-solve",
           "--convergence-window", str(int(_bridge.get("convergence_window") or 2)),
           "--web-domain-tiers", str(_bridge.get("web_domain_tiers") or ""),
           "--advanced-auto" if (cfg.get("advanced_auto", True) or _bridge.get("advanced_auto")) else "--no-advanced-auto",
           "--dgtf-engine-bridge" if cfg.get("dgtf_engine_bridge", True) else "--no-dgtf-engine-bridge",
           "--all-on-profile" if cfg.get("all_on_profile", True) else "--no-all-on-profile",
           "--production-engine" if cfg.get("production_engine_enabled", True) else "--no-production-engine",
           "--long-term-memory" if cfg.get("long_term_memory", True) else "--no-long-term-memory",
           "--self-feedback" if cfg.get("self_feedback", True) else "--no-self-feedback",
           "--answer-llm" if cfg.get("answer_llm", True) else "--no-answer-llm",
           "--autonomy-enabled" if cfg.get("autonomy_enabled", True) else "--no-autonomy-enabled",
           "--llm-base-url", str(cfg.get("llm_base_url") or "http://127.0.0.1:8773/v1"),
           "--llm-model", str(cfg.get("llm_model") or "local"),
           "--remote-enabled" if cfg.get("remote_api_enabled") else "--no-remote-enabled",
           "--remote-base-url", str(cfg.get("remote_base_url") or "https://api.deepseek.com/v1"),
           "--remote-model", str(cfg.get("remote_model") or "deepseek-chat"),
           "--remote-key-env", str(cfg.get("remote_key_env") or "Super_Agent_API_KEY"),
           "--checkpoint-file", str(CHECKPOINT_DIR / (sid + ".json")),
           "--max-tokens", str(max(0, int(cfg.get("max_tokens") or 0))),
           "--max-wall", str(max(0.0, float(cfg.get("max_wall_seconds") or 0))),
           "--thinking", str(cfg.get("thinking") or "off"),
           "--history-file", str(hist_file)]
    if resume:
        cmd.append("--resume")
    if not cfg.get("self_review", True):
        cmd.append("--no-review")
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    proc = None
    final_text = ""
    final_executed = []
    trace_events = []
    saw_done = False
    run_ok = False
    yield {"type": "session", "session_id": sid, "run_id": rid}
    try:
        proc = subprocess.Popen(cmd, cwd=str(ROOT), env=env,
                                stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL,
                                text=True, encoding="utf-8", errors="replace",
                                bufsize=1)
        with _AUTO_LOCK:
            _AUTO_ACTIVE[sid] = proc
            _AUTO_ACTIVE[rid] = proc
        for line in proc.stdout or []:
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except Exception:  # noqa: BLE001
                yield {"type": "log", "text": line[:3000]}
                continue
            trace_events.append(ev)
            if len(trace_events) > 800:
                trace_events = trace_events[-800:]
            if ev.get("type") == "final":
                final_text = str(ev.get("text") or "")
                final_executed = list(ev.get("executed") or [])
            if ev.get("type") == "done":
                saw_done = True
                run_ok = bool(ev.get("ok"))
            yield ev
        try:
            proc.wait(timeout=10)
        except Exception:  # noqa: BLE001
            pass
        if not saw_done:
            yield {"type": "done", "ok": False, "status": "cancelled",
                   "session_id": sid}
    except Exception as exc:  # noqa: BLE001
        yield {"type": "error", "error": "%s: %s" % (type(exc).__name__, exc)}
    finally:
        with _AUTO_LOCK:
            _AUTO_ACTIVE.pop(sid, None)
            _AUTO_ACTIVE.pop(rid, None)
        try:
            hist_file.unlink()
        except Exception:  # noqa: BLE001
            pass
        if proc is not None and proc.poll() is None:
            try:
                proc.kill()
            except Exception:  # noqa: BLE001
                pass
        try:
            if proc is not None and proc.stdout is not None:
                proc.stdout.close()
            if proc is not None and proc.stdin is not None:
                proc.stdin.close()
        except Exception:  # noqa: BLE001
            pass
        try:
            if run_ok:
                (CHECKPOINT_DIR / (sid + ".json")).unlink(missing_ok=True)
        except Exception:  # noqa: BLE001
            pass
        try:
            SESSION_DIR.mkdir(parents=True, exist_ok=True)
            trace_path(sid).write_text(
                "\n".join(json.dumps(e, ensure_ascii=False) for e in trace_events),
                encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
        if final_text:
            history.append({"task": task, "final": final_text,
                            "ts": time.time(), "session_id": sid})
            save_session(sid, history)
            try:
                _steps = [{"title": "route", "status": "done",
                           "detail": "route=" + str(_x)}
                          for _x in final_executed[:8]] or [
                    {"title": "route", "status": "done", "detail": "route=answer"}]
                _m = {"id": rid, "goal": task,
                      "status": "done" if run_ok else "failed",
                      "attempts": 1, "steps": _steps}
                if run_ok:
                    from dgtf_super_agent.src.sa_eml import observe as _sa_obs
                    _sa_obs(ROOT, _m)
                    from dgtf_super_agent.src.self_learning import record as _sl_rec
                    _sl_rec(ROOT, _m)
                    try:
                        if "direct" not in final_executed:
                            from dgtf_super_agent.src.skill_library import record as _sk_rec
                            _sk_rec(ROOT, _m)
                    except Exception:
                        pass
                    try:
                        from dgtf_super_agent.src.critique import record as _cr_rec
                        _cr_rec(ROOT, _m)
                    except Exception:
                        pass
            except Exception:  # noqa: BLE001
                pass


def run_team(question: str, backend: str = "dry", rounds: int = 1,
             max_tokens: int = 0, max_wall_seconds: float = 0.0) -> dict:
    q = str(question or "").strip()
    if not q:
        raise ValueError("question_required")
    if len(q) > 4000:
        raise ValueError("question_too_long")
    backend = (backend or "dry").strip().lower()
    if backend not in ("dry", "v2"):
        raise ValueError("bad_backend")
    # 默认给 App 侧一个总成本/墙钟上限；调用方显式给值则覆盖。
    if int(max_tokens or 0) <= 0:
        max_tokens = int(os.getenv("DGTF_AGENT_MAX_TOKENS", "80000") or 80000)
    if float(max_wall_seconds or 0) <= 0:
        max_wall_seconds = float(os.getenv("DGTF_AGENT_MAX_WALL", "300") or 300)
    # 串行化真实后端，避免同时多请求放大成本。
    with _LOCK:
        if backend == "v2":
            data = _run_v2_subprocess(q, rounds, max_tokens, max_wall_seconds)
            out = dict(data.get("team") or {})
            usage = dict(data.get("usage") or {})
        else:
            team = _build_team(backend, rounds, max_tokens, max_wall_seconds)
            out = team.run(q)
            usage = {"calls": 0, "tokens": 0}
    return {
        "ok": bool((out.get("total") or {}).get("status") == "done"),
        "schema": "meta_dgtf_app.agent_console.v1",
        "backend": backend,
        "usage": usage,
        "team": out,
    }

LOCAL_AUTONOMY_AUDIT = ROOT / "dgtf_memory" / "local_autonomy_selftest.json"


def local_autonomy_status():
    """只读：判断当前 Super Agent 是否具备不依赖 DSH 的本地自主能力。"""
    cfg = load_config()
    lc = {}
    try:
        from local_chain import health_snapshot as _lc_health
        lc = _lc_health()
    except Exception as exc:  # noqa: BLE001
        lc = {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
    dsh_required = bool(cfg.get("dsh_super_agent_takeover"))
    remote = bool(cfg.get("remote_api_enabled"))
    local_llm = str(cfg.get("llm_base_url") or "").startswith("http://127.0.0.1:8773")
    lc_ok = bool(lc.get("ok") and lc.get("service_ok") and lc.get("shim_ok"))
    _checks = {
        "local_chain": lc_ok,
        "local_llm": local_llm,
        "no_dsh_dependency": not dsh_required,
        "no_remote_dependency": not remote,
    }
    _ok = bool(all(_checks.values()))
    # ★ [告警去噪] 「本地自主」是一项能力，不是每次开机都必须满足的契约。
    #   当前部署显式开启 dsh_super_agent_takeover + remote_api_enabled（统一 KEY），
    #   这时 ok=False 是**设计如此**，不该让 /api/health 永远挂一条 yellow warning
    #   （长期假告警会把真故障淹掉）。by_design=True 时 health 不再计入告警，
    #   但 ok 仍如实为 False，能力真相不粉饰。
    _by_design = bool((not _ok) and lc_ok and local_llm
                      and (dsh_required or remote))
    if _ok:
        _reason = ""
    elif _by_design:
        _reason = "部署形态为 DSH 接管 + 远程 API（配置显式开启），本地自主不适用"
    else:
        _reason = "本地链路或本地模型不可用"
    return {
        "ok": _ok,
        "by_design": _by_design,
        "reason": _reason,
        "schema": "meta_dgtf.local_autonomy.v1",
        "backend": str(cfg.get("backend") or ""),
        "model": str(cfg.get("model") or ""),
        "llm_base_url": str(cfg.get("llm_base_url") or ""),
        "llm_model": str(cfg.get("llm_model") or ""),
        "local_llm": local_llm,
        "remote_api_enabled": remote,
        "dsh_required": dsh_required,
        "local_chain": lc,
        "missions": local_autonomy_mission_summary(),
        "checks": {
            "local_chain": lc_ok,
            "local_llm": local_llm,
            "no_dsh_dependency": not dsh_required,
            "no_remote_dependency": not remote,
        },
    }




def local_autonomy_mission(goal="", max_wall=120):
    """把一条本地自主任务放入持久队列，由 mission_worker 自动领取执行。"""
    from dgtf_super_agent.src.mission import create as _mission_create
    text = str(goal or "").strip() or (
        "本地自主化验收：检查 guard 与任务队列状态，记录本地执行结果。")
    row = _mission_create(
        ROOT, text, max_attempts=1, permission="read-only",
        max_wall=float(max_wall or 120),
        config={"source": "local_autonomy", "executor": "deterministic",
                "adaptive_retry": False},
        priority=1)
    try:
        ensure_mission_worker(0)
    except Exception:
        pass
    return row


def local_autonomy_mission_summary(limit=50):
    try:
        from dgtf_super_agent.src.mission import list_missions as _lm
        rows = [m for m in _lm(ROOT, limit)
                if str((m.get("config") or {}).get("source") or "")
                == "local_autonomy"]
    except Exception:
        rows = []
    counts = {}
    for m in rows:
        k = str(m.get("status") or "unknown")
        counts[k] = int(counts.get(k) or 0) + 1
    last = rows[0] if rows else None
    return {"total": len(rows), "counts": counts,
            "last": last,
            "done": int(counts.get("done") or 0),
            "failed": int(counts.get("failed") or 0)}


def local_autonomy_selftest(task="", timeout=45):
    """真实跑一条本地自主闭环，证明不需要 DSH / 远程 API。"""
    import time
    task = str(task or "").strip() or "本地自主自检：请用一句话回答 1+1 等于几？"
    cfg = load_config()
    cfg.update({
        "backend": "dgtf_super_agent",
        "dsh_super_agent_takeover": False,
        "remote_api_enabled": False,
        "max_steps": 1,
        "max_tool_steps": 1,
        "max_tokens": 4000,
        "max_wall_seconds": max(10, min(90, int(timeout or 45))),
        "self_review": False,
        "model": "deepseek-flash",
        "llm_base_url": "http://127.0.0.1:8773/v1",
        "llm_model": "local",
    })
    t0 = time.time()
    final = ""
    done = None
    error = ""
    try:
        for ev in stream_autonomous(task, cfg):
            if ev.get("type") == "final":
                final = str(ev.get("text") or "")
            elif ev.get("type") == "done":
                done = ev
            elif ev.get("type") == "error":
                error = str(ev.get("error") or ev)
    except Exception as exc:  # noqa: BLE001
        error = "%s: %s" % (type(exc).__name__, exc)
    out = {
        "ok": bool(done and done.get("ok") and not error),
        "schema": "meta_dgtf.local_autonomy_selftest.v1",
        "task": task,
        "wall_s": round(time.time() - t0, 2),
        "final": final[:1000],
        "done": done or {},
        "error": error[:1000],
        "dsh_required": False,
        "remote_api_enabled": False,
        "checked_at": time.time(),
    }
    try:
        LOCAL_AUTONOMY_AUDIT.parent.mkdir(parents=True, exist_ok=True)
        LOCAL_AUTONOMY_AUDIT.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                        encoding="utf-8")
    except Exception:
        pass
    return out

