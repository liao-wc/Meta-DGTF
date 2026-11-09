# -*- coding: utf-8 -*-
"""Two concurrent App Super Agent dry sessions; both must finish cleanly."""
import argparse, json, ssl, threading, time, urllib.request, http.cookiejar, uuid
from pathlib import Path

ROOT = Path(r"D:\Meta-DGTF-道生三阶模型")
TOK = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
BASE = "https://127.0.0.1:8765"
ctx = ssl._create_unverified_context()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
                                 urllib.request.HTTPSHandler(context=ctx))

def req(path, data=None, method=None, timeout=90):
    sep = "&" if "?" in path else "?"
    b = json.dumps(data).encode() if data is not None else None
    h = {"Content-Type": "application/json"} if b is not None else {}
    r = op.open(urllib.request.Request(BASE + path + sep + "t=" + TOK, data=b, headers=h,
                                       method=method or ("POST" if b is not None else "GET")),
                timeout=timeout)
    return r.status, json.loads(r.read().decode("utf-8", "replace"))

csrf = req("/api/csrf")[1]["csrf"]
body = {"task": "检查工作区", "backend": "dry", "permission": "read-only"}
started = time.perf_counter()
out = {"ok": False, "steps": [], "sessions": []}

def one(tag, sid):
    data = dict(body, session_id=sid)
    try:
        r = op.open(urllib.request.Request(BASE + "/api/agent/autonomous/stream?t=" + TOK,
                                           data=json.dumps(data).encode(),
                                           headers={"Content-Type": "application/json",
                                                    "X-CSRF-Token": csrf}, method="POST"),
                    timeout=90)
        rows = []
        for line in r:
            try: rows.append(json.loads(line.decode("utf-8", "replace")))
            except Exception: pass
        out["sessions"].append({"tag": tag, "sid": sid, "events": len(rows),
                                "done": [x for x in rows if x.get("type") == "done"]})
    except Exception as exc:  # noqa: BLE001
        out["sessions"].append({"tag": tag, "sid": sid, "error": type(exc).__name__ + ": " + str(exc)})

ap = argparse.ArgumentParser()
ap.add_argument("--sessions", type=int, default=2)
ARGS = ap.parse_args()
N = max(1, min(128, int(ARGS.sessions or 2)))
ts = []
for i in range(N):
    sid = "conc-%02d-%s" % (i + 1, uuid.uuid4().hex[:6])
    ts.append(threading.Thread(target=one, args=("S%d" % (i + 1), sid)))
for t in ts: t.start()
for t in ts: t.join(timeout=180)
for s in out["sessions"]:
    out["steps"].append({"step": "session_" + s["tag"], "ok": bool(s.get("done")) and not s.get("error"),
                         "detail": "events=%s done=%s" % (s.get("events"), bool(s.get("done")))})
out["wall_s"] = round(time.perf_counter() - started, 3)
out["sessions_count"] = N
out["ok"] = all(x["ok"] for x in out["steps"]) and len({s["sid"] for s in out["sessions"]}) == N
(ROOT / "docs" / "agent_concurrency_e2e_latest.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False))
raise SystemExit(0 if out["ok"] else 1)
