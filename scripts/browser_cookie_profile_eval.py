# -*- coding: utf-8 -*-
"""Real-site cookie persistence across browser restarts."""
import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROFILE = ROOT / "dgtf_memory" / "evals" / "work" / "browser_cookie_profile"


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_super_agent.src import web_research as wr
    shutil.rmtree(PROFILE, ignore_errors=True)
    PROFILE.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    try:
        r1 = wr.browser_sequence(
            "https://httpbin.org/response-headers?Set-Cookie=session%3DSA_AGENT%3B%20Max-Age%3D3600%3B%20Path%3D%2F",
            [{"action": "wait", "seconds": 1.2}],
            max_chars=3000, profile_dir=str(PROFILE))
        r2 = wr.browser_sequence(
            "https://httpbin.org/cookies",
            [{"action": "wait", "seconds": 0.5}],
            max_chars=3000, profile_dir=str(PROFILE))
        text1 = str(r1.get("text") or "")
        text2 = str(r2.get("text") or "")
        set_ok = ("Set-Cookie" in text1 and
                  "session=SA_AGENT" in text1.replace(" ", ""))
        read_ok = '"session": "SA_AGENT"' in text2
        ok = bool(set_ok and read_ok and r1.get("ok") and r2.get("ok"))
        row = {"task": "real_site_cookie_profile", "ok": ok,
               "elapsed_s": round(time.time() - t0, 1),
               "phase1": text1[-500:], "phase2": text2[-500:],
               "phase1_error": r1.get("error"),
               "phase2_error": r2.get("error")}
    finally:
        try:
            shutil.rmtree(PROFILE, ignore_errors=True)
        except Exception:
            pass
    out = {"schema": "dgtf.browser_cookie_profile.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if row["ok"] else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "browser_cookie_profile_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
