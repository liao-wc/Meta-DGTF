"""Outcome feedback and route priors for the unified kernel."""
from __future__ import annotations

import json
import math
import time
from pathlib import Path


class FeedbackStore:
    def __init__(self, root):
        self.root = Path(root)
        self.path = self.root / "runs" / "v2main" / "feedback.json"

    def _load(self):
        try:
            if self.path.is_file():
                data = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return {"routes": dict(data.get("routes") or {}),
                            "recent": list(data.get("recent") or [])}
        except Exception:
            pass
        return {"routes": {}, "recent": []}

    def _save(self, data):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            data["recent"] = list(data.get("recent") or [])[-200:]
            self.path.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                                 encoding="utf-8")
        except Exception:
            pass

    @staticmethod
    def reward(status, quality, tools=0, review_negative=False, latency=0.0):
        base = 1.0 if status == "done" else 0.0
        q = max(0.0, min(100.0, float(quality or 0))) / 100.0
        tool_bonus = min(0.1, max(0, int(tools or 0)) * 0.01)
        penalty = 0.3 if review_negative else 0.0
        time_penalty = min(0.2, max(0.0, float(latency or 0)) / 600.0)
        return round(max(0.0, base * 0.6 + q * 0.3 + tool_bonus
                         - penalty - time_penalty), 4)

    def record(self, route, status="done", quality=50, tools=0,
               review_negative=False, latency=0.0, task=""):
        rw = self.reward(status, quality, tools, review_negative, latency)
        data = self._load()
        rows = data["routes"].setdefault(str(route or "state"),
                                         {"n": 0, "success": 0,
                                          "reward_sum": 0.0})
        rows["n"] = int(rows.get("n") or 0) + 1
        rows["success"] = int(rows.get("success") or 0) + (1 if status == "done" else 0)
        rows["reward_sum"] = float(rows.get("reward_sum") or 0) + rw
        data["recent"].append({"ts": time.time(), "route": str(route or ""),
                               "status": status, "quality": quality,
                               "reward": rw, "task": str(task or "")[:200]})
        self._save(data)
        return rw

    def stats(self):
        data = self._load()
        total_n = sum(int(v.get("n") or 0) for v in data["routes"].values())
        out = {}
        for route, row in data["routes"].items():
            n = int(row.get("n") or 0)
            mean = float(row.get("reward_sum") or 0) / max(1, n)
            explore = math.sqrt(math.log(max(2, total_n + 1)) / max(1, n))
            out[route] = {"n": n, "success": int(row.get("success") or 0),
                          "success_rate": round(int(row.get("success") or 0)
                                                / max(1, n), 4),
                          "mean_reward": round(mean, 4),
                          "ucb": round(mean + 0.2 * explore, 4)}
        return out

    @staticmethod
    def choose(candidates, fallback="state", min_n=2):
        scores = {k: float(v.get("ucb") or 0) for k, v in candidates.items()}
        eligible = [k for k in scores if k in ("state", "fixed", "advanced",
                                               "production")]
        if not eligible:
            return fallback
        best = max(eligible, key=lambda k: scores[k])
        best_n = int((candidates.get(best) or {}).get("n") or 0)
        return best if best_n >= int(min_n) else fallback

    def snapshot(self):
        return {"path": str(self.path), "routes": self.stats(),
                "recent": self._load().get("recent", [])[-10:]}
