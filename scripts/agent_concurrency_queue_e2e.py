# -*- coding: utf-8 -*-
"""1024 App sessions with a bounded client queue (128 workers)."""
import json, ssl, time, urllib.request, http.cookiejar, uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(r"D:\Meta-DGTF-道生三阶模型")
TOK = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
BASE = "https://127.0.0.1:8765"
ctx = ssl._create_unverified_context()
jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar),
                                 urllib.request.HTTPSHandler(context=ctx))
def req(path, data=None, method=None, timeout=180):
    sep = "&" if "?" in path else "?"
    b = json.dumps(data).encode() if data is not None else None
    h = {"Content-Type": "application/json"} if b is not None else {}
    r = op.open(urllib.request.Request(BASE + path + sep + "t=" + TOK, data=b, headers=h,
                                       method=method or ("POST" if b is not None else "GET")),
                timeout=timeout)
    return json.loads(r.read().decode("utf-8", "replace"))
csrf = req("/api/csrf")["csrf"]
N = 1024
WORKERS = 128
out = {"ok": False, "sessions": N, "workers": WORKERS, "done": 0, "errors": []}
def one(i):
    sid = "q-%04d-%s" % (i, uuid.uuid4().hex[:6])
    body = {"task": "检查工作区", "backend": "dry", "permission": "read-only", "session_id": sid}
    r = op.open(urllib.request.Request(BASE + "/api/agent/autonomous/stream?t=" + TOK,
                                       data=json.dumps(body).encode(),
                                       headers={"Content-Type": "application/json",
                                                "X-CSRF-Token": csrf}, method="POST"), timeout=180)
    done = False
    for line in r:
        try:
            ev = json.loads(line.decode("utf-8", "replace"))
        except Exception:
            continue
        if ev.get("type") == "done":
            done = True
    return done
started = time.perf_counter()
with ThreadPoolExecutor(max_workers=WORKERS) as pool:
    futs = [pool.submit(one, i) for i in range(N)]
    for f in as_completed(futs):
        try:
            if f.result():
                out["done"] += 1
        except Exception as exc:  # noqa: BLE001
            if len(out["errors"]) < 10:
                out["errors"].append("%s: %s" % (type(exc).__name__, exc))
out["wall_s"] = round(time.perf_counter() - started, 2)
out["ok"] = out["done"] == N
(ROOT / "docs" / "agent_concurrency_queue_latest.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False)[:2000])
raise SystemExit(0 if out["ok"] else 1)
