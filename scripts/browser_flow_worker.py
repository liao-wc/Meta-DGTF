# -*- coding: utf-8 -*-
"""Run a browser flow in a clean subprocess and emit JSON."""
from __future__ import annotations
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import browser_auto


def main() -> int:
    args = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}
    ev = []
    try:
        g = browser_auto.goto(str(args.get("url") or ""))
        ev.append({"type": "browser_goto", "url": str(args.get("url") or ""),
                   "ok": bool(g.get("ok")), "title": g.get("title")})
        if not g.get("ok"):
            out = {"ok": False, "error": "goto_failed", "evidence": ev,
                   "text": str(g.get("error") or "")}
            print(json.dumps(out, ensure_ascii=False)); return 1
        fs = str(args.get("fill_selector") or "")
        if fs:
            f = browser_auto.fill(fs, str(args.get("fill_text") or ""))
            ev.append({"type": "browser_fill", "selector": fs, "ok": bool(f.get("ok"))})
            if not f.get("ok"):
                out = {"ok": False, "error": "fill_failed", "evidence": ev}
                print(json.dumps(out, ensure_ascii=False)); return 1
        cs = str(args.get("click_selector") or "")
        if cs:
            c = browser_auto.click(cs)
            ev.append({"type": "browser_click", "selector": cs, "ok": bool(c.get("ok"))})
            if not c.get("ok"):
                out = {"ok": False, "error": "click_failed", "evidence": ev}
                print(json.dumps(out, ensure_ascii=False)); return 1
        snap = browser_auto.snapshot(8000)
        ev.append({"type": "browser_snapshot", "ok": bool(snap.get("ok")),
                   "title": snap.get("title")})
        out = {"ok": bool(snap.get("ok")), "evidence": ev,
               "title": snap.get("title"), "text": snap.get("text")}
        print(json.dumps(out, ensure_ascii=False))
        return 0 if out["ok"] else 1
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:400],
                          "evidence": ev}, ensure_ascii=False))
        return 1
    finally:
        try:
            browser_auto.close()
        except Exception:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
