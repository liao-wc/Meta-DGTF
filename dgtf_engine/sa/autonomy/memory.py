# -*- coding: utf-8 -*-
"""Episodic memory for autonomous goals: what worked, what failed and why."""
from __future__ import annotations

import contextlib
import json
import threading
import time
from pathlib import Path


class MemoryStore:
    def __init__(self, root=".", path: str = ""):
        self.root = Path(root).resolve()
        self.path = Path(path) if path else (
            self.root / "dgtf_memory" / "autonomy" / "memory.jsonl")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def record(self, goal: dict, action: dict, outcome: str,
               lesson: str = "", evidence=None, cost: float = 0.0,
               dnt=None, engine=None) -> dict:
        rec = {"schema": "meta_dgtf.autonomy.memory.v1",
               "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
               "goal_id": str((goal or {}).get("id") or ""),
               "goal_title": str((goal or {}).get("title") or ""),
               "action": str((action or {}).get("type") or ""),
               "outcome": str(outcome or ""),
               "lesson": str(lesson or "")[:1000],
               "evidence": [str(x)[:500] for x in (evidence or [])][:10],
               "dnt": dict(dnt or {}),
               "engine": dict(engine or {}),
               "cost": float(cost or 0.0)}
        line = json.dumps(rec, ensure_ascii=False, sort_keys=True)
        with self._lock:
            with self._record_guard():
                with self.path.open("a", encoding="utf-8") as fh:
                    fh.write(line + "\n")
            if rec["lesson"] and rec["outcome"] in ("done", "failed"):
                self._append_lesson(rec)
        return rec

    _MAX_LESSONS = 2000

    @contextlib.contextmanager
    def _record_guard(self):
        """主记忆文件跨进程追加锁。"""
        path = self.path.with_suffix(self.path.suffix + ".lock")
        path.parent.mkdir(parents=True, exist_ok=True)
        fh = path.open("a+b")
        locked = False
        try:
            try:
                import msvcrt
            except Exception:  # noqa: BLE001
                locked = True
            else:
                try:
                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
                    locked = True
                except OSError:
                    locked = False
            yield locked
        finally:
            if locked:
                try:
                    import msvcrt
                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
                except Exception:  # noqa: BLE001
                    pass
            try:
                fh.close()
            except Exception:  # noqa: BLE001
                pass

    def _lesson_path(self) -> Path:
        return self.path.with_name("lesson_index.jsonl")

    @contextlib.contextmanager
    def _lesson_guard(self):
        """教训索引跨进程写锁（读-改-写必须原子）。"""
        path = self._lesson_path().with_suffix(".lock")
        path.parent.mkdir(parents=True, exist_ok=True)
        fh = path.open("a+b")
        locked = False
        try:
            try:
                import msvcrt
            except Exception:  # noqa: BLE001
                locked = True
            else:
                try:
                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
                    locked = True
                except OSError:
                    locked = False
            yield locked
        finally:
            if locked:
                try:
                    import msvcrt
                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
                except Exception:  # noqa: BLE001
                    pass
            try:
                fh.close()
            except Exception:  # noqa: BLE001
                pass

    def _append_lesson(self, rec: dict) -> None:
        try:
            with self._lesson_guard():
                return self._append_lesson_locked(rec)
        except Exception:  # noqa: BLE001
            pass

    def _append_lesson_locked(self, rec: dict) -> None:
        try:
            path = self._lesson_path()
            row = {"ts": rec.get("ts"), "lesson": rec.get("lesson")[:1000],
                   "goal_title": rec.get("goal_title")[:300],
                   "outcome": rec.get("outcome")}
            lines = []
            if path.is_file():
                lines = path.read_text(encoding="utf-8").splitlines()
            lines.append(json.dumps(row, ensure_ascii=False))
            if len(lines) > self._MAX_LESSONS:
                lines = lines[-self._MAX_LESSONS:]
            tmp = path.with_suffix(".tmp")
            tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
            tmp.replace(path)
        except Exception:  # noqa: BLE001
            pass

    _MAX_TAIL = 5000

    def tail(self, n: int = 30) -> list:
        n = max(1, min(self._MAX_TAIL, int(n or 30)))
        with self._lock:
            try:
                lines = self.path.read_text(encoding="utf-8").splitlines()
            except Exception:
                return []
        rows = []
        for line in lines[-n:]:
            try:
                rows.append(json.loads(line))
            except Exception:
                continue
        return rows

    def search(self, query: str, n: int = 10) -> list:
        q = str(query or "").strip().lower()
        if not q:
            return self.tail(n)
        import re as _re
        terms = [t for t in _re.findall(r"[a-z0-9_]{2,}|[\u4e00-\u9fff]{2,}", q)
                 if t]
        terms = list(dict.fromkeys(terms))[:12]
        if not terms:
            terms = [q]
        rows = self.tail(2000)
        scored = []
        for idx, r in enumerate(rows):
            blob = (str(r.get("goal_title")) + " " + str(r.get("lesson")) + " "
                    + " ".join(str(x) for x in (r.get("evidence") or []))
                    + " " + json.dumps(r.get("dnt") or {}, ensure_ascii=False)
                    + " " + json.dumps(r.get("engine") or {},
                                       ensure_ascii=False)).lower()
            score = 0
            for t in terms:
                if t in blob:
                    # 技术/英文词更有区分度；中文泛词权重低。
                    score += 3 if (_re.search(r"[a-z]", t) and len(t) >= 3) else 1
            if score:
                scored.append((score, idx, r))
        if not scored:
            # 主记忆无命中时回查高价值教训索引。
            try:
                idxp = self._lesson_path()
                if idxp.is_file():
                    for pos, line in enumerate(reversed(
                            idxp.read_text(encoding="utf-8").splitlines())):
                        try:
                            row = json.loads(line)
                        except Exception:
                            continue
                        blob = (str(row.get("goal_title")) + " "
                                + str(row.get("lesson"))).lower()
                        score = sum(
                            3 if (_re.search(r"[a-z]", t) and len(t) >= 3)
                            else 1 for t in terms if t in blob)
                        if score:
                            scored.append((score, pos, row))
            except Exception:  # noqa: BLE001
                pass
        scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
        return [r for _, _, r in scored[:max(1, int(n))]]

    def lessons(self, n: int = 20) -> list:
        out, seen = [], set()
        for r in reversed(self.tail(1000)):
            lesson = str(r.get("lesson") or "")
            if lesson and lesson not in seen:
                seen.add(lesson)
                out.append(lesson)
            if len(out) >= n:
                return out
        try:
            idx = self._lesson_path()
            if idx.is_file():
                for line in reversed(idx.read_text(
                        encoding="utf-8").splitlines()):
                    try:
                        lesson = str(json.loads(line).get("lesson") or "")
                    except Exception:
                        continue
                    if lesson and lesson not in seen:
                        seen.add(lesson)
                        out.append(lesson)
                    if len(out) >= n:
                        break
        except Exception:  # noqa: BLE001
            pass
        return out

    def stats(self, window: int = 0) -> dict:
        import os
        _w = int(window or os.getenv("DGTF_STATS_WINDOW", "100") or 100)
        _w = max(1, min(1000, _w))
        rows = self.tail(5000)
        ok = sum(1 for r in rows if r.get("outcome") == "done")
        hit_rows = [r for r in rows
                    if int(((r.get("engine") or {}).get("memory_hits") or 0)) > 0]
        hit_ok = sum(1 for r in hit_rows if r.get("outcome") == "done")
        hint_rows = [r for r in rows
                     if int(((r.get("engine") or {}).get("retry_hints_n") or 0)) > 0]
        hint_ok = sum(1 for r in hint_rows if r.get("outcome") == "done")
        hybrid_rows = [r for r in rows
                       if str(((r.get("engine") or {}).get("hybrid_mode") or ""))]
        hybrid_modes = {}
        for r in hybrid_rows:
            mode = str(((r.get("engine") or {}).get("hybrid_mode") or ""))
            cell = hybrid_modes.setdefault(
                mode, {"runs": 0, "done": 0, "total_ms": 0})
            cell["runs"] += 1
            cell["total_ms"] += int(((r.get("engine") or {}).get(
                "hybrid_elapsed_ms") or 0))
            if r.get("outcome") == "done":
                cell["done"] += 1
        hybrid_first_arms = {}
        for r in hybrid_rows:
            arm = str(((r.get("engine") or {}).get("hybrid_first_arm") or ""))
            if not arm:
                continue
            cell = hybrid_first_arms.setdefault(
                arm, {"runs": 0, "done": 0, "total_ms": 0})
            cell["runs"] += 1
            cell["total_ms"] += int(((r.get("engine") or {}).get(
                "hybrid_elapsed_ms") or 0))
            if r.get("outcome") == "done":
                cell["done"] += 1
        for cell in hybrid_modes.values():
            cell["avg_ms"] = (round(cell["total_ms"] / cell["runs"], 1)
                              if cell["runs"] else None)
        for cell in hybrid_first_arms.values():
            cell["avg_ms"] = (round(cell["total_ms"] / cell["runs"], 1)
                              if cell["runs"] else None)
        planner_arms = {}
        for r in rows:
            arm = str(((r.get("engine") or {}).get("planner_arm") or ""))
            if not arm:
                continue
            cell = planner_arms.setdefault(
                arm, {"runs": 0, "done": 0, "tokens": 0, "total_ms": 0})
            cell["runs"] += 1
            cell["tokens"] += int(((r.get("engine") or {}).get(
                "planner_tokens") or 0))
            cell["total_ms"] += int(((r.get("engine") or {}).get(
                "hybrid_elapsed_ms") or 0))
            if r.get("outcome") == "done":
                cell["done"] += 1
        for cell in planner_arms.values():
            cell["avg_tokens"] = (round(cell["tokens"] / cell["runs"], 1)
                                  if cell["runs"] else None)
            cell["avg_ms"] = (round(cell["total_ms"] / cell["runs"], 1)
                              if cell["runs"] else None)
        # ★ 滑窗：最近 100 条，避免历史长任务污染当前成本决策。
        recent = rows[-_w:]
        recent_planner_arms = {}
        for r in recent:
            arm = str(((r.get("engine") or {}).get("planner_arm") or ""))
            if not arm:
                continue
            cell = recent_planner_arms.setdefault(
                arm, {"runs": 0, "done": 0, "tokens": 0, "total_ms": 0})
            cell["runs"] += 1
            cell["tokens"] += int(((r.get("engine") or {}).get(
                "planner_tokens") or 0))
            cell["total_ms"] += int(((r.get("engine") or {}).get(
                "hybrid_elapsed_ms") or 0))
            if r.get("outcome") == "done":
                cell["done"] += 1
        for cell in recent_planner_arms.values():
            cell["avg_tokens"] = (round(cell["tokens"] / cell["runs"], 1)
                                  if cell["runs"] else None)
            cell["avg_ms"] = (round(cell["total_ms"] / cell["runs"], 1)
                              if cell["runs"] else None)
        # ★ 100 条窗口 + 指数衰减：近期权重高，旧样本仍保留但逐渐减弱。
        try:
            _decay = float(os.getenv("DGTF_STATS_DECAY", "0.9") or 0.9)
        except Exception:  # noqa: BLE001
            _decay = 0.9
        _decay = max(0.5, min(0.999, _decay))
        decay_planner_arms = {}
        _n = len(recent)
        for _i, r in enumerate(recent):
            arm = str(((r.get("engine") or {}).get("planner_arm") or ""))
            if not arm:
                continue
            w = _decay ** (_n - 1 - _i)
            cell = decay_planner_arms.setdefault(
                arm, {"runs": 0, "done": 0, "weight": 0.0,
                       "tokens_w": 0.0, "ms_w": 0.0})
            cell["runs"] += 1
            cell["weight"] += w
            cell["tokens_w"] += int(((r.get("engine") or {}).get(
                "planner_tokens") or 0)) * w
            cell["ms_w"] += int(((r.get("engine") or {}).get(
                "hybrid_elapsed_ms") or 0)) * w
            if r.get("outcome") == "done":
                cell["done"] += 1
        for cell in decay_planner_arms.values():
            cell["avg_tokens"] = (round(cell["tokens_w"] / cell["weight"], 1)
                                  if cell["weight"] else None)
            cell["avg_ms"] = (round(cell["ms_w"] / cell["weight"], 1)
                              if cell["weight"] else None)
            del cell["tokens_w"]; del cell["ms_w"]
        hybrid_ok = sum(1 for r in hybrid_rows if r.get("outcome") == "done")
        return {"path": str(self.path), "total": len(rows),
                "done": ok, "failed": len(rows) - ok,
                "memory_hit_runs": len(hit_rows),
                "memory_hit_done": hit_ok,
                "memory_hit_rate": (round(hit_ok / len(hit_rows), 4)
                                    if hit_rows else None),
                "retry_hint_runs": len(hint_rows),
                "retry_hint_done": hint_ok,
                "retry_hint_rate": (round(hint_ok / len(hint_rows), 4)
                                    if hint_rows else None),
                "hybrid_runs": len(hybrid_rows),
                "hybrid_done": hybrid_ok,
                "hybrid_rate": (round(hybrid_ok / len(hybrid_rows), 4)
                                if hybrid_rows else None),
                "hybrid_modes": hybrid_modes,
                "hybrid_first_arms": hybrid_first_arms,
                "planner_arms": planner_arms,
                "recent_planner_arms": recent_planner_arms,
                "decay_planner_arms": decay_planner_arms,
                "recent_window": _w,
                "stats_decay": _decay}
