"""Small per-session route memory for the unified kernel."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path


class RouteMemory:
    def __init__(self, path, max_items=10, max_chars=1200,
                 channels=("content", "context", "self")):
        self.path = Path(path)
        self.max_items = max(1, min(50, int(max_items or 10)))
        self.max_chars = max(200, min(8000, int(max_chars or 1200)))
        self.channels = set(channels or ("content", "context", "self"))

    def _load(self):
        try:
            if self.path.is_file():
                data = json.loads(self.path.read_text(encoding="utf-8"))
                return data if isinstance(data, list) else []
        except Exception:
            pass
        return []

    def recall(self, query, limit=3):
        if not self.channels:
            return []
        rows = self._load()
        terms = [x for x in re.split(r"s+", str(query or "").lower()) if len(x) >= 2]

        def score(row):
            blob = (str(row.get("task") or "") + " " + str(row.get("answer") or "")).lower()
            return sum(1 for t in terms if t[:24] in blob)

        rows = sorted(rows, key=score, reverse=True)
        out = []
        for row in rows:
            if score(row) <= 0 and out:
                continue
            answer = str(row.get("answer") or "").strip()
            if not answer:
                continue
            out.append({"task": str(row.get("task") or "")[:300],
                        "answer": answer[:self.max_chars]})
            if len(out) >= max(1, min(6, int(limit or 3))):
                break
        return out

    def remember(self, task, answer):
        if "content" not in self.channels and "self" not in self.channels:
            return
        text = str(answer or "").strip()
        if not text:
            return
        rows = self._load()
        rows.append({"ts": time.time(), "task": str(task or "")[:1000],
                     "answer": text[:self.max_chars]})
        rows = rows[-self.max_items:]
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(rows[-self.max_items:],
                                            ensure_ascii=False, indent=1),
                                 encoding="utf-8")
        except Exception:
            pass
