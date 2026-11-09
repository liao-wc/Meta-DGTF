# -*- coding: utf-8 -*-
"""Two-case real v2 Super Agent quality eval."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNNER = ROOT / "meta_dgtf_agent" / "autonomous_runner.py"


def run_case(name, task, expected, max_tokens, mcp="", permission="read-only", check=None):
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    cmd = [sys.executable, str(RUNNER), "--task", task, "--backend", "v2",
           "--permission", permission, "--max-steps", "8",
           "--max-tool-steps", "1", "--max-tokens", str(max_tokens),
           "--max-wall", "180"]
    if mcp:
        cmd += ["--mcp-config", mcp]
    p = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=280)
    rows = []
    for line in p.stdout.splitlines():
        try:
            rows.append(json.loads(line))
        except Exception:
            pass
    final = next((str(r.get("text") or "") for r in rows if r.get("type") == "final"), "")
    done = next((r for r in rows if r.get("type") == "done"), {})
    ok = bool(done.get("ok")) and expected in final
    extra = ""
    if check:
        try:
            extra = str(check())
            ok = ok and bool(check())
        except Exception as exc:
            extra = "%s: %s" % (type(exc).__name__, exc)
            ok = False
    return {"name": name, "task": task, "expected": expected,
            "final": final, "status": done.get("status"),
            "tokens": done.get("tokens"), "cache_hits": done.get("cache_hits"),
            "ok": ok, "calls": done.get("calls"), "check": extra}


def main():
    cases = [
        run_case("arithmetic", "用一句话回答 3+3 等于几", "6", 20000),
        run_case("mcp_version", "读取 README.md 前 100 字，然后只回答：项目 App 版本号是多少？不要描述过程。",
                 "2.4.1", 30000, str(ROOT / "configs" / "mcp_filesystem.json")),
    ]
    res = {"schema": "meta_dgtf_agent.llm_eval.v1", "cases": cases,
           "passed": sum(1 for c in cases if c["ok"]), "total": len(cases),
           "ok": all(c["ok"] for c in cases)}
    print(json.dumps(res, ensure_ascii=False))
    raise SystemExit(0 if res["ok"] else 1)


if __name__ == "__main__":
    main()