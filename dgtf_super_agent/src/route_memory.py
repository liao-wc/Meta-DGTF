"""Three-channel per-session memory for the unified route kernel."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

CHANNELS = ("content", "context", "self")


class RouteMemory:
    def __init__(self, path, max_items=10, max_chars=1200,
                 channels=("content", "context", "self")):
        self.path = Path(path)
        self.max_items = max(1, min(50, int(max_items or 10)))
        self.max_chars = max(200, min(8000, int(max_chars or 1200)))
        self.channels = [c for c in (channels or CHANNELS) if c in CHANNELS]

    def _load(self):
        try:
            if not self.path.is_file():
                return {c: [] for c in CHANNELS}
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("channels"), dict):
                return {c: list(data["channels"].get(c) or []) for c in CHANNELS}
            # migrate legacy single-list format into the content channel
            rows = data if isinstance(data, list) else []
            return {"content": rows, "context": [], "self": []}
        except Exception:
            return {c: [] for c in CHANNELS}

    def recall(self, query, limit=3):
        if not self.channels:
            return []
        terms = [x for x in re.split(r"\s+", str(query or "").lower()) if len(x) >= 2]
        rows = self._load()
        out = []
        for channel in self.channels:
            for row in rows.get(channel) or []:
                if str(row.get("answer") or "").strip().startswith("长期记忆"):
                    continue
                blob = (str(row.get("task") or "") + " "
                        + str(row.get("answer") or "") + " "
                        + str(row.get("context") or "") + " "
                        + str(row.get("self") or "")).lower()
                if terms and not any(t[:24] in blob for t in terms):
                    continue
                item = {"channel": channel,
                        "task": str(row.get("task") or "")[:300],
                        "answer": str(row.get("answer") or "")[:self.max_chars]}
                if channel == "context":
                    item["context"] = str(row.get("context") or "")[:self.max_chars]
                elif channel == "self":
                    item["self"] = str(row.get("self") or "")[:self.max_chars]
                out.append(item)
        return out[:max(1, min(6, int(limit or 3)))]

    def remember(self, task, answer, context="", self_note=""):
        if not self.channels:
            return
        rows = self._load()
        base = {"ts": time.time(), "task": str(task or "")[:1000],
                "answer": str(answer or "")[:self.max_chars]}
        if "content" in self.channels:
            rows["content"].append(dict(base))
            rows["content"] = rows["content"][-self.max_items:]
        if "context" in self.channels:
            rows["context"].append({**base, "context": str(context or "")[:self.max_chars]})
            rows["context"] = rows["context"][-self.max_items:]
        if "self" in self.channels:
            rows["self"].append({**base, "self": str(self_note or "")[:self.max_chars]})
            rows["self"] = rows["self"][-self.max_items:]
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps({"channels": rows},
                                            ensure_ascii=False, indent=1),
                                 encoding="utf-8")
        except Exception:
            pass
