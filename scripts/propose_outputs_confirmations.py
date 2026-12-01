# -*- coding: utf-8 -*-
"""把产物库审计中需要人工确认的问题写成 App 修复提案（幂等）。"""
from __future__ import annotations
import hashlib, json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUDIT = ROOT / "docs" / "outputs_audit_latest.json"
PROPOSALS = ROOT / "dgtf_memory" / "dsh_proposals"
POLICY_CANDIDATES = [ROOT / "configs" / "autonomy_policy.json",
                     ROOT / "dgtf_memory" / "autonomy_policy.json"]
NL = chr(10)


def _load(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _save(rec):
    PROPOSALS.mkdir(parents=True, exist_ok=True)
    p = PROPOSALS / (str(rec["id"]) + ".json")
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)


def _mk(cat, title, detail, plan_lines, severity="med"):
    h = hashlib.sha256(cat.encode("utf-8")).hexdigest()[:10]
    return {"id": "prop-audit-" + h, "ts": time.time(),
            "task": {"kind": "quality_flag", "severity": severity,
                     "title": title, "detail": detail,
                     "category_id": cat,
                     "source_run": "outputs_library_audit"},
            "plan": NL.join(plan_lines), "plan_gap": False, "session_id": "",
            "conversation_id": "", "status": "pending", "approver": "",
            "events": []}


def _metrics_for(cat, d):
    c = d.get("counts") or {}
    rs = d.get("run_status") or {}
    if cat == "quality-needs-evidence":
        return {"needs_evidence": int(c.get("needs_evidence") or 0),
                "unverified": int(c.get("unverified") or 0),
                "answer_ready_false": int(c.get("answer_ready_false") or 0)}
    if cat == "artifact-pairing":
        return {"missing_md_n": int(d.get("missing_md_n") or c.get("missing_md_n") or 0),
                "missing_pack_n": int(d.get("missing_pack_n") or c.get("missing_pack_n") or 0)}
    if cat == "duplicate-questions":
        return {"duplicate_questions": int(d.get("duplicate_questions")
                                          or c.get("duplicate_questions") or 0)}
    if cat == "run-errors":
        return {"error": int(rs.get("error") or 0),
                "interrupted": int(rs.get("interrupted") or 0)}
    return {}


def _policy_hold(cat, d):
    """SA 已做过的历史策略：指标不显著恶化则不重复打扰人工。"""
    pol = {}
    for _p in POLICY_CANDIDATES:
        pol = _load(_p, {})
        if pol:
            break
    dec = (pol.get("decisions") or {}).get(cat) or {}
    if str(dec.get("decision") or "") != "hold":
        return False, ""
    base = dec.get("baseline") or {}
    cur = _metrics_for(cat, d)
    factor = float(dec.get("max_factor") or 1.15)
    for k, b in base.items():
        if int(cur.get(k) or 0) > int(float(b) * factor):
            return False, "metric_growth:%s=%s>%s" % (k, cur.get(k), b)
    return True, str(dec.get("reason") or "SA policy hold")[:300]


def main() -> int:
    d = _load(AUDIT, {})
    if not d:
        print("no audit")
        return 1
    c = d.get("counts") or {}
    rs = d.get("run_status") or {}
    made = []
    n1, n2 = int(c.get("needs_evidence") or 0), int(c.get("unverified") or 0)
    if n1 or n2:
        made.append(_mk(
            "quality-needs-evidence",
            "产物库质量问题需人工确认：needs_evidence=%d，unverified=%d" % (n1, n2),
            "全产物库审计发现 %d 条 needs_evidence、%d 条 unverified；涉及证据门/官方源/联网策略，不能靠改题型分类掩盖。" % (n1, n2),
            ["提案（不自动改代码/阈值）：",
             "1. 复核 needs_evidence 与 unverified 的 packed 清单，按领域分组；",
             "2. 对事实题确认 web/官方源策略是否生效，必要时补 1 次 web-on 真跑验证；",
             "3. 若发现分类误判，只修确定性规则并跑 fast_gate/selftest/V2；",
             "4. 若发现证据缺口，保留 needs_evidence，不把缺陷改成 verified；",
             "5. 记录改动前后 quality、tokens、verified 率。",
             "需要人工确认：是否允许追加真跑（预算/题目范围）以及是否接受 web 成本。",
             "验证：fast_gate.py；selftest.py；run_v2_tests.py；precheck_quality.py。"],
            "high"))
    mm = int(d.get("missing_md_n") or c.get("missing_md_n") or 0)
    mp = int(d.get("missing_pack_n") or c.get("missing_pack_n") or 0)
    if mm or mp:
        made.append(_mk(
            "artifact-pairing",
            "产物配对缺口需人工确认：md 无 packed=%d，packed 无 md=%d" % (mp, mm),
            "历史产物存在 md/packed 不配对；可能是分层产物、旧格式或归档不完整。需人工确认哪些可重建、哪些只归档，不能直接删除。",
            ["提案：",
             "1. 以 docs/outputs_audit_latest.json 的配对缺口为清单；",
             "2. 区分 layer/中间产物与主产物；主产物缺 packed 时优先从 run.json/原始日志回放；",
             "3. 不删除任何历史文件；不配对项移动到 archive 需人工确认；",
             "4. 重建后跑 outputs_library_audit.py，确认配对缺口下降且无新增异常。",
             "需要人工确认：是否允许回放/重建，是否允许归档移动。"]))
    dup = int(d.get("duplicate_questions") or c.get("duplicate_questions") or 0)
    if dup:
        made.append(_mk(
            "duplicate-questions",
            "重复题目需人工确认：%d 组" % dup,
            "重复题会重复消耗 API；可能来自缓存未命中、语义缓存阈值或人工重跑。需确认是否收紧缓存/合并题目，避免误复用不同答案。",
            ["提案：",
             "1. 从 outputs_library_audit 的重复题清单抽样；",
             "2. 检查 _find_cached_pack / 语义缓存为何未命中（opts、web、题型差异）；",
             "3. 只优化确定性缓存键/去重，不降低答案质量门；",
             "4. 变更后跑缓存回归 + App selftest，确认无错题复用。",
             "需要人工确认：是否接受更激进的缓存命中策略。"]))
    ne = int(rs.get("error") or 0) + int(rs.get("interrupted") or 0)
    if ne:
        made.append(_mk(
            "run-errors",
            "异常 run 需人工确认：error=%d，interrupted=%d" % (int(rs.get("error") or 0), int(rs.get("interrupted") or 0)),
            "产物库存在 error/interrupted run；可能是服务重启、并发锁、引擎异常或超时。需确认是否重跑及是否需要修复恢复逻辑。",
            ["提案：",
             "1. 列出对应 run.json 与日志尾部；",
             "2. 区分服务重启/并发锁/引擎错误；",
             "3. 修复可确定性恢复的孤儿任务标记；",
             "4. 对需重跑的题走人工确认，不自动消耗预算。",
             "验证：runner 恢复/列表接口 + selftest。",
             "需要人工确认：是否重跑及预算上限。"],
            "high"))
    created, reopened, held = [], [], []
    for rec in made:
        _cat = str((rec.get("task") or {}).get("category_id") or "")
        _hold, _why = _policy_hold(_cat, d)
        if _hold:
            held.append({"id": rec["id"], "category": _cat, "reason": _why})
            print("policy_hold", rec["id"], _why[:120])
            continue
        p = PROPOSALS / (rec["id"] + ".json")
        if p.exists():
            # ★ 20261118：提案 id 由类别哈希生成，文件一旦是 superseded/closed，
            #   指标回升时既不会新建（同名存在）也不会被 reassess 复核（只扫
            #   pending）——人工确认通道静默失明。文件已终结就按当前证据重开。
            try:
                old = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                old = None
            status = str((old or {}).get("status") or "")
            if old is not None and status not in ("pending",
                                                  "human_confirmation_required"):
                merged = dict(old)
                merged.update(rec)
                merged["status"] = "pending"
                merged.pop("resolved_at", None)
                merged["resolution_reason"] = ""
                merged["reopened_at"] = time.time()
                merged["reopen_count"] = int(old.get("reopen_count") or 0) + 1
                merged["events"] = list(old.get("events") or [])[-8:] + [{
                    "ts": time.time(), "type": "reopened", "from": status,
                    "reason": "产物库指标回升，重新进入人工确认"}]
                _save(merged)
                reopened.append(rec["id"])
                print("reopened", rec["id"], rec["task"]["title"])
            else:
                print("exists", rec["id"])
            continue
        _save(rec)
        created.append(rec["id"])
        print("created", rec["id"], rec["task"]["title"])
    print(json.dumps({"ok": True, "created": created, "reopened": reopened,
                      "held": held,
                      "skipped": len(made) - len(created) - len(reopened) - len(held)},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
