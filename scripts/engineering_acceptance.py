# -*- coding: utf-8 -*-
"""Dedicated engineering-agent acceptance checks (reproducible)."""
import json
import ssl
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://127.0.0.1:8765"


def _token():
    return (ROOT / "dgtf_memory" / ".access_token").read_text(
        encoding="utf-8").strip()


def _get(path):
    ctx = ssl._create_unverified_context()
    url = BASE + path + ("&" if "?" in path else "?") + "t=" + _token()
    return json.loads(urllib.request.urlopen(
        url, context=ctx, timeout=60).read().decode("utf-8", "replace"))


def main():
    sys.path.insert(0, str(ROOT))
    checks = []

    def add(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    try:
        h = _get("/api/health?full=1")
        add("health", not h.get("warnings"),
            {"version": (h.get("app") or {}).get("version"),
             "warnings": h.get("warnings") or [],
             "balance": (h.get("balance_guard") or {}).get("amount_cny")})
    except Exception as exc:
        add("health", False, "%s: %s" % (type(exc).__name__, str(exc)[:200]))

    try:
        from dgtf_super_agent.src import agent_loop as al
        r = al.run("读取 dgtf_memory/evals/repos/requests-2.32.3/src/"
                   "requests/api.py 中的 def get", 2)
        add("agent_codebase", bool(r.get("ok")) and
            "def get" in str(r.get("answer")), {
                "ok": r.get("ok"), "adapter": r.get("adapter"),
                "step_count": r.get("step_count")})
        cat = al.tool_catalog()
        add("tool_catalog", len(cat) >= 20,
            {"count": len(cat),
             "read_only": sum(1 for x in cat if x["safety"] == "read_only")})
        audit = al.list_audit(20)
        add("audit", isinstance(audit, list),
            {"recent": len(audit)})
        tid = "acc_" + time.strftime("%H%M%S")
        tr = al.run("当前 App 版本和余额是多少？", 3, task_id=tid)
        st = al.task_status(tid)
        stt = ((st or {}).get("task") or {}).get("status")
        add("long_task_checkpoint", bool(tr.get("ok")) and stt == "done", {
            "task_id": tid, "run_ok": tr.get("ok"), "status": stt})
        hist = al._exec_tool("self_release_history", {})
        add("release_history", bool(hist.get("ok")),
            {"ok": hist.get("ok")})
        try:
            dr = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "app_release.py"),
                 "--version", "2.16.441", "--dry-run", "--skip-checks"],
                cwd=str(ROOT), capture_output=True, text=True, timeout=90)
            dr_out = (dr.stdout or "") + (dr.stderr or "")
            add("release_dry_run", dr.returncode == 0 and
                "DRY-RUN" in dr_out and "未写入任何文件" in dr_out, {
                    "returncode": dr.returncode,
                    "tail": dr_out[-300:]})
        except Exception as exc:
            add("release_dry_run", False, str(exc)[:200])

        try:
            import importlib.util
            import tempfile
            spec = importlib.util.spec_from_file_location(
                "dgtf_release_guard",
                str(ROOT / "scripts" / "app_self_release_guard.py"))
            guard = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(guard)
            _snaps = sorted((ROOT / "dgtf_memory" / "autonomy" /
                             "release_snapshots").glob("*"))
            snap = _snaps[-1] if _snaps else None
            if snap:
                with tempfile.TemporaryDirectory() as td:
                    guard.ROOT = Path(td)
                    guard._restore(snap)
                    restored = all((Path(td) / rel).is_file()
                                   for rel in guard.TARGET_PATHS)
                    same = all(
                        (Path(td) / rel).read_bytes() ==
                        (snap / rel).read_bytes()
                        for rel in guard.TARGET_PATHS
                        if (snap / rel).is_file())
                add("rollback_restore_sandbox", restored and same, {
                    "targets": len(guard.TARGET_PATHS),
                    "restored": restored, "identical": same})
            else:
                add("rollback_restore_sandbox", False, {"error": "no_snapshot"})
        except Exception as exc:
            add("rollback_restore_sandbox", False,
                "%s: %s" % (type(exc).__name__, str(exc)[:200]))
        wd = "accept_chain_" + time.strftime("%H%M%S")
        w1 = al._exec_tool("write_file", {
            "path": wd + "/calc.py",
            "content": "def add(a, b):\n    return a + b\n"})
        w2 = al._exec_tool("write_file", {
            "path": wd + "/test_calc.py",
            "content": "from calc import add\n\ndef test_add():\n"
                       "    assert add(2, 3) == 5\n"})
        tr2 = al._exec_tool("run_tests", {"path": wd})
        add("write_test_chain", bool(w1.get("ok")) and bool(w2.get("ok"))
            and bool(tr2.get("ok")), {
                "write": [w1.get("ok"), w2.get("ok")],
                "tests": tr2.get("ok"),
                "returncode": tr2.get("returncode")})
    except Exception as exc:
        add("agent_tools", False, "%s: %s" % (type(exc).__name__, str(exc)[:200]))

    try:
        snaps = sorted((ROOT / "dgtf_memory" / "autonomy" /
                        "release_snapshots").glob("*"))
        latest = snaps[-1] if snaps else None
        manifest = {}
        ok_snap = False
        if latest:
            try:
                manifest = json.loads((latest / "MANIFEST.json").read_text(
                    encoding="utf-8"))
                files = manifest.get("files") or []
                ok_snap = bool(files) and all(
                    (latest / f).is_file() for f in files)
            except Exception:
                ok_snap = False
        add("release_snapshot", bool(snaps) and ok_snap, {
            "count": len(snaps), "latest": latest.name if latest else "",
            "manifest_files": len(manifest.get("files") or [])})
    except Exception as exc:
        add("release_snapshot", False, str(exc)[:200])

    try:
        evals = sorted((ROOT / "docs" / "reports").glob("agent_eval_loop_*.json"))
        add("eval_artifact", bool(evals), {
            "count": len(evals),
            "latest": evals[-1].name if evals else ""})
    except Exception as exc:
        add("eval_artifact", False, str(exc)[:200])

    passed = sum(1 for c in checks if c["ok"])
    out = {"schema": "dgtf.engineering.acceptance.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "pass": passed, "total": len(checks),
           "score": round(100.0 * passed / max(1, len(checks)), 1),
           "checks": checks}
    (ROOT / "docs" / "reports").mkdir(parents=True, exist_ok=True)
    fp = ROOT / "docs" / "reports" / (
        "engineering_acceptance_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    md = ["# 专用工程代理验收", "",
          "- score: %s/%s = %s%%" % (passed, len(checks), out["score"]), ""]
    for c in checks:
        md.append("- [%s] %s: %s" % ("OK" if c["ok"] else "FAIL", c["name"],
                                     json.dumps(c["detail"], ensure_ascii=False)))
    fp.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"ok": passed == len(checks), "score": out["score"],
                      "pass": passed, "total": len(checks),
                      "out": str(fp)}, ensure_ascii=False))
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
