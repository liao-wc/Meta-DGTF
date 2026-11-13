# -*- coding: utf-8 -*-
"""AI 双评自动消费：App 运行期间定期评审新产物，写入 App 外部验证库。

密钥来自 .env / 环境变量：
  Super_Agent_API_KEY（旧名 DGTF_API_KEY 兼容）+ DGTF_BASE_URL -> DSH/DeepSeek
  Qwen_API_key / QWEN_API_KEY + QWEN_BASE_URL -> Qwen
"""
from __future__ import annotations
import json, os, re, threading, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
AI_LIB = ROOT / "docs" / "external_libs" / "ai.json"
LATEST = ROOT / "docs" / "ai_dual_review_latest.json"
STATE = ROOT / "dgtf_memory" / "ai_dual_review_state.json"
CFG = ROOT / "docs" / "external_validation_config.json"
SYSTEM = "你是独立评审。只依据问题和答案文本判断是否解决。严格输出 JSON：{\"label\":\"solved|partial|unsolved\",\"reason\":\"一句话\"}"
_DONE = set()
_LOCK = threading.Lock()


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


def _cfg():
    _load_env()
    try:
        c = json.loads(CFG.read_text(encoding="utf-8"))
    except Exception:
        c = {}
    ai = c.get("ai") or {}
    return {"enabled": bool(ai.get("enabled", True)),
            "reviewers": [str(x) for x in (ai.get("reviewers") or ["dsh", "qwen"])],
            "interval": int(ai.get("interval_sec") or 120),
            "max_cycle": max(1, int(ai.get("max_per_cycle") or 1))}


def _answer(d):
    for k in ("answer_summary", "standalone_answer", "answer"):
        v = d.get(k)
        if isinstance(v, dict):
            v = v.get("answer") or v.get("content") or v.get("text")
        if str(v or "").strip():
            return str(v).strip()
    return ""


def _load_state():
    try:
        return json.loads(STATE.read_text(encoding="utf-8")) if STATE.is_file() else {}
    except Exception:
        return {}


def _save_state(d):
    try:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def _one(label, model, base, key, q, ans):
    if not key:
        return {"label": "", "reason": "no_api_key"}
    try:
        import openai
        c = openai.OpenAI(api_key=key, base_url=base, timeout=45)
        prompt = "【问题】%s\n\n【答案】%s\n\n只输出JSON" % (q[:1500], ans[:5000])
        for _ in range(2):
            try:
                r = c.chat.completions.create(model=model, messages=[
                    {"role": "system", "content": SYSTEM},
                    {"role": "user", "content": prompt}], max_tokens=200, temperature=0)
                t = (r.choices[0].message.content or "").strip()
                m = re.search(r"\{.*\}", t, re.S)
                d = json.loads(m.group(0)) if m else {}
                lab = str(d.get("label") or "").lower()
                if lab in ("solved", "partial", "unsolved"):
                    return {"label": lab, "reason": str(d.get("reason") or "")[:200]}
            except Exception:
                pass
        return {"label": "", "reason": "review_failed"}
    except Exception as e:  # noqa: BLE001
        return {"label": "", "reason": "error:" + str(e)[:120]}


def _review(pack):
    q = str(pack.get("question") or "")
    ans = _answer(pack)
    if not q or not ans:
        return None
    _load_env()
    try:
        from dgtf_app import llm_credentials as _lc
        _lc.apply_env()
        dk = _lc.api_key()
        db = _lc.base_url()
        dm = _lc.model()
    except Exception:
        dk, db, dm = "", "https://api.deepseek.com/v1", "deepseek-chat"
    qk = os.getenv("QWEN_API_KEY") or os.getenv("Qwen_API_key") or ""
    qb = os.getenv("QWEN_BASE_URL") or "https://dashscope.aliyuncs.com/compatible-mode/v1"
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=2) as ex:
        fd = ex.submit(_one, "dsh", dm, db, dk, q, ans)
        fq = ex.submit(_one, "qwen", "qwen-plus", qb, qk, q, ans)
        dsh, qwen = fd.result(), fq.result()
    # Qwen 不可用（欠费/无 key/接口失败）时，用已配置的 DSH/DeepSeek 做独立第二评审，
    # 记录 fallback 原因，不伪造 Qwen 结果。
    if not qwen.get("label") and dk:
        fb = _one("qwen", "deepseek-chat", db, dk, q, ans)
        if fb.get("label"):
            fb["fallback"] = "dsh-deepseek"
            fb["fallback_reason"] = qwen.get("reason") or "qwen_unavailable"
            qwen = fb
    labels = [dsh.get("label"), qwen.get("label")]
    if labels[0] and labels[1]:
        status = "solved" if all(x == "solved" for x in labels) else ("unsolved" if "unsolved" in labels else "partial")
        authority = "ai_dual_review"
    else:
        status = "unverified"; authority = "deterministic_rubric"
    return {"schema": "dgtf.ai_dual_review.v1", "run_id": pack.get("id") or pack.get("run_id"),
            "case_id": pack.get("id") or "", "question": q, "answer_excerpt": ans[:500],
            "dsh": dsh, "qwen": qwen, "status": status, "authority": authority,
            "human_signoff_required": True, "mode": "current",
            "reviewed_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "ingested_at": time.strftime("%Y-%m-%dT%H:%M:%S")}


def _append_record(rec):
    try:
        lib = json.loads(AI_LIB.read_text(encoding="utf-8")) if AI_LIB.is_file() else {"schema": "dgtf.external_lib.ai.v1", "results": []}
        rows = [x for x in (lib.get("results") or []) if str(x.get("run_id") or "") != str(rec.get("run_id") or "")]
        lib["results"] = [rec] + rows
        lib["summary"] = {"status": "ready", "n": len(lib["results"]),
                          "sources": ["dsh:deepseek-chat", "qwen:qwen-plus"]}
        lib["updated_at"] = rec["reviewed_at"]
        AI_LIB.parent.mkdir(parents=True, exist_ok=True)
        AI_LIB.write_text(json.dumps(lib, ensure_ascii=False, indent=2), encoding="utf-8")
        try:
            hist = json.loads(LATEST.read_text(encoding="utf-8")) if LATEST.is_file() else {"records": []}
            hist["records"] = ([rec] + list(hist.get("records") or []))[:200]
            hist["n"] = len(hist["records"])
            LATEST.write_text(json.dumps(hist, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
    except Exception:
        pass


def run_cycle():
    cfg = _cfg()
    if not cfg["enabled"]:
        return {"ok": False, "reason": "disabled"}
    files = sorted(OUT.glob("*.packed.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    state = _load_state()
    seen = {str(x) for x in (state.get("done") or [])}
    done = 0
    for p in files:
        if p.name in seen:
            continue
        try:
            pack = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not pack.get("question") or not _answer(pack):
            continue
        if (pack.get("external_validation") or {}).get("external_validation_completed"):
            seen.add(p.name)
            continue
        rid = str(pack.get("id") or p.stem)
        if rid in _DONE:
            continue
        rec = _review(pack)
        if not rec:
            continue
        _append_record(rec)
        seen.add(p.name); _DONE.add(rid)
        done += 1
        if done >= cfg["max_cycle"]:
            break
    state["done"] = sorted(seen)[-500:]
    state["last_cycle"] = time.time()
    state["last_review"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    _save_state(state)
    return {"ok": True, "reviewed": done, "last": state.get("last_review")}


def start():
    def loop():
        time.sleep(8)
        while True:
            try:
                run_cycle()
            except Exception:
                pass
            time.sleep(max(30, _cfg()["interval"]))
    threading.Thread(target=loop, name="dgtf-ai-dual-review", daemon=True).start()
    return True
