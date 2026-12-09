# -*- coding: utf-8 -*-
"""Persistent autonomy goal store.

A goal is durable state, not a prompt: it survives restarts and is the unit
the autonomy loop claims, attempts, verifies and completes.
"""
from __future__ import annotations

import contextlib
import ctypes
import json
import msvcrt
import os
import threading
import time
import uuid
from pathlib import Path

STATUSES = ("pending", "active", "done", "blocked", "failed")


def _pid_alive(pid) -> bool:
    try:
        pid = int(pid or 0)
    except Exception:
        return False
    if pid <= 0:
        return False
    try:
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
        if not h:
            return False
        ctypes.windll.kernel32.CloseHandle(h)
        return True
    except Exception:
        # Unknown platform/API: do not steal a live goal on uncertainty.
        return True


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _atomic_write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp-" + uuid.uuid4().hex[:8])
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    last = None
    for i in range(40):
        try:
            os.replace(str(tmp), str(path))
            return
        except PermissionError as exc:  # Windows host lock
            last = exc
            time.sleep(min(0.5, 0.03 * (1.25 ** min(i, 12))))
    # 原子替换长期失败时退化为直接写（调用方通常持有跨进程锁）。
    try:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                        encoding="utf-8")
        tmp.unlink(missing_ok=True)
        return
    except Exception as exc:  # noqa: BLE001
        last = last or exc
    try:
        tmp.unlink(missing_ok=True)
    except Exception:
        pass
    if last:
        raise last


class GoalStore:
    def __init__(self, root=".", path: str = ""):
        self.root = Path(root).resolve()
        self.path = Path(path) if path else (
            self.root / "dgtf_memory" / "autonomy" / "goals.json")
        self._lock = threading.RLock()
        if not self.path.is_file():
            self._save({"schema": "meta_dgtf.autonomy.goals.v1",
                        "updated_at": _now(), "goals": []})
        self._data = self._load()

    def _load(self) -> dict:
        try:
            obj = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            obj = {"schema": "meta_dgtf.autonomy.goals.v1", "goals": []}
        obj.setdefault("goals", [])
        return obj

    def _save(self, data: dict = None) -> None:
        data = data if data is not None else self._data
        data["updated_at"] = _now()
        _atomic_write(self.path, data)
        self._data = data

    def reload(self) -> None:
        with self._lock:
            self._data = self._load()

    def goals(self) -> list:
        with self._lock:
            return [dict(x) for x in self._data.get("goals", [])]

    def get(self, goal_id: str) -> dict:
        with self._lock:
            for g in self._data.get("goals", []):
                if str(g.get("id")) == str(goal_id):
                    return dict(g)
        return {}

    @contextlib.contextmanager
    def _xlock(self):
        """Cross-process lock for goals.json (App + autonomy + mission worker)."""
        lock = self.path.with_name(self.path.name + ".lock")
        lock.parent.mkdir(parents=True, exist_ok=True)
        fh = None
        deadline = time.time() + 10.0
        while time.time() < deadline:
            try:
                fh = open(lock, "a+b")
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                try:
                    if fh:
                        fh.close()
                except Exception:
                    pass
                fh = None
                time.sleep(0.02)
        if fh is None:
            # 锁拿不到也不能静默丢目标；退化为进程内串行。
            yield
            return
        try:
            yield
        finally:
            try:
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            except Exception:
                pass
            try:
                fh.close()
            except Exception:
                pass

    def add(self, title: str, objective: str = "", priority: int = 5,
            success_criteria=None, source: str = "user", parent: str = "",
            dedupe: bool = True, max_attempts: int = 3) -> dict:
        title = str(title or "").strip()
        objective = str(objective or title).strip()
        if not title:
            raise ValueError("goal title required")
        with self._xlock():
            self._data = self._load()
            return self._add_locked(title, objective, priority, success_criteria,
                                    source, parent, dedupe, max_attempts)

    def _add_locked(self, title, objective, priority, success_criteria, source,
                    parent, dedupe, max_attempts) -> dict:
        with self._lock:
            if dedupe:
                for g in self._data.get("goals", []):
                    if (str(g.get("title")) == title
                            and str(g.get("status")) in ("pending", "active")):
                        return dict(g)
            g = {"id": "g-" + uuid.uuid4().hex[:12],
                 "title": title, "objective": objective,
                 "priority": int(priority), "status": "pending",
                 "source": str(source or "user"), "parent": str(parent or ""),
                 "success_criteria": list(success_criteria or []),
                 "attempts": 0, "max_attempts": max(1, int(max_attempts)),
                 "created_at": _now(), "updated_at": _now(),
                 "started_at": "", "finished_at": "", "evidence": [],
                 "last_error": "", "result": {}}
            self._data.setdefault("goals", []).append(g)
            self._save()
            return dict(g)

    @contextlib.contextmanager
    def _xlocked(self):
        """跨进程锁 + 最新数据，供写操作使用。"""
        with self._xlock():
            self._data = self._load()
            with self._lock:
                yield

    def next_ready(self) -> dict:
        """取下一个待办目标；2026-12-09 起跳过前提已失效的目标。

        纪律：
        - **只读过滤**：premise_dead 的目标仍留在 goals.json 里保持 pending，
          不标记、不写回——将来前提恢复（例如脏文件又出现）仍能被选中。
        - **不跳过非 premise_dead**：done / pending / 判定异常一律照旧参与排序，
          避免启发式误判把正常目标饿死。
        - **可关**：DGTF_SA_STALE_GATE=0 退回旧行为（只按 status 过滤）。
        """
        with self._xlocked():
            rows = [g for g in self._data.get("goals", [])
                    if str(g.get("status")) == "pending"]
            rows.sort(key=lambda g: (int(g.get("priority")
                                            if g.get("priority") is not None
                                            else 5),
                                     str(g.get("created_at") or "")))
            if not rows:
                return {}
            enabled = str(os.getenv("DGTF_SA_STALE_GATE", "1")).strip().lower() \
                not in ("0", "false", "off", "no")
            if not enabled:
                return dict(rows[0])
            try:
                # 双路导入：包内走相对，顶层/动态加载走绝对。
                #   只写相对导入会 ValueError 且被外层 except 吞掉 ⇒
                #   stale gate 静默失效却看起来在工作（route_stats 踩过同坑）。
                try:
                    from ..stale_goals import Ctx as _StaleCtx
                    from ..stale_goals import evaluate as _stale_eval
                except (ImportError, ValueError):
                    from dgtf_engine.sa.stale_goals import Ctx as _StaleCtx
                    from dgtf_engine.sa.stale_goals import evaluate as _stale_eval
                ctx = _StaleCtx(str(self.root))
                for g in rows:
                    if _stale_eval(g, ctx).get("verdict") != "premise_dead":
                        return dict(g)
                # 全部前提失效：不返回第一个（会让空转），返回空让 policy 走提案路径
                return {}
            except Exception:
                # 判定失败一律降级为原行为，并留痕到 logger（受 verbose 控制会静默，
                # 故同时写 status 证据由上层 tick 负责；这里不引入新副作用）。
                return dict(rows[0])

    def start(self, goal_id: str) -> dict:
        with self._xlock():
            self._data = self._load()
            with self._lock:
                for g in self._data.get("goals", []):
                    if str(g.get("id")) == str(goal_id):
                        g["status"] = "active"
                        g["attempts"] = int(g.get("attempts") or 0) + 1
                        g["started_at"] = _now()
                        g["updated_at"] = _now()
                        g["owner_pid"] = os.getpid()
                        g["heartbeat_at"] = _now()
                        self._save()
                        return dict(g)
        return {}

    def _post_goal_cleanup(self) -> None:
        """Goal 终态收尾：只清理测试资源，失败不影响 goal 结果。"""
        try:
            import subprocess as _sp
            import sys as _sys
            script = self.root / "scripts" / "sa_cleanup.py"
            if not script.is_file():
                return
            _sp.run([_sys.executable, "-u", str(script)],
                    cwd=str(self.root), stdout=_sp.DEVNULL,
                    stderr=_sp.DEVNULL, timeout=60)
        except Exception:  # noqa: BLE001
            return

    def finish(self, goal_id: str, status: str, result: dict = None,
               evidence=None, error: str = "") -> dict:
        status = str(status or "failed")
        if status not in STATUSES:
            status = "failed"
        with self._xlock():
            self._data = self._load()
            with self._lock:
                for g in self._data.get("goals", []):
                    if str(g.get("id")) == str(goal_id):
                        g["status"] = status
                        g["updated_at"] = _now()
                        g["finished_at"] = _now()
                        g["result"] = dict(result or {})
                        g["last_error"] = str(error or "")[:1200]
                        for _k in ("owner_pid", "heartbeat_at", "lease_until"):
                            g.pop(_k, None)
                        if evidence:
                            g.setdefault("evidence", []).extend(
                                [str(x)[:1000] for x in (evidence or [])][:20])
                        self._save()
                        _done = dict(g)
                        try:
                            self._post_goal_cleanup()
                        except Exception:  # noqa: BLE001
                            pass
                        return _done
        return {}

    def retry_or_fail(self, goal_id: str, error: str,
                      result: dict = None) -> dict:
        g = self.get(goal_id)
        if not g:
            return {}
        attempts = int(g.get("attempts") or 0)
        max_attempts = int(g.get("max_attempts") or 1)
        if attempts < max_attempts:
            with self._xlock():
                self._data = self._load()
                with self._lock:
                    for x in self._data.get("goals", []):
                        if str(x.get("id")) == str(goal_id):
                            x["status"] = "pending"
                            x["last_error"] = str(error or "")[:1200]
                            x["result"] = dict(result or {})
                            x["updated_at"] = _now()
                            for _k in ("owner_pid", "heartbeat_at",
                                       "lease_until"):
                                x.pop(_k, None)
                            self._save()
                            return dict(x)
        return self.finish(goal_id, "failed", result=result, error=error)

    def patch(self, goal_id: str, fields: dict) -> dict:
        """Partial update (e.g. dnt_history) under cross-process lock."""
        with self._xlock():
            self._data = self._load()
            for g in self._data.get("goals", []):
                if str(g.get("id")) == str(goal_id):
                    g.update(dict(fields or {}))
                    self._save()
                    return dict(g)
        return {}

    def heartbeat(self, goal_id: str) -> dict:
        """Refresh the running goal's lease without changing attempts."""
        with self._xlock():
            self._data = self._load()
            for g in self._data.get("goals", []):
                if str(g.get("id")) == str(goal_id):
                    if str(g.get("status")) != "active":
                        return {}
                    g["heartbeat_at"] = _now()
                    g["updated_at"] = _now()
                    g["owner_pid"] = os.getpid()
                    self._save()
                    return dict(g)
        return {}

    def recover_stale(self, max_age_s: float = 1800.0,
                      max_retry_age_s: float = 86400.0,
                      limit: int = 200) -> list:
        """Recover active goals whose owner died or whose heartbeat is stale.

        Old stale goals are failed with evidence; recently stale goals with
        retries left are requeued. No goal is silently deleted.
        """
        now = time.time()
        recovered = []
        with self._xlocked():
            for g in self._data.get("goals", []):
                if str(g.get("status")) != "active":
                    continue
                if len(recovered) >= max(1, int(limit or 200)):
                    break
                last_ts = 0.0
                for k in ("heartbeat_at", "updated_at", "started_at"):
                    raw = str(g.get(k) or "")
                    try:
                        last_ts = max(last_ts, time.mktime(time.strptime(
                            raw, "%Y-%m-%dT%H:%M:%S")))
                    except Exception:
                        pass
                age = now - last_ts if last_ts else 1e12
                owner = int(g.get("owner_pid") or 0)
                owner_dead = bool(owner and not _pid_alive(owner))
                if not owner_dead and age <= max(60.0, float(max_age_s)):
                    continue
                attempts = int(g.get("attempts") or 0)
                max_attempts = int(g.get("max_attempts") or 1)
                requeue = (age <= max(60.0, float(max_retry_age_s))
                           and attempts < max_attempts)
                old = str(g.get("status"))
                g["status"] = "pending" if requeue else "failed"
                g["last_error"] = (
                    "recovered_stale_retry" if requeue
                    else "recovered_stale_failed")
                g["updated_at"] = _now()
                g.setdefault("evidence", []).append(
                    "recovered_stale:owner_pid=%s:age_s=%s:from=%s"
                    % (owner, round(age, 1), old))
                for _k in ("owner_pid", "heartbeat_at", "lease_until"):
                    g.pop(_k, None)
                recovered.append({"id": g.get("id"), "title": g.get("title"),
                                  "status": g["status"], "age_s": round(age, 1),
                                  "owner_dead": owner_dead})
            if recovered:
                self._save()
        return recovered

    def stats(self) -> dict:
        with self._xlocked():
            rows = self._data.get("goals", [])
            out = {s: 0 for s in STATUSES}
            for g in rows:
                s = str(g.get("status") or "pending")
                out[s] = out.get(s, 0) + 1
            out["total"] = len(rows)
            out["path"] = str(self.path)
            out["updated_at"] = self._data.get("updated_at")
            return out


def seed_phases(store: GoalStore) -> list:
    """Seed the four autonomy phases once per store."""
    phases = [
        ("P0 自主闭环：目标持久化+心跳+感知+验证回滚",
         "实现并验证 autonomy loop 的 P0：持久目标、心跳 daemon、环境感知、"
         "测试验证、checkpoint/rollback、App 状态端点、kill switch。", 1,
         ["autonomy P0 单测通过", "daemon run_once 可记录目标完成/失败",
          "App /api/autonomy/status 可用"]),
        ("P1 异常驱动自动修复",
         "接入 sensors 异常发现（测试失败/未提交变更/依赖缺失/App 不健康），"
         "自动生成修复目标并执行验证。", 2,
         ["异常→目标生成测试通过", "修复目标可完成/失败可记录"]),
        ("P2 自我修改 worktree",
         "自主修改自身代码时使用独立 git worktree，测试/验收通过才合并，"
         "失败自动丢弃。", 3, ["worktree 创建/丢弃测试通过", "验证门禁生效"]),
        ("P3 开放目标/预算/独立评审",
         "SA 从 backlog/指标自己提出目标，带预算、超时、风险分级和独立评审；"
         "无人工提示可连续运行并安全停止。", 4,
         ["proposal 生成/去重测试通过", "预算与评审门禁通过"]),
    ]
    out = []
    for title, obj, pri, criteria in phases:
        out.append(store.add(title, obj, priority=pri,
                             success_criteria=criteria, source="seed"))
    return out
