# -*- coding: utf-8 -*-
"""External benchmark: SimpleQA public subset (strict/contains)."""
from __future__ import annotations
import argparse
import csv
import io
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
DATA = ROOT / "dgtf_memory" / "evals" / "simple_qa_test_set.csv"
URL = "https://openaipublic.blob.core.windows.net/simple-evals/simple_qa_test_set.csv"


def _load_rows():
    DATA.parent.mkdir(parents=True, exist_ok=True)
    if not DATA.is_file():
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        b = op.open(urllib.request.Request(URL, headers={
            "User-Agent": "dgtf-bench"}), timeout=120).read()
        DATA.write_bytes(b)
    text = DATA.read_text(encoding="utf-8", errors="replace")
    rows = list(csv.DictReader(io.StringIO(text)))
    return [r for r in rows if r.get("problem") and r.get("answer")]


def _norm(s):
    s = str(s or "").lower()
    s = re.sub(r"[^a-z0-9\u4e00-\u9fff ]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s




def _key():
    try:
        for ln in (ROOT / ".env").read_text(encoding="utf-8", errors="replace").splitlines():
            if ln.startswith("DGTF_API_KEY="):
                return ln.split("=", 1)[1].strip().strip('"').strip("'")
    except Exception:
        pass
    return ""




def _extract_answer(question, answer):
    text = str(answer or "").strip()
    if not text:
        return ""
    if "\n" in text:
        first = text.splitlines()[0].strip()
        if len(first) <= 120:
            return first
    key = _key()
    if not key:
        return text.split("\n")[0][:200]
    prompt = ("Extract only the shortest factual answer (entity/date/number) "
              "from the predicted answer. Output only the answer, no explanation.\n"
              "Question: " + str(question)[:400] + "\nPredicted: " + text[:1200])
    body = json.dumps({"model": "deepseek-chat",
                       "messages": [{"role": "user", "content": prompt}],
                       "temperature": 0, "max_tokens": 40}).encode()
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions", data=body,
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + key,
                 "User-Agent": "dgtf-simpleqa-extract"})
    try:
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        d = json.loads(op.open(req, timeout=60).read().decode("utf-8", "replace"))
        return str(((d.get("choices") or [{}])[0].get("message") or {})
                   .get("content") or "").strip().strip('"')[:200]
    except Exception:
        return text.split("\n")[0][:200]


def _judge(gold, answer):
    if not str(answer or "").strip():
        return False
    key = _key()
    if not key:
        return None
    tpl_path = ROOT / "dgtf_super_agent" / "evals" / "simpleqa_grader_template.txt"
    try:
        tpl = tpl_path.read_text(encoding="utf-8")
        prompt = tpl.format(question="", target=str(gold)[:500],
                            predicted_answer=str(answer)[:2000])
    except Exception:
        prompt = ("Grade whether the predicted answer contains the gold answer. "
                  "Output only A (CORRECT), B (INCORRECT) or C (NOT_ATTEMPTED).\n"
                  "Gold: " + str(gold)[:500] + "\nPredicted: " + str(answer)[:2000])
    body = json.dumps({"model": "deepseek-chat",
                       "messages": [{"role": "user", "content": prompt}],
                       "temperature": 0, "max_tokens": 20}).encode()
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions", data=body,
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + key,
                 "User-Agent": "dgtf-simpleqa-grader"})
    try:
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        d = json.loads(op.open(req, timeout=60).read().decode("utf-8", "replace"))
        txt = str(((d.get("choices") or [{}])[0].get("message") or {})
                  .get("content") or "").strip().upper()
        return txt.startswith("A")
    except Exception:
        return None


def _score(gold, answer):
    g = _norm(gold)
    a = _norm(answer)
    if not g or not a:
        return False, False
    return (g == a, g in a)


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--judge", action="store_true")
    a = ap.parse_args(argv)
    rows = _load_rows()[a.offset:a.offset + a.limit]
    from dgtf_super_agent.src import agent_loop
    out = []
    t0 = time.time()
    for i, r in enumerate(rows, 1):
        q, gold = r["problem"], r["answer"]
        st = time.time()
        try:
            res = agent_loop.run(q, max_steps=5, session_id="simpleqa-%d" % i)
            ans = str(res.get("answer") or "")
            steps = [s.get("tool") for s in (res.get("steps") or [])]
            err = res.get("error") or ""
        except Exception as exc:
            ans, steps, err = "", [], "%s: %s" % (type(exc).__name__, str(exc)[:200])
        exact, contains = _score(gold, ans)
        judged = _judge(gold, ans) if a.judge else None
        out.append({"i": i, "question": q, "gold": gold, "answer": ans[:1200],
                    "judge": judged,
                    "exact": exact, "contains": contains,
                    "tools": steps, "error": err,
                    "elapsed_s": round(time.time() - st, 1)})
        print(json.dumps({"i": i, "exact": exact, "contains": contains,
                          "gold": gold, "answer": ans[:200],
                          "tools": steps}, ensure_ascii=True), flush=True)
    n = len(out)
    exact_n = sum(1 for x in out if x["exact"])
    contains_n = sum(1 for x in out if x["contains"])
    judge_n = (sum(1 for x in out if x["judge"])
               if a.judge else None)
    result = {"schema": "dgtf.agent.simpleqa.v1",
              "benchmark": "SimpleQA public CSV",
              "source": URL, "offset": a.offset, "limit": a.limit,
              "n": n, "exact": exact_n, "contains": contains_n,
              "exact_pct": round(100.0 * exact_n / max(1, n), 1),
              "contains_pct": round(100.0 * contains_n / max(1, n), 1),
              "judge": judge_n,
              "judge_pct": (round(100.0 * judge_n / max(1, n), 1)
                            if a.judge else None),
              "elapsed_s": round(time.time() - t0, 1), "rows": out}
    d = ROOT / "docs" / "reports"
    d.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    fp = d / ("agent_simpleqa_%s.json" % ts)
    fp.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    md = ["# SimpleQA 外部子集", "",
          "- n: %d" % n, "- exact: %d (%.1f%%)" % (exact_n, result["exact_pct"]),
          "- contains: %d (%.1f%%)" % (contains_n, result["contains_pct"]),
          "- judge: %s" % (result.get("judge_pct")),
          "- elapsed: %ss" % result["elapsed_s"], "",
          "| # | exact | gold | answer |", "|---|---|---|---|"]
    for x in out:
        md.append("| %d | %s | %s | %s |" % (
            x["i"], "Y" if x["exact"] else "N",
            str(x["gold"]).replace("|", "/")[:60],
            str(x["answer"]).replace("|", "/")[:80]))
    (d / ("agent_simpleqa_%s.md" % ts)).write_text("\n".join(md) + "\n",
                                                   encoding="utf-8")
    print(json.dumps({"n": n, "exact": exact_n, "contains": contains_n,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
