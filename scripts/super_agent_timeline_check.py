# -*- coding: utf-8 -*-
"""统一 Super Agent 会话视图汇聚与派发去重验收。"""
import json
import ssl
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CTX = ssl._create_unverified_context()
BASE = "https://127.0.0.1:8765"


def _token():
    try:
        return (ROOT / "dgtf_memory" / ".access_token").read_text(
            encoding="utf-8").strip()
    except Exception:
        return ""


def _wait_health(timeout=120):
    end = time.time() + timeout
    while time.time() < end:
        try:
            with urllib.request.urlopen(
                    BASE + "/api/health?t=" + _token(), context=CTX,
                    timeout=5) as r:
                if json.loads(r.read().decode("utf-8", "replace")).get("ok"):
                    return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(3)
    return False


def req(path, data=None, timeout=30):
    url = BASE + path + ("&" if "?" in path else "?") + "t=" + _token()
    r = urllib.request.Request(
        url, data=None if data is None else json.dumps(data).encode(),
        headers={"Content-Type": "application/json"},
        method="GET" if data is None else "POST")
    with urllib.request.urlopen(r, context=CTX, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def main():
    out = {"ok": False}
    t0 = time.time()
    a = req("/api/super_agent/unified/timeline")
    first_s = time.time() - t0
    t1 = time.time()
    b = req("/api/super_agent/unified/timeline")
    second_s = time.time() - t1
    events = a.get("events") or []
    ids = [str(e.get("id") or "") for e in events]
    srcs = sorted((a.get("sources") or {}).keys())
    types = sorted({str(e.get("type") or "") for e in events})
    out["timeline"] = {
        "ok": bool(a.get("ok")), "events": len(events),
        "sources": srcs, "types": types,
        "first_s": round(first_s, 2), "second_s": round(second_s, 2),
        "unique_ids": len(set(ids)) == len(ids),
        "cache_fast": second_s < max(2.0, first_s * 0.5),
    }
    # 派发去重：同一任务连续提交两次，第二次应复用 run
    dup = {}
    try:
        dup = {}
        id1 = ""
        _dedupe_deadline = time.time() + 240
        for _attempt in range(6):
            if time.time() > _dedupe_deadline:
                break
            # App 重启窗口会 ConnectionReset：每次尝试单独兜底并退避重试。
            try:
                _task = "请只回复：时间线去重验收"
                if _attempt:
                    _task += " #" + str(int(time.time() * 1000))
                r1 = req("/api/super_agent/unified/run",
                         {"task": _task, "mode": "local"})
                r2 = req("/api/super_agent/unified/run",
                         {"task": _task, "mode": "local"})
                id1 = str((r1.get("run") or {}).get("id") or "")
                id2 = str((r2.get("run") or {}).get("id") or "")
                dup = {"id1": id1, "id2": id2,
                       "deduped": bool(r2.get("deduped")),
                       "same": bool(id1 and id1 == id2),
                       "attempt": _attempt + 1}
                if dup["deduped"] and dup["same"]:
                    break
            except Exception as exc:  # noqa: BLE001
                dup = {"error": type(exc).__name__ + ": " + str(exc)[:120],
                       "attempt": _attempt + 1}
                # 连接被拒/重置通常是 App 正在重启：先等健康再重试。
                _wait_health(60)
            time.sleep(5)
        # 等待首个任务收尾
        _wait_end = time.time() + 45
        for _ in range(60):
            if time.time() > _wait_end:
                break
            st = req("/api/super_agent/unified/status").get("latest") or {}
            if str(st.get("id") or "") == id1 and str(st.get("status") or "") not in (
                    "running", "queued"):
                break
            time.sleep(1)
    except Exception as exc:  # noqa: BLE001
        dup = {"error": str(exc)[:200]}
    out["dedupe"] = dup
    out["ok"] = bool(
        out["timeline"]["ok"] and len(events) >= 3
        and out["timeline"]["unique_ids"]
        and out["timeline"]["cache_fast"]
        and len(srcs) >= 2
        and dup.get("deduped") and dup.get("same"))
    print(json.dumps(out, ensure_ascii=False, indent=1))
    raise SystemExit(0 if out["ok"] else 1)


if __name__ == "__main__":
    main()
