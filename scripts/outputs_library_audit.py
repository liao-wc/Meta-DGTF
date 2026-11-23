# -*- coding: utf-8 -*-
"""全产物库分析：扫描 outputs/ 下所有 packed / md / run.json。

用法：
  python scripts/outputs_library_audit.py
  python scripts/outputs_library_audit.py --json-out docs/outputs_audit_latest.json
  python scripts/outputs_library_audit.py --since 2026-11-01 --limit 200
"""
from __future__ import annotations
import argparse, datetime, json, re, sys, time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
_REPORT_DIR = ROOT / "docs" / "reports"


def _norm_q(q: str) -> str:
    return re.sub(r"\s+", "", str(q or "")).lower()


def _parse_since(value: str):
    s = str(value or "").strip()
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%Y%m%d"):
        try:
            return datetime.datetime.strptime(s, fmt).timestamp()
        except ValueError:
            continue
    raise SystemExit("--since 需为 YYYY-MM-DD 或 YYYYMMDD")


def _mtime(fp: Path) -> float:
    try:
        return fp.stat().st_mtime
    except OSError:
        return 0.0


_NAME_TS_RE = re.compile(r"^(?:run_|patrol_)?(20\d{6})(?:_(\d{6}))?")


def _name_ts(fp: Path) -> float:
    """从产物文件名解析生成时间（YYYYMMDD[_HHMMSS]），解析失败返回 0。"""
    m = _NAME_TS_RE.match(fp.name)
    if not m:
        return 0.0
    try:
        return datetime.datetime.strptime(
            m.group(1) + (m.group(2) or "000000"), "%Y%m%d%H%M%S").timestamp()
    except ValueError:
        return 0.0


def _file_ts(fp: Path) -> float:
    """产物生成时间：优先文件名内嵌时间戳，回退 mtime（mtime 可能被批量重写）。"""
    return _name_ts(fp) or _mtime(fp)


def _ts_basis(fp: Path) -> str:
    """产物时间判据：name=文件名内嵌时间；mtime=文件修改时间（可能被批量重写）。"""
    if _name_ts(fp):
        return "name"
    return "mtime" if _mtime(fp) else "unknown"


def _year(ts: float) -> str:
    return datetime.datetime.fromtimestamp(ts).strftime("%Y") if ts else "unknown"


def _iso(ts: float) -> str:
    return datetime.datetime.fromtimestamp(ts).isoformat(timespec="seconds") if ts else ""


def _origin(fp: Path) -> str:
    try:
        rel = fp.parent.relative_to(OUT).as_posix()
    except ValueError:
        return "outside"
    return "root" if rel in ("", ".") else rel


def _stem(fp: Path) -> str:
    name = fp.name
    for suffix in (".packed.json", ".run.json", ".md"):
        if name.endswith(suffix):
            return name[:-len(suffix)]
    return fp.stem


def _short(v, limit: int = 60) -> str:
    """把 engine/mode 等字段收敛成短字符串，避免把整段配置写进分层键。"""
    if isinstance(v, dict):
        for k in ("name", "id", "mode", "version", "engine"):
            if v.get(k):
                return str(v[k])[:limit]
        return ""
    if isinstance(v, list):
        return ",".join(str(x) for x in v[:3])[:limit]
    return str(v or "").strip()[:limit]


def _source_of(fp: Path, run_meta: dict) -> str:
    """产物来源：优先同名 run.json 的 engine/mode，其次按命名前缀分类。"""
    meta = run_meta.get(_stem(fp)) or {}
    engine = _short(meta.get("engine"), 40)
    if engine:
        mode = _short(meta.get("mode"), 24)
        return "run:" + engine + (("/" + mode) if mode else "")
    if fp.name.startswith("patrol_"):
        return "patrol"
    if fp.name.startswith("run_"):
        return "run_task"
    if _name_ts(fp):
        return "direct"
    return "other"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default="")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--since", default="",
                    help="只统计 mtime 在该日期（含）之后的产物；年份/来源按文件名内嵌时间或 mtime 归因，YYYY-MM-DD")
    ap.add_argument("--limit", type=int, default=20,
                    help="每个缺口原因最多保留的样本数；0=不限")
    args = ap.parse_args()
    since = _parse_since(args.since)
    limit = max(0, int(args.limit))
    packs = sorted(OUT.glob("*.packed.json"))
    mds = sorted(OUT.glob("*.md"))
    runs = sorted(OUT.glob("*.run.json"))
    all_runs = list(runs)
    all_pack_names = {p.name[:-len(".packed.json")] for p in packs}
    all_md_names = {p.name[:-3] for p in mds}
    # 全库最早 packed：用于判断 md 是否早于 packed 机制，必须在 --since 过滤前取
    first_pack_ts = min((t for t in (_file_ts(p) for p in packs) if t), default=0.0)
    if since is not None:
        packs = [p for p in packs if _mtime(p) >= since]
        mds = [p for p in mds if _mtime(p) >= since]
        runs = [p for p in runs if _mtime(p) >= since]
    # 同名 run.json 元数据：来源/引擎归因用全库，避免 --since 把早于窗口的
    # run.json 滤掉后，窗口内产物被误判成 direct/run_task（历史误判）。
    # 但 run_status 仍只统计窗口内 run，保持 --since 的窗口语义。
    all_run_meta = {}
    for fp in all_runs:
        try:
            d = json.loads(fp.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            continue
        all_run_meta[_stem(fp)] = {
            "engine": _short(d.get("engine")),
            "mode": _short(d.get("mode"), 24),
            "status": str(d.get("status") or "?"),
        }
    window_run_stems = {_stem(p) for p in runs}
    run_meta = {k: v for k, v in all_run_meta.items() if k in window_run_stems}
    issues = []
    warnings = []
    stats = Counter()
    qualities = Counter()
    flags = Counter()
    stops = Counter()
    routes = Counter()
    questions = defaultdict(list)
    pack_meta = {}
    md_meta = {p.name: {"mtime": _mtime(p), "file_ts": _file_ts(p),
                        "source": _source_of(p, all_run_meta)} for p in mds}
    verified = needs = unverified = ready_false = 0
    missing_quality = 0
    tokens = []
    stale = 0
    now = time.time()
    # answer_ready=false 缺口分层：年份/来源/原因/flags + 受 --limit 限制的样本。
    # 该口径只读 quality 字段，不改写任何产物。
    ready_false_by_year = Counter()
    ready_false_by_source = Counter()
    ready_false_reasons = Counter()
    ready_false_flags = Counter()
    ready_false_samples = []
    for fp in packs:
        stats["packed"] += 1
        mt = _mtime(fp)
        try:
            d = json.loads(fp.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            issues.append("packed JSON 损坏：" + fp.name)
            pack_meta[fp.name] = {"mtime": mt, "file_ts": _file_ts(fp),
                                  "source": _source_of(fp, all_run_meta),
                                  "engine": "", "ready": None}
            continue
        q = d.get("quality") or {}
        pack_meta[fp.name] = {"mtime": mt,
                              "file_ts": _file_ts(fp),
                              "source": _source_of(fp, all_run_meta),
                              "engine": str(d.get("engine_version") or ""),
                              "ready": q.get("answer_ready")}
        meta = pack_meta[fp.name]
        aq = str(q.get("answer_quality") or "")
        qualities[aq or "(missing)"] += 1
        if not q:
            missing_quality += 1
        if aq == "verified":
            verified += 1
        elif aq == "needs_evidence":
            needs += 1
        elif aq:
            unverified += 1
        q_flags = [str(f) for f in (q.get("flags") or [])]
        if q.get("answer_ready") is False:
            ready_false += 1
            reason = (str(q.get("answer_ready_reason") or "").strip()[:120]
                      or "(无原因)")
            ready_false_by_year[_year(meta["file_ts"])] += 1
            ready_false_by_source[meta["source"]] += 1
            ready_false_reasons[reason] += 1
            for f in q_flags:
                ready_false_flags[f] += 1
            if not limit or len(ready_false_samples) < limit:
                ready_false_samples.append({
                    "file": fp.name, "year": _year(meta["file_ts"]),
                    "source": meta["source"],
                    "engine": meta["engine"] or "unknown",
                    "quality": aq or "(missing)", "reason": reason,
                    "flags": q_flags[:8],
                    "file_ts_basis": _ts_basis(fp),
                })
        for f in q_flags:
            flags[f] += 1
        st = str((q.get("stop") or {}).get("primary") or d.get("stop") or "")
        if st:
            stops[st[:40]] += 1
        r = d.get("route")
        if isinstance(r, list):
            routes[",".join(str(x) for x in r)] += 1
        try:
            tokens.append(float(d.get("llm_tokens") or 0))
        except Exception:
            pass
        qn = _norm_q(d.get("question") or "")
        if qn:
            questions[qn].append(fp.name)
        try:
            if now - fp.stat().st_mtime > 30 * 86400:
                stale += 1
        except OSError:
            pass
    # md 配对
    pack_names = {p.name[:-len(".packed.json")] for p in packs}
    md_names = {p.name[:-3] for p in mds}
    # 配对按全库名字判断，--since 只限定要统计的缺口，避免窗口边界误判
    missing_md = sorted(pack_names - all_md_names)
    missing_pack = sorted(md_names - all_pack_names)
    if missing_md:
        warnings.append("packed 无 md：%d 条" % len(missing_md))
    if missing_pack:
        warnings.append("md 无 packed：%d 条" % len(missing_pack))
    # 缺口分层：年份/来源/引擎/配对状态 + 可复核样本；只读，不改产物
    by_year = {"packed": Counter(), "md": Counter(), "run": Counter()}
    by_origin = {"packed": Counter(), "md": Counter(), "run": Counter()}
    by_source = {"packed": Counter(), "md": Counter(), "run": Counter()}
    by_engine = Counter()
    by_pairing = {
        "both": len(pack_names & all_md_names),
        "md_only": len(missing_pack),
        "packed_only": len(missing_md),
    }
    gap_reasons = Counter()
    gap_by_year = defaultdict(Counter)
    gap_by_source = defaultdict(Counter)
    gap_samples = defaultdict(list)

    def _add_gap(reason, kind, name, fts, mts, source, extra=None, basis=""):
        gap_reasons[reason] += 1
        gap_by_year[reason][_year(fts)] += 1
        gap_by_source[reason][source] += 1
        bucket = gap_samples[reason]
        if limit and len(bucket) >= limit:
            return
        row = {"file": name, "kind": kind, "reason": reason,
               "year": _year(fts), "source": source,
               "file_ts": _iso(fts), "mtime": _iso(mts),
               "file_ts_basis": basis}
        if extra:
            row.update(extra)
        bucket.append(row)

    for fp in packs:
        meta = pack_meta.get(fp.name, {})
        by_year["packed"][_year(meta.get("file_ts") or _file_ts(fp))] += 1
        by_origin["packed"][_origin(fp)] += 1
        by_source["packed"][meta.get("source") or _source_of(fp, all_run_meta)] += 1
        eng = (meta.get("engine")
               or str((all_run_meta.get(_stem(fp)) or {}).get("engine") or "")
               or "unknown")
        by_engine[eng] += 1
    for fp in mds:
        meta = md_meta.get(fp.name, {})
        by_year["md"][_year(meta.get("file_ts") or _file_ts(fp))] += 1
        by_origin["md"][_origin(fp)] += 1
        by_source["md"][meta.get("source") or _source_of(fp, all_run_meta)] += 1
    for fp in runs:
        by_year["run"][_year(_file_ts(fp))] += 1
        by_origin["run"][_origin(fp)] += 1
        by_source["run"][_source_of(fp, all_run_meta)] += 1

    for name in missing_pack:
        meta = md_meta.get(name + ".md", {})
        fts = meta.get("file_ts") or 0.0
        mts = meta.get("mtime") or 0.0
        if (OUT / (name + ".run.json")).is_file():
            reason = "run_without_packed"
        elif first_pack_ts and fts and fts < first_pack_ts:
            reason = "legacy_before_packed"
        else:
            reason = "packed_missing_current"
        _add_gap(reason, "md_only", name + ".md", fts, mts,
                 meta.get("source") or "unknown",
                 basis=_ts_basis(OUT / (name + ".md")))

    for name in missing_md:
        meta = pack_meta.get(name + ".packed.json", {})
        reason = "answer_not_ready" if meta.get("ready") is False else "md_missing"
        _add_gap(reason, "packed_only", name + ".packed.json",
                 meta.get("file_ts") or 0.0, meta.get("mtime") or 0.0,
                 meta.get("source") or "unknown",
                 {"engine": meta.get("engine") or "unknown"},
                 basis=_ts_basis(OUT / (name + ".packed.json")))
    # run.json 状态
    run_status = Counter()
    for meta in run_meta.values():
        run_status[str(meta.get("status") or "?")] += 1
    bad_runs = [k for k in run_status if k in ("error", "interrupted", "failed")]
    if bad_runs:
        warnings.append("异常 run 状态：" + ", ".join("%s=%d" % (k, run_status[k]) for k in bad_runs))
    # 重复题
    dups = {k: v for k, v in questions.items() if len(v) > 1}
    if dups:
        warnings.append("重复题目：%d 组" % len(dups))
    if needs:
        warnings.append("needs_evidence：%d" % needs)
    if ready_false:
        warnings.append("answer_ready=false：%d" % ready_false)
    if missing_quality:
        issues.append("缺少 quality 段：%d" % missing_quality)
    # 质量分布
    if qualities:
        top_q = qualities.most_common(5)
    else:
        top_q = []
    # 建议
    recs = []
    if needs:
        recs.append("优先复核 needs_evidence：按官方源/联网策略补证，不要只改分类")
    if ready_false_reasons.get("(无原因)"):
        recs.append("answer_ready=false 中 %d 条缺 answer_ready_reason，先补原因再决定是否重跑"
                    % ready_false_reasons["(无原因)"])
    if dups:
        recs.append("重复题可走缓存/语义去重，减少无效真跑")
    if missing_md:
        recs.append("为 packed 生成/恢复对应 md，保证产物可读")
    if missing_pack:
        recs.append("md 无 packed 按原因分层：legacy 标历史豁免，packed_missing_current 才补包")
    if bad_runs:
        recs.append("排查异常 run 日志与中断原因，避免重复失败")
    if stale:
        recs.append("30 天以上旧产物可归档，不要删除")
    if not recs:
        recs.append("产物库结构正常，继续积累")
    out = {"ok": not issues, "generated_at": time.time(),
           "counts": {"packed": len(packs), "md": len(mds), "run_json": len(runs),
                      "verified": verified, "needs_evidence": needs,
                      "unverified": unverified, "answer_ready_false": ready_false,
                      "missing_quality": missing_quality, "stale_30d": stale},
           "qualities": dict(qualities), "top_flags": flags.most_common(20),
           "top_stops": stops.most_common(15), "routes": dict(routes),
           "run_status": dict(run_status),
           "duplicate_questions": len(dups),
           "missing_md_n": len(missing_md), "missing_pack_n": len(missing_pack),
           "filters": {"since": args.since, "limit": limit,
                       "first_pack_ts": _iso(first_pack_ts),
                       "window": {"packed": len(packs), "md": len(mds),
                                  "run": len(runs)}},
           "strata": {
               "by_year": {k: dict(sorted(v.items())) for k, v in by_year.items()},
               "by_origin": {k: dict(sorted(v.items())) for k, v in by_origin.items()},
               "by_source": {k: dict(sorted(v.items())) for k, v in by_source.items()},
               "by_engine": dict(by_engine.most_common(20)),
               "by_pairing": by_pairing,
               "gap_reasons": dict(gap_reasons.most_common(20)),
               "gap_by_year": {k: dict(sorted(v.items()))
                               for k, v in gap_by_year.items()},
               "gap_by_source": {k: dict(sorted(v.items()))
                                 for k, v in gap_by_source.items()},
               "answer_ready_false_by_year": dict(sorted(ready_false_by_year.items())),
               "answer_ready_false_by_source": dict(sorted(ready_false_by_source.items())),
               "answer_ready_false_reasons": dict(ready_false_reasons.most_common(20)),
               "answer_ready_false_flags": dict(ready_false_flags.most_common(20)),
           },
           "answer_ready_false_samples": ready_false_samples,
           "gap_samples": {k: v for k, v in gap_samples.items()},
           "issues": issues, "warnings": warnings, "recommendations": recs}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    if args.json_out:
        op = ROOT / args.json_out
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print("JSON_OUT", op)
    if args.strict and issues:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
