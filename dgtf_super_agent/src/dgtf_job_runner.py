"""Detached runner for one DGTF production-engine job."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--job-dir", required=True)
    ap.add_argument("--job-id", required=True)
    ap.add_argument("--task", required=True)
    ap.add_argument("--max-tokens", type=int, default=90000)
    a = ap.parse_args()
    root = Path(a.root)
    job_dir = Path(a.job_dir)
    mp = job_dir / (a.job_id + ".json")
    meta = json.loads(mp.read_text(encoding="utf-8"))
    engine = root / "dgtf_engine" / "dgtf_v2" / "engine" / "Meta-DGTF-V2.4.1.py"
    cmd = [sys.executable, str(engine), a.task,
           "--mode", "fast", "--route", "0,1,both,all",
           "--rounds", "1", "--max-minutes", "2",
           "--max-tokens", str(max(1000, int(a.max_tokens or 90000))),
           "--no-self-check"]
    try:
        proc = subprocess.run(cmd, cwd=str(root), capture_output=True,
                              text=True, encoding="utf-8",
                              errors="replace", timeout=600)
        out = (proc.stdout or "") + "\n" + (proc.stderr or "")
        art = ""
        m = re.search(r"已保存[:：]\s*(outputs[^\r\n]+)", out)
        if m:
            art = m.group(1).strip()
        meta.update({"status": "done" if proc.returncode == 0 else "error",
                     "rc": proc.returncode, "artifact": art,
                     "output_tail": out[-12000:],
                     "finished": time.time()})
    except Exception as exc:
        meta.update({"status": "error", "rc": -1,
                     "error": "%s: %s" % (type(exc).__name__, exc),
                     "finished": time.time()})
    try:
        tmp = mp.with_suffix(".tmp")
        tmp.write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        tmp.replace(mp)
    except Exception:
        pass


if __name__ == "__main__":
    main()
