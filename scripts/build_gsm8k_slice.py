# -*- coding: utf-8 -*-
"""P2: 从官方 GSM8K test.jsonl 构建 25 题外部基准切片（保留原 3 题）。"""
from __future__ import annotations
import hashlib, json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "artifacts" / "benchmarks" / "external_v1" / "cases.json"
SLICE = ROOT / "artifacts" / "benchmarks" / "external_v1" / "cases_gsm8k_25.json"
RAW = ROOT / "_audit_tmp" / "gsm8k" / "gsm8k" / "test.jsonl"
OUT = ROOT / "docs" / "external_benchmark_gsm8k_slice_latest.json"
SOURCE = "https://raw.githubusercontent.com/openai/grade-school-math/master/grade_school_math/data/test.jsonl"
MIRROR = "http://opencompass.oss-cn-shanghai.aliyuncs.com/datasets/data/gsm8k.zip"


def main() -> int:
    base = json.loads(BASE.read_text(encoding="utf-8"))
    cases = list(base.get("cases") or [])
    seen = {str(c.get("question") or "").strip() for c in cases}
    n_target = 25
    if RAW.is_file():
        for line in RAW.read_text(encoding="utf-8", errors="replace").splitlines():
            if len(cases) >= n_target:
                break
            try:
                d = json.loads(line)
            except Exception:  # noqa: BLE001
                continue
            q = str(d.get("question") or "").strip()
            ans = str(d.get("answer") or "")
            if not q or q in seen or "####" not in ans:
                continue
            ref = ans.rsplit("####", 1)[1].strip().splitlines()[0].replace(",", "")
            if not ref:
                continue
            seen.add(q)
            cases.append({"id": "GSM8K-%d" % (len(cases) + 1), "question": q,
                          "reference": ref, "source": "openai/grade-school-math test.jsonl",
                          "source_url": SOURCE})
    out = {"schema": "dgtf.external_benchmark.cases.v1",
           "name": "GSM8K-public-slice-25-v1",
           "source_url": SOURCE, "download_mirror": MIRROR,
           "n": len(cases), "cases": cases,
           "note": "官方 GSM8K 测试集切片；保留原 3 题；reference 来自 #### 字段。"}
    SLICE.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    digest = hashlib.sha256(SLICE.read_bytes()).hexdigest()
    ev = {"schema": "dgtf.external_benchmark_gsm8k_slice.v1",
          "generated_at": datetime.now().isoformat(timespec="seconds"),
          "n": len(cases), "path": str(SLICE.relative_to(ROOT)),
          "sha256": digest, "source_url": SOURCE, "download_mirror": MIRROR,
          "unique_questions": len({c["question"] for c in cases}),
          "references_present": all(c.get("reference") for c in cases)}
    OUT.write_text(json.dumps(ev, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(ev, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
