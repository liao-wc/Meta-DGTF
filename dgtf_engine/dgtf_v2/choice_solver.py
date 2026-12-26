# -*- coding: utf-8 -*-
"""闭合选择题独立求解器：逐项排除，返回单一选项。不参与事实 verified 混用。"""
from __future__ import annotations
import json, os, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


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


def _options(question: str) -> list:
    q = str(question or "").replace("\\n", "\n")
    out = []
    for letter in "ABCD":
        m = re.search(r"(?:^|\n)" + letter + r"[\.、]\s*(.+)", q)
        if m:
            out.append((letter, m.group(1).strip()))
    return out


def solve(question: str) -> dict:
    opts = _options(question)
    if len(opts) < 4:
        return {"ok": False, "reason": "options_not_found"}
    _load_env()
    _lt = None
    try:
        from dgtf_v2.external_pipeline import _local_llm_target as _lts
        _lt = _lts()
    except Exception:  # noqa: BLE001
        _lt = None
    if _lt:
        from dgtf_v2.local_prompt_budget import char_budget as _char_budget
        key, base, _model = _lt["key"], _lt["base"], _lt["model"]
        # ★ [V2.4.21] 与 answer_at_stop / external_pipeline 同口径：本地预算 +
        #   required 硬约束，防超上下文与无 answer 字段的空选择。
        _kw = {"response_format": {"type": "json_schema",
                                    "json_schema": {"name": "dgtf_choice",
                                                    "schema": {
                                                        "type": "object",
                                                        "properties": {
                                                            "answer": {"type": "string"},
                                                            "reason": {"type": "string"}},
                                                        "required": ["answer", "reason"]}}},
               "extra_body": {"chat_template_kwargs": {
                   "enable_thinking": False}}}
    else:
        key = os.getenv("DGTF_API_KEY") or os.getenv("DEEPSEEK_API_KEY") or ""
        base = os.getenv("DGTF_BASE_URL") or os.getenv("DEEPSEEK_BASE_URL") or "https://api.deepseek.com/v1"
        _model = "deepseek-chat"
        _kw = {}
    if not key:
        return {"ok": False, "reason": "no_api_key"}
    try:
        from openai import OpenAI
        cli = OpenAI(api_key=key, base_url=base, timeout=120 if _lt else 60)
        q = str(question or "").split("\n请只输出最终选项字母")[0]
        user = ("逐项检查每个选项，排除错误项，再给出一个最终选项。只输出 JSON："
                '{"answer":"A|B|C|D","reason":"一句话","eliminated":{"A":"...","B":"...","C":"...","D":"..."}}。'
                "\n\n【题目】\n" + q)
        if _lt:
            user = user[:_char_budget()]
        r = cli.chat.completions.create(
            model=_model, messages=[
                {"role": "system", "content": "你是严谨的选择题求解器。必须逐项排除。"},
                {"role": "user", "content": user}], max_tokens=900, temperature=0.0,
            **_kw)
        # [V2.4.15] bring usage (with the actual model) back to the caller for
        #   unified accounting; the call is already paid even if parsing fails.
        _u = getattr(r, "usage", None)
        _usage = None
        if _u is not None:
            _usage = {"prompt_tokens": getattr(_u, "prompt_tokens", 0) or 0,
                      "completion_tokens": getattr(_u, "completion_tokens", 0) or 0,
                      "total_tokens": getattr(_u, "total_tokens", 0) or 0,
                      "model": _model}
        text = r.choices[0].message.content or ""
        m = re.search(r"\{.*\}", text, re.S)
        try:
            d = json.loads(m.group(0)) if m else {}
        except Exception:  # noqa: BLE001
            return {"ok": False, "reason": "bad_json", "usage": _usage}
        letter = str(d.get("answer") or "").strip().upper()[:1]
        if letter not in ("A", "B", "C", "D"):
            return {"ok": False, "reason": "bad_answer", "usage": _usage}
        return {"ok": True, "answer": letter, "reason": str(d.get("reason") or "")[:300],
                "eliminated": d.get("eliminated") or {}, "usage": _usage}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "reason": "error:" + str(e)[:200]}
