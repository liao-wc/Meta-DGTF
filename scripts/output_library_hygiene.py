# -*- coding: utf-8 -*-
"""P3 数据与审计卫生报告：只读盘点 + 可逆建议，不删除/不改写历史产物。"""
from __future__ import annotations
import argparse, json, re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
DOCS = ROOT / "docs"
REPORT = DOCS / "output_library_hygiene_latest.json"


def _norm_q(q):
    return re.sub(r"\s+", "", str(q or "")).lower()


def _size_dir(p: Path) -> int:
    try:
        return sum(x.stat().st_size for x in p.rglob("*") if x.is_file())
    except Exception:  # noqa: BLE001
        return 0


def _load_json(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def _review_summary(p: Path):
    d = _load_json(p)
    return {"schema": d.get("schema"), "total": d.get("total"),
            "categories": d.get("categories"), "decisions": d.get("decisions")} if d else {}


def build(limit: int = 80) -> dict:
    packs = sorted(OUT.glob("*.packed.json"))
    mds = sorted(OUT.glob("*.md"))
    pack_names = {p.name[:-len(".packed.json")] for p in packs}
    md_names = {p.name[:-3] for p in mds}
    missing_md = sorted(pack_names - md_names)
    missing_pack = sorted(md_names - pack_names)
    dup = defaultdict(list)
    reasons = Counter()
    qmap = {}
    for p in packs:
        try:
            d = json.loads(p.read_text(encoding="utf-8", errors="replace"))
        except Exception:  # noqa: BLE001
            continue
        qn = _norm_q(d.get("question") or "")
        if qn:
            dup[qn].append(p.name)
            qmap[p.name] = str(d.get("question") or "")
        q = d.get("quality") or {}
        if q.get("answer_ready") is False:
            r = str(q.get("answer_ready_reason") or "").strip()
            reasons[(r[:120] or "(无原因)")] += 1
    dup_groups = []
    extra = 0
    for qn, names in dup.items():
        if len(names) <= 1:
            continue
        ordered = sorted(names, key=lambda n: (OUT / n).stat().st_mtime, reverse=True)
        extra += len(ordered) - 1
        dup_groups.append({"question": qmap.get(ordered[0], ""),
                           "n": len(ordered), "canonical": ordered[0],
                           "duplicates": ordered[1:limit]})
    dup_groups.sort(key=lambda x: x["n"], reverse=True)
    ann = {}
    ap = DOCS / "human_signoff_historical_annotations.json"
    if ap.is_file():
        try:
            ann = json.loads(ap.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            ann = {}
    out = {
        "schema": "dgtf.data_hygiene.v1",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "note": "只读盘点；不删除、不改写历史产物/已签记录。建议动作需人工确认。",
        "outputs": {
            "packed": len(packs), "md": len(mds),
            "pack_only_n": len(missing_md),
            "md_only_n": len(missing_pack),
            "pack_only_sample": missing_md[:limit],
            "md_only_sample": missing_pack[:limit],
            "duplicate_groups_n": len(dup_groups),
            "duplicate_extra_files_n": extra,
            "duplicate_groups_sample": dup_groups[:limit],
            "answer_ready_false_n": sum(reasons.values()),
            "answer_ready_false_reasons": [{"reason": k, "n": v} for k, v in reasons.most_common(20)],
            "classification": {
                "pack_only": "保留 packed；不伪造 md；库中可只读结构化浏览",
                "md_only": "legacy 只读；不补造 packed，不当作新结论",
                "duplicates": "保留全部；报告给出 canonical（最新 mtime），不做破坏性删除",
                "answer_ready_false": "按原因保留；不得把 unverified 改成 verified",
            },
        },
        "signed": {
            "historical_annotations_n": len(ann.get("records") or []),
            "immutable": True,
            "note": "历史签署记录只读注解；不改签名/账本。",
        },
        "audit_tmp": {"bytes": _size_dir(ROOT / "_audit_tmp")},
        "duplicate_archive": _load_json(DOCS / "output_duplicates_archive_latest.json"),
        "test_fixture_restore": _review_summary(DOCS / "test_fixture_restore_latest.json"),
        "answer_ready_false_review": _review_summary(DOCS / "answer_ready_false_review_latest.json"),
        "answer_ready_false_decisions": _review_summary(DOCS / "answer_ready_false_decisions_latest.json"),
        "abnormal_run_review": _review_summary(DOCS / "abnormal_run_review_latest.json"),
        "output_scheduler_decision": _load_json(DOCS / "output_scheduler_decision_latest.json"),
        "release_admission_decision": _load_json(DOCS / "release_admission_decision_latest.json"),
        "decisions": {
            "pack_only": "A_keep_readonly_structured",
            "md_only": "A_keep_legacy",
            "duplicates": "B_archive_old_duplicates_except_test_fixtures",
            "test_fixtures": "restored_from_archive_for_gate_only",
            "answer_ready_false": "reviewed_by_reason",
            "abnormal_runs": "reviewed_by_log",
        },
        "recommendations": [
            "pack-only / md-only 只做分类，不相互伪造",
            "重复题按 canonical 展示，原文件保留",
            "answer_ready=false 保留真实状态，禁止批量翻真",
            "历史签署记录只加注解，不改签名",
            "_audit_tmp 只清可重建的旧包/缓存，保留证据文件",
        ],
    }
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=80)
    a = ap.parse_args()
    o = build(a.limit)
    print(json.dumps({"ok": True, "report": str(REPORT),
                      "packed": o["outputs"]["packed"], "md": o["outputs"]["md"],
                      "pack_only": o["outputs"]["pack_only_n"],
                      "md_only": o["outputs"]["md_only_n"],
                      "dup_groups": o["outputs"]["duplicate_groups_n"],
                      "annotations": o["signed"]["historical_annotations_n"]},
                     ensure_ascii=False))
