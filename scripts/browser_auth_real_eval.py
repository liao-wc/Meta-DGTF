# -*- coding: utf-8 -*-
"""Real-site HTTP Basic auth: correct vs wrong credentials."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import web_research as wr
    rows = []
    t0 = time.time()
    for label, url, expect_ok in (
            ("correct", "https://user:passwd@httpbin.org/basic-auth/user/passwd", True),
            ("wrong", "https://user:wrong@httpbin.org/basic-auth/user/passwd", False)):
        r = wr.browser_sequence(url, [{"action": "wait", "seconds": 1.0}],
                                max_chars=3000)
        text = str(r.get("text") or "")
        if expect_ok:
            ok = bool(r.get("ok")) and '"authenticated": true' in text
        else:
            ok = ('"authenticated": true' not in text)
        rows.append({"case": label, "ok": ok, "url": r.get("url"),
                     "text": text[:400], "error": r.get("error")})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.browser_auth_real.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "browser_auth_real_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
