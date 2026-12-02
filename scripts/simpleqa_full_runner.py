# -*- coding: utf-8 -*-
"""Official SimpleQA full runner with checkpoint/resume and balance gate."""
import argparse
import json
import math
import ssl
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVAL = ROOT / "scripts" / "agent_simpleqa_eval.py"
PROGRESS = ROOT / "dgtf_memory" / "evals" / "simpleqa_full_progress.json"
DATASET = ROOT / "dgtf_memory" / "evals" / "simple_qa_test_set.csv"


def balance():
    try:
        t = (ROOT / "dgtf_memory" / ".access_token").read_text(
            encoding="utf-8").strip()
        ctx = ssl._create_unverified_context()
        h = json.loads(urllib.request.urlopen(
            "https://127.0.0.1:8765/api/health?full=1&t=" + t,
            context=ctx, timeout=20).read())
        return (h.get("balance_guard") or {}).get("amount_cny")
    except Exception:
        return None


def wilson(k, n):
    if n <= 0:
        return [0, 0]
    p = k / n
    z = 1.96
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round(100 * (c - h) / d, 1), round(100 * (c + h) / d, 1)]


def load_progress():
    if PROGRESS.is_file():
        return json.loads(PROGRESS.read_text(encoding="utf-8"))
    return {"next_offset": 0, "rows": [], "batches": [], "stopped": ""}


def save_progress(p):
    PROGRESS.parent.mkdir(parents=True, exist_ok=True)
    PROGRESS.write_text(json.dumps(p, ensure_ascii=False) + "\n",
                        encoding="utf-8")


def run_batch(offset, limit):
    cmd = [sys.executable, str(EVAL), "--limit", str(limit),
           "--offset", str(offset), "--judge"]
    r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                       timeout=1800)
    out = None
    for ln in (r.stdout or "").splitlines():
        ln = ln.strip()
        if ln.startswith("{") and '"n"' in ln:
            try:
                out = json.loads(ln)
            except Exception:
                pass
    files = sorted((ROOT / "docs" / "reports").glob(
        "agent_simpleqa_*.json"), key=lambda x: x.stat().st_mtime)
    if not files:
        return None, (r.stdout or "")[-500:] + (r.stderr or "")[-500:]
    d = json.loads(files[-1].read_text(encoding="utf-8"))
    if out and d.get("n") != out.get("n"):
        return None, "n_mismatch newest=%s expected=%s" % (
            d.get("n"), out.get("n"))
    return d, ""


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", type=int, default=20)
    ap.add_argument("--total", type=int, default=0)
    ap.add_argument("--max-batches", type=int, default=0)
    ap.add_argument("--min-balance", type=float, default=2.0)
    ap.add_argument("--reset", action="store_true")
    a = ap.parse_args(argv)
    total = a.total
    if total <= 0:
        total = max(0, sum(1 for _ in DATASET.open(encoding="utf-8")) - 1)
    if a.reset and PROGRESS.exists():
        PROGRESS.unlink()
    p = load_progress()
    batches = 0
    while p["next_offset"] < total:
        if a.max_batches and batches >= a.max_batches:
            p["stopped"] = "max_batches"
            break
        bal = balance()
        p["balance_before"] = bal
        if bal is not None and float(bal) <= a.min_balance:
            p["stopped"] = "balance_low"
            break
        off = p["next_offset"]
        limit = min(a.batch, total - off)
        d, err = run_batch(off, limit)
        if d is None:
            p["stopped"] = "batch_failed: " + err[-300:]
            save_progress(p)
            print(json.dumps({"ok": False, "offset": off, "error": err[-300:]},
                             ensure_ascii=False))
            return 1
        before = len(p["rows"])
        p["rows"].extend(d.get("rows") or [])
        p["next_offset"] = off + limit
        p["batches"].append({"offset": off, "limit": limit,
                             "n": d.get("n"), "exact": d.get("exact"),
                             "contains": d.get("contains"),
                             "judge": d.get("judge"),
                             "balance_before": bal,
                             "balance_after": balance(),
                             "out": d.get("_out")})
        save_progress(p)
        batches += 1
        print(json.dumps({"batch": len(p["batches"]), "offset": off,
                          "n": d.get("n"), "judge": d.get("judge"),
                          "next": p["next_offset"],
                          "balance": balance()}, ensure_ascii=False),
              flush=True)
    n = len(p["rows"])
    k = sum(1 for x in p["rows"] if x.get("judge") is True)
    out = {"schema": "dgtf.simpleqa.full.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "done": p["next_offset"], "total": total, "n": n,
           "judge": k, "judge_pct": round(100 * k / n, 1) if n else 0,
           "judge_ci95": wilson(k, n), "stopped": p["stopped"],
           "batches": p["batches"], "rows": p["rows"]}
    fp = ROOT / "docs" / "reports" / (
        "simpleqa_full_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.parent.mkdir(parents=True, exist_ok=True)
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    md = ["# SimpleQA 全量进度", "",
          "- done: %s/%s" % (p["next_offset"], total),
          "- n: %s judge: %s (%s%%)" % (n, k, out["judge_pct"]),
          "- CI95: %s" % out["judge_ci95"],
          "- stopped: %s" % p["stopped"]]
    fp.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "done": p["next_offset"],
                      "total": total, "n": n, "judge": k,
                      "judge_pct": out["judge_pct"],
                      "ci95": out["judge_ci95"],
                      "stopped": p["stopped"], "out": str(fp)},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
