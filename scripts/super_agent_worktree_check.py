#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Per-ticket git worktree isolation: write, patch capture, apply, cleanup."""
import json
import ssl
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://127.0.0.1:8765"
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl._create_unverified_context()
PROBE = "super_agent_worktree_probe.txt"


def req(path, method="GET", data=None, timeout=90):
    url = BASE + path + ("&" if "?" in path else "?") + "t=" + TOKEN
    body = None
    headers = {}
    if data is not None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(request, context=CTX, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    global PROBE
    PROBE = "super_agent_worktree_probe_%d.txt" % int(time.time())
    out = {"ok": False, "checks": []}

    def check(name, cond, detail=None):
        out["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
        return bool(cond)

    probe_path = ROOT / PROBE
    orig_conf = {}
    try:
        cfg = req("/api/super_agent/worker_isolation")
        conf = cfg.get("config") or {}
        orig_conf = dict(conf)
        if not (conf.get("enabled") and conf.get("cleanup")
                and conf.get("merge_mode") == "patch"):
            saved = req("/api/super_agent/worker_isolation", method="POST",
                        data={"enabled": True, "mode": "worktree",
                              "merge_mode": "patch", "cleanup": True})
            conf = saved.get("config") or conf
        check("isolation.config", bool(conf.get("enabled"))
              and conf.get("merge_mode") == "patch",
              conf)

        task = ("请在工作目录创建文件 " + PROBE +
                "，内容为 worktree-ok，然后返回完成信息。")
        _wt_sid = "worktree-check-" + str(int(time.time() * 1000))
        run = req("/api/super_agent/unified/run", method="POST",
                  data={"task": task, "mode": "local", "force": True,
                        "local_session_id": _wt_sid})
        r = run.get("run") or {}
        rid = str(r.get("id") or "")
        iso = r.get("isolation") or {}
        latest = r
        for _ in range(100):
            time.sleep(3)
            st = req("/api/super_agent/unified/status?run_id=" + rid).get("latest") or {}
            if str(st.get("id") or "") == rid:
                latest = st
                if str(st.get("status") or "") not in ("running", "queued"):
                    break
        check("isolation.done", str(latest.get("status") or "") == "done",
              {"status": latest.get("status"),
               "final": str(latest.get("final") or "")[:240]})

        wd = ROOT / "dgtf_memory" / "super_agent_workers" / rid
        iso_file = wd / "isolation.json"
        for _ in range(180):
            if iso_file.is_file():
                break
            time.sleep(1)
        # run 响应里的 isolation 可能晚于任务提交才落盘；以 worker 目录
        # isolation.json 为准，避免把“异步落盘”误判为隔离失败。
        check("isolation.run",
              bool(rid) and (iso_file.is_file()
                             or (iso.get("enabled") is True
                                 and bool(iso.get("dsh_session_id"))
                                 and bool(iso.get("worktree")))),
              {"id": rid, "isolation": iso,
               "isolation_file": iso_file.is_file(),
               "isolation_error": r.get("isolation_error")})
        merge = {}
        if iso_file.is_file():
            try:
                _iso_data = json.loads(iso_file.read_text(encoding="utf-8"))
                merge = _iso_data.get("result") or {}
            except Exception:
                merge = {}
        for _ in range(30):
            if (wd / "merge.json").is_file():
                try:
                    _m = json.loads((wd / "merge.json").read_text(
                        encoding="utf-8"))
                    if _m.get("changed") is not None:
                        merge = _m
                        break
                except Exception:
                    pass
            time.sleep(0.5)
        patch = wd / "changes.patch"
        patch_text = patch.read_text(encoding="utf-8") if patch.is_file() else ""
        wt_rel = str(merge.get("worktree") or "")
        worktree = (ROOT / wt_rel) if wt_rel else None
        check("isolation.patch",
              merge.get("changed") is True and bool(patch_text)
              and PROBE in patch_text,
              {"changed": merge.get("changed"),
               "patch": str(patch.relative_to(ROOT)) if patch.is_file() else "",
               "patch_bytes": len(patch_text)})
        check("isolation.cleanup",
              merge.get("cleanup") is True
              and (worktree is None or not worktree.exists()),
              {"cleanup": merge.get("cleanup"),
               "worktree_exists": bool(worktree and worktree.exists())})
        check("isolation.main_untouched", not probe_path.exists(),
              {"path": str(probe_path), "exists": probe_path.exists()})

        applied = req("/api/super_agent/worker_isolation/apply", method="POST",
                      data={"ticket_id": rid})
        check("isolation.apply", applied.get("ok") is True
              and probe_path.is_file()
              and probe_path.read_text(encoding="utf-8").strip() == "worktree-ok",
              {"apply": applied, "exists": probe_path.exists()})
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:400]
    finally:
        try:
            if probe_path.exists():
                probe_path.unlink()
        except Exception:
            pass
        try:
            # worktree 套件会全局打开隔离；结束后恢复原配置，避免污染
            # local_run 等其他套件的本地任务。
            if orig_conf:
                req("/api/super_agent/worker_isolation", method="POST",
                    data={"enabled": bool(orig_conf.get("enabled")),
                          "mode": str(orig_conf.get("mode") or "worktree"),
                          "merge_mode": str(orig_conf.get("merge_mode") or "patch"),
                          "cleanup": bool(orig_conf.get("cleanup"))})
        except Exception:
            pass
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
