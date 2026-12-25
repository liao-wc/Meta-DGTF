# -*- coding: utf-8 -*-
"""独立答案综合（外部综合器）：把账本材料写成不依赖账本的答案。

注意：这是**外部综合**，不是 DGTF 原生答案；输出必须带 provenance 与 caveat。
"""
from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

SYSTEM = "你是回答者，不是流程记录员。"

def _needs_ontology(question: str) -> bool:
    q = str(question or "")
    # 只在题目本身涉及秩序/创造/道生/过程哲学时启用本体论要求；
    # 事实、算术、决策题直接回答，避免把“秩序/创造”套到所有题上。
    keys = ("秩序", "创造", "道生", "涌现", "本体", "本体论", "DGTF",
            "creation", "order", "emergent")
    return any(k.lower() in q.lower() for k in keys)


def build_prompt(question: str, material: list, anchors: bool = True) -> str:
    mats = "\n- ".join(str(x)[:220] for x in (material or [])[:5])
    if not _needs_ontology(question):
        return (
            "问题：" + str(question) + "\n\n"
            "材料：\n- " + mats + "\n\n"
            "要求：\n"
            "1. 先直接给出最终答案/判断；计算题只给最终数字。\n"
            "2. 再给 2-4 条关键理由；不要写过程账本或流程报告。\n"
            "3. 材料不足时明确说不能判定，不得编造。\n"
            "4. 不得把材料中的具体观察当作已证事实；若使用，标注[材料未证]，"
            "不得作为核心论证支点。\n"
            "5. 不得提账本、子问题、DGTF。\n"
            "5. 200–500字。\n"
            "6. 结尾列出仍未证的前提。\n"
        )
    p = (
        "问题：" + str(question) + "\n\n"
        "材料：\n- " + mats + "\n\n"
        "要求：\n"
        "1. 定义秩序 = 对可能变换的约束集；创造₁ = 相对给定约束集不可推导的差异；"
        "创造₂ = 创造₁通过选择—执行—资源层并实际改变约束边界。\n"
        "2. 承认创造₁是关系性概念，秩序是它的参照性构成前提。\n"
        "3. 区分参照性构成与制度性构成；不得只靠定义合成。\n"
        "4. 给一个正面判断，并给可反驳条件。\n"
        "5. 不得提账本、子问题、流程、DGTF；不得使用未定义的『产量』。\n"
        "6. 300–600字。\n"
        "7. 不得把材料中的具体观察当作已证事实；若必须使用，逐条标注[材料未证]，"
        "且不得把未证观察作为核心论证支点；\n"
        "8. 每个具体化支点必须显式写出「从概念框架 → 该支点」的推导步骤；\n"
        "9. 结尾列出仍未证的前提。\n"
    )
    if anchors:
        p += (
            "7. 若使用经验锚点（如未被接受的数学证明、被关闭的 PR），必须说明："
            "该锚点的前提是否独立于结论；若不能说明，明确标为未证前提。\n"
        )
    return p


def synthesize(question: str, material: list, config: dict | None = None) -> dict:
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except Exception:
        pass
    import openai
    import yaml
    cfg = config or {}
    if not cfg:
        try:
            cfg = yaml.safe_load((ROOT / "dgtf_config.yaml").read_text(encoding="utf-8")) or {}
        except Exception:
            cfg = {}
    api = cfg.get("api") or {}
    key = (os.getenv("DGTF_API_KEY") or os.getenv("OPENAI_API_KEY")
           or str(api.get("key") or "")).strip()
    if not key:
        return {"ok": False, "error": "no api key"}
    # ★ [V2.4.11] 配置 api.base_url 优先于 .env 的 DGTF_BASE_URL（后者常是云端，
    #   本机余额不足会 402 空转）。本地端点时关思考。
    base = (str(api.get("base_url") or "").strip()
            or os.getenv("DGTF_BASE_URL")
            or "https://api.deepseek.com/v1").strip()
    model = (str(api.get("default_model") or "").strip()
             or os.getenv("DGTF_MODEL")
             or "deepseek-chat").strip()
    client = openai.OpenAI(api_key=key, base_url=base, timeout=120)
    _kw = {}
    _h = base.split("//", 1)[-1].split("/", 1)[0].split("@")[-1]
    _host = _h[1:].split("]", 1)[0] if _h.startswith("[") else _h.split(":", 1)[0]
    if _host.strip().lower() in ("127.0.0.1", "localhost", "::1"):
        _kw["extra_body"] = {"chat_template_kwargs": {"enable_thinking": False}}
    r = client.chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": SYSTEM},
                  {"role": "user", "content": build_prompt(question, material)}],
        temperature=0.35, max_tokens=6000, **_kw)
    ans = (r.choices[0].message.content or "").strip()
    usage = {"prompt_tokens": getattr(r.usage, "prompt_tokens", None),
             "completion_tokens": getattr(r.usage, "completion_tokens", None),
             "total_tokens": getattr(r.usage, "total_tokens", None),
             "model": model}
    return {"ok": bool(ans), "answer": ans, "usage": usage, "model": model,
            "provenance": "external_synthesis",
            "caveat": "外部综合，不是 DGTF 原生答案；锚点前提仍可能未证。"}


def write_markdown(path, question: str, packet: dict) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        "# 独立答案（外部综合，不是过程账本）\n\n问题：" + str(question)
        + "\n\n" + str(packet.get("answer") or "") + "\n\n"
        + "> provenance: " + str(packet.get("provenance") or "")
        + "；caveat: " + str(packet.get("caveat") or "") + "\n",
        encoding="utf-8")
    return p
