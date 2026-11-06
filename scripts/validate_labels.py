# -*- coding: utf-8 -*-
"""A/C 标签验证：人工评分或外部基准 → 配对指标。"""
import argparse, csv, json, random, statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABELS = {"solved": 1.0, "partial": 0.5, "unsolved": 0.0}


def _read_rows(path):
    p = Path(path)
    if p.suffix.lower() == ".jsonl":
        return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    if p.suffix.lower() == ".json":
        d = json.loads(p.read_text(encoding="utf-8"))
        return d.get("rows") or d.get("cases") or []
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _label(row, side):
    lab = str(row.get(side + "_label") or "").strip().lower()
    if lab in LABELS:
        _src = str(row.get("verdict") or row.get("reviewer") or "").strip()
        if not _src or _src.lower() in ("human", "manual"):
            _src = "human"
        return LABELS[lab], _src
    # 外部基准：verdict/label/expected 三选一
    for k in ("verdict", "label", "expected_label"):
        v = str(row.get(k) or "").strip().lower()
        if v in LABELS:
            return LABELS[v], "external"
    return None, ""


def evaluate(rows):
    paired = []
    for r in rows:
        f, fs = _label(r, "fused")
        h, hs = _label(r, "heuristic")
        if f is None or h is None:
            continue
        paired.append({"case_id": r.get("case_id"), "fused": f, "heuristic": h,
                       "source": fs or hs, "question": r.get("question")})
    n = len(paired)
    if not n:
        return {"schema": "dgtf.label_validation.v1", "status": "no_labels",
                "n": 0, "message": "缺少 fused/heuristic 标签"}
    diff = [x["fused"] - x["heuristic"] for x in paired]
    rng = random.Random(20261106)
    boot = []
    for _ in range(5000):
        boot.append(statistics.mean(rng.choice(diff) for _ in range(n)))
    boot.sort()
    p = sum(1 for x in boot if x <= 0) / len(boot)
    return {"schema": "dgtf.label_validation.v1", "status": "ok", "n": n,
            "fused_rate": round(statistics.mean(x["fused"] for x in paired), 3),
            "heuristic_rate": round(statistics.mean(x["heuristic"] for x in paired), 3),
            "diff_mean": round(statistics.mean(diff), 3),
            "diff_ci95": [round(boot[125], 3), round(boot[-125], 3)],
            "p_le0": round(p, 4), "paired": paired,
            "note": "标签来源=human/external；0/partial/1 计分"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", default="docs/answer_review_pack.csv")
    ap.add_argument("--benchmark", default="")
    ap.add_argument("--out", default="docs/label_validation_latest.json")
    a = ap.parse_args()
    rows = _read_rows(a.labels)
    if a.benchmark:
        b = _read_rows(a.benchmark)
        byq = {str(x.get("question") or ""): x for x in b}
        for r in rows:
            x = byq.get(str(r.get("question") or ""))
            if x:
                for side in ("fused", "heuristic"):
                    if x.get(side + "_label") and not r.get(side + "_label"):
                        r[side + "_label"] = x[side + "_label"]
    out = evaluate(rows)
    out["labels_file"] = str(a.labels)
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("status", "n", "fused_rate", "heuristic_rate", "diff_mean") if k in out}, ensure_ascii=False))


if __name__ == "__main__":
    main()
