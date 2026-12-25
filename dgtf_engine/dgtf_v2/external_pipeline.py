# -*- coding: utf-8 -*-
"""外部验证层：在引擎产物生成时一次完成规则/AI双评/外部基准，再交人类签署。"""
from __future__ import annotations
import json, os, re, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CFG = ROOT / "docs" / "external_validation_config.json"
AI_LIB = ROOT / "docs" / "external_libs" / "ai.json"
RULES_LIB = ROOT / "docs" / "external_libs" / "rules.json"
BENCH_LIB = ROOT / "docs" / "external_libs" / "benchmark.json"
CASES = Path(__import__("os").environ.get(
    "DGTF_BENCHMARK_CASES")
    or (ROOT / "artifacts" / "benchmarks" / "external_v1" / "cases.json"))
SYSTEM = "你是独立评审。只依据问题和答案文本判断是否解决。严格输出 JSON：{\"label\":\"solved|partial|unsolved\",\"reason\":\"一句话\"}"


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
    return c


def _ans(p):
    for k in ("answer_summary", "standalone_answer", "answer"):
        v = p.get(k)
        if isinstance(v, dict):
            v = v.get("answer") or v.get("content") or v.get("text")
        if str(v or "").strip():
            return str(v).strip()
    return ""


def _local_llm_target():
    """本地 LLM 端点优先（V2.4.9）：引擎 api.base_url 指向本机时返回
    {base, model, key, timeout}，否则 None。

    ★ 为什么：外部验证（AI 双评 + guardian 兜底）原来只读 .env 的
      DeepSeek/Qwen 云端配置；本机无余额/无效 key 时 402/400 空转
      （实测一次跑次 6 次失败调用 + 十余秒等待）。本地 35B 就位后优先用它。
    开关：DGTF_EXTERNAL_AI_LOCAL=0 关回云端；DGTF_EXTERNAL_AI_BASE /
          DGTF_EXTERNAL_AI_MODEL / DGTF_EXTERNAL_AI_TIMEOUT 可显式覆盖。
    """
    _load_env()
    flag = str(os.getenv("DGTF_EXTERNAL_AI_LOCAL") or "").strip().lower()
    if flag in ("0", "false", "off", "no"):
        return None
    base = str(os.getenv("DGTF_EXTERNAL_AI_BASE") or "").strip()
    model = str(os.getenv("DGTF_EXTERNAL_AI_MODEL") or "").strip()
    if not base:
        try:
            import yaml
            cfg = yaml.safe_load((ROOT / "dgtf_config.yaml").read_text(
                encoding="utf-8")) or {}
            api = cfg.get("api") or {}
            base = str(api.get("base_url") or "").strip()
            model = model or str(api.get("default_model") or "").strip()
        except Exception:
            base = ""
    if not base:
        return None
    _h = base.split("//", 1)[-1].split("/", 1)[0].split("?", 1)[0]
    _h = _h.split("@")[-1]
    if _h.startswith("["):
        _host = _h[1:].split("]", 1)[0].strip().lower()
    else:
        _host = _h.split(":", 1)[0].strip().lower()
    if flag not in ("1", "true", "on", "yes") and _host not in (
            "127.0.0.1", "localhost", "::1"):
        return None
    try:
        _to = float(os.getenv("DGTF_EXTERNAL_AI_TIMEOUT") or 90)
    except (TypeError, ValueError):
        _to = 90.0
    return {"base": base.rstrip("/"),
            "model": model or "qwen3.6-35b-a3b",
            "key": os.getenv("DGTF_LOCAL_KEY") or "local-shim",
            "timeout": _to}


def _push_usage(usage_out, r, model):
    """[V2.4.16] Append one actual API call's usage to usage_out (if given).

    Called right after every chat.completions.create so retries / cloud
    fallbacks are each counted, and no usage is lost on parse failure.
    """
    if usage_out is None:
        return
    try:
        u = getattr(r, "usage", None)
        if u is None and isinstance(r, dict):
            u = r.get("usage")
        if u is None:
            return

        def _g(k):
            if isinstance(u, dict):
                return u.get(k)
            return getattr(u, k, 0)

        usage_out.append({"prompt_tokens": int(_g("prompt_tokens") or 0),
                          "completion_tokens": int(_g("completion_tokens") or 0),
                          "total_tokens": int(_g("total_tokens") or 0),
                          "model": str(model or "")})
    except Exception:  # noqa: BLE001
        pass


def _sum_usage(items):
    """[V2.4.16] Aggregate per-call usage records into one usage dict."""
    rows = [x for x in (items or []) if isinstance(x, dict)]
    if not rows:
        return None
    pt = sum(int(x.get("prompt_tokens") or 0) for x in rows)
    ct = sum(int(x.get("completion_tokens") or 0) for x in rows)
    tt = sum(int(x.get("total_tokens") or 0) for x in rows) or (pt + ct)
    models = []
    for x in rows:
        m = str(x.get("model") or "")
        if m and m not in models:
            models.append(m)
    return {"prompt_tokens": pt, "completion_tokens": ct, "total_tokens": tt,
            "calls": len(rows), "model": ",".join(models)}


def _one(model, base, key, q, ans, local=False, timeout=45, usage_out=None):
    if not key:
        return {"label": "", "reason": "no_api_key"}
    try:
        import openai
        c = openai.OpenAI(api_key=key, base_url=base, timeout=float(timeout))
        prompt = "【问题】%s\n\n【答案】%s\n\n只输出JSON" % (q[:1500], ans[:5000])
        _kw = {}
        if local:
            # ★ V2.4.9：qwen3.6-35b 对「只输出JSON」会回显题面 JSON 而非 label；
            #   把字段格式写进 user + json_object + 关思考才稳定出 label/reason。
            from dgtf_v2.local_prompt_budget import fit as _fit_prompt
            _fmt = ("\n\n只输出一个 JSON 对象，"
                    "格式：{\"label\":\"solved|partial|unsolved\","
                    "\"reason\":\"一句话\"}，不要输出其它内容。")
            _f = _fit_prompt(q, ans, fmt=_fmt,
                             caps={"q": 1500, "ans": 5000},
                             overhead=len("【问题】\n\n【答案】"),
                             order=("ans", "q"))
            prompt = ("【问题】%s\n\n【答案】%s%s"
                      % (_f["q"], _f["ans"], _f["fmt"]))
            # ★ [V2.4.12] 本地 llama-server/Forge 忽略 json_object，用 json_schema
            #   做硬约束（与 V2.4.11 引擎主链一致）；required 防省略关键字段。
            _kw = {"response_format": {
                       "type": "json_schema",
                       "json_schema": {"name": "dgtf_ext_review",
                                       "schema": {"type": "object",
                                                  "properties": {
                                                      "label": {"type": "string"},
                                                      "reason": {"type": "string"}},
                                                  "required": ["label", "reason"]}}},
                   "extra_body": {"chat_template_kwargs": {
                       "enable_thinking": False}}}
        for _ in range(2):
            try:
                r = c.chat.completions.create(model=model, messages=[
                    {"role": "system", "content": SYSTEM},
                    {"role": "user", "content": prompt}], max_tokens=200,
                    temperature=0, **_kw)
                _push_usage(usage_out, r, model)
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


def _ai_review(q, ans, usage_out=None):
    _load_env()
    lt = _local_llm_target()
    if lt:
        _loc = _one(lt["model"], lt["base"], lt["key"], q, ans, local=True,
                    timeout=lt.get("timeout") or 90, usage_out=usage_out)
        if _loc.get("label"):
            _q = dict(_loc)
            _q["fallback"] = "local-single-model"
            _q["fallback_reason"] = "本地端点单模型：双评复用同一本地评审结果"
            return dict(_loc), _q
    dk = os.getenv("DGTF_API_KEY") or os.getenv("DEEPSEEK_API_KEY") or ""
    db = os.getenv("DGTF_BASE_URL") or os.getenv("DEEPSEEK_BASE_URL") or "https://api.deepseek.com/v1"
    qk = os.getenv("QWEN_API_KEY") or os.getenv("Qwen_API_key") or ""
    qb = os.getenv("QWEN_BASE_URL") or "https://dashscope.aliyuncs.com/compatible-mode/v1"
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=2) as ex:
        fd = ex.submit(_one, "deepseek-chat", db, dk, q, ans,
                       usage_out=usage_out)
        fq = ex.submit(_one, "qwen-plus", qb, qk, q, ans,
                       usage_out=usage_out)
        dsh, qwen = fd.result(), fq.result()
    if not qwen.get("label") and dk:
        fb = _one("deepseek-chat", db, dk, q, ans, usage_out=usage_out)
        if fb.get("label"):
            fb["fallback"] = "dsh-deepseek"; fb["fallback_reason"] = qwen.get("reason") or "qwen_unavailable"
            qwen = fb
    return dsh, qwen


def _norm(x):
    s = str(x or "").strip().replace(",", "").replace("$", "").replace("。", "")
    return re.sub(r"^[^\d\-+.]+|[^\d\-.]+$", "", s)


def _benchmark(q, ans):
    try:
        data = json.loads(CASES.read_text(encoding="utf-8"))
        qn = re.sub(r"\s+", " ", str(q or "").strip().lower())
        for c in data.get("cases") or []:
            cq = re.sub(r"\s+", " ", str(c.get("question") or "").strip().lower())
            if not cq:
                continue
            # 容忍引擎自动追加的“只给最终数字”等指令；仍要求题面主体相同。
            if not (qn == cq or qn.startswith(cq + " ") or cq.startswith(qn + " ")):
                continue
            ref = str(c.get("reference") or "")
            strict = bool(ref and _norm(ans) == _norm(ref))
            contains = bool(ref and re.search(r"(?<![\d.])" + re.escape(_norm(ref)) + r"(?![\d.])",
                                              str(ans).replace(",", "")))
            return {"status": "ready" if (strict or contains) else "fail",
                    "name": data.get("name"), "matched_case_id": c.get("id"),
                    "reference": ref, "strict_pass": strict, "contains_reference": contains,
                    "source_url": c.get("source_url"),
                    "ingested_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    except Exception:
        pass
    return {"status": "not_matched", "name": "GSM8K-public-mini-v1",
            "note": "题面未匹配外部基准条目"}


GUARDIAN = ROOT / "docs" / "external_guardian_latest.json"
GUARDIAN_LIB = ROOT / "docs" / "external_libs" / "guardian.json"


def _guardian_app(q, ans, val, cfg):
    """调用 App 的 DSH headless Agent 做总验证；App 不可用时返回 None。"""
    try:
        import ssl, urllib.request, urllib.parse
        root = ROOT
        tok = (root / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
        csrf = (root / "dgtf_memory" / ".csrf_token").read_text(encoding="utf-8").strip()
        if not tok or not csrf:
            return None
        base = os.getenv("DGTF_APP_BASE") or "https://127.0.0.1:8765"
        url = base.rstrip("/") + "/api/external/guardian/agent?t=" + urllib.parse.quote(tok)
        mods = {"rules": val.get("deterministic"), "ai": val.get("ai"),
                "benchmark": val.get("benchmark")}
        body = json.dumps({"question": q, "answer_excerpt": ans,
                           "modules": mods, "timeout_sec": int(cfg.get("timeout_sec") or 120),
                           "model": str(cfg.get("model") or "")},
                          ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(url, data=body, method="POST",
                                     headers={"Content-Type": "application/json",
                                              "X-CSRF-Token": csrf})
        ctx = ssl._create_unverified_context()  # noqa: SLF001
        with urllib.request.urlopen(req, timeout=int(cfg.get("timeout_sec") or 120) + 20,
                                    context=ctx) as resp:
            j = json.loads(resp.read().decode("utf-8", errors="replace"))
        if not j.get("ok"):
            return None
        text = str(j.get("text") or "").strip()
        m = re.search(r"\{.*\}", text, re.S)
        d = json.loads(m.group(0)) if m else {}
        st = str(d.get("status") or "").lower()
        if st not in ("pass", "partial", "fail"):
            return None
        se = d.get("self_eval") if isinstance(d.get("self_eval"), dict) else {}
        sel = str(se.get("label") or "").lower()
        if sel not in ("solved", "partial", "unsolved"):
            sel = "partial"
        return {"status": st,
                "self_eval": {"label": sel, "reason": str(se.get("reason") or "")[:300],
                              "explicit": True},
                "reason": str(d.get("reason") or "")[:300],
                "authority": "dsh_agent_guardian",
                "runner": "app-dsh-headless",
                "agent_session_id": str(j.get("session_id") or ""),
                "completed_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    except Exception:
        return None


def _guardian(q, ans, val, usage_out=None):
    cfg = (_cfg().get("guardian") or {})
    if not cfg.get("enabled", True):
        return {"status": "disabled", "reason": "guardian_disabled_by_config",
                "authority": "dsh_agent_guardian", "runner": "disabled",
                "completed_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    if str(cfg.get("runner") or "app-dsh-headless") != "model":
        r = _guardian_app(q, ans, val, cfg)
        if r:
            return r
        m = _guardian_model(q, ans, val, usage_out=usage_out)
        if isinstance(m, dict):
            m["runner"] = "model-fallback"
            m["agent_session_id"] = ""
            m["reason"] = "App DSH headless 不可用/未返回有效 JSON；" + str(m.get("reason") or "")
            # ★ 2026-11-24：降级运行也必须留结构化自评（否则下游只看到空 dict）。
            m.setdefault("self_eval", {
                "label": "unsolved",
                "reason": "guardian 降级运行（model-fallback），未做模型自评"})
        return m
    return _guardian_model(q, ans, val, usage_out=usage_out)


def _guardian_model(q, ans, val, usage_out=None):
    _load_env()
    cfg = (_cfg().get("guardian") or {})
    if not cfg.get("enabled", True):
        return {"status": "disabled", "reason": "guardian_disabled_by_config",
                "authority": "dsh_agent_guardian",
                "completed_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    lt = _local_llm_target()
    if lt:
        dk, db = lt["key"], lt["base"]
        dm = lt["model"]
    else:
        dk = os.getenv("DGTF_API_KEY") or os.getenv("DEEPSEEK_API_KEY") or ""
        db = os.getenv("DGTF_BASE_URL") or os.getenv("DEEPSEEK_BASE_URL") or "https://api.deepseek.com/v1"
        dm = str(cfg.get("model") or "deepseek-chat")
    if not dk:
        return {"status": "error", "reason": "no_dsh_key", "authority": "dsh_agent_guardian",
                "completed_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    summary = json.dumps({"rules": val.get("deterministic"), "ai": val.get("ai"),
                          "benchmark": val.get("benchmark")}, ensure_ascii=False, default=str)
    system = ("你是 DSH Agent 外部验证总守护。先对产物答案本身做自评，再检查规则验证、AI双评、"
              "外部基准三部分是否完整、是否互相冲突。只输出JSON："
              '{\"status\":\"pass|partial|fail\",\"self_eval\":{\"label\":\"solved|partial|unsolved\",\"reason\":\"一句话\"},\"reason\":\"一句话\"}')
    prompt = "【问题】\n" + q[:1200] + "\n\n【答案摘要】\n" + ans[:2500] + "\n\n【三项验证】\n" + summary[:4000]
    _kw = {}
    if lt:
        # ★ V2.4.9：本地 qwen3.6-35b 需显式字段格式（否则回显 {"label":...} 而非 status/self_eval）。
        from dgtf_v2.local_prompt_budget import fit as _fit_prompt
        system = ("你是 DSH Agent 外部验证总守护。先对产物答案本身做自评，再检查规则验证、"
                  "AI双评、外部基准三部分是否完整、是否互相冲突。只输出JSON。")
        _fmt = ("\n\n只输出一个 JSON 对象，格式：{\"status\":\"pass|partial|fail\","
                "\"self_eval\":{\"label\":\"solved|partial|unsolved\",\"reason\":\"一句话\"},"
                "\"reason\":\"一句话\"}，不要输出其它内容。")
        _f = _fit_prompt(q, ans, summary, fmt=_fmt,
                         caps={"q": 1200, "ans": 2500, "summary": 4000},
                         overhead=(len("【问题】\n") + len("\n\n【答案摘要】\n")
                                   + len("\n\n【三项验证】\n")),
                         order=("summary", "ans", "q"))
        prompt = ("【问题】\n" + _f["q"] + "\n\n【答案摘要】\n" + _f["ans"]
                  + "\n\n【三项验证】\n" + _f["summary"] + _f["fmt"])
        # ★ [V2.4.12] 本地 guardian 同步用 json_schema 硬约束；required 防省略字段。
        _kw = {"response_format": {
                   "type": "json_schema",
                   "json_schema": {"name": "dgtf_ext_guardian",
                                   "schema": {"type": "object",
                                              "properties": {
                                                  "status": {"type": "string"},
                                                  "self_eval": {"type": "object",
                                                                "properties": {
                                                                    "label": {"type": "string"},
                                                                    "reason": {"type": "string"}},
                                                                "required": ["label", "reason"]},
                                                  "reason": {"type": "string"}},
                                              "required": ["status", "self_eval", "reason"]}}},
               "extra_body": {"chat_template_kwargs": {"enable_thinking": False}}}
    try:
        import openai
        _to = int(lt["timeout"]) if lt else int(cfg.get("timeout_sec") or 45)
        c = openai.OpenAI(api_key=dk, base_url=db, timeout=_to)
        r = c.chat.completions.create(model=dm,
                                      messages=[{"role": "system", "content": system},
                                                {"role": "user", "content": prompt}],
                                      max_tokens=300, temperature=0, **_kw)
        _push_usage(usage_out, r, dm)
        t = (r.choices[0].message.content or "").strip()
        m = re.search(r"\{.*\}", t, re.S)
        d = json.loads(m.group(0)) if m else {}
        st = str(d.get("status") or "").lower()
        if st not in ("pass", "partial", "fail"):
            st = "error"
        se = d.get("self_eval") if isinstance(d.get("self_eval"), dict) else {}
        sel = str(se.get("label") or "").lower()
        _se_present = sel in ("solved", "partial", "unsolved")
        if not _se_present:
            sel = "unsolved" if st == "fail" else ("partial" if st == "partial" else "solved")
        self_eval = {"label": sel, "reason": str(se.get("reason") or "")[:300],
                     "explicit": bool(_se_present)}
        _reason = str(d.get("reason") or "")[:300]
        if cfg.get("require_self_eval", True) and not _se_present:
            st = "partial" if st != "fail" else "fail"
            _reason = "总验证未返回产物自评。" + _reason
        return {"status": st, "self_eval": self_eval, "reason": _reason,
                "authority": "dsh_agent_guardian",
                "completed_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    except Exception as e:  # noqa: BLE001
        return {"status": "error", "reason": "guardian_error:" + str(e)[:160],
                "authority": "dsh_agent_guardian",
                # ★ 错误也要留痕：没自评就显式说"没自评 + 为什么"，不留空。
                "self_eval": {"label": "unsolved",
                              "reason": "guardian 未完成自评（error: %s）"
                                        % str(e)[:120]},
                "completed_at": time.strftime("%Y-%m-%dT%H:%M:%S")}


def _record_guardian(q, run_id, g, val, ans=''):
    rec = {"schema": "dgtf.external_guardian.v1", "run_id": run_id, "question": q,
           "answer_excerpt": str(ans or "")[:500],
           "status": g.get("status"), "reason": g.get("reason"),
           "authority": "dsh_agent_guardian", "runner": g.get("runner") or "model",
           "agent_session_id": g.get("agent_session_id") or "",
           "completed_at": g.get("completed_at"),
           "validation_status": val.get("status"), "validation_authority": val.get("authority"),
           "rules": (val.get("deterministic") or {}).get("status"),
           "ai": ((val.get("ai") or {}).get("dsh") or {}).get("label"),
           "benchmark": (val.get("benchmark") or {}).get("status"),
           "self_eval": g.get("self_eval") or {},
           "human_signoff_required": True}
    try:
        hist = json.loads(GUARDIAN.read_text(encoding="utf-8")) if GUARDIAN.is_file() else {"schema": "dgtf.external_guardian.v1", "latest": None, "records": []}
        hist["records"] = ([rec] + list(hist.get("records") or []))[:200]
        hist["latest"] = rec
        hist["n"] = len(hist["records"])
        GUARDIAN.write_text(json.dumps(hist, ensure_ascii=False, indent=2), encoding="utf-8")
        lib = json.loads(GUARDIAN_LIB.read_text(encoding="utf-8")) if GUARDIAN_LIB.is_file() else {"schema": "dgtf.external_lib.guardian.v1", "results": []}
        lib["results"] = [rec] + [x for x in (lib.get("results") or []) if str(x.get("run_id") or "") != str(run_id)]
        lib["summary"] = {"status": "ready", "n": len(lib["results"]), "authority": "dsh_agent_guardian"}
        GUARDIAN_LIB.write_text(json.dumps(lib, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def _append_rules(q, ans, run_id, val, ai):
    rec = {"schema": "dgtf.external_lib.rules.v1", "case_id": run_id, "run_id": run_id,
           "question": q, "answer_excerpt": str(ans or "")[:500], "mode": "current",
           "status": (val.get("deterministic") or {}).get("status"),
           "authority": val.get("authority") or "deterministic_rubric",
           "deterministic_status": (val.get("deterministic") or {}).get("status"),
           "ai": ai, "human_required": True,
           "ingested_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    try:
        lib = json.loads(RULES_LIB.read_text(encoding="utf-8")) if RULES_LIB.is_file() else {"schema": "dgtf.external_lib.rules.v1", "results": []}
        rows = [x for x in (lib.get("results") or []) if str(x.get("run_id") or x.get("case_id") or "") != str(run_id)]
        lib["results"] = [rec] + rows
        lib["summary"] = {"status": "ready", "n": len(lib["results"]), "source": "rules at generation"}
        lib["updated_at"] = rec["ingested_at"]
        RULES_LIB.write_text(json.dumps(lib, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def _append_ai(q, ans, dsh, qwen, run_id, status, authority):
    rec = {"schema": "dgtf.ai_dual_review.v1", "run_id": run_id, "case_id": run_id,
           "question": q, "answer_excerpt": ans[:500], "dsh": dsh, "qwen": qwen,
           "status": status, "authority": authority, "human_signoff_required": True,
           "mode": "current", "ingested_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    try:
        lib = json.loads(AI_LIB.read_text(encoding="utf-8")) if AI_LIB.is_file() else {"schema": "dgtf.external_lib.ai.v1", "results": []}
        rows = [x for x in (lib.get("results") or []) if str(x.get("run_id") or "") != str(run_id)]
        lib["results"] = [rec] + rows
        lib["summary"] = {"status": "ready", "n": len(lib["results"]), "sources": ["dsh:deepseek-chat", "qwen:qwen-plus"]}
        AI_LIB.write_text(json.dumps(lib, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def validate_at_generation(result: dict) -> dict:
    q = str(result.get("question") or "")
    ans = _ans(result)
    rid = str(result.get("id") or "")
    # 只对真实产物执行；测试用的 x/pack_x 等合成 id 不触发 API/写库。
    if not (rid.startswith("run_") or __import__("re").match(r"^\d{8}_", rid)):
        return result
    if not q or not ans:
        return result
    cfg = _cfg()
    # rules
    from dgtf_v2.external_validation import auto_validate
    ai_cfg = cfg.get("ai") or {}
    dsh = {"label": "", "reason": "not_run"}
    qwen = {"label": "", "reason": "not_run"}
    _ext_usage = []
    if ai_cfg.get("enabled", True):
        dsh, qwen = _ai_review(q, ans, usage_out=_ext_usage)
    ai = {"dsh": dsh, "qwen": qwen}
    # 规则校验使用本层已经拿到的答案，不依赖上层 answer_summary 是否已回填。
    _rule_input = dict(result)
    _rule_input["answer"] = ans
    _rule_input["answer_summary"] = {"answer": ans}
    val = auto_validate(_rule_input, ai={"dsh": dsh.get("label"), "qwen": qwen.get("label")})
    bench = _benchmark(q, ans)
    val["ai"] = ai
    val["benchmark"] = bench
    g = _guardian(q, ans, val, usage_out=_ext_usage)
    val["guardian"] = g
    _record_guardian(q, rid, g, val, ans)
    val["external_validation_completed"] = g.get("status") in ("pass", "partial", "fail")
    val["completed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    if bench.get("status") == "ready":
        val["benchmark_authority"] = "external_benchmark"
    result["external_validation"] = val
    result["external_validation_completed"] = bool(val["external_validation_completed"])
    result["external_guardian"] = g
    _append_rules(q, ans, str(result.get("id") or ""), val, ai)
    _append_ai(q, ans, dsh, qwen, str(result.get("id") or ""), val.get("status"), val.get("authority"))
    # [V2.4.16] external validation LLM calls bypass self.llm; account them
    #   here (save_result calls this after api_usage was built in run()).
    try:
        _agg = _sum_usage(_ext_usage)
        if _agg:
            from dgtf_v2.usage_ledger import account as _ul_acct
            _ul_acct(result, _agg, "external_validation")
    except Exception:  # noqa: BLE001
        pass
    try:
        if bench.get("status") != "ready":
            return result
        lib = json.loads(BENCH_LIB.read_text(encoding="utf-8")) if BENCH_LIB.is_file() else {"schema": "dgtf.external_lib.benchmark.v1", "results": []}
        rows = [x for x in (lib.get("results") or []) if str(x.get("case_id") or "") != str(result.get("id") or "")]
        rec = {"question": q, "verdict": "solved" if bench.get("strict_pass") else ("partial" if bench.get("contains_reference") else "unsolved"),
               "source": "external:" + str(bench.get("name") or ""), "mode": "external_reference",
               "case_id": str(result.get("id") or ""), "answer_excerpt": ans[:300],
               "reference": bench.get("reference"), "strict_pass": bench.get("strict_pass"),
               "contains_reference": bench.get("contains_reference"), "source_url": bench.get("source_url"),
               "ingested_at": bench.get("ingested_at") or time.strftime("%Y-%m-%dT%H:%M:%S")}
        lib["results"] = [rec] + rows
        lib["summary"] = {"status": "ready", "n": len(lib["results"]), "source": "external benchmark at generation"}
        BENCH_LIB.write_text(json.dumps(lib, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass
    return result
