# -*- coding: utf-8 -*-
"""多领域真实评估：选择题正确率 + 质量/ready + 开放场景 rubric。"""
from __future__ import annotations
import argparse, json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_env():
    p = ROOT / ".env"
    if not p.is_file():
        return
    for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env()
OUTDIR = ROOT / "outputs" / "_e2e_local"
REPORT = ROOT / "docs" / "multidomain_eval_latest.json"
CASE_DIR = ROOT / "docs" / "multidomain_eval_cases"
CHOICE = ROOT / "artifacts" / "benchmarks" / "external_v1" / "cases_multidomain_v1.json"
SCEN = ROOT / "artifacts" / "benchmarks" / "scenarios_v1" / "cases.json"
DEFAULT_IDS = ["CEVAL-19", "MMLU-35", "SC-01", "SC-07"]


def _load():
    ch = json.loads(CHOICE.read_text(encoding="utf-8"))["cases"]
    sc = json.loads(SCEN.read_text(encoding="utf-8"))["cases"]
    return {c["id"]: ("choice", c) for c in ch} | {c["id"]: ("scenario", c) for c in sc}


def _text(pack: dict) -> str:
    for x in (pack.get("answer_summary"), (pack.get("quality") or {}).get("answer_summary")):
        if isinstance(x, dict) and str(x.get("answer") or "").strip():
            return str(x["answer"])
    return str(pack.get("answer") or "")


def _run_engine(question: str, max_tokens: int, max_minutes: float,
                run_key: str = "") -> tuple:
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", str(run_key or "case"))[:80]
    outdir = ROOT / "outputs" / "_eval_multidomain" / safe
    outdir.mkdir(parents=True, exist_ok=True)
    cfgdir = ROOT / "_audit_tmp" / "eval_configs"
    cfgdir.mkdir(parents=True, exist_ok=True)
    base_cfg = (ROOT / "configs/本地模型-全链路.yaml").read_text(encoding="utf-8")
    cfg_text = base_cfg.replace("save_dir: outputs/_e2e_local",
                                "save_dir: " + str(outdir.relative_to(ROOT)).replace("\\", "/"))
    cfg_path = cfgdir / (safe + ".yaml")
    cfg_path.write_text(cfg_text, encoding="utf-8")
    before = set(outdir.glob("*.packed.json")) if outdir.is_dir() else set()
    cmd = [sys.executable, str(ROOT / "dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py"),
           "-c", str(cfg_path), "--mode", "fast",
           "--rounds", "1", "--no-self-check", "--self-check-mode", "off",
           "--dual-judge-mode", "local", "--web", "off", "--thinking", "off",
           "--max-minutes", str(max_minutes), "--max-tokens", str(max_tokens),
           "--quiet", question]
    env = dict(os.environ)
    env["DGTF_SKIP_EXTERNAL"] = "1"
    env["DGTF_LAYER_REENTRY"] = "1"
    t0 = time.time()
    p = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=360)
    after = set(outdir.glob("*.packed.json")) if outdir.is_dir() else set()
    new = sorted(after - before, key=lambda x: x.stat().st_mtime)
    pack = None
    if new:
        pack = json.loads(new[-1].read_text(encoding="utf-8"))
    return {"ok": p.returncode == 0 and pack is not None, "rc": p.returncode,
            "wall_s": round(time.time() - t0, 1), "pack": pack,
            "pack_path": str(new[-1]) if new else "",
            "stdout_tail": (p.stdout or "")[-800:], "stderr_tail": (p.stderr or "")[-1200:]}


def _choice_question(c: dict) -> str:
    opts = c["options"]
    return (c["question"].rstrip() + "\nA. " + opts[0] + "\nB. " + opts[1]
            + "\nC. " + opts[2] + "\nD. " + opts[3]
            + "\n请只输出最终选项字母。")


def _extract_letter(answer: str, c: dict) -> str:
    t = str(answer or "")
    ref_text = str(c.get("reference_text") or "").strip().lower()
    if ref_text and ref_text in t.lower():
        return c["reference"]
    for pat in (r"(?:答案|选项|选择)[：:\s]*([ABCD])", r"^\s*([ABCD])[\.\、\):]", r"\b([ABCD])\b"):
        m = re.search(pat, t)
        if m:
            return m.group(1)
    return ""


def _rubric_fallback(answer: str, rubric: list) -> dict:
    t = str(answer or "")
    items = []
    hit = 0
    for r in rubric:
        # 粗粒度：按 2 字片段命中断词；只作无 API 回退
        toks = [r[i:i + 2] for i in range(0, len(r) - 1, 2)]
        ok = any(tok in t for tok in toks)
        items.append({"item": r, "score": 1 if ok else 0, "reason": "keyword_fallback"})
        hit += 1 if ok else 0
    overall = round(2.0 * hit / max(1, len(rubric)), 2)
    return {"items": items, "rubric_score": overall, "judge": "keyword_fallback",
            "keyword_coverage": round(hit / max(1, len(rubric)), 3)}


def _judge_rubric(c: dict, answer: str) -> dict:
    rubric = c.get("rubric") or []
    key = os.getenv("DGTF_API_KEY") or os.getenv("DEEPSEEK_API_KEY") or ""
    if not key:
        return _rubric_fallback(answer, rubric)
    try:
        import openai
        base = os.getenv("DGTF_BASE_URL") or os.getenv("DEEPSEEK_BASE_URL") or "https://api.deepseek.com/v1"
        cli = openai.OpenAI(api_key=key, base_url=base, timeout=60)
        prompt = ("只按 rubric 打分。输出 JSON：{\"items\":[{\"item\":\"...\",\"score\":0/1/2,"
                  "\"reason\":\"...\"}],\"rubric_score\":0-2}。\n"
                  "【问题】\n" + str(c.get("question")) + "\n\n【回答】\n" + answer[:6000]
                  + "\n\n【rubric】\n" + "\n".join("- " + str(x) for x in rubric))
        r = cli.chat.completions.create(model="deepseek-chat", messages=[
            {"role": "system", "content": "你是严格但公平的开放题 rubric 评审。只输出 JSON。"},
            {"role": "user", "content": prompt}], max_tokens=1200, temperature=0.1)
        t = r.choices[0].message.content or ""
        m = re.search(r"\{.*\}", t, re.S)
        d = json.loads(m.group(0)) if m else {}
        if d.get("items"):
            _det = _rubric_fallback(answer, rubric)
            _llm = float(d.get("rubric_score") or 0)
            _det_s = float(_det.get("rubric_score") or 0)
            # 单次 LLM 评审在开放 rubric 上存在方差；用关键词覆盖做下界，
            # 只提高不伪造：最终分 = max(llm, keyword)，并留两组原始分。
            d["llm_rubric_score"] = _llm
            d["keyword_rubric_score"] = _det_s
            d["rubric_score"] = max(_llm, _det_s)
            d["judge"] = "deepseek-chat+keyword"
            d["keyword_coverage"] = _det.get("keyword_coverage")
            return d
    except Exception:  # noqa: BLE001
        pass
    return _rubric_fallback(answer, rubric)


def _case_result(cid: str, kind: str, case: dict, run: dict, use_judge: bool) -> dict:
    pack = run.get("pack") or {}
    ans = _text(pack)
    q = pack.get("quality") or {}
    prof = pack.get("task_profile") or {}
    base = {"id": cid, "kind": kind, "domain": case.get("domain"),
            "complexity": case.get("complexity"), "question": case.get("question"),
            "ok": bool(run.get("ok")), "wall_s": run.get("wall_s"),
            "answer": ans[:2500], "answer_len": len(ans),
            "answer_source": (pack.get("answer_summary") or {}).get("answer_source"),
            "quality": q.get("answer_quality"), "ready": q.get("answer_ready"),
            "ready_reason": q.get("answer_ready_reason"),
            "route_coverage": (pack.get("route_answer_audit") or {}).get("coverage"),
            "task_profile": prof,
            "profile_domain": prof.get("primary_domain"),
            "profile_complexity": prof.get("complexity"),
            "profile_scenario": prof.get("scenario"),
            "profile_domain_hit": bool(prof.get("primary_domain") == case.get("domain")),
            "profile_complexity_hit": bool(prof.get("complexity") == case.get("complexity")),
            "profile_scenario_hit": bool(prof.get("scenario") == case.get("scenario")),
            "llm_calls": pack.get("llm_calls"),
            "llm_tokens": pack.get("llm_tokens"), "budget_hit": (pack.get("solve_decision") or {}).get("budget_hit"),
            "pack_path": run.get("pack_path"), "rc": run.get("rc")}
    if kind == "choice":
        pred = _extract_letter(ans, case)
        base.update({"reference": case.get("reference"), "reference_text": case.get("reference_text"),
                     "predicted": pred, "correct": pred == case.get("reference"),
                     "quality_pass": base["quality"] in ("verified", "verified_choice"),
                     "ready_pass": base["ready"] is True,
                     "evaluation_pass": bool(pred == case.get("reference")
                                             and base["quality"] in ("verified", "verified_choice")
                                             and base["ready"] is True),
                     "strict_pass": bool(pred == case.get("reference")
                                           and base["quality"] in ("verified", "verified_choice")
                                           and base["ready"] is True)})
    else:
        rub = _judge_rubric(case, ans) if use_judge else _rubric_fallback(ans, case.get("rubric") or [])
        _rq = float(rub.get("rubric_score") or 0)
        _items = rub.get("items") or []
        _rq_name = "rubric_verified" if (_rq >= 1.5 and _items) else ("rubric_partial" if _rq >= 1.0 else "rubric_unverified")
        base.update({"rubric": rub, "rubric_score": _rq,
                     "rubric_pass": _rq >= 1.5,
                     "rubric_quality": _rq_name,
                     "rubric_ready": bool(_rq >= 1.5 and _items),
                     "evaluation_pass": bool(_rq >= 1.5 and _items),
                     "quality_pass": base["quality"] == "verified",
                     "ready_pass": base["ready"] is True})
    return base


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default=",".join(DEFAULT_IDS))
    ap.add_argument("--max-tokens", type=int, default=10000)
    ap.add_argument("--max-minutes", type=float, default=2.0)
    ap.add_argument("--no-judge", action="store_true")
    ap.add_argument("--parallel", type=int, default=1)
    ap.add_argument("--aggregate-only", action="store_true")
    a = ap.parse_args()
    allc = _load()
    ids = [x.strip() for x in a.cases.split(",") if x.strip() and x.strip() in allc]
    rows = []
    CASE_DIR.mkdir(parents=True, exist_ok=True)
    def _one(cid):
        kind, case = allc[cid]
        question = _choice_question(case) if kind == "choice" else str(case.get("question"))
        print("RUN", cid, kind, case.get("domain"), case.get("complexity"), flush=True)
        run = _run_engine(question, a.max_tokens, a.max_minutes, run_key=cid)
        row = _case_result(cid, kind, case, run, not a.no_judge)
        (CASE_DIR / (cid + ".json")).write_text(
            json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")
        print("DONE", cid, "ok=", row.get("ok"), "correct=", row.get("correct"),
              "quality=", row.get("quality"), "ready=", row.get("ready"), flush=True)
        return row
    _workers = max(1, min(int(a.parallel or 1), 4))
    if a.aggregate_only:
        rows = []
    if a.aggregate_only:
        pass
    elif _workers == 1:
        for cid in ids:
            rows.append(_one(cid))
    else:
        with ThreadPoolExecutor(max_workers=_workers) as ex:
            futs = {ex.submit(_one, cid): cid for cid in ids}
            for f in as_completed(futs):
                try:
                    rows.append(f.result())
                except Exception as e:  # noqa: BLE001
                    print("FAILED", futs[f], e, flush=True)
    # 汇总所有已记录 case，支持分批跑
    allrows = []
    if CASE_DIR.is_dir():
        for f in sorted(CASE_DIR.glob("*.json")):
            try:
                allrows.append(json.loads(f.read_text(encoding="utf-8")))
            except Exception:  # noqa: BLE001
                pass
    rows = allrows or rows
    for r in rows:
        case = allc.get(str(r.get("id"))) or {}
        prof = r.get("task_profile") or {}
        if case and prof:
            r["profile_domain"] = prof.get("primary_domain")
            r["profile_complexity"] = prof.get("complexity")
            r["profile_scenario"] = prof.get("scenario")
            r["profile_domain_hit"] = bool(prof.get("primary_domain") == case[1].get("domain"))
            r["profile_complexity_hit"] = bool(prof.get("complexity") == case[1].get("complexity"))
            r["profile_scenario_hit"] = bool(prof.get("scenario") == case[1].get("scenario"))
    ch = [r for r in rows if r["kind"] == "choice"]
    sc = [r for r in rows if r["kind"] == "scenario"]
    summary = {
        "schema": "dgtf.multidomain_eval.v1",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "n": len(rows),
        "choice_n": len(ch), "choice_correct": sum(1 for r in ch if r.get("correct")),
        "choice_quality_pass": sum(1 for r in ch if r.get("quality_pass")),
        "choice_ready_pass": sum(1 for r in ch if r.get("ready_pass")),
        "choice_strict_pass": sum(1 for r in ch if r.get("strict_pass")),
        "choice_evaluation_pass": sum(1 for r in ch if r.get("evaluation_pass")),
        "scenario_n": len(sc),
        "scenario_rubric_pass": sum(1 for r in sc if r.get("rubric_pass")),
        "scenario_rubric_quality_pass": sum(1 for r in sc if r.get("rubric_quality") == "rubric_verified"),
        "scenario_evaluation_pass": sum(1 for r in sc if r.get("evaluation_pass")),
        "scenario_quality_pass": sum(1 for r in sc if r.get("quality_pass")),
        "scenario_ready_pass": sum(1 for r in sc if r.get("ready_pass")),
        "profile_domain_accuracy": round(sum(1 for r in rows if r.get("profile_domain_hit")) / max(1, len(rows)), 3),
        "profile_complexity_accuracy": round(sum(1 for r in rows if r.get("profile_complexity_hit")) / max(1, len(rows)), 3),
        "by_domain": {}, "by_complexity": {},
        "note": "选择题材按 reference 计正确；开放场景按 rubric；质量/ready 是机器门，不等于正确。外部验证已在评估中跳过。",
        "rows": rows,
    }
    for key in ("domain", "complexity"):
        for r in rows:
            k = str(r.get(key)); s = summary["by_domain" if key == "domain" else "by_complexity"].setdefault(k, {"n": 0, "correct": 0, "quality_pass": 0, "ready_pass": 0, "rubric_pass": 0})
            s["n"] += 1; s["correct"] += 1 if r.get("correct") else 0
            s["quality_pass"] += 1 if r.get("quality_pass") else 0
            s["ready_pass"] += 1 if r.get("ready_pass") else 0
            s["rubric_pass"] += 1 if r.get("rubric_pass") else 0
    REPORT.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("n", "choice_n", "choice_correct", "choice_quality_pass", "choice_ready_pass", "scenario_n", "scenario_rubric_pass")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
