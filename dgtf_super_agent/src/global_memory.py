"""Cross-session long-term memory for the unified route kernel."""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path

CHANNELS = ("content", "context", "self")


class GlobalMemory:
    def __init__(self, root, max_items=500, channels=CHANNELS,
                 decay_days=30):
        self.root = Path(root)
        self.path = self.root / "runs" / "v2main" / "global_memory.json"
        self.max_items = max(20, min(5000, int(max_items or 500)))
        self.channels = [c for c in (channels or CHANNELS) if c in CHANNELS]
        self.decay_days = max(0, float(decay_days or 0))

    def _load(self):
        try:
            if self.path.is_file():
                data = json.loads(self.path.read_text(encoding="utf-8"))
                rows = data.get("items") if isinstance(data, dict) else data
                return list(rows or [])
        except Exception:
            pass
        return []

    def _save(self, rows):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps({"items": rows[-self.max_items:]},
                                            ensure_ascii=False, indent=1),
                                 encoding="utf-8")
        except Exception:
            pass

    @staticmethod
    def _fp(task, answer):
        return hashlib.sha1((str(task) + "|" + str(answer)).encode(
            "utf-8", "replace")).hexdigest()[:16]

    def remember(self, task, answer, channel="content", context="",
                 self_note="", quality=50, route="state"):
        if not self.channels:
            return False
        channel = channel if channel in self.channels else self.channels[0]
        text = str(answer or "").strip()
        if not str(task or "").strip() or not text:
            return False
        now = time.time()
        rows = self._load()
        fp = self._fp(task, answer)
        for row in rows:
            if row.get("fp") == fp:
                row["ts"] = now
                row["quality"] = float(quality or 0)
                row["route"] = str(route or "")
                row["uses"] = int(row.get("uses") or 0) + 1
                if context:
                    row["context"] = str(context)[:1200]
                if self_note:
                    row["self"] = str(self_note)[:1200]
                self._save(rows)
                return False
        rows.append({"fp": fp, "ts": now, "channel": channel,
                     "task": str(task)[:1000], "answer": text[:2000],
                     "context": str(context)[:1200],
                     "self": str(self_note)[:1200],
                     "quality": float(quality or 0),
                     "route": str(route or ""), "uses": 0})
        self._save(rows)
        return True

    def recall(self, query, limit=3):
        if not self.channels:
            return []
        terms = [x for x in re.split(r"s+", str(query or "").lower())
                 if len(x) >= 2]
        now = time.time()
        scored = []
        for row in self._load():
            if row.get("channel") not in self.channels:
                continue
            _ans = str(row.get("answer") or "").strip()
            if _ans.startswith("长期记忆") or _ans.startswith("三通道会话记忆"):
                continue
            blob = (str(row.get("task") or "") + " "
                    + str(row.get("answer") or "")).lower()
            hits = sum(1 for t in terms if t[:24] in blob)
            if terms and hits <= 0:
                continue
            age_days = max(0.0, (now - float(row.get("ts") or now)) / 86400.0)
            decay = 1.0
            if self.decay_days > 0:
                decay = max(0.2, 1.0 - age_days / (self.decay_days * 5.0))
            score = (hits or 1) * 2.0 + float(row.get("quality") or 0) / 100.0                 + float(row.get("uses") or 0) * 0.05
            scored.append((score * decay, row))
        scored.sort(key=lambda x: x[0], reverse=True)
        out = []
        for score, row in scored[:max(1, min(6, int(limit or 3)))]:
            out.append({"channel": row.get("channel"),
                        "task": str(row.get("task") or "")[:300],
                        "answer": str(row.get("answer") or "")[:1200],
                        "context": str(row.get("context") or "")[:600],
                        "self": str(row.get("self") or "")[:600],
                        "quality": row.get("quality"),
                        "route": row.get("route"),
                        "score": round(score, 2)})
        return out

    def snapshot(self):
        rows = self._load()
        return {"path": str(self.path), "items": len(rows),
                "channels": self.channels,
                "by_channel": {c: sum(1 for r in rows
                                      if r.get("channel") == c)
                               for c in self.channels}}
