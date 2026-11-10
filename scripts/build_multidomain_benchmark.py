# -*- coding: utf-8 -*-
"""多领域多场景基准：C-Eval（中文）+ MMLU（英文）+ GSM8K（数学）覆盖面。"""
from __future__ import annotations
import csv, hashlib, json
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CE = ROOT / "_audit_tmp" / "ceval" / "ceval" / "formal_ceval" / "dev"
MM = ROOT / "_audit_tmp" / "mmlu" / "mmlu" / "dev"
OUT = ROOT / "artifacts" / "benchmarks" / "external_v1" / "cases_multidomain_v1.json"
DOC = ROOT / "docs" / "multidomain_benchmark_latest.json"

CE_SUBJECTS = [
    ("advanced_mathematics", "math", "complex"),
    ("college_physics", "natural_science", "complex"),
    ("clinical_medicine", "medicine_health", "complex"),
    ("law", "law_policy", "complex"),
    ("college_economics", "economics_finance", "complex"),
    ("chinese_language_and_literature", "language_literature", "complex"),
    ("modern_chinese_history", "history_archaeology", "medium"),
    ("college_programming", "computing_ai", "complex"),
    ("business_administration", "business_management", "complex"),
    ("high_school_geography", "geography_climate", "simple"),
    ("art_studies", "arts_culture", "simple"),
    ("civil_servant", "law_policy", "medium"),
]
MM_SUBJECTS = [
    ("astronomy", "natural_science", "medium"),
    ("anatomy", "medicine_health", "medium"),
    ("business_ethics", "philosophy_ethics", "complex"),
    ("college_computer_science", "computing_ai", "complex"),
    ("high_school_us_history", "history_archaeology", "medium"),
    ("high_school_macroeconomics", "economics_finance", "medium"),
    ("high_school_psychology", "social_psychology", "simple"),
    ("moral_disputes", "philosophy_ethics", "medium"),
    ("prehistory", "history_archaeology", "medium"),
    ("management", "business_management", "medium"),
    ("high_school_biology", "natural_science", "simple"),
    ("college_physics", "natural_science", "complex"),
]
CE_URL = "https://github.com/SJTU-LIT/ceval"
MM_URL = "https://github.com/hendrycks/test"


def _read_ce(path: Path):
    with path.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            opts = [str(r.get(k) or "").strip() for k in ("A", "B", "C", "D")]
            ref = str(r.get("answer") or "").strip()
            if not r.get("question") or ref not in ("A", "B", "C", "D"):
                continue
            yield {"question": str(r["question"]), "options": opts, "answer": ref,
                   "explanation": str(r.get("explanation") or "")[:800]}


def _read_mm(path: Path):
    with path.open(encoding="utf-8", newline="") as f:
        for r in csv.reader(f):
            if len(r) < 6:
                continue
            q, a, b, c, d, ref = r[:6]
            ref = str(ref).strip().upper()
            if not q or ref not in ("A", "B", "C", "D"):
                continue
            yield {"question": q, "options": [a, b, c, d], "answer": ref,
                   "explanation": ""}


def main() -> int:
    cases = []
    for subj, domain, complexity in CE_SUBJECTS:
        f = CE / (subj + "_dev.csv")
        if not f.is_file():
            continue
        for row in list(_read_ce(f))[:2]:
            cases.append({"id": "CEVAL-%02d" % (len(cases) + 1), "language": "zh",
                          "domain": domain, "complexity": complexity,
                          "scenario": "factual_qa", "subject": subj,
                          "question": row["question"], "options": row["options"],
                          "reference": row["answer"],
                          "reference_text": row["options"][ord(row["answer"]) - 65],
                          "source": "C-Eval dev", "source_url": CE_URL})
    for subj, domain, complexity in MM_SUBJECTS:
        f = MM / (subj + "_dev.csv")
        if not f.is_file():
            continue
        for row in list(_read_mm(f))[:2]:
            cases.append({"id": "MMLU-%02d" % (len(cases) + 1), "language": "en",
                          "domain": domain, "complexity": complexity,
                          "scenario": "factual_qa", "subject": subj,
                          "question": row["question"], "options": row["options"],
                          "reference": row["answer"],
                          "reference_text": row["options"][ord(row["answer"]) - 65],
                          "source": "MMLU dev", "source_url": MM_URL})
    out = {"schema": "dgtf.external_benchmark.cases.v1",
           "name": "MultiDomain-CEval-MMLU-v1",
           "source_urls": [CE_URL, MM_URL],
           "n": len(cases), "cases": cases,
           "note": "多领域多语言选择题切片；reference 为官方选项字母，附 reference_text。"}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    dom = Counter(c["domain"] for c in cases)
    cplx = Counter(c["complexity"] for c in cases)
    lang = Counter(c["language"] for c in cases)
    ev = {"schema": "dgtf.multidomain_benchmark.v1",
          "generated_at": datetime.now().isoformat(timespec="seconds"),
          "n": len(cases), "domains": dict(dom), "complexity": dict(cplx),
          "languages": dict(lang), "subjects": len({c["subject"] for c in cases}),
          "simple": cplx.get("simple", 0), "complex": cplx.get("complex", 0),
          "path": str(OUT.relative_to(ROOT)),
          "sha256": hashlib.sha256(OUT.read_bytes()).hexdigest(),
          "source_urls": [CE_URL, MM_URL],
          "coverage_note": "C-Eval/MMLU 选择题覆盖多领域；复杂开放场景另由 scenario suite 覆盖。"}
    DOC.write_text(json.dumps(ev, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(ev, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
