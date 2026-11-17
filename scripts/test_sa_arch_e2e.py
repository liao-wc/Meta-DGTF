# -*- coding: utf-8 -*-
"""架构 E2E：App 重启后，dry_run 走完 11 层并发布，再人工签署。

服务不在线时 exit 2（SKIP），不制造假 PASS。
"""
import json
import ssl
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://127.0.0.1:8765"
CTX = ssl._create_unverified_context()


def _token():
    try:
        return (ROOT / "dgtf_memory" / ".access_token").read_text().strip()
    except Exception:
        return ""


def _req(path, data=None, timeout=60):
    tok = _token()
    sep = "&" if "?" in path else "?"
    url = BASE + path + (sep + "t=" + tok if tok else "")
    if data is None:
        req = urllib.request.Request(url)
    else:
        req = urllib.request.Request(
            url, data=json.dumps(data).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, context=CTX, timeout=timeout) as r:
        return json.loads(r.read().decode())


def main():
    if not _token():
        print("SKIP 缺少 dgtf_memory/.access_token（App 未启动？）")
        return 2
    sid = "arch-e2e-" + str(int(time.time()))
    try:
        start = _req("/api/super_agent/unified/run", {
            "task": "架构E2E演练：确认 11 层与发布产物",
            "async": True, "dispatch": True, "dry_run": True,
            "local_session_id": sid}, timeout=60)
    except Exception as exc:  # noqa: BLE001
        print("SKIP App 不可达：%s" % str(exc)[:160])
        return 2
    run = (start or {}).get("run") or {}
    rid = str(run.get("id") or "")
    latest = run
    deadline = time.time() + 120
    while time.time() < deadline:
        if str(latest.get("status") or "") in ("done", "error"):
            break
        time.sleep(1.5)
        try:
            st = _req("/api/super_agent/unified/status?run_id=" + rid)
            cur = (st or {}).get("latest") or {}
            if str(cur.get("id") or "") == rid:
                latest = cur
        except Exception:
            pass
    arch = (latest or {}).get("arch") or {}
    layers = arch.get("layers") or []
    checks = {
        "status_done": str((latest or {}).get("status")) == "done",
        "layers_11": len(layers) == 11,
        "layer_ids": [x.get("layer") for x in layers] == [str(i) for i in range(11)],
        "audit_not_fail": str((arch.get("audit") or {}).get("status")) != "fail",
        "published": bool((arch.get("publication") or {}).get("published")),
        "external_unverified": str((arch.get("external") or {}).get("status")) == "unverified",
    }
    d = str((arch.get("publication") or {}).get("final_dir") or "")
    files = sorted(p.name for p in Path(d).glob("*")) if d and Path(d).is_dir() else []
    checks["files"] = all(x in files for x in (
        "answer.md", "run.json", "audit.json", "acceptance.json",
        "external.json", "trace.ndjson"))
    try:
        card = _req("/api/agent/orchestration/architecture")
        checks["arch_card_11"] = len(((card or {}).get("architecture") or {})
                                     .get("layers") or []) == 11
    except Exception:
        checks["arch_card_11"] = False
    try:
        sg = _req("/api/super_agent/arch/signoff", {
            "run_id": rid, "label": "pass", "note": "E2E 人工签署"})
        checks["signoff"] = bool((sg or {}).get("ok")) and str(
            ((sg or {}).get("external") or {}).get("authority")) == "human_signoff"
    except Exception:
        checks["signoff"] = False
    ok = all(checks.values())
    print(json.dumps({"ok": ok, "run_id": rid, "checks": checks,
                      "dir": d}, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
