"""事件轨迹：仿真的事实来源。

- 只记"决策事实"（类型 + 关键字段），不记时间戳、不记对象 repr；
- `digest()` 输出稳定哈希，用于确定性重放比对；
- 任何 float 统一 round 到 6 位，避免浮点尾巴导致假差异。
"""
from __future__ import annotations

import hashlib
import json


def _canon(obj):
    if isinstance(obj, dict):
        return {str(k): _canon(v) for k, v in sorted(obj.items(), key=lambda kv: str(kv[0]))}
    if isinstance(obj, (list, tuple)):
        return [_canon(x) for x in obj]
    if isinstance(obj, float):
        return round(obj, 6)
    if isinstance(obj, (str, int, bool)) or obj is None:
        return obj
    return str(obj)


class Trace:
    def __init__(self):
        self.events = []

    def add(self, kind, **fields):
        item = {"kind": str(kind)}
        item.update(_canon(fields))
        self.events.append(item)
        return item

    def kinds(self):
        return [e["kind"] for e in self.events]

    def of(self, kind):
        return [e for e in self.events if e["kind"] == kind]

    def canonical(self):
        return json.dumps(self.events, ensure_ascii=False, sort_keys=True,
                          separators=(",", ":"))

    def digest(self):
        return hashlib.sha256(self.canonical().encode("utf-8")).hexdigest()[:16]
