# -*- coding: utf-8 -*-
"""CLI：从 packed 产物生成独立综合答案（默认 dry-run，不花云）。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--packed", default="")
    ap.add_argument("--question", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--run", action="store_true",
                    help="真正调用云；默认只打印拟用材料与 prompt 长度")
    a = ap.parse_args()
    packs = ([Path(a.packed)] if a.packed else
             sorted((ROOT / "outputs").glob("*.packed.json"),
                    key=lambda p: p.stat().st_mtime, reverse=True))
    if not packs or not packs[0].is_file():
        print("no packed")
        return 2
    d = json.loads(packs[0].read_text(encoding="utf-8", errors="replace"))
    q = a.question or str(d.get("question") or "")
    mats = d.get("answer_candidates") or []
    if not mats:
        try:
            from dgtf_v2.answer_candidates import extract
            ans = str(((d.get("answer_summary") or {}).get("answer")) or "")
            mats = extract(q, d.get("views") or {}, ans)
        except Exception:  # noqa: BLE001
            mats = []
    from dgtf_v2.standalone_synthesis import build_prompt, synthesize, write_markdown
    prompt = build_prompt(q, mats)
    if not a.run:
        print(json.dumps({"mode": "dry-run", "packed": packs[0].name,
                          "question": q, "material_n": len(mats),
                          "prompt_chars": len(prompt),
                          "out": a.out or ""}, ensure_ascii=False))
        return 0
    packet = synthesize(q, mats)
    if not packet.get("ok"):
        print(json.dumps(packet, ensure_ascii=False))
        return 1
    out = Path(a.out or (ROOT / "outputs" / (packs[0].stem + ".standalone.md")))
    write_markdown(out, q, packet)
    j = out.with_suffix(".json")
    j.write_text(json.dumps(packet, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"ok": True, "out": str(out), "usage": packet.get("usage")},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
