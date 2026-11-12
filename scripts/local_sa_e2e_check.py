# -*- coding: utf-8 -*-
"""端到端验收：本地 Super Agent 对话 -> 独立 DSH 会话 -> 工具读取 -> 回写本地会话。"""
import json
import ssl
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text().strip()
CTX = ssl._create_unverified_context()
BASE = "https://127.0.0.1:8765"
MARKER = "local-sa-e2e-ok"
TMP = ROOT / "dgtf_memory" / "local_sa_e2e.txt"


def post(path, data, timeout=60):
    req = urllib.request.Request(
        BASE + path + "?t=" + TOKEN, data=json.dumps(data).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, context=CTX, timeout=timeout) as r:
        return json.loads(r.read().decode())


def get(path):
    sep = "&" if "?" in path else "?"
    with urllib.request.urlopen(BASE + path + sep + "t=" + TOKEN,
                                context=CTX, timeout=30) as r:
        return json.loads(r.read().decode())


def main():
    TMP.write_text(MARKER, encoding="utf-8")
    sid = "local-e2e-" + str(int(time.time()))
    result = {"ok": False, "local_session_id": sid}
    try:
        start = post("/api/agent/local/chat/async", {
            "local_session_id": sid,
            "text": "请读取 dgtf_memory/local_sa_e2e.txt 并只回复文件内容。",
        })
        result["async"] = {k: start.get(k) for k in
                           ("ok", "local_session_id", "dsh_session_id")}
        deadline = time.time() + 150
        entry = {}
        while time.time() < deadline:
            time.sleep(3)
            st = get("/api/agent/local/chat/status?local_session_id=" + sid)
            entry = st.get("entry") or {}
            result["status"] = st.get("status")
            if st.get("status") != "running":
                break
        result["final"] = str(entry.get("final") or "")
        result["steps"] = entry.get("steps") or []
        result["binding_mode"] = "dedicated"
        result["ok"] = (result.get("status") == "done"
                        and MARKER in result["final"]
                        and len(result["steps"]) > 0)
    except Exception as exc:  # noqa: BLE001
        result["error"] = str(exc)[:300]
    finally:
        try:
            TMP.unlink()
        except Exception:
            pass
    print(json.dumps(result, ensure_ascii=False, indent=1))
    raise SystemExit(0 if result["ok"] else 1)


if __name__ == "__main__":
    main()
