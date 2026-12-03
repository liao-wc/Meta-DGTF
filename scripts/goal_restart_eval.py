# -*- coding: utf-8 -*-
"""Goal persistence: run step1 in parent, finish in a new process."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
A = ROOT / "dgtf_memory" / "evals" / "work" / "goal_restart_a.txt"


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_goals as ag
    A.unlink(missing_ok=True)
    rel = "dgtf_memory/evals/work/goal_restart_a.txt"
    c = ag.create_goal("跨进程恢复", steps=[
        {"text": "用 write_file 写 %s，内容 STEP1" % rel,
         "verify": "file_contains:%s::STEP1" % rel},
        {"text": "用 append_file 在 %s 追加 STEP2" % rel,
         "verify": "file_contains:%s::STEP2" % rel},
        {"text": "用 read_file 读取 %s 并报告" % rel,
         "verify": "file_contains:%s::STEP1" % rel},
    ])
    gid = c["goal"]["id"]
    t0 = time.time()
    ag.run_goal_loop(gid, max_steps=1, retry=0)
    g1 = ag.get_goal(gid)["goal"]
    done1 = sum(1 for x in g1.get("steps") or [] if x.get("done"))
    child_code = (
        "import sys,json;sys.path.insert(0, r'%s');"
        "from dgtf_engine.sa import agent_goals as ag;"
        "r=ag.run_goal_loop(r'%s', max_steps=5, retry=1);"
        "g=ag.get_goal(r'%s')['goal'];"
        "print(json.dumps({'status':g.get('status'),"
        "'done':sum(1 for x in g.get('steps') or [] if x.get('done'))}))"
        % (ROOT, gid, gid))
    ch = subprocess.run([sys.executable, "-c", child_code],
                        capture_output=True, text=True, timeout=180)
    g2 = ag.get_goal(gid)["goal"]
    text = A.read_text(encoding="utf-8") if A.is_file() else ""
    try:
        child_out = json.loads(
            [x for x in (ch.stdout or "").splitlines() if x.startswith("{")][-1])
    except Exception:
        child_out = {"raw": (ch.stdout or "")[-300:] + (ch.stderr or "")[-300:]}
    ok = (done1 == 1 and ch.returncode == 0 and
          child_out.get("status") == "done" and
          child_out.get("done") == 3 and
          g2.get("status") == "done" and
          "STEP1" in text and "STEP2" in text)
    row = {"task": "goal_restart_resume", "ok": ok, "goal_id": gid,
           "done_before_restart": done1,
           "child": child_out, "child_rc": ch.returncode,
           "final_status": g2.get("status"),
           "final_done": sum(1 for x in g2.get("steps") or []
                             if x.get("done")),
           "text": text[:100],
           "elapsed_s": round(time.time() - t0, 1)}
    out = {"schema": "dgtf.goal.restart.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "goal_restart_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
