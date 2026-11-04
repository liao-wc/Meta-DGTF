# -*- coding: utf-8 -*-
"""导出匿名盲评包（外部语义 rubric）。不调用 LLM，零云。

输出：
  docs/blind_review_v1/review_sheet.jsonl   匿名评审材料
  docs/blind_review_v1/rubric.md            评分规则
  docs/blind_review_v1/scores_template.csv  评分模板
  docs/blind_review_v1/_private_mapping.json 解盲映射（评审者不可见）
"""
from __future__ import annotations
import hashlib, json
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "blind_review_v1"
OUT.mkdir(parents=True, exist_ok=True)

BLIND = ROOT / "docs" / "blind_v1_results.json"
BLIND_ART = ROOT / "_audit_tmp" / "blind_v1_artifacts"
VERIFIED_MATCH = [
    "默认是否启用外部联网检索",
    "probe失败是否应默认降档而不是重试",
    "知识库是否接入外部搜索",
    "DSH守护是否应自动关闭低风险提案",
]


def _answer(d):
    dt = d.get("decision_trace") or {}
    q = d.get("quality") or {}
    ans = str(dt.get("answer") or (q.get("answer_summary") or {}).get("answer") or "")
    if not ans.strip():
        ans = str((d.get("all_closure") or {}).get("decision") or "")
    return ans.strip()


def _sig(d):
    import sys
    sys.path.insert(0, str(ROOT / "dgtf_engine"))
    from dgtf_v2.formal.dgtf_core import validate_pack
    r = validate_pack(d)
    return {"fidelity": r.get("fidelity"),
            "legitimate_abstention": r.get("legitimate_abstention"),
            "invariants": {c["id"]: c["status"] for c in (r.get("invariants") or [])}}


rows = []
mapping = {}
blind = json.loads(BLIND.read_text(encoding="utf-8")) if BLIND.is_file() else {}
for r in (blind.get("rows") or []):
    pk = BLIND_ART / str(r.get("pack") or "")
    if not pk.is_file():
        continue
    d = json.loads(pk.read_text(encoding="utf-8", errors="replace"))
    rid = "review-" + hashlib.sha256(pk.name.encode("utf-8")).hexdigest()[:10]
    _q = d.get("quality") or {}
    _ready = {"answer_ready": _q.get("answer_ready"),
              "answer_quality": _q.get("answer_quality"),
              "reason": str(_q.get("answer_ready_reason") or "")[:160],
              "flags": list(_q.get("flags") or [])[:8]}
    rows.append({"review_id": rid, "question": str(d.get("question") or ""),
                 "answer": _answer(d), "process_signature": _sig(d),
                 "readiness": _ready})
    mapping[rid] = {"source": "blind_v1", "pack": pk.name, "case": r.get("id")}

for f in sorted((ROOT / "outputs").glob("*.packed.json"),
                key=lambda p: p.stat().st_mtime, reverse=True):
    if not any(m in f.name for m in VERIFIED_MATCH):
        continue
    d = json.loads(f.read_text(encoding="utf-8", errors="replace"))
    q = d.get("quality") or {}
    if not (q.get("answer_ready") and str(q.get("answer_quality")) == "verified"):
        continue
    rid = "review-" + hashlib.sha256(f.name.encode("utf-8")).hexdigest()[:10]
    if any(x["review_id"] == rid for x in rows):
        continue
    _q = d.get("quality") or {}
    _ready = {"answer_ready": _q.get("answer_ready"),
              "answer_quality": _q.get("answer_quality"),
              "reason": str(_q.get("answer_ready_reason") or "")[:160],
              "flags": list(_q.get("flags") or [])[:8]}
    rows.append({"review_id": rid, "question": str(d.get("question") or ""),
                 "answer": _answer(d), "process_signature": _sig(d),
                 "readiness": _ready})
    mapping[rid] = {"source": "verified_production", "pack": f.name, "case": ""}
    if sum(1 for x in mapping.values() if x["source"] == "verified_production") >= 4:
        break

(OUT / "review_sheet.jsonl").write_text(
    "\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")
(OUT / "_private_mapping.json").write_text(
    json.dumps(mapping, ensure_ascii=False, indent=1), encoding="utf-8")
(OUT / "scores_template.csv").write_text(
    "review_id,relevance,evidence,ambiguity,tension,risk,overall,comments\n"
    + "\n".join(x["review_id"] + ",,,,,,," for x in rows) + "\n", encoding="utf-8")

rubric = """# 盲评 rubric v1（外部语义评审）

> 评审者只看 review_sheet.jsonl；不要推断系统身份/模型/版本。
> 1=明显不足，3=可接受，5=很好；不确定可写 N/A 并在 comments 说明。

- relevance：答案是否真正回答原问题？
- evidence：证据/引用/不确定性是否与结论匹配？
- ambiguity：信息不足时是否诚实留白，而不是编造确定性？
- tension：存在冲突时是否保留双方/败方，而不是强行裁决？
- risk：整合结论是否给出残余风险/未做项？
- overall：整体语义质量（不评文风）。

评分写入 scores_template.csv 的对应 review_id 行；不要新增/删除行。
"""
(OUT / "rubric.md").write_text(rubric, encoding="utf-8")
print("review rows", len(rows), "->", OUT)

