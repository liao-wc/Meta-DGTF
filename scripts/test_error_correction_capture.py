# -*- coding: utf-8 -*-
"""判据：错误/纠正候选捕获（只产候选 + 不写答案 + 签名去重 + 变异体）。"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from dgtf_app import error_correction_capture as ecc  # noqa: E402

FAILS = []


def check(cond, label):
    if not cond:
        FAILS.append(label)


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "proposals.jsonl"
        os.environ["DGTF_PROPOSALS_PATH"] = str(p)
        try:
            r = ecc.capture("selftest", "核对判据", "读数格缺责任人",
                            "补上创建时间列作为责任人依据")
            check(bool(r.get("ok")), "capture_ok")
            rows = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()]
            check(len(rows) == 1, "one_row")
            row = rows[0]
            check(row.get("status") == "open", "status_open")
            check(row.get("source_assessment") == "error-correction", "source_tag")
            check(row.get("writes_answer") is False, "no_answer_write")
            check(row.get("writes_memory") is False, "no_memory_write")
            check(row.get("requires_signoff") is True, "signoff_required")
            check(bool(row.get("signature")), "signature_present")

            dup = ecc.capture("selftest2", "核对判据", "读数格缺责任人",
                              "补上创建时间列作为责任人依据")
            check(bool(dup.get("deduplicated")), "dedup_hit")

            # 自带变异体：缺纠正必须判红
            bad = ecc.capture("selftest", "核对判据", "读数格缺责任人", "")
            check(bad.get("ok") is False, "mutant_missing_correction")

            check(ecc.recent()["n"] == 1, "recent_count")
            check(ecc.status()["error_correction"] == 1, "status_count")
        finally:
            os.environ.pop("DGTF_PROPOSALS_PATH", None)

    server = (ROOT / "dgtf_app" / "server.py").read_text(encoding="utf-8")
    check("/api/super_agent/error_correction" in server, "status_api")
    # 既有提案表不能被本模块改写成 resolved
    real = ROOT / "dgtf_memory" / "self_improvement_proposals.jsonl"
    if real.is_file():
        check(ecc.path() == real, "fallback_to_real_path")

    if FAILS:
        print("FAIL:", ",".join(FAILS))
        return 1
    print("PASS: error_correction 只产候选/签名去重/不绕签核/变异体 全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
