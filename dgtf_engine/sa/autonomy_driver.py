"""自主循环驱动（多任务 + 长期模式）。

三层分工不变：
- 内核 `autonomy_loop` 只决定下一步；
- 驱动负责：读任务表 → 取环境观察 → 调执行器 → 落状态 → 写流水；
- 执行器可替换：`executor_port` 按权限选实现（演练 / 只读 mission / 读写 autonomous）。

存储：
    dgtf_memory/autonomy/missions.json   任务表 {missions: {id: state}, order: [...]}
    dgtf_memory/autonomy/events.jsonl    流水

长期模式（recurring）：
- 一轮走完（预算步数用尽）后不判终态，而是重新武装：status=waiting，next_run_at=now+interval；
- 每日轮次受 daily_cap 限制，跨日自动清零；
- 停止原因里用 `recurring_rearm` / `daily_cap` 区分，便于观测。
"""
from __future__ import annotations

import json
import os
import threading
import time
import uuid
import functools
from pathlib import Path

from dgtf_engine.sa.file_lock import exclusive
from dgtf_engine.sa import autonomy_loop as loop
from dgtf_engine.sa import executor_port
from dgtf_engine.sa import autonomy_templates as tpl
from dgtf_engine.sa import goal_rounds as gr

ROOT = Path(__file__).resolve().parent.parent.parent
STATE_DIR = ROOT / "dgtf_memory" / "autonomy"
STORE_PATH = STATE_DIR / "missions.json"
EVENTS_PATH = STATE_DIR / "events.jsonl"
LEGACY_PATH = STATE_DIR / "latest.json"   # 2.11.258 前的单任务文件，首次启动时迁移

_LOCK = threading.RLock()
_TICK_LOCK = threading.RLock()
_THREAD = None
_STOP = threading.Event()
_LATEST_ID = {"id": ""}
_MAX_CONCURRENT_RUNNING = 2
_BOUNDARY = {"done": False}
_BOUNDARY_AT = time.time()


def _store_tx(func):
    """API 读改写事务：进程内 _LOCK + 跨进程 store 文件锁（可重入）。"""
    @functools.wraps(func)
    def _wrapped(*args, **kwargs):
        with _LOCK:
            with exclusive(STORE_PATH, timeout=45.0):
                return func(*args, **kwargs)
    return _wrapped


def _tick_lock_path():
    return STORE_PATH.with_name(STORE_PATH.name + ".tick")


def _tick_tx(func):
    """跨进程 tick 串行（独立 .tick 锁，不占 store 锁，pause/stop 仍可进入）。"""
    @functools.wraps(func)
    def _wrapped(*args, **kwargs):
        with _TICK_LOCK:
            with exclusive(_tick_lock_path(), timeout=130.0):
                return func(*args, **kwargs)
    return _wrapped


# ── 存储 ────────────────────────────────────────────────────────────
def _atomic_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    # ★ [SA V0.16.23] 唯一临时文件 + os.replace；固定 .tmp 在并发/跨进程
    #   写入时会互相踩，导致 replace 失败或 JSON 半写。
    tmp = path.with_name(path.name + ".tmp-" + uuid.uuid4().hex[:8])
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(str(tmp), str(path))


def _control_marker() -> str:
    """读全局 PAUSE/STOP marker（xiaosa.pause/stop 写入同一 autonomy 目录）。"""
    try:
        if (STATE_DIR / "STOP").exists():
            return "STOP"
        if (STATE_DIR / "PAUSE").exists():
            return "PAUSE"
    except Exception:  # noqa: BLE001
        pass
    return ""


def _clear_control_markers() -> None:
    for name in ("STOP", "PAUSE"):
        try:
            (STATE_DIR / name).unlink(missing_ok=True)
        except Exception:  # noqa: BLE001
            pass


def _load_store() -> dict:
    for p in (STORE_PATH, LEGACY_PATH):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(data, dict) and isinstance(data.get("missions"), dict):
            return data
        if isinstance(data, dict) and data.get("mission_id"):
            mid = str(data["mission_id"])
            return {"missions": {mid: data}, "order": [mid]}
    return {"missions": {}, "order": []}


def _save_store(store: dict):
    _atomic_json(STORE_PATH, store)


def _summ(st: dict) -> dict:
    out = loop.summary(st)
    if st.get("plan_only"):
        out["plan_only"] = True
        out["plan_output"] = str(st.get("last_output") or "")[:6000]
        out["plan_status"] = str(st.get("plan_status") or "pending")
    if st.get("goal_rounds"):
        out["goal_rounds"] = gr.summary(st["goal_rounds"])
    if st.get("last_output"):
        out["output"] = str(st.get("last_output"))[:8000]
    out["last_note"] = str(st.get("last_note") or "")
    return out


@_store_tx
def _disarm_restored_goals() -> bool:
    """进程/会话边界：恢复出来的 active goal 先 disarm，等待显式 resume。

    只处理本进程启动前创建的 mission；本进程内新 start 的 goal 保持 armed。
    """
    if _BOUNDARY["done"]:
        return False
    with _LOCK:
        if _BOUNDARY["done"]:
            return False
        store = _load_store()
        changed = False
        for st in (store.get("missions") or {}).values():
            g = st.get("goal_rounds")
            if not g or g.get("phase") != "active":
                continue
            try:
                created = float(g.get("created_at") or 0)
            except (TypeError, ValueError):
                created = 0.0
            if created >= _BOUNDARY_AT:
                continue
            try:
                st["goal_rounds"] = gr.on_session_boundary(g)
            except Exception:
                continue
            if str(st.get("status") or "") == loop.STATUS_RUNNING:
                st["status"] = loop.STATUS_PAUSED
                st["stop_reason"] = "goal_requires_resume"
            changed = True
        if changed:
            _save_store(store)
        _BOUNDARY["done"] = True
        return changed


@_store_tx
def load_state(mid: str = "") -> dict:
    with _LOCK:
        _disarm_restored_goals()
        store = _load_store()
        if mid:
            return dict(store["missions"].get(mid) or {})
        order = store.get("order") or []
        if _LATEST_ID["id"] and _LATEST_ID["id"] in store["missions"]:
            return dict(store["missions"][_LATEST_ID["id"]])
        if order:
            return dict(store["missions"].get(order[-1]) or {})
        return {}


@_store_tx
def save_state(state: dict):
    if not state or not state.get("mission_id"):
        return
    with _LOCK:
        store = _load_store()
        mid = str(state["mission_id"])
        store["missions"][mid] = state
        order = [x for x in (store.get("order") or []) if x != mid]
        order.append(mid)
        store["order"] = order[-200:]
        _save_store(store)
        _LATEST_ID["id"] = mid


def list_missions(limit: int = 30) -> list:
    _disarm_restored_goals()
    store = _load_store()
    order = list(reversed(store.get("order") or []))
    out = []
    for mid in order[:max(1, int(limit or 30))]:
        st = store["missions"].get(mid)
        if st:
            out.append(_summ(st))
    return out


def _log(event: dict):
    try:
        EVENTS_PATH.parent.mkdir(parents=True, exist_ok=True)
        with _LOCK:
            with EVENTS_PATH.open("a", encoding="utf-8") as f:
                f.write(json.dumps(event, ensure_ascii=False) + "\n")
    except Exception:
        pass


# ── 环境与执行器 ────────────────────────────────────────────────────
def probe_local_model(url: str = "http://127.0.0.1:8773/v1/models",
                      timeout: float = 1.5) -> bool:
    import urllib.request
    try:
        with urllib.request.urlopen(url, timeout=float(timeout)) as r:
            return 100 <= int(getattr(r, "status", 0)) < 500
    except Exception:
        return False


def env_probe_default() -> bool:
    if probe_local_model():
        return True
    try:
        from dgtf_engine.sa import dsh_client
        return bool(dsh_client.available(timeout=2))
    except Exception:
        return False


def step_local_mission(state: dict, timeout_s: float = 90) -> dict:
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
            from dgtf_engine.sa.mission import get as _get
            cur = _get(ROOT, mid) or {}
        except Exception:
            cur = {}
        st = str(cur.get("status") or "")
        if st in ("done", "failed", "error", "cancelled"):
            # ★ mission 记录里 result 才是真实产出；note 只是状态串。
            #   原来只回 note（"mission xxx done"）等于把答案丢掉，
            #   下游会把占位符当答案交给用户（假成功）。
            return {"ok": st == "done", "progress": st != last,
                    "answer": str(cur.get("result") or cur.get("error") or ""),
                    "note": "mission %s %s" % (mid, st)}
        last = st
        time.sleep(1.0)
    return {"ok": False, "progress": False, "note": "mission %s 超时" % mid}


def step_fake(state: dict, timeout_s: float = 1.0) -> dict:
    time.sleep(0.05)
    return {"ok": True, "progress": True, "note": "dry-run 步"}


# ── 长期模式 ────────────────────────────────────────────────────────
def _today() -> str:
    return time.strftime("%Y-%m-%d")


def _rearm_if_recurring(st: dict, now: float) -> dict:
    """一轮走完后：长期任务重新武装，否则保持终态。"""
    if not st.get("recurring"):
        return st
    if _today() != str(st.get("rounds_day") or ""):
        st["rounds_day"] = _today()
        st["rounds_today"] = 0
    if str(st.get("status") or "") in (loop.STATUS_DONE,):
        rounds = int(st.get("rounds_today") or 0) + 1
        st["rounds_today"] = rounds
        cap = int(st.get("daily_cap") or 0)
        if cap and rounds >= cap:
            st["status"] = loop.STATUS_DONE
            st["stop_reason"] = "daily_cap"
            return st
        st["status"] = loop.STATUS_WAITING
        st["next_run_at"] = float(now) + float(st.get("interval_s") or 0)
        st["step"] = 0
        st["no_progress"] = 0
        st["failures"] = 0
        st["wait_s"] = 0.0
        st["stop_reason"] = "recurring_rearm"
        st["last_action"] = "rearm"
    return st


# ── 调度 ────────────────────────────────────────────────────────────
def _record_mission_outcome(st: dict) -> None:
    """Append terminal mission outcome to SA self journal (one-shot)."""
    try:
        from dgtf_engine.sa import self_kernel as _sk
        _sk.append_journal({
            "type": "autonomy_mission",
            "mission_id": str(st.get("mission_id") or ""),
            "goal": str(st.get("goal") or "")[:500],
            "status": str(st.get("status") or ""),
            "stop_reason": str(st.get("stop_reason") or ""),
            "steps_done": int(st.get("steps_done") or st.get("step") or 0),
            "permission": str(st.get("permission") or ""),
        })
        try:
            from dgtf_engine.sa import self_messages
            self_messages.push_sa(
                "小SA Mission 结果：" + str(st.get("goal") or "")[:160]
                + " → " + str(st.get("status") or "")
                + ("（" + str(st.get("stop_reason") or "") + "）"
                   if st.get("stop_reason") else ""),
                kind="mission", refs=[str(st.get("mission_id") or "")])
        except Exception:  # noqa: BLE001
            pass
    except Exception:  # noqa: BLE001
        pass


def _tick_one(st: dict, step_fn, env_probe, now: float) -> dict:
    status = str(st.get("status") or "")
    _was_terminal = status in loop.TERMINAL
    # ★ [SA V0.16.23] 全局 PAUSE/STOP（xiaosa.pause/stop 写入）必须先于任何
    #   step 执行生效；原实现它们只对 loop.GoalStore 生效，Mission 线程继续写文件。
    if status in (loop.STATUS_RUNNING, loop.STATUS_WAITING):
        _mk = _control_marker()
        if _mk:
            st["status"] = loop.STATUS_PAUSED
            st["stop_reason"] = ("manual_stop" if _mk == "STOP"
                                 else "manual_pause")
            st["updated_at"] = float(now or 0.0)
            return st
    if status == loop.STATUS_WAITING:
        if float(st.get("next_run_at") or 0) <= float(now):
            st["status"] = loop.STATUS_RUNNING
            st["stop_reason"] = ""
        else:
            return st
    if str(st.get("status") or "") != loop.STATUS_RUNNING:
        return st
    # DSH goal-round 语义：active 但未 armed 时不允许自动续行；round 用尽则 block。
    g = st.get("goal_rounds")
    if g:
        if g.get("phase") == "blocked":
            st["status"] = loop.STATUS_BLOCKED
            st["stop_reason"] = str((g.get("blocker") or {}).get("code")
                                    or st.get("stop_reason") or "goal_blocked")
            return st
        if g.get("phase") == "paused":
            st["status"] = loop.STATUS_PAUSED
            st["stop_reason"] = "goal_paused"
            return st
        if g.get("phase") == "complete":
            st["status"] = loop.STATUS_DONE
            st["stop_reason"] = "goal_complete"
            return st
        if g.get("phase") == "active" and g.get("activation") != "armed":
            st["status"] = loop.STATUS_PAUSED
            st["stop_reason"] = "goal_requires_resume"
            return st
        if (g.get("phase") == "active"
                and int(g.get("rounds_started") or 0) >= int(g.get("max_goal_rounds") or 0)):
            g = gr.update(g, "block", {"code": "round-limit",
                                       "message": "reached max goal rounds"}, now=now)
            st["goal_rounds"] = g
            st["status"] = loop.STATUS_BLOCKED
            st["stop_reason"] = "round_limit"
            return st
    obs = {"env_available": bool(env_probe()), "goal_done": False}
    act = loop.decide(st, obs)
    res = {}
    if act["action"] == loop.ACTION_CONTINUE:
        _step_to = float(st.get("step_timeout_s") or 90.0)
        _is_first_plan = (int(st.get("step") or 0) == 0
                          and not (st.get("actions") or [])
                          and not st.get("plan_used"))
        _plan_budget = float(st.get("plan_budget_s") or 25.0)
        if _is_first_plan:
            _step_to = max(1.0, min(_step_to, _plan_budget))
        _res_box = {}
        def _run_step():
            try:
                _res_box.update(step_fn(st) or {})
            except Exception as exc:  # noqa: BLE001
                _res_box.update({"ok": False, "progress": False,
                                 "note": "执行器异常：%s" % str(exc)[:160]})
        _th_step = threading.Thread(target=_run_step, daemon=True,
                                    name="sa-mission-step")
        _th_step.start()
        _th_step.join(timeout=max(1.0, _step_to))
        if _th_step.is_alive():
            if _is_first_plan:
                res = {"ok": False, "progress": False,
                       "note": "规划超时（%.0fs），已放弃首轮规划" % _step_to,
                       "plan_timeout": True, "plan_ms": int(_step_to * 1000)}
            else:
                res = {"ok": False, "progress": False,
                       "note": "执行超时（%.0fs）已放弃本次返回" % _step_to,
                       "plan_ms": int(_step_to * 1000),
                       "step_timeout": True}
        else:
            res = dict(_res_box)
        st["plan_used"] = True
        if res.get("plan_ms") is not None:
            st["plan_ms"] = int(res.get("plan_ms") or 0)
        if res.get("backend"):
            st["plan_backend"] = str(res.get("backend"))[:80]
    st = loop.apply(st, act, res, now=now)
    if res.get("plan_timeout"):
        # 首轮规划超时优先于 budget_steps_failed 的泛化原因。
        if st.get("status") not in loop.TERMINAL:
            st["status"] = loop.STATUS_BLOCKED
        if str(st.get("stop_reason") or "") in ("", "budget_steps_failed"):
            st["stop_reason"] = "plan_timeout"
    elif res.get("step_timeout"):
        # ★ [SA V0.16.23] 非首轮执行超时：原线程无法强杀，若继续按失败重试，
        #   下一 tick 会与仍在运行的旧 step 并发重复写文件/跑命令。这里直接
        #   blocked(step_timeout)，要求人工 resume 后才再跑。
        if st.get("status") not in loop.TERMINAL:
            st["status"] = loop.STATUS_BLOCKED
        if str(st.get("stop_reason") or "") in ("", "budget_steps_failed"):
            st["stop_reason"] = "step_timeout"
    if res.get("output"):
        st["last_output"] = str(res.get("output"))[:8000]
    if g and act["action"] == loop.ACTION_CONTINUE:
        try:
            g = gr.update(g, "record_round", now=now)
            st["goal_rounds"] = g
            if g.get("phase") == "blocked" and str(st.get("status") or "") not in loop.TERMINAL:
                st["status"] = loop.STATUS_BLOCKED
                st["stop_reason"] = "round_limit"
        except ValueError:
            pass
    if g:
        try:
            if str(st.get("status") or "") == loop.STATUS_DONE and g.get("phase") != "complete":
                st["goal_rounds"] = gr.update(g, "complete", now=now)
            elif (str(st.get("status") or "") == loop.STATUS_BLOCKED
                  and g.get("phase") == "active"):
                st["goal_rounds"] = gr.update(
                    g, "block", {"code": str(st.get("stop_reason") or "blocked"),
                                 "message": "SA mission blocked"}, now=now)
            elif str(st.get("status") or "") == loop.STATUS_PAUSED and g.get("phase") == "active":
                st["goal_rounds"] = gr.update(g, "pause", now=now)
        except ValueError:
            pass
    # 执行期间用户写入 PAUSE/STOP：本次 step 已完成，但非终态结果必须让位给
    # 人工控制态，避免下一 tick 已 RUNNING 继续跑（step 可能耗时 90s）。
    _mk_end = _control_marker()
    if (_mk_end and str(st.get("status") or "")
            in (loop.STATUS_RUNNING, loop.STATUS_WAITING)):
        st["status"] = loop.STATUS_PAUSED
        st["stop_reason"] = ("manual_stop" if _mk_end == "STOP"
                             else "manual_pause")
        st["updated_at"] = now
    st = _rearm_if_recurring(st, now)
    if (not _was_terminal
            and str(st.get("status") or "") in loop.TERMINAL):
        _record_mission_outcome(st)
    _log({"at": now, "mission_id": st.get("mission_id"), "action": act["action"],
          "reason": act["reason"], "status": st.get("status"),
          "result": {k: res.get(k) for k in ("ok", "progress", "note")}})
    return st


@_store_tx
def _commit_tick(st: dict, old_status: str) -> dict:
    """保存 tick 结果；若执行期间用户已 pause/stop，则保留人工控制态。

    ★ [SA V0.16.23] 原实现 save_state(st) 会用 tick 开始时读到的 RUNNING
    覆盖刚写入的 paused/blocked（step 可跑 90s，窗口很大）。这里重新读当前
    状态：若已是 paused/blocked，保留其控制态，仅把本次执行产出/历史带过去。
    """
    mid = str(st.get("mission_id") or "")
    with _LOCK:
        cur = (_load_store().get("missions") or {}).get(mid) or {}
        try:
            if (cur and str(cur.get("status") or "")
                    in (loop.STATUS_PAUSED, loop.STATUS_BLOCKED)
                    and str(cur.get("status") or "") != str(old_status or "")):
                for k in ("last_output", "history", "step", "plan_ms",
                          "plan_backend", "last_note", "updated_at"):
                    if k in st:
                        cur[k] = st[k]
                st = cur
        except Exception:  # noqa: BLE001
            pass
        save_state(st)
    return st


@_tick_tx
def _tick_once(step_fn, env_probe, now=None, mid: str = "") -> dict:
    """推进一个任务（默认最近那个）。保留给判据与调试用。"""
    now = float(now or time.time())
    with _TICK_LOCK:
        st = load_state(mid)
        if not st:
            return {}
        _before = str(st.get("status") or "")
        st = _tick_one(st, step_fn, env_probe, now)
        st = _commit_tick(st, _before)
        return st


@_tick_tx
def _tick_all(step_fn, env_probe, now=None) -> list:
    now = float(now or time.time())
    with _TICK_LOCK:
        _disarm_restored_goals()
        store = _load_store()
        order = store.get("order") or []
        running = 0
        out = []
        for mid in order:
            st = dict(store["missions"].get(mid) or {})
            if not st:
                continue
            stt = str(st.get("status") or "")
            if stt not in (loop.STATUS_RUNNING, loop.STATUS_WAITING):
                out.append(st)
                continue
            if stt == loop.STATUS_RUNNING and running >= _MAX_CONCURRENT_RUNNING:
                out.append(st)
                continue
            before = stt
            st = _tick_one(st, step_fn, env_probe, now)
            if before == loop.STATUS_RUNNING or str(st.get("status")) == loop.STATUS_RUNNING:
                running += 1
            st = _commit_tick(st, before)
            out.append(st)
        return out


def _loop(stop_event, step_fn, env_probe, tick_s):
    while not stop_event.wait(max(1.0, float(tick_s))):
        try:
            _tick_all(step_fn, env_probe)
        except Exception as exc:  # noqa: BLE001
            _log({"at": time.time(), "error": "%s: %s" % (type(exc).__name__, exc)})


# ── 对外 API ────────────────────────────────────────────────────────
def _inline_readonly_actions(goal: str) -> list:
    """Deterministic fallback for common read-only goals.

    Keeps simple missions from being stuck in slow generic planning.
    """
    g = str(goal or "")
    acts = []
    if "tmp" in g.lower() and ("列" in g or "目录" in g):
        acts.append({"op": "list_dir", "path": "tmp"})
    m = __import__("re").search(r"(docs/[^\s，。；;]+\.(?:md|txt|json))", g)
    if m and ("读" in g or "查看" in g):
        acts.append({"op": "read_file", "path": m.group(1)})
    if ("git" in g.lower() or "工作区" in g) and "状态" in g:
        acts.append({"op": "run_cmd", "cmd": "git status --short"})
    if __import__("re").search(
            r"(运行状态|在线状态|健康|daemon|守护|系统状态)", g):
        acts.append({"op": "status_probe"})
    if __import__("re").search(r"(窗口列表|列出.{0,12}窗口|看看.{0,8}窗口|"
                               r"查看.{0,12}(?:可见窗口|窗口标题)|"
                               r"有哪些窗口|可见窗口)", g):
        acts.append({"op": "window_list"})
    if __import__("re").search(r"(进程列表|列出.{0,8}进程|看看.{0,8}进程|"
                               r"运行.{0,8}进程|有哪些进程)", g):
        acts.append({"op": "process_list"})
    _mw = __import__("re").search(
        r"(?:写入|创建|写)文件\s+([^\s，。；;]+)\s*(?:内容|：|:)?\s*(.+)$", g)
    if _mw:
        acts.append({"op": "write_file", "path": _mw.group(1),
                     "content": _mw.group(2).strip()})
    if __import__("re").search(r"(磁盘|空间|存储).{0,8}(剩余|空间|占用|检查|查看)"
                               r"|(剩余|检查|查看).{0,8}(磁盘|空间|存储)", g):
        acts.append({"op": "disk_probe"})
    _mw = __import__("re").search(
        r"(?:读取网页|抓取网页|访问网页|打开网页|抓取|fetch)\s*"
        r"(https?://[^\s，。；;]+)", g)
    if _mw:
        acts.append({"op": "web_fetch", "url": _mw.group(1).rstrip("）)")})
    if __import__("re").search(
            r"(前台窗口|当前窗口|光标位置|剪贴板|情境|屏幕状态)", g):
        acts.append({"op": "context_probe"})
    _ma = __import__("re").search(
        r"(?:打开|启动|运行)\s*(记事本|计算器|画图|资源管理器|notepad|calc|mspaint|explorer)", g, __import__("re").I)
    if _ma:
        _app_ma = _ma.group(1).lower()
        _app_ma = {"notepad": "记事本", "calc": "计算器",
                   "mspaint": "画图", "explorer": "资源管理器"}.get(_app_ma, _app_ma)
        acts.append({"op": "app_launch", "app": _app_ma})
    _ml = __import__("re").search(
        r"(?:本地回答|本地模型回答|用本地模型回答|local answer)\s*[：:]\s*(.+)$", g)
    if _ml:
        acts.append({"op": "local_answer", "question": _ml.group(1).strip()})
    _mo = __import__("re").search(
        r"(?:读取|查看)(Excel|excel|Word|word)(?:文件|表格)?\s+"
        r"([^\s，。；;]+\.(?:xlsx|docx))", g)
    if _mo:
        _app_mo = "Word" if _mo.group(1).lower() == "word" else "Excel"
        acts.append({"op": "office_read", "app": _app_mo,
                     "path": _mo.group(2)})
    _mf = __import__("re").search(
        r"(?:读取|查看|读)文件\s+([^\s，。；;]+)", g)
    if _mf:
        acts.append({"op": "read_file", "path": _mf.group(1)})
    _md = __import__("re").search(
        r"(?:列出|查看)目录\s+([^\s，。；;]+)", g)
    if _md:
        acts.append({"op": "list_dir", "path": _md.group(1)})
    if __import__("re").search(r"(截屏|截图|看看屏幕|屏幕截图|看屏幕)", g):
        acts.append({"op": "screenshot"})
    if __import__("re").search(r"(CPU|cpu|内存|资源使用|性能|负载).{0,12}"
                               r"(检查|查看|状态|使用|报告)|(检查|查看).{0,12}"
                               r"(CPU|cpu|内存|资源使用|性能|负载)", g):
        acts.append({"op": "system_probe"})
    if ("读" in g
            and __import__("re").search(r"(最新|最近).{0,8}(报告|文档|验收)", g)):
        try:
            _files = sorted((ROOT / "docs" / "reports").glob("*.md"),
                            key=lambda x: x.stat().st_mtime, reverse=True)
            if _files:
                acts.append({"op": "read_file",
                             "path": str(_files[0].relative_to(ROOT))
                             .replace("\\", "/")})
        except Exception:  # noqa: BLE001
            pass
    return acts


@_store_tx
def start(goal: str, max_steps: int = 3, dry_run: bool = False,
          tick_s: float = 5.0, step_timeout_s: float = 90.0,
          plan_budget_s: float = 25.0,
          recurring: bool = False, interval_s: float = 0.0,
          daily_cap: int = 0,
          permission: str = executor_port.READ_ONLY,
          allow_write: bool = False, executor: str = "",
          actions: list = None, template: str = "",
          max_goal_rounds: int = gr.DEFAULT_MAX_ROUNDS,
          plan_only: bool = False, instructions: str = "",
          approval_mode: str = "never") -> dict:
    global _THREAD
    goal = str(goal or "").strip()
    if template:
        _t = tpl.get(ROOT, template)
        if not _t:
            return {"ok": False, "error": "模板不存在：%s" % template}
        actions = tpl.expand(_t.get("actions"), {"goal": goal})
        permission = str(_t.get("permission") or permission)
        allow_write = bool(_t.get("allow_write") or allow_write)
        if not goal:
            goal = str(_t.get("title") or template)
    if not goal:
        return {"ok": False, "error": "goal 不能为空"}
    plan_only = bool(plan_only)
    if plan_only:
        # Plan Mode 不写工作区，不需要 allow_write。
        permission = executor_port.READ_ONLY
        allow_write = False
    _acts = list(actions or [])
    if not _acts and not plan_only:
        _acts = _inline_readonly_actions(goal)
    # 去重：规划器偶尔会为同一意图生成重复动作（实测 read_file 出现两次）。
    _uniq_acts = []
    for _a_u in _acts:
        if _a_u not in _uniq_acts:
            _uniq_acts.append(_a_u)
    _acts = _uniq_acts
    for _a in _acts:
        _ok, _why = executor_port.validate_action(_a)
        if not _ok:
            return {"ok": False, "error": "动作校验失败：%s" % _why, "action": _a}
    if str(permission) == executor_port.WORKSPACE_WRITE and not allow_write:
        # 写权限必须显式确认，避免"顺手点一下"就把工作区改了。
        return {"ok": False, "error": "写权限需要 allow_write=true（显式确认）"}
    with _LOCK:
        _mk = _control_marker()
        if _mk:
            return {"ok": False,
                    "error": ("global_paused" if _mk == "PAUSE"
                              else "global_stopped"),
                    "marker": _mk,
                    "hint": "先 xiaosa/autonomy_driver.resume() 清除全局暂停/停止"}
        _steps = len(_acts) if _acts else max(1, int(max_steps or 3))
        st = loop.new_state(goal, max_steps=max(1, int(_steps)))
        st["mission_id"] = "%s-%d" % (st["mission_id"], int(time.time() * 1000) % 100000)
        st["status"] = loop.STATUS_RUNNING
        st["created_at"] = time.time()
        st["updated_at"] = st["created_at"]
        st["dry_run"] = bool(dry_run)
        st["recurring"] = bool(recurring)
        st["interval_s"] = max(0.0, float(interval_s or 0))
        st["daily_cap"] = max(0, int(daily_cap or 0))
        st["rounds_today"] = 0
        st["rounds_day"] = _today()
        st["permission"] = str(permission)
        st["step_timeout_s"] = float(step_timeout_s or 90.0)
        st["plan_budget_s"] = float(plan_budget_s or 25.0)
        st["plan_used"] = False
        st["plan_only"] = plan_only
        st["approval_mode"] = ("ask" if str(approval_mode or "").lower() == "ask"
                               else "never")
        st["instructions"] = str(instructions or "")[:8000]
        st["executor"] = str(executor or "")
        if _acts:
            st["actions"] = _acts
        st["root"] = str(ROOT)
        st["goal_rounds"] = gr.new(goal, max_goal_rounds, now=st["created_at"])
        save_state(st)
        _log({"at": st["created_at"], "event": "start", "mission_id": st["mission_id"],
              "goal": goal, "max_steps": st["budget"]["max_steps"],
              "dry_run": bool(dry_run), "recurring": bool(recurring)})
        # 执行器由端口按任务属性选择（dry_run / 只读 mission / 读写 autonomous）
        step_fn = (lambda s: executor_port.run_step(s, step_timeout_s).as_dict())
        probe = (lambda: True) if dry_run else env_probe_default
        if _THREAD is None or not _THREAD.is_alive():
            _STOP.clear()
            _THREAD = threading.Thread(target=_loop, args=(_STOP, step_fn, probe, tick_s),
                                       daemon=True, name="sa-autonomy")
            _THREAD.start()
        return {"ok": True, "state": _summ(st), "missions": list_missions()}


def _pick(action: str, mid: str = "") -> dict:
    st = load_state(mid)
    if not st:
        return {"ok": False, "error": "找不到任务"}
    return st


@_store_tx
def edit_goal(mid: str = "", goal: str = "", max_goal_rounds=None,
              expected_revision=None) -> dict:
    """编辑 goal 文本/上限；带 CAS 时拒绝陈旧 revision。"""
    with _LOCK:
        st = _pick("edit_goal", mid)
        if not st.get("mission_id"):
            return st
        g = st.get("goal_rounds")
        if not g:
            return {"ok": False, "error": "mission has no goal_rounds",
                    "state": _summ(st)}
        payload = {}
        if goal:
            payload["goal"] = str(goal)[:4000]
        if max_goal_rounds is not None:
            payload["max_goal_rounds"] = int(max_goal_rounds)
        try:
            g = gr.update(g, "edit", payload,
                          expected_revision=expected_revision)
        except (ValueError, TypeError) as exc:
            return {"ok": False, "error": str(exc), "state": _summ(st)}
        st["goal_rounds"] = g
        if goal:
            st["goal"] = str(goal)[:4000]
        st["updated_at"] = time.time()
        save_state(st)
        return {"ok": True, "state": _summ(st)}


def plans(limit: int = 30) -> dict:
    """列出 plan-only 使命（跨进程持久），供 App/审批入口恢复。"""
    try:
        cap = max(1, min(200, int(limit or 30)))
    except (TypeError, ValueError):
        cap = 30
    store = _load_store()
    rows = []
    for st in (store.get("missions") or {}).values():
        if not isinstance(st, dict) or not st.get("plan_only"):
            continue
        rows.append({
            "mission_id": str(st.get("mission_id") or ""),
            "goal": str(st.get("goal") or "")[:500],
            "status": str(st.get("status") or ""),
            "plan_status": str(st.get("plan_status") or "pending"),
            "plan_output": str(st.get("last_output") or "")[:4000],
            "plan_child": str(st.get("plan_child") or ""),
            "goal_rounds": gr.summary(st.get("goal_rounds") or {})
            if st.get("goal_rounds") else {},
            "updated_at": float(st.get("updated_at") or 0),
        })
    rows.sort(key=lambda x: float(x.get("updated_at") or 0), reverse=True)
    return {"ok": True, "plans": rows[:cap], "count": min(len(rows), cap),
            "total": len(rows)}


@_store_tx
def approve_plan(mid: str = "", allow_write: bool = False,
                 max_steps: int = 0) -> dict:
    """把只出计划任务的结果作为已批准计划，启动一次执行任务。"""
    with _LOCK:
        st = _pick("approve_plan", mid)
        if not st.get("mission_id"):
            return st
        if not st.get("plan_only"):
            return {"ok": False, "error": "mission is not plan_only",
                    "state": _summ(st)}
        goal = str(st.get("goal") or "")
        plan = str(st.get("last_output") or "").strip()
        if not plan:
            return {"ok": False, "error": "plan_output_empty",
                    "state": _summ(st)}
        perm = executor_port.WORKSPACE_WRITE if allow_write else executor_port.READ_ONLY
        steps = int(max_steps or (st.get("budget") or {}).get("max_steps") or 3)
        res = start(goal,
                    max_steps=max(1, min(32, steps)),
                    permission=perm, allow_write=bool(allow_write),
                    instructions="已批准计划：\n" + plan[:6000],
                    plan_only=False)
        if res.get("ok"):
            st["plan_status"] = "approved"
            st["plan_approved_at"] = time.time()
            try:
                st["plan_child"] = str(((res.get("state") or {}).get("mission_id")) or "")
            except Exception:
                st["plan_child"] = ""
            save_state(st)
        return res


@_store_tx
def reject_plan(mid: str = "", reason: str = "") -> dict:
    with _LOCK:
        st = _pick("reject_plan", mid)
        if not st.get("mission_id"):
            return st
        if not st.get("plan_only"):
            return {"ok": False, "error": "mission is not plan_only",
                    "state": _summ(st)}
        st["plan_status"] = "rejected"
        st["plan_rejected_reason"] = str(reason or "")[:500]
        st["plan_rejected_at"] = time.time()
        st["updated_at"] = time.time()
        save_state(st)
        return {"ok": True, "state": _summ(st)}


@_store_tx
def pause(mid: str = "") -> dict:
    with _LOCK:
        st = _pick("pause", mid)
        if not st.get("mission_id"):
            return st
        st = loop.pause(st, now=time.time())
        if st.get("goal_rounds"):
            try:
                st["goal_rounds"] = gr.update(st["goal_rounds"], "pause")
            except ValueError:
                pass
        save_state(st)
        return {"ok": True, "state": _summ(st), "missions": list_missions()}


@_store_tx
def resume(mid: str = "") -> dict:
    with _LOCK:
        st = _pick("resume", mid)
        if not st.get("mission_id"):
            return st
        # ★ [SA V0.16.23] 恢复任务时清掉全局 PAUSE/STOP；否则下一 tick 立刻
        #   又会被 marker 暂停，出现“resume 了但永远不跑”。
        _clear_control_markers()
        if st.get("goal_rounds"):
            try:
                st["goal_rounds"] = gr.update(st["goal_rounds"], "resume")
            except ValueError:
                pass
        st = loop.resume(st, now=time.time())
        save_state(st)
        return {"ok": True, "state": _summ(st), "missions": list_missions()}


@_store_tx
def stop(mid: str = "") -> dict:
    with _LOCK:
        st = _pick("stop", mid)
        if not st.get("mission_id"):
            return st
        if str(st.get("status") or "") in loop.TERMINAL:
            return {"ok": True, "state": _summ(st), "missions": list_missions(),
                    "note": "already_terminal"}
        st["status"] = loop.STATUS_BLOCKED
        st["stop_reason"] = "manual_stop"
        st["updated_at"] = time.time()
        if st.get("goal_rounds"):
            try:
                st["goal_rounds"] = gr.update(
                    st["goal_rounds"], "block",
                    {"code": "manual-stop", "message": "user stopped mission"})
            except ValueError:
                pass
        save_state(st)
        return {"ok": True, "state": _summ(st), "missions": list_missions()}


def templates() -> dict:
    return {"ok": True, "items": tpl.list_all(ROOT)}


def save_template(name: str, payload: dict) -> dict:
    return tpl.save(ROOT, name, payload or {})


def delete_template(name: str) -> dict:
    return tpl.delete(ROOT, name)


def preview_template(name: str, goal: str = "") -> dict:
    row = tpl.get(ROOT, name)
    if not row:
        return {"ok": False, "error": "模板不存在"}
    return preview(tpl.expand(row.get("actions"), {"goal": goal}))


def preview(actions) -> dict:
    """预览动作清单会改什么（只读，不落盘）。"""
    acts = list(actions or [])
    try:
        items = executor_port.preview_actions(ROOT, acts)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
    return {"ok": all(i.get("ok") for i in items) if items else False,
            "count": len(items), "items": items}


def status(mid: str = "", limit: int = 20) -> dict:
    st = load_state(mid)
    hist = (st.get("history") or [])[-int(limit or 20):]
    return {"ok": True,
            "state": _summ(st) if st else {"status": loop.STATUS_IDLE},
            "history": hist,
            "missions": list_missions(),
            "running": len([m for m in list_missions(50)
                            if str(m.get("status")) == loop.STATUS_RUNNING]),
            "thread_alive": bool(_THREAD and _THREAD.is_alive())}
