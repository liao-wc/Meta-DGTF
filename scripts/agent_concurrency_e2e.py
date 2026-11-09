# -*- coding: utf-8 -*-
"""Two concurrent App Super Agent dry sessions; both must finish cleanly."""
import json, ssl, threading, urllib.request, http.cookiejar, uuid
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

sid1 = "conc-a-" + uuid.uuid4().hex[:6]
sid2 = "conc-b-" + uuid.uuid4().hex[:6]
ts = [threading.Thread(target=one, args=("A", sid1)), threading.Thread(target=one, args=("B", sid2))]
for t in ts: t.start()
for t in ts: t.join(timeout=120)
for s in out["sessions"]:
    out["steps"].append({"step": "session_" + s["tag"], "ok": bool(s.get("done")) and not s.get("error"),
                         "detail": "events=%s done=%s" % (s.get("events"), bool(s.get("done")))})
out["ok"] = all(x["ok"] for x in out["steps"]) and len({s["sid"] for s in out["sessions"]}) == 2
(ROOT / "docs" / "agent_concurrency_e2e_latest.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False))
raise SystemExit(0 if out["ok"] else 1)
