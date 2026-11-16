"""自主循环驱动：把 `autonomy_loop` 的纯状态机接到真实执行器上。

分工：
- 内核（autonomy_loop）只决定"下一步干什么"，不碰 IO；
- 驱动负责：读状态 → 取环境观察 → 调执行器 → 落状态 → 写 trace；
- 执行器可替换：默认是本地 mission 队列（零 API 成本），也支持 dry-run 假步。

持久化：
    dgtf_memory/autonomy/latest.json     当前任务状态（原子写）
    dgtf_memory/autonomy/events.jsonl    每次决策/一步一行的流水
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

from . import autonomy_loop as loop

ROOT = Path(__file__).resolve().parent.parent.parent
STATE_DIR = ROOT / "dgtf_memory" / "autonomy"
STATE_PATH = STATE_DIR / "latest.json"
EVENTS_PATH = STATE_DIR / "events.jsonl"

_LOCK = threading.RLock()
_THREAD = None
_STOP = threading.Event()


def _atomic_json(path: Path, data: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(str(tmp), str(path))


def load_state() -> dict:
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_state(state: dict):
    _atomic_json(STATE_PATH, state)


def _log(event: dict):
    try:
        EVENTS_PATH.parent.mkdir(parents=True, exist_ok=True)
        with EVENTS_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
    except Exception:
        pass


# ── 执行器 ──────────────────────────────────────────────────────────
def probe_local_model(url: str = "http://127.0.0.1:8773/v1/models",
                      timeout: float = 1.5) -> bool:
    """本地 OpenAI 兼容服务是否在听。零成本、不触发推理。"""
    import urllib.request
    try:
        with urllib.request.urlopen(url, timeout=float(timeout)) as r:
            return 100 <= int(getattr(r, "status", 0)) < 500
    except Exception:
        return False


def env_probe_default() -> bool:
    """自主循环的环境判据：本地模型可用，或 DSH 在跑。

    不用 agent_console.local_autonomy_status() —— 它当前因
    `No module named 'local_chain'` 恒返回 ok=false，会把循环卡在 waiting。
    """
    if probe_local_model():
        return True
    try:
        from dgtf_super_agent.src import dsh_client
        return bool(dsh_client.available(timeout=2))
    except Exception:
        return False


def step_local_mission(state: dict, timeout_s: float = 90) -> dict:
    """跑一步：投一条只读 mission，等它终态。零 API 成本（走本地模型）。"""
    try:
        from dgtf_app.agent_console import local_autonomy_mission
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "progress": False, "note": "导入失败：%s" % exc}
    row = local_autonomy_mission(goal=str(state.get("goal") or ""), max_wall=int(timeout_s))
    mid = str((row or {}).get("id") or (row or {}).get("mission_id") or "")
    if not mid:
        return {"ok": False, "progress": False, "note": "mission 未创建"}
    deadline = time.time() + float(timeout_s)
    last = ""
    while time.time() < deadline:
        try:
            from dgtf_super_agent.src.mission import get as _get
            cur = _get(ROOT, mid) or {}
        except Exception:
            cur = {}
        st = str(cur.get("status") or "")
        if st in ("done", "failed", "error", "cancelled"):
            return {"ok": st == "done", "progress": st != last,
                    "note": "mission %s %s" % (mid, st)}
        last = st
        time.sleep(1.0)
    return {"ok": False, "progress": False, "note": "mission %s 超时" % mid}


def step_fake(state: dict, timeout_s: float = 1.0) -> dict:
    """dry-run 假步：只验证循环链路，不碰模型。"""
    time.sleep(0.05)
    return {"ok": True, "progress": True, "note": "dry-run 步"}


# ── 驱动 ────────────────────────────────────────────────────────────
def _tick_once(step_fn, env_probe, now=None) -> dict:
    with _LOCK:
        st = load_state()
        if str(st.get("status") or "") != loop.STATUS_RUNNING:
            return st
        obs = {"env_available": bool(env_probe()), "goal_done": False}
        act = loop.decide(st, obs)
        res = {}
        if act["action"] == loop.ACTION_CONTINUE:
            try:
                res = step_fn(st) or {}
            except Exception as exc:  # noqa: BLE001
                res = {"ok": False, "progress": False,
                       "note": "执行器异常：%s" % str(exc)[:160]}
        st = loop.apply(st, act, res, now=now or time.time())
        save_state(st)
        _log({"at": time.time(), "mission_id": st.get("mission_id"),
              "action": act["action"], "reason": act["reason"],
              "result": {k: res.get(k) for k in ("ok", "progress", "note")}})
        return st


def _loop(stop_event, step_fn, env_probe, tick_s):
    while not stop_event.wait(max(1.0, float(tick_s))):
        try:
            _tick_once(step_fn, env_probe)
        except Exception as exc:  # noqa: BLE001
            _log({"at": time.time(), "error": "%s: %s" % (type(exc).__name__, exc)})


def start(goal: str, max_steps: int = 3, dry_run: bool = False,
          tick_s: float = 5.0, step_timeout_s: float = 90.0) -> dict:
    """开始一条自主任务。已存在未终结任务时拒绝，避免叠跑。"""
    global _THREAD
    with _LOCK:
        cur = load_state()
        _alive = bool(_THREAD and _THREAD.is_alive())
        if str(cur.get("status") or "") in (loop.STATUS_RUNNING, loop.STATUS_WAITING,
                                            loop.STATUS_PAUSED) and _alive:
            return {"ok": False, "error": "已有未结束任务", "state": loop.summary(cur)}
        if cur and str(cur.get("status") or "") in (loop.STATUS_RUNNING, loop.STATUS_WAITING):
            # 线程已死但状态还挂着：判为陈旧，接管并留痕，别让下一次 start 永远被拒。
            cur["status"] = loop.STATUS_BLOCKED
            cur["stop_reason"] = "stale_restart"
            save_state(cur)
            _log({"at": time.time(), "event": "stale_takeover",
                  "mission_id": cur.get("mission_id")})
        st = loop.new_state(goal, max_steps=max(1, int(max_steps or 3)))
        st["status"] = loop.STATUS_RUNNING
        st["created_at"] = time.time()
        st["updated_at"] = st["created_at"]
        st["dry_run"] = bool(dry_run)
        save_state(st)
        _log({"at": st["created_at"], "event": "start", "goal": goal,
              "max_steps": st["budget"]["max_steps"], "dry_run": bool(dry_run)})
        step_fn = step_fake if dry_run else (
            lambda s: step_local_mission(s, step_timeout_s))
        probe = (lambda: True) if dry_run else env_probe_default
        _STOP.clear()
        _THREAD = threading.Thread(target=_loop, args=(_STOP, step_fn, probe, tick_s),
                                   daemon=True, name="sa-autonomy")
        _THREAD.start()
        return {"ok": True, "state": loop.summary(st)}


def pause(reason: str = "manual") -> dict:
    with _LOCK:
        st = load_state()
        if not st:
            return {"ok": False, "error": "无任务"}
        st = loop.pause(st, now=time.time())
        save_state(st)
        return {"ok": True, "state": loop.summary(st)}


def resume() -> dict:
    with _LOCK:
        st = load_state()
        if not st:
            return {"ok": False, "error": "无任务"}
        st = loop.resume(st, now=time.time())
        save_state(st)
        return {"ok": True, "state": loop.summary(st)}


def stop() -> dict:
    global _THREAD
    with _LOCK:
        st = load_state()
        if not st:
            return {"ok": False, "error": "无任务"}
        if str(st.get("status") or "") in loop.TERMINAL:
            # 已经收口的任务不许被 stop 改写成 blocked —— 那会把"跑完了"变成"被打断"。
            _STOP.set()
            return {"ok": True, "state": loop.summary(st), "note": "already_terminal"}
        st["status"] = loop.STATUS_BLOCKED
        st["stop_reason"] = "manual_stop"
        st["updated_at"] = time.time()
        save_state(st)
        _STOP.set()
        return {"ok": True, "state": loop.summary(st)}


def status(limit: int = 20) -> dict:
    st = load_state()
    hist = (st.get("history") or [])[-int(limit or 20):]
    return {"ok": True, "state": loop.summary(st) if st else {"status": loop.STATUS_IDLE},
            "history": hist, "thread_alive": bool(_THREAD and _THREAD.is_alive())}
