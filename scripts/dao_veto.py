# -*- coding: utf-8 -*-
"""道审否决登记（v0）：允许对某份产物记录一次“暂缓/退回”，不改写产物本身。"""
from __future__ import annotations

import argparse
import json
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT = ROOT / "docs" / "dao_audit" / "vetoes.json"


def load(registry: Path | None = None) -> list:
    p = Path(registry) if registry else DEFAULT
    if not p.is_file():
        return []
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return list(d.get("vetoes") or [])
    except Exception:  # noqa: BLE001
        return []


def save(vetoes: list, registry: Path | None = None) -> Path:
    p = Path(registry) if registry else DEFAULT
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"schema": "dgtf.dao_veto.v0", "vetoes": vetoes},
                            ensure_ascii=False, indent=1), encoding="utf-8")
    return p


def add(pack: str, reason: str, by: str = "human", registry: Path | None = None) -> dict:
    v = {"id": "veto-" + uuid.uuid4().hex[:10], "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
         "pack": pack, "reason": reason, "by": by, "active": True}
    save(load(registry) + [v], registry)
    return v


def active_packs(registry: Path | None = None) -> set:
    return {v["pack"] for v in load(registry) if v.get("active")}


def clear(vid: str, registry: Path | None = None) -> bool:
    vs = load(registry)
    hit = False
    for v in vs:
        if v.get("id") == vid:
            v["active"] = False
            hit = True
    save(vs, registry)
    return hit


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", default="")
    ap.add_argument("--reason", default="")
    ap.add_argument("--by", default="human")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--clear", default="")
    ap.add_argument("--registry", default="")
    a = ap.parse_args()
    reg = Path(a.registry) if a.registry else None
    if a.list:
        print(json.dumps({"vetoes": load(reg)}, ensure_ascii=False, indent=1))
        return 0
    if a.clear:
        print(json.dumps({"cleared": clear(a.clear, reg)}))
        return 0
    if not a.pack or not a.reason:
        print("需要 --pack 和 --reason（或 --list/--clear）")
        return 2
    v = add(a.pack, a.reason, a.by, reg)
    print(json.dumps(v, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

