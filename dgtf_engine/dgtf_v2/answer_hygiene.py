# -*- coding: utf-8 -*-
"""答案卫生扫描：模板泄漏与危险成功标记（检测，不自动改语义）。"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

MARKERS = ("===WEB-NEED===",)
DANGER = ("clean=True", "4/4 达标", "过程门 ✅")
SELF_DEFEAT_PATTERNS = [
    r"伪合",
    r"换题",
    r"答非所问",
    r"没有正面回答",
    r"原问题.{0,12}(仍|没有).{0,8}(悬|答|回答)",
    # 自陈「换对象」并明说不是逼近答案：方法替换，不能 ready。
    r"换对象.{0,24}并非.{0,12}逼近",
]
CONTRADICTION_PATTERNS = [
    (r"clean[=:：\s]*True", r"closure_gap|有缺口|缺口\s*[1-9]|遗留\s*[1-9]"),
    (r"达标层\s*4/4", r"有缺口|缺口\s*[1-9]|gaps?\s*[1-9]"),
]


_KANA = re.compile(r"[\u3040-\u30ff]")
_HANGUL = re.compile(r"[\uac00-\ud7af]")
_HAN = re.compile(r"[\u4e00-\u9fff]")

# ★ [V2.4.6+/2026-12-14] 答案语言守卫。
#   背景（真 API 诊断 docs/diag_answer_language_20261030.json）：HTTP 404 题曾
#   整句输出日文（「…は…で…示します」），且其中一次 answer_ready=True —— 日文
#   答案被当成合格答案放出去了。V2.2.79 只在**证据选择**阶段给日文降权
#   （evidence.py score -= 0.9），**最终答案层没有任何守卫**：证据再干净，
#   模型仍可能用错语言作答，链条断在最后一步。
#   这里补上末端守卫：中文题被日文/韩文主导 ⇒ answer_ready=False（只降 ready，
#   不改写答案语义，与本模块「只检测」的定位一致）。
#   阈值保守，避免误伤「中文答案里引用日文专名」（如 アニメ 3 字）。
_LANG_KANA_MIN = 8      # 假名 >= 8 字才认为是被日文主导（引用专名远低于此）
_LANG_HANGUL_MIN = 8
_LANG_MIXED_RATIO = 0.15  # 非中文目标语言占答案非空白字符的比例下限


def language_audit(question: str, answer: str) -> dict:
    """答案语言与问题语言是否匹配（只给读数和判定，不改写答案）。"""
    q = str(question or "")
    a = str(answer or "")
    q_han, q_kana, q_hang = (len(_HAN.findall(q)), len(_KANA.findall(q)),
                             len(_HANGUL.findall(q)))
    # 问题语言：中文题 = 有汉字、且几乎不含假名/韩文
    q_is_zh = bool(q_han) and q_kana == 0 and q_hang == 0
    a_kana, a_hang, a_han = (len(_KANA.findall(a)), len(_HANGUL.findall(a)),
                             len(_HAN.findall(a)))
    nospace = max(1, len(re.sub(r"\s+", "", a)))
    kana_ratio = a_kana / nospace
    hangul_ratio = a_hang / nospace
    mismatch = []
    if q_is_zh:
        if a_kana >= _LANG_KANA_MIN and kana_ratio >= _LANG_MIXED_RATIO:
            mismatch.append("answer dominated by Japanese kana (%d chars, %.0f%%)"
                            % (a_kana, kana_ratio * 100))
        if a_hang >= _LANG_HANGUL_MIN and hangul_ratio >= _LANG_MIXED_RATIO:
            mismatch.append("answer dominated by Korean Hangul (%d chars, %.0f%%)"
                            % (a_hang, hangul_ratio * 100))
    return {"question_lang": "zh" if q_is_zh else "other",
            "question_script": {"han": q_han, "kana": q_kana, "hangul": q_hang},
            "answer_script": {"han": a_han, "kana": a_kana, "hangul": a_hang},
            "kana_ratio": round(kana_ratio, 3),
            "hangul_ratio": round(hangul_ratio, 3),
            "mismatch": mismatch,
            "ok": not mismatch}


def scan(text: str) -> dict:
    t = str(text or "")
    found = [m for m in MARKERS if m in t]
    danger = [d for d in DANGER if d in t]
    contra = [{"claim": a, "conflict": b}
              for a, b in CONTRADICTION_PATTERNS
              if re.search(a, t) and re.search(b, t)]
    self_defeat = [pat for pat in SELF_DEFEAT_PATTERNS if re.search(pat, t)]
    return {"markers": found, "danger_claims": danger,
            "contradictions": contra,
            "self_defeat": self_defeat,
            "clean": (not found) and (not danger) and (not contra),
            "chars": len(t)}


def report(packed: dict) -> dict:
    parts = [str(packed.get("answer") or "")]
    for v in (packed.get("views") or {}).values():
        try:
            parts.append(json.dumps(v, ensure_ascii=False, default=str))
        except Exception:  # noqa: BLE001
            parts.append(str(v))
    res = scan("\n".join(parts))
    res["language"] = language_audit(str(packed.get("question") or ""),
                                     str(packed.get("answer") or ""))
    res["schema"] = "dgtf.answer_hygiene.v0"
    res["note"] = "只检测，不自动改答案语义"
    return res


def guard(packed: dict, answer_text: str = "") -> dict:
    """卫生门：模板泄漏/危险标记存在时强制 answer_ready=False。"""
    try:
        views_txt = json.dumps(packed.get("views") or {}, ensure_ascii=False,
                               default=str)
    except Exception:  # noqa: BLE001
        views_txt = str(packed.get("views") or {})
    rep = scan(str(answer_text or "") + "\n" + views_txt)
    # ★ 语言守卫：中文题被日文/韩文主导 ⇒ 不可 ready（见 language_audit 注释）
    _lang = language_audit(str(packed.get("question") or ""),
                           str(answer_text or ""))
    rep["language"] = _lang
    rep["schema"] = "dgtf.answer_hygiene.v0"
    rep["note"] = "只检测，不自动改答案语义"
    packed["answer_hygiene"] = rep
    dt = packed.get("decision_trace") or {}
    if _lang.get("mismatch") and dt.get("answer_ready"):
        dt["raw_answer_ready"] = bool(dt.get("raw_answer_ready") or True)
        dt["answer_ready"] = False
        dt["answer_ready_reason"] = (
            "答案语言与问题不符，禁止 ready：" + "; ".join(_lang["mismatch"])[:120])
    if rep.get("self_defeat") and dt.get("answer_ready"):
        dt["raw_answer_ready"] = bool(dt.get("raw_answer_ready") or True)
        dt["answer_ready"] = False
        dt["answer_ready_reason"] = (
            "答案自陈换题/伪合，禁止 ready：" + ",".join(rep["self_defeat"])[:120])
    if (not rep.get("clean")) and dt.get("answer_ready"):
        dt["raw_answer_ready"] = bool(dt.get("raw_answer_ready") or True)
        dt["answer_ready"] = False
        dt["answer_ready_reason"] = (
            "答案卫生未过：模板泄漏/危险成功标记 "
            + ",".join((rep.get("markers") or [])
                       + (rep.get("danger_claims") or []))[:120])
    return rep


def refresh_final(packed: dict, at: str = "final_answer_frozen") -> dict:
    """最终答案定型后重算卫生门读数（只刷新读数，不改答案语义）。

    ★ 为什么需要：打包期的 `guard(packed, _ans0)` 常发生在答案尚未生成时，
      `_ans0` 为空；之后 `answer_at_stop` / 答案段装配 / 外部回退补出正文，
      `answer_hygiene.language.answer_script` 与 `markers` / `self_defeat`
      就停留在旧文本上。真跑 20261228_034718 的 681 字中文答案却记 han=0。
    ★ 与 `answer_gates.align_final_answer` 同口径：判定规则、阈值、block
      语义都不变；`guard` 只会降级 ready，绝不复活打包期已撤销的 ready。
    ★ `chars` 保留「最终正文 + views 文本」联合扫描长度的历史口径，
      另写 `answer_chars` / `views_chars` / `answer_sha` / `refreshed_at`
      让正文与视图字数可直接对账。
    """
    if not isinstance(packed, dict):
        return {}
    asum = packed.get("answer_summary")
    if not isinstance(asum, dict):
        q = packed.get("quality")
        asum = (q.get("answer_summary") if isinstance(q, dict)
                and isinstance(q.get("answer_summary"), dict) else {})
    ans = str(asum.get("answer") or "")
    rep = guard(packed, ans)
    try:
        views_txt = json.dumps(packed.get("views") or {}, ensure_ascii=False,
                               default=str)
    except Exception:  # noqa: BLE001
        views_txt = str(packed.get("views") or "")
    rep["answer_chars"] = len(ans)
    rep["views_chars"] = len(views_txt)
    rep["answer_sha"] = (hashlib.sha256(ans.encode("utf-8")).hexdigest()[:16]
                         if ans.strip() else "")
    rep["refreshed_at"] = str(at or "final_answer_frozen")
    return rep


def strip_template_leaks(text: str) -> str:
    """去掉最终 md 里的 WEB-NEED 协议标记（不改其它语义）。"""
    out = []
    for line in str(text or "").splitlines():
        if line.strip().startswith("===WEB-NEED==="):
            continue
        out.append(line.replace("===WEB-NEED===", ""))
    return "\n".join(out)
