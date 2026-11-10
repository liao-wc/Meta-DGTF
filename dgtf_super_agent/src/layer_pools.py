"""Four layer pools for the unified Super Agent route."""
from __future__ import annotations

import json

LANES = ("0", "1", "both", "all")
POOL_KEYS = ("0", "1", "both", "all", "total")
KINDS = ("candidates", "sub_questions", "web_results", "threads",
         "actions", "evidence")


def _fingerprint(item):
    try:
        return json.dumps(item, ensure_ascii=False, sort_keys=True)[:2000]
    except Exception:
        return str(item)[:2000]


class LayerPool:
    def __init__(self, lane, max_items=24):
        self.lane = str(lane)
        self.max_items = max(4, int(max_items or 24))
        self.items = {k: [] for k in KINDS}
        self._seen = {k: set() for k in KINDS}

    def add(self, kind, item):
        kind = str(kind or "evidence")
        if kind not in self.items:
            kind = "evidence"
        if item is None:
            return False
        if isinstance(item, (str, int, float)):
            item = {"text": str(item)[:800]}
        elif isinstance(item, dict):
            item = {k: (str(v)[:800] if isinstance(v, (str, int, float, bool))
                        else v) for k, v in item.items()}
        else:
            item = {"text": str(item)[:800]}
        fp = _fingerprint(item)
        if fp in self._seen[kind]:
            return False
        self._seen[kind].add(fp)
        self.items[kind].append(item)
        if len(self.items[kind]) > self.max_items:
            old = self.items[kind].pop(0)
            self._seen[kind].discard(_fingerprint(old))
        return True

    def count(self, kind=None):
        if kind:
            return len(self.items.get(kind) or [])
        return sum(len(v) for v in self.items.values())

    def snapshot(self, sample=3):
        return {k: {"count": len(v), "sample": v[:max(1, int(sample or 3))]}
                for k, v in self.items.items()}


class PoolBook:
    def __init__(self, max_items=24):
        self.pools = {lane: LayerPool(lane, max_items=max_items) for lane in LANES}
        self.pools["total"] = LayerPool("total", max_items=max_items * 4)

    def add(self, lane, kind, item):
        lane = str(lane or "")
        if lane not in self.pools:
            lane = "all"
        ok = self.pools[lane].add(kind, item)
        if lane != "total":
            self.pools["total"].add(kind, dict(item) if isinstance(item, dict)
                                    else {"text": str(item)})
        return ok

    def get(self, lane):
        return self.pools.get(str(lane), LayerPool(str(lane)))

    def counts(self):
        return {lane: self.pools[lane].snapshot() for lane in POOL_KEYS}

    def signals(self):
        c = {k: sum(self.pools[l].count(k) for l in LANES) for k in KINDS}
        c["tension"] = bool(c["threads"] or c["web_results"])
        c["decision"] = bool(c["actions"])
        return c

    def snapshot(self):
        return {"lanes": POOL_KEYS, "counts": {
            lane: {k: self.pools[lane].count(k) for k in KINDS}
            for lane in POOL_KEYS},
            "pools": {lane: self.pools[lane].snapshot() for lane in POOL_KEYS},
            "total": self.pools["total"].snapshot()}
