# -*- coding: utf-8 -*-
"""SA self-feedback reinforcement learning + memory layer."""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import threading
import time
from pathlib import Path

from dgtf_engine.sa.arch import state_io as _state

FEEDBACK_CATEGORIES = (
    "quality", "tool", "speed", "ui", "bug", "other",
)
CATEGORY_PREFIX_RE = None
SCHEMA = "meta_dgtf.sa.feedback_memory.v1"
ALPHA = 0.22
MAX_EPISODES = 1200
MAX_STATES = 600
MIN_VISITS = 3
_ARCH_CACHE = {}
_ARCH_CACHE_TTL = 15.0


def _tok(text: str) -> set:
    s = str(text or "").lower()
    chars = [c for c in s if 0x4e00 <= ord(c) <= 0x9fff]
    grams = set()
    for i in range(max(0, len(chars) - 1)):
        grams.add(chars[i] + chars[i + 1])
    for w in re.findall(r"[a-z0-9_./-]{2,}", s):
        grams.add("w:" + w[:40])
    return grams


def _sim(a: str, b: str) -> float:
    x, y = _tok(a), _tok(b)
    if not x or not y:
        return 0.0
    return len(x & y) / float(len(x | y))


def _hash_vec(text: str, dims: int = 256) -> list:
    """确定性稀疏哈希向量；无外部 embedding 时的向量召回回退。"""
    vec = [0.0] * int(dims)
    s = str(text or "").lower()
    toks = list(_tok(s))
    chars = [c for c in s if 0x4e00 <= ord(c) <= 0x9fff]
    toks += ["".join(chars[i:i + 3]) for i in range(max(0, len(chars) - 2))]
    for t in toks:
        h = int(hashlib.sha1(t.encode("utf-8")).hexdigest()[:8], 16)
        vec[h % dims] += 1.0
    norm = math.sqrt(sum(x * x for x in vec))
    return [x / norm for x in vec] if norm else vec


def _cos(a: list, b: list) -> float:
    if not a or not b:
        return 0.0
    return sum(x * y for x, y in zip(a, b))


def _task_class(task: str, cap: str = "") -> str:
    try:
        from .dynamic_orchestrator import task_class as _tc
        return _tc(task, cap)
    except Exception:
        return "qa"


class FeedbackMemory:
    def __init__(self, root="."):
        self.root = Path(root).resolve()
        self.dir = self.root / "dgtf_memory" / "sa_feedback"
        self.episodes_path = self.dir / "episodes.jsonl"
        self.q_path = self.dir / "q_table.json"
        self.backend_q_path = self.dir / "backend_q.json"
        self.semantic_path = self.dir / "semantic.json"
        self.human_path = self.dir / "human_feedback.jsonl"
        self._lock = threading.RLock()

    def _ensure(self):
        self.dir.mkdir(parents=True, exist_ok=True)

    def add_episode(self, ep: dict) -> dict:
        row = dict(ep or {})
        row.setdefault("ts", time.time())
        # ★ [SA V0.16.11] 跨实例同路径串行：dispatch 每次新建 FeedbackMemory，
        #   实例级 _lock 保护不到并发请求，append 可能交错、prune 可能丢行。
        with _state.path_lock(self.episodes_path), self._lock:
            self._ensure()
            try:
                with self.episodes_path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(row, ensure_ascii=False) + chr(10))
            except Exception:
                return {}
            # ★ 行数缓存：每 append 后只更新计数，不再整文件重读（见 state_io）。
            _state.note_append(self.episodes_path, 1)
            self._prune_episodes()
        return row

    def _prune_episodes(self):
        try:
            if _state.line_count(self.episodes_path) <= MAX_EPISODES:
                return
            lines = self.episodes_path.read_text(
                encoding="utf-8", errors="replace").splitlines()
            if len(lines) > MAX_EPISODES:
                self.episodes_path.write_text(
                    chr(10).join(lines[-MAX_EPISODES:]) + chr(10),
                    encoding="utf-8")
                _state.set_line_count(self.episodes_path, MAX_EPISODES)
        except Exception:
            pass

    def episode_count(self) -> int:
        return _state.line_count(self.episodes_path)

    def episodes(self) -> list:
        rows = []
        try:
            for line in self.episodes_path.read_text(
                    encoding="utf-8", errors="replace").splitlines():
                try:
                    rows.append(json.loads(line))
                except Exception:
                    pass
        except Exception:
            return []
        return rows

    def recall(self, task: str, k: int = 3) -> list:
        task = str(task or "")
        scored = []
        eps = self.episodes()
        texts = [str(ep.get("task") or "") for ep in eps]
        bge = None
        try:
            from dgtf_engine.sa.arch.embedding import embed_cached
            _v = embed_cached([task] + texts)
            if _v and len(_v) == len(eps) + 1:
                bge = _v
        except Exception:
            bge = None
        qv = bge[0] if bge else _hash_vec(task)
        vec_kind = "bge" if bge else "hash"
        for i, ep in enumerate(eps):
            sim = _sim(task, texts[i])
            if bge:
                vec = _cos(qv, bge[i + 1])
                score = 0.45 * sim + 0.55 * vec
            else:
                vec = _cos(qv, _hash_vec(texts[i]))
                score = 0.6 * sim + 0.4 * vec
            if score > 0:
                scored.append((score, sim, vec, ep, vec_kind))
        scored.sort(key=lambda x: -x[0])
        out = []
        for score, sim, vec, ep, vec_kind in scored[:max(1, int(k or 3))]:
            out.append({"task": str(ep.get("task") or "")[:300],
                        "mode": str(ep.get("mode") or ""),
                        "backend": str(ep.get("backend") or ""),
                        "ok": bool(ep.get("ok")),
                        "quality": ep.get("quality"),
                        "ms": ep.get("ms"),
                        "sim": round(sim, 3), "vec": round(vec, 3),
                        "vec_kind": vec_kind,
                        "score": round(score, 3),
                        "summary": str(ep.get("summary") or "")[:500],
                        "lesson": str(ep.get("lesson") or "")[:400]})
        return out

    def _quality(self, arch: dict) -> float:
        try:
            eng = dict(arch.get("engine") or {})
            native = dict((eng.get("meta") or {}).get("native") or {})
            q = dict(native.get("quality") or {})
            if q.get("score") is not None:
                return max(0.0, min(1.0, float(q.get("score")) / 100.0))
        except Exception:
            pass
        aud = str(((arch.get("audit") or {})).get("status") or "")
        return 0.85 if aud == "pass" else (0.55 if aud == "warn" else 0.2)

    def reward_hacking_risk(self, arch: dict) -> list:
        """DSec 风格：高奖励但缺独立证据 -> 标记/降权，不采信自评。"""
        reasons = []
        aud = str((arch.get("audit") or {}).get("status") or "")
        pub = bool((arch.get("publication") or {}).get("published"))
        acc = str((arch.get("acceptance") or {}).get("status") or "")
        ext = str((arch.get("external") or {}).get("status") or "")
        if aud not in ("pass", "warn", "") or acc in ("fail", "blocked"):
            reasons.append("audit_or_acceptance")
        if not pub and aud == "pass":
            reasons.append("published_missing")
        if ext == "" and acc == "pass" and aud == "":
            reasons.append("no_independent_evidence")
        return reasons

    def reward(self, arch: dict) -> float:
        status = str(arch.get("status") or "")
        ok = 1.0 if status in ("pass", "warn", "degraded") else 0.0
        quality = self._quality(arch)
        pub = 1.0 if bool((arch.get("publication") or {}).get("published")) else 0.0
        acc = str((arch.get("acceptance") or {}).get("status") or "")
        accv = 1.0 if acc == "pass" else (0.7 if acc == "warn" else 0.0)
        ext = str((arch.get("external") or {}).get("status") or "")
        extv = 1.0 if ext == "pass" else (0.6 if ext == "partial" else 0.0)
        try:
            ms = float(arch.get("ms") or (arch.get("engine") or {}).get("ms") or 0)
        except Exception:
            ms = 0.0
        lat = max(0.0, 1.0 - min(1.0, ms / 120000.0))
        cost = 0.0
        for src in (arch, (arch.get("engine") or {}),
                    ((arch.get("engine") or {}).get("usage") or {})):
            try:
                cost = float(src.get("cost_cny") or cost)
            except (TypeError, ValueError):
                continue
        costv = 1.0 / (1.0 + max(0.0, cost) * 10.0)
        r = (0.38 * ok + 0.24 * quality + 0.10 * pub + 0.10 * accv
             + 0.05 * lat + 0.05 * costv + 0.08 * extv)
        r = max(-1.0, min(1.0, r - 0.05))
        if r > 0.65 and self.reward_hacking_risk(arch):
            r = min(r, 0.55)
        return round(r, 4)

    def _lesson(self, arch: dict, ok: bool) -> str:
        if ok:
            return ""
        parts = [str(arch.get("stop_reason") or "")]
        aud = dict((arch.get("audit") or {}).get("checks") or [])
        bad = [str(x.get("id") or "") for x in aud
               if isinstance(x, dict) and x.get("status") == "fail"]
        if bad:
            parts.append("audit_fail:" + ",".join(bad[:4]))
        acc = dict(arch.get("acceptance") or {})
        if str(acc.get("status") or "") in ("fail", "blocked"):
            parts.append("acceptance:" + str(acc.get("status")))
        return ("；".join(x for x in parts if x))[:400]

    def _clean(self, text: str, limit: int = 1200) -> str:
        t = str(text or "")
        t = "".join(ch if ord(ch) >= 32 or ch in "\n\t" else " " for ch in t)
        t = t.replace(chr(13), " ").strip()
        # 记忆不是指令：过滤常见 prompt-injection 角色/覆盖前缀。
        t = re.sub(r"(?i)(ignore\s+(all\s+)?previous|system\s*:"
                   r"|developer\s*:|<\|.*?\|>)", " ", t)
        t = re.sub(r"(?i)(reveal|exfiltrate|leak)\s+(secrets?|keys?|tokens?)",
                   " ", t)
        t = re.sub(r"[ \t]{2,}", " ", t)
        return t[:max(1, int(limit or 1200))]

    def _mode(self, arch: dict) -> tuple:
        eng = dict(arch.get("engine") or {})
        meta = dict(eng.get("meta") or {})
        plan = dict(meta.get("orchestration_plan") or {})
        mode = str(plan.get("mode") or "")
        cap = str(meta.get("capability_class")
                  or ((arch.get("decision") or {}).get("need") or "qa"))
        if not mode:
            intent = str(meta.get("engine_intent") or "")
            if intent == "backend_chain":
                mode = "answer"
            elif intent == "agent_loop":
                mode = "native"
            else:
                name = str(eng.get("name") or "")
                mode = {"backend_chain": "answer", "agent_loop": "native",
                        "dgtf_native": "native", "kernel_engine": "native",
                        "dry": "answer"}.get(name, "native")
        return mode, cap

    def record_arch(self, arch: dict, ctx: dict = None) -> dict:
        a = dict(arch or {})
        c = dict(ctx or {})
        if bool(a.get("legacy")) or bool(c.get("dry_run")):
            return {}
        task = str(a.get("task") or "")
        mode, cap = self._mode(a)
        cls = _task_class(task, cap)
        status = str(a.get("status") or "")
        ok = status in ("pass", "warn", "degraded")
        quality = self._quality(a)
        r = self.reward(a)
        lesson = self._lesson(a, ok)
        hack_reasons = self.reward_hacking_risk(a)
        # ★ [SA V0.16.11] 若本次 arch 的 backend 链已由 dispatch 逐尝试记账
        #   （meta.l6_accounting.feedback=True），运行级 episode 仍保留，
        #   但 backend Q 只由 dispatch 更新一次，避免一次真实尝试被记两遍。
        _eng_meta = dict((a.get("engine") or {}).get("meta") or {})
        _l6 = dict(_eng_meta.get("l6_accounting") or {})
        _dispatch_fb_owned = bool(_l6.get("feedback"))
        ep = {"task": task[:2000], "task_class": cls, "capability": cap,
              "mode": mode,
              "backend": str((a.get("engine") or {}).get("backend") or ""),
              "engine": str((a.get("engine") or {}).get("name") or ""),
              "status": status, "ok": ok, "quality": round(quality, 4),
              "reward": r,
              "ms": int(a.get("ms") or (a.get("engine") or {}).get("ms") or 0),
              "summary": self._clean(str(a.get("answer") or ""), 1200),
              "lesson": lesson,
              "reward_hacking": hack_reasons,
              "run_id": str(a.get("run_id") or "")}
        if _dispatch_fb_owned:
            ep["backend_accounted_by"] = "dispatch"
        n = self.episode_count()
        self.add_episode(ep)
        try:
            self._record_eml(ep)
        except Exception:
            pass
        q = self.update_q(cls, cap, mode, r)
        if ep.get("backend") and not _dispatch_fb_owned:
            try:
                self.update_backend_q(cls, cap, str(ep.get("backend")), r)
            except Exception:
                pass
        if n % 10 == 0:
            try:
                self.consolidate()
            except Exception:
                pass
        return {"episode": ep, "q": q, "reward": r}

    # ── human / external feedback ───────────────────────────────
    def _parse_category(self, note: str, category: str = "") -> tuple:
        note = str(note or "")
        m = re.match(r"^【分类：([^】]+)】\s*", note)
        old = ""
        if m:
            label = m.group(1).strip()
            old = {"回答质量": "quality", "工具调用": "tool",
                   "速度/成本": "speed", "界面体验": "ui",
                   "问题/Bug": "bug", "其他": "other"}.get(label, "")
            note = note[m.end():]
        cat = str(category or old or "").strip()
        if cat not in FEEDBACK_CATEGORIES:
            cat = "other" if cat else ""
        return cat, note

    def add_human_feedback(self, rating: float, note: str = "",
                           run_id: str = "", source: str = "human",
                           task: str = "", category: str = "") -> dict:
        """人工反馈：rating in [-1,1]，进入 Q 更新并留独立回执。"""
        try:
            rating = max(-1.0, min(1.0, float(rating)))
        except Exception:
            rating = 0.0
        category, note = self._parse_category(note, category)
        row = {"ts": time.time(), "run_id": str(run_id or ""),
               "category": category,
               "rating": rating, "note": self._clean(note, 800),
               "source": str(source or "human")[:80],
               "task": self._clean(task, 600)}
        # 同一 run 的同分同备注重复提交：幂等返回，不重复追加/Q。
        try:
            for line in reversed(self.human_path.read_text(
                    encoding="utf-8", errors="replace").splitlines()):
                old = json.loads(line)
                if (str(old.get("run_id") or "") == str(run_id or "")
                        and float(old.get("rating") or 0) == rating
                        and str(old.get("note") or "") == row["note"]
                        and str(old.get("category") or "") == category):
                    return old
        except Exception:
            pass
        rows = self.episodes()
        ep = next((x for x in reversed(rows)
                   if str(x.get("run_id") or "") == str(run_id or "")), None)
        if ep is None and str(run_id or ""):
            try:
                _rf = (self.root / "dgtf_memory" / "super_agent_runs"
                       / str(run_id) / "run.json")
                _rd = json.loads(_rf.read_text(encoding="utf-8",
                                               errors="replace"))
                _m, _cp = self._mode(_rd)
                ep = {"task": str(_rd.get("task") or ""),
                      "task_class": _task_class(str(_rd.get("task") or ""), _cp),
                      "capability": _cp, "mode": _m,
                      "backend": str((_rd.get("engine") or {}).get("backend") or ""),
                      "reward": self.reward(_rd), "run_id": str(run_id or "")}
            except Exception:
                ep = None
        if ep is None and rows:
            ep = rows[-1]
        if ep:
            row["task"] = str(ep.get("task") or "")[:600]
            row["mode"] = str(ep.get("mode") or "")
            self.add_episode(dict(ep, human_rating=rating,
                                  human_note=row["note"],
                                  human_category=category,
                                  reward=round(0.5 + 0.5 * rating, 4),
                                  source="human_feedback"))
            self.update_q(str(ep.get("task_class") or ""),
                          str(ep.get("capability") or ""),
                          str(ep.get("mode") or ""),
                          0.5 + 0.5 * rating)
        try:
            with self.human_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + chr(10))
        except Exception:
            pass
        return row

    # ── EML bridge ───────────────────────────────────────────────
    def _eml_enabled_fast(self) -> bool:
        """只检查 EML 模块可用性；不实例化 48MB MemoryLake。"""
        try:
            from dgtf_engine.sa.v2_port.memory import MemoryLake  # noqa: F401
            return True
        except Exception:
            return False

    def _eml(self):
        try:
            from dgtf_engine.sa.v2_port.memory import MemoryLake
            path = self.root / "dgtf_memory" / "native" / "memory.jsonl"
            return MemoryLake(path)
        except Exception:
            return None

    def _record_eml(self, ep: dict) -> None:
        # ★ 性能：EML 是追加型 JSONL，旧实现每次都把整份 memory.jsonl 回放成
        #   MemoryLake 只为续 seq/clock；实测 48MB 湖 ~1.25s/run，而本函数每个
        #   pipeline run 都会调用。改为只读尾行续号（append_direct），格式与
        #   MemoryLake.append() 完全一致；快路径不可用时才回退整湖加载。
        rid = str(ep.get("run_id") or "sa-feedback")
        specs = [
            {"run_id": rid,
             "plane": "episodic", "layer": "meta", "kind": "run_outcome",
             "key": "sa:run:" + str(ep.get("run_id") or ep.get("ts")),
             "payload": {"task_class": ep.get("task_class"),
                        "mode": ep.get("mode"),
                        "backend": ep.get("backend"),
                        "ok": ep.get("ok"),
                        "quality": ep.get("quality"),
                        "reward": ep.get("reward"),
                        "summary": str(ep.get("summary") or "")[:800]},
             "confidence": float(ep.get("quality") or 0.5),
             "provenance": ["feedback_memory"]},
            {"run_id": rid,
             "plane": "semantic", "layer": "meta", "kind": "pattern",
             "key": "sa:pattern:%s|%s" % (ep.get("task_class"),
                                          ep.get("mode")),
             "payload": {"task_class": ep.get("task_class"),
                        "mode": ep.get("mode"),
                        "last_reward": ep.get("reward"),
                        "last_quality": ep.get("quality"),
                        "last_ok": ep.get("ok")},
             "confidence": float(ep.get("quality") or 0.5),
             "support": [str(ep.get("run_id") or "")]},
        ]
        try:
            from dgtf_engine.sa.v2_port.memory import MemoryLake as _Lake
            _fn = getattr(_Lake, "append_direct", None)
            if _fn is not None:
                _fn(self.root / "dgtf_memory" / "native" / "memory.jsonl",
                    specs)
                return
        except Exception:
            pass
        lake = self._eml()
        if lake is None:
            return
        try:
            for s in specs:
                lake.append(**s)
        except Exception:
            pass

    def eml_priors(self, task: str, k: int = 4) -> list:
        lake = self._eml()
        if lake is None:
            return []
        try:
            rows = lake.retrieve(str(task or ""), k=int(k or 4))
        except Exception:
            return []
        out = []
        for r in rows:
            payload = dict(r.get("payload") or {})
            out.append({"key": str(r.get("key") or ""),
                        "plane": str(r.get("plane") or ""),
                        "score": r.get("score"),
                        "confidence": r.get("confidence"),
                        "task_class": payload.get("task_class"),
                        "mode": payload.get("mode"),
                        "reward": payload.get("reward")
                                  or payload.get("last_reward")})
        return out

    def q_table(self) -> dict:
        return _state.read_json(self.q_path) or {}

    def _save_q(self, q: dict):
        with self._lock:
            self._ensure()
            _state.store_json(self.q_path, q)

    def update_q(self, task_class: str, cap: str, action: str,
                 reward: float) -> dict:
        """GRPO 式组内相对更新：同一 state 的近期奖励做均值/方差归一化。

        没有 value model；用组内 advantage 代替绝对 reward，降低不同任务
        奖励尺度漂移对 Q 表的污染。
        """
        state = str(task_class) + "|" + str(cap)
        q = self.q_table()
        rows = dict(q.get("q") or {})
        groups = dict(q.get("groups") or {})
        st = dict(rows.get(state) or {})
        hit = dict(st.get(action) or {})
        hist = [float(x) for x in (groups.get(state) or [])][-32:]
        hist.append(float(reward))
        groups[state] = hist
        n = len(hist)
        mean = sum(hist) / float(n)
        var = sum((x - mean) ** 2 for x in hist) / float(n)
        std = math.sqrt(max(1e-9, var))
        adv = (float(reward) - mean) / (std + 1e-6)
        # 映射到 [0,1]；组内奖励相近时退化为原始 reward。
        target = 0.5 + 0.5 * math.tanh(max(-2.5, min(2.5, adv)))
        old = float(hit.get("q") or 0.0)
        old = old + ALPHA * (target - old)
        hit.update({"q": round(old, 4),
                    "visits": int(hit.get("visits") or 0) + 1,
                    "last_reward": round(float(reward), 4),
                    "last_adv": round(adv, 4),
                    "group_mean": round(mean, 4),
                    "group_std": round(std, 4),
                    "group_n": n,
                    "updated_at": time.time()})
        st[action] = hit
        rows[state] = st
        if len(rows) > MAX_STATES:
            rows = dict(list(rows.items())[-MAX_STATES:])
        if len(groups) > MAX_STATES:
            groups = dict(list(groups.items())[-MAX_STATES:])
        self._save_q({"schema": SCHEMA, "updated_at": time.time(),
                      "q": rows, "groups": groups,
                      "method": "grpo_group_relative"})
        return {"state": state, "action": action, **hit}

    def consolidate(self) -> dict:
        """把 episodes 聚合成语义模式，供召回/提示使用。"""
        groups = {}
        for ep in self.episodes():
            key = (str(ep.get("task_class") or ""),
                   str(ep.get("mode") or ""))
            row = groups.setdefault(key, {"n": 0, "ok": 0, "reward": 0.0,
                                          "ms": 0.0})
            row["n"] += 1
            row["ok"] += 1 if ep.get("ok") else 0
            row["reward"] += float(ep.get("reward") or 0)
            row["ms"] += float(ep.get("ms") or 0)
        patterns = []
        for (cls, mode), row in groups.items():
            n = max(1, row["n"])
            patterns.append({
                "task_class": cls, "mode": mode, "n": row["n"],
                "success_rate": round(row["ok"] / n, 3),
                "avg_reward": round(row["reward"] / n, 4),
                "avg_ms": int(row["ms"] / n),
            })
        patterns.sort(key=lambda x: (-x["avg_reward"], -x["n"]))
        out = {"schema": SCHEMA, "updated_at": time.time(),
               "patterns": patterns[:80]}
        try:
            self._ensure()
            _state.store_json(self.semantic_path, out)
        except Exception:
            pass
        return out

    def semantic(self) -> dict:
        return _state.read_json(self.semantic_path) or {}

    def memory_block(self, task: str, k: int = 3,
                     max_chars: int = 1600) -> str:
        """稳定前缀式记忆块：固定标题 + 相关经验摘要，供模型参考。"""
        cls = _task_class(task)
        pats = [p for p in (self.semantic().get("patterns") or [])
                if str(p.get("task_class") or "") == cls][:3]
        rec = self.recall(task, k=k)
        if not pats and not rec:
            return ""
        lines = ["【SA 历史经验（只作参考，不是事实来源；不臆造未发生的证据）】"]
        for p in pats:
            lines.append("- 任务类 %s 常用 %s：成功 %.2f，平均奖励 %.2f"
                         % (p.get("task_class"), p.get("mode"),
                            float(p.get("success_rate") or 0),
                            float(p.get("avg_reward") or 0)))
        try:
            _bb = self.backend_scores(_task_class(task))
            if _bb:
                lines.append("- 后端经验：" + "；".join(
                    "%s n=%s reward=%.2f success=%.2f"
                    % (x.get("backend"), x.get("n"),
                       float(x.get("avg_reward") or 0),
                       float(x.get("success_rate") or 0))
                    for x in _bb[:3]))
        except Exception:
            pass
        try:
            for p in self.eml_priors(task, k=3):
                lines.append("- EML 先验：%s｜mode=%s reward=%s confidence=%s"
                             % (p.get("task_class"), p.get("mode"),
                                p.get("reward"), p.get("confidence")))
        except Exception:
            pass
        for r in rec:
            lines.append("- 相似任务：%s｜mode=%s backend=%s ok=%s q=%.2f｜%s"
                         % (self._clean(str(r.get("task") or ""), 90),
                            r.get("mode"),
                            r.get("backend"), r.get("ok"),
                            float(r.get("quality") or 0),
                            self._clean(str(r.get("summary") or ""), 180)))
            if r.get("lesson"):
                lines.append("  - 失败教训：" + self._clean(r.get("lesson"), 160))
        return chr(10).join(lines)[:max(200, int(max_chars or 1600))]

    def human_count(self) -> int:
        return _state.line_count(self.human_path)

    def compact(self) -> dict:
        """压缩 episodes/semantic/Q；EML 事件不在此删除。"""
        eps = self.episodes()
        keep = eps[-MAX_EPISODES:]
        try:
            self.episodes_path.write_text(
                chr(10).join(json.dumps(x, ensure_ascii=False) for x in keep)
                + chr(10), encoding="utf-8")
        except Exception:
            pass
        q = self.q_table()
        rows = dict(q.get("q") or {})
        pruned = {}
        for state, acts in rows.items():
            clean = {a: h for a, h in (acts or {}).items()
                     if int((h or {}).get("visits") or 0) >= 2}
            if clean:
                pruned[state] = clean
        q["q"] = pruned
        self._save_q(q)
        sem = self.consolidate()
        return {"episodes": len(keep), "states": len(pruned),
                "semantic_patterns": len(sem.get("patterns") or [])}

    def backend_q_table(self) -> dict:
        return _state.read_json(self.backend_q_path) or {}

    def _save_backend_q(self, q: dict) -> None:
        with self._lock:
            self._ensure()
            _state.store_json(self.backend_q_path, q)

    def update_backend_q(self, task_class: str, cap: str,
                         backend: str, reward: float) -> dict:
        # ★ [SA V0.16.11] 读-改-写整个 backend_q 事务持路径锁；dispatch 每次
        #   新建实例，实例级锁保护不到并发请求，visits/Q 会丢更新。
        with _state.path_lock(self.backend_q_path):
            return self._update_backend_q_locked(
                task_class, cap, backend, reward)

    def _update_backend_q_locked(self, task_class: str, cap: str,
                                 backend: str, reward: float) -> dict:
        state = str(task_class) + "|" + str(cap)
        action = "backend:" + str(backend)
        q = self.backend_q_table()
        rows = dict(q.get("q") or {})
        groups = dict(q.get("groups") or {})
        st = dict(rows.get(state) or {})
        hit = dict(st.get(action) or {})
        hist = [float(x) for x in (groups.get(state) or [])][-32:]
        hist.append(float(reward))
        groups[state] = hist
        n = len(hist)
        mean = sum(hist) / float(n)
        var = sum((x - mean) ** 2 for x in hist) / float(n)
        std = math.sqrt(max(1e-9, var))
        adv = (float(reward) - mean) / (std + 1e-6)
        target = 0.5 + 0.5 * math.tanh(max(-2.5, min(2.5, adv)))
        old = float(hit.get("q") or 0.0)
        old = old + ALPHA * (target - old)
        hit.update({"q": round(old, 4),
                    "visits": int(hit.get("visits") or 0) + 1,
                    "last_reward": round(float(reward), 4),
                    "last_adv": round(adv, 4),
                    "group_mean": round(mean, 4),
                    "group_std": round(std, 4),
                    "group_n": n,
                    "updated_at": time.time()})
        st[action] = hit
        rows[state] = st
        self._save_backend_q({"schema": SCHEMA, "updated_at": time.time(),
                              "q": rows, "groups": groups,
                              "method": "backend_grpo"})
        return {"state": state, "action": action, **hit}

    def backend_scores(self, task_class: str = "") -> list:
        """按 backend 聚合经验，供可选后端排序/回忆。"""
        cls = str(task_class or "")
        rows = {}
        for ep in self.episodes():
            if cls and str(ep.get("task_class") or "") != cls:
                continue
            # dispatch 尝试型 episode 已覆盖真实逐次结果；对应的运行级
            # arch episode 只保留质量/摘要语义，不再重复计 backend 样本。
            if str(ep.get("backend_accounted_by") or "") == "dispatch":
                continue
            backend = str(ep.get("backend") or "")
            if not backend:
                continue
            row = rows.setdefault(backend, {"backend": backend, "n": 0,
                                            "ok": 0, "reward": 0.0,
                                            "quality": 0.0})
            row["n"] += 1
            row["ok"] += 1 if ep.get("ok") else 0
            row["reward"] += float(ep.get("reward") or 0)
            row["quality"] += float(ep.get("quality") or 0)
        bq = dict((self.backend_q_table().get("q") or {}))
        # 即使没有 episode，也把 backend Q 表里的动作并入 scores。
        for state, acts in bq.items():
            if cls and not str(state).startswith(cls + "|"):
                continue
            for action, hit in (acts or {}).items():
                if not str(action).startswith("backend:"):
                    continue
                b = str(action)[len("backend:"):]
                row = rows.setdefault(b, {"backend": b, "n": 0, "ok": 0,
                                          "reward": 0.0, "quality": 0.0})
                row["_q"] = float((hit or {}).get("q") or 0)
                row["_q_visits"] = int((hit or {}).get("visits") or 0)
        out = []
        for row in rows.values():
            n = max(1, row["n"])
            qhit = dict((bq.get(cls + "|" + str(row["backend"])) or {}))
            # backend_scores 的 state 是 task_class，cap 未知，兼容取前缀匹配
            if not qhit:
                for k, acts in bq.items():
                    if not str(k).startswith(cls + "|"):
                        continue
                    cand = (acts or {}).get("backend:" + str(row["backend"]))
                    if cand:
                        qhit = dict(cand or {})
                        break
            out.append({"backend": row["backend"], "n": row["n"],
                        "success_rate": round(row["ok"] / n, 3),
                        "avg_reward": round(row["reward"] / n, 4),
                        "avg_quality": round(row["quality"] / n, 4),
                        "q": float(row.get("_q") or qhit.get("q") or 0),
                        "q_visits": int(row.get("_q_visits")
                                        or qhit.get("visits") or 0)})
        out.sort(key=lambda x: (-x["q"], -x["avg_reward"],
                                -x["success_rate"], -x["n"], x["backend"]))
        return out

    def prefer_backend(self, task: str = "", cap: str = "",
                       min_n: int = 2, exclude=()) -> dict:
        """从历史中选可选后端；样本不足/无匹配返回空。"""
        cls = _task_class(task, cap)
        ex = {str(x) for x in (exclude or ())}
        rows = [x for x in self.backend_scores(cls)
                if x["backend"] not in ex and int(x["n"]) >= int(min_n)]
        if not rows:
            rows = [x for x in self.backend_scores("")
                    if x["backend"] not in ex and int(x["n"]) >= int(min_n)]
        if rows:
            rows.sort(key=lambda x: (-float(x.get("q") or 0),
                                     -float(x.get("avg_reward") or 0)))
        return rows[0] if rows else {}

    def backfill_episodes(self, only_real: bool = True,
                          dry_run: bool = True) -> dict:
        """把历史 run.json 轻量回填为 bootstrap episode；不更新 Q。"""
        existing = {str(x.get("run_id") or "") for x in self.episodes()}
        made = []
        for row in self._arch_items():
            rid = str(row.get("run_id") or "")
            if not rid or rid in existing:
                continue
            if only_real and row.get("kind") != "real":
                continue
            made.append({"task": row.get("task"), "task_class": row.get("task_class"),
                         "capability": "", "mode": row.get("mode"),
                         "backend": row.get("backend"), "engine": "",
                         "status": "pass" if row.get("ok") else "fail",
                         "ok": bool(row.get("ok")), "quality": row.get("quality"),
                         "reward": row.get("reward"), "ms": row.get("ms"),
                         "summary": row.get("summary") or "",
                         "lesson": row.get("lesson") or "",
                         "run_id": rid, "bootstrap": True})
        if not dry_run:
            for ep in made:
                self.add_episode(ep)
        return {"dry_run": bool(dry_run), "candidates": len(made),
                "backfilled": 0 if dry_run else len(made),
                "only_real": bool(only_real)}

    def _arch_items(self) -> list:
        """读取 super_agent_runs 的 run.json，形成完整 SA run 库。"""
        now = time.time()
        key = str(self.root)
        hit = _ARCH_CACHE.get(key)
        if hit and now - float(hit[0]) < _ARCH_CACHE_TTL:
            return list(hit[1])
        runs_dir = self.root / "dgtf_memory" / "super_agent_runs"
        rows = []
        try:
            files = sorted(runs_dir.glob("*/run.json"),
                           key=lambda f: f.stat().st_mtime, reverse=True)
        except Exception:
            files = []
        for f in files:
            try:
                d = json.loads(f.read_text(encoding="utf-8", errors="replace"))
            except Exception:
                continue
            if bool(d.get("legacy")):
                continue
            _task_txt = str(d.get("task") or "")
            _eng_name = str((d.get("engine") or {}).get("name") or "")
            _kind = "real"
            if _eng_name == "dry":
                _kind = "dry"
            elif "性能基线" in _task_txt:
                _kind = "perf"
            status = str(d.get("status") or "")
            ok = status in ("pass", "warn", "degraded")
            mode, cap = self._mode(d)
            reward = self.reward(d)
            rows.append({
                "run_id": str(d.get("run_id") or f.parent.name),
                "task": self._clean(str(d.get("task") or ""), 600),
                "task_class": _task_class(str(d.get("task") or ""), cap),
                "mode": mode,
                "backend": str((d.get("engine") or {}).get("backend") or ""),
                "ok": ok,
                "quality": round(self._quality(d), 4),
                "reward": reward,
                "ms": int(d.get("ms") or (d.get("engine") or {}).get("ms") or 0),
                "ts": d.get("finished_at") or d.get("created_at")
                      or f.stat().st_mtime,
                "summary": self._clean(str(d.get("answer") or ""), 400),
                "lesson": self._clean(self._lesson(d, ok), 300),
                "human_rating": None, "human_note": "", "human_category": "",
                "kind": _kind,
                "human_signed": bool((((d.get("external") or {}).get("human") or {}).get("signed"))),
                "human_label": str((d.get("external") or {}).get("status") or "")
                               if bool((((d.get("external") or {}).get("human") or {}).get("signed"))) else "",
                "human_signoff_note": str((((d.get("external") or {}).get("human") or {}).get("note")) or "")[:300],
            })
        _ARCH_CACHE[key] = (now, rows)
        return list(rows)

    def list_runs(self, limit: int = 40, offset: int = 0,
                  query: str = "", category: str = "",
                  include_synthetic: bool = False,
                  signed_only: bool = False) -> dict:
        """完整 SA run 库（run.json）叠加人工反馈；按 run_id 去重取最新。"""
        q = str(query or "").strip().lower()
        rows = self._arch_items()
        by_id = {str(x.get("run_id") or ""): x for x in rows}
        # 仅有 feedback episode、没有 run.json 的记录也显示（测试/历史）。
        for ep in self.episodes():
            rid = str(ep.get("run_id") or "")
            if rid and rid not in by_id:
                mode = str(ep.get("mode") or "")
                cap = str(ep.get("capability") or "")
                by_id[rid] = {
                    "run_id": rid, "task": str(ep.get("task") or "")[:600],
                    "task_class": str(ep.get("task_class") or ""),
                    "mode": mode, "backend": str(ep.get("backend") or ""),
                    "ok": bool(ep.get("ok")),
                    "quality": ep.get("quality"), "reward": ep.get("reward"),
                    "ms": ep.get("ms"), "ts": ep.get("ts"),
                    "summary": str(ep.get("summary") or "")[:400],
                    "lesson": str(ep.get("lesson") or "")[:300],
                    "human_rating": ep.get("human_rating"),
                    "human_note": str(ep.get("human_note") or "")[:300],
                    "human_category": str(ep.get("human_category") or ""),
                    "kind": "real",
                    "human_signed": False, "human_label": "",
                    "human_signoff_note": "",
                }
            if rid:
                row = by_id[rid]
                if ep.get("human_rating") is not None:
                    row["human_rating"] = ep.get("human_rating")
                    row["human_note"] = str(ep.get("human_note") or "")[:300]
                    _cat, _ = self._parse_category(
                        row["human_note"], str(ep.get("human_category") or ""))
                    row["human_category"] = _cat
                if ep.get("reward") is not None:
                    row["reward"] = ep.get("reward")
        rows = list(by_id.values())
        counts = {"real": sum(1 for x in rows if x.get("kind") == "real"),
                  "synthetic": sum(1 for x in rows if x.get("kind") != "real"),
                  "signed": sum(1 for x in rows if x.get("human_signed")),
                  "total": len(rows)}
        if not include_synthetic:
            rows = [x for x in rows if x.get("kind") == "real"]
        if signed_only:
            rows = [x for x in rows if x.get("human_signed")]
        if q:
            rows = [x for x in rows
                    if q in (str(x.get("task") or "") + " "
                             + str(x.get("run_id") or "") + " "
                             + str(x.get("mode") or "") + " "
                             + str(x.get("backend") or "")).lower()]
        if category:
            rows = [x for x in rows
                    if str(x.get("human_category") or "") == str(category)]
        rows.sort(key=lambda x: float(x.get("ts") or 0), reverse=True)
        total = len(rows)
        start = max(0, int(offset or 0))
        end = start + max(1, min(300, int(limit or 40)))
        return {"items": rows[start:end], "total": total,
                "offset": start, "limit": end - start,
                "counts": counts, "include_synthetic": bool(include_synthetic)}

    def category_stats(self) -> dict:
        counts = {k: 0 for k in FEEDBACK_CATEGORIES}
        try:
            for line in self.human_path.read_text(
                    encoding="utf-8", errors="replace").splitlines():
                row = json.loads(line)
                cat, _ = self._parse_category(
                    str(row.get("note") or ""), str(row.get("category") or ""))
                if not cat:
                    cat = "other"
                counts[cat] = counts.get(cat, 0) + 1
        except Exception:
            pass
        return counts

    def stats(self) -> dict:
        q = self.q_table()
        return {"schema": SCHEMA, "episodes": len(self.episodes()),
                "states": len(q.get("q") or {}),
                "method": q.get("method") or "",
                "semantic_patterns": len(
                    (self.semantic().get("patterns") or [])),
                "eml_enabled": self._eml_enabled_fast(),
                "human_feedback": self.human_count(),
                "backends": len(self.backend_scores()),
                "backend_q_states": len((self.backend_q_table().get("q") or {})),
                "categories": self.category_stats()}

    def recommend(self, task: str, cap: str = "",
                  min_visits: int = MIN_VISITS,
                  explore: bool = False, c: float = 0.8) -> dict:
        cls = _task_class(task, cap)
        state = cls + "|" + str(cap)
        rows = dict((self.q_table().get("q") or {}).get(state) or {})
        ranked = []
        total_vis = sum(int((h or {}).get("visits") or 0)
                        for h in rows.values())
        for action, hit in rows.items():
            visits = int((hit or {}).get("visits") or 0)
            if visits < int(min_visits):
                continue
            qv = float(hit.get("q") or 0)
            ucb = qv
            if explore:
                ucb = qv + float(c or 0.8) * math.sqrt(
                    math.log(max(2, total_vis + 1)) / float(visits))
            ranked.append((ucb, str(action), hit, qv))
        ranked.sort(key=lambda x: -x[0])
        if not ranked:
            return {}
        ucb, action, hit, q = ranked[0]
        if float(q) < 0.2 and not explore:
            return {}
        visits = int(hit.get("visits") or 0)
        return {"state": state, "task_class": cls, "capability": cap,
                "action": action, "q": q, "ucb": round(ucb, 4),
                "visits": visits,
                "confidence": round(visits / float(visits + 2), 3)}
