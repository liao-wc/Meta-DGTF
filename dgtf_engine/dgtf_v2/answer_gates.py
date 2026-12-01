# -*- coding: utf-8 -*-
"""答案门：答案是否**针对本题**、跨视角一致性是否够格。

为什么需要（实测，见 `docs/产物质量分析_20261028.md`）
------------------------------------------------------
现有就绪门只校验两件事：四层过程标准达标、事实卡 answered 且有官方证据 id。
它拦得住「空」，拦不住「偏」—— 实测三个反例都 `answer_ready=True`：

  · 「成年人正常心率是多少次每分钟」→ 答案给的是**定义**，coverage **1.00**
  · 「HTTP 503 表示什么」→ 答案讲的是 `Retry-After` 响应头，coverage 0.90
  · 「HTTP 301 表示什么」→ 答案讲「指定网址的方式」，coverage 0.50

⇒ `coverage` 是「研究层子问题被作答的加权比例」，**不是**「答案回答了问题」。
本模块补这条。

能力边界（必须如实，避免被当全量）
--------------------------------
`relevance` 用可复算的 token / 题型规则，只能抓「答案完全没提题目实体」。
**抓不到「提了实体但主句答错」** —— 例如 HTTP 401 的答案主句讲 100 状态码、
401 只在括号里，本模块会放行。那类需要语义判官。故 `suspect` 数是**下限**。

设计约束
--------
1. **纯函数、零依赖、可离线复算**：不调 LLM、不读文件。
2. **不确定就 `weak`，绝不硬判 `suspect`**：证据不足时放行（宁可漏报，
   不可把正确答案判死 —— 方向错的判据比没判据更危险，本模块第一版就
   因为「题目里任意数字当锚」把 11 个正确的 GDP 数值题全判成 suspect）。
3. **年份不是答案锚**：题面「2024年GDP增速是多少」里 2024 是限定条件，
   答案「5.0%」不含它依然正确。
4. **题型分叉**：数值题的答案本来就是纯数字，拿题干 token 比必然误判。
5. **数字锚按数值比，不按子串比**：`30` 不是 `300` 的命中；中文
   （`三十`）、万/亿（`30万` == `三十万`）、全角与空格写法都要归一。
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from typing import Any, Dict, Optional

# ── 识别用正则 ────────────────────────────────────────────
#: 题面数字锚。带可选「万/亿」后缀，供数值归一（`30万` == `三十万`）。
#: ★ 不把「千/百」当后缀：`5464千米` 里的「千」是长度单位，不是 5464×1000。
_NUM = re.compile(r"\d{2,5}(?:[.,]\d+)*\s*[万亿]?")
_ABBR = re.compile(r"[A-Za-z][A-Za-z0-9_.\-]{1,}")
_CJK = re.compile(r"[\u4e00-\u9fa5]{2,}")
_DIGIT = re.compile(r"[0-9]|[一二三四五六七八九十百千万亿两]")
#: 数值型题的问法（问的是「多少」而不是「是什么」）
_NUMERIC_Q = re.compile(
    r"多少|几[个项种年月天条件次]|多大|多高|多长|多重|多快|百分之|几成|"
    r"占比|增速|涨幅|总量|总额|比例|排名|第几")
#: 明确要定义/解释的问法 —— 与上一条同时出现时以「问定义」为准
_DEF_Q = re.compile(r"表示什么|是什么|的定义|什么意思|含义|指的是")

#: 题干里不具标识性的高频词
_STOP = frozenset({
    "什么", "表示", "是否", "多少", "哪些", "如何", "为什么", "怎么", "怎样",
    "介绍", "解释", "说明", "作用", "意思", "含义", "状态", "代码", "状态码",
    "协议", "请问", "一下", "区别", "关系", "原因", "影响", "特点", "定义",
})

#: 英文里不具标识性的词
_STOP_EN = frozenset({"the", "a", "an", "is", "of", "in", "to", "and", "or",
                      "http", "https", "www", "com"})

#: 跨视角一致性下限（Krippendorff）：低于此值只能算「暂定」
ALPHA_ACCEPT = 0.667
ALPHA_STRONG = 0.800


def _year(tok: str) -> bool:
    return len(tok) == 4 and tok.isdigit() and 1900 <= int(tok) <= 2099


def answer_digest(text: str) -> str:
    """答案文本指纹（sha256 前 16 位；空文本返回 ""）。

    ★ 只用于**对齐「被门禁评估的文本」与「最终落盘的文本」**，不参与判定。
      2026-12-01 经济真跑的事故就是两者错位：产物 answer 含 `49.4%`，
      门禁却记 `数字锚 '49.4' 未命中答案`。
    """
    s = str(text or "")
    if not s.strip():
        return ""
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]


# ── 数字锚：数值归一比较 ─────────────────────────────────
# 为什么不能裸 `anchor in answer`：`30` 是 `300` 的子串（会误命中），
# 而中文/全角写法（`三十`、`３０`、`3 0`）又不是子串（会误杀）。
# 故把题面锚与答案里的数字都归一成数值再比较。
_CN_DIGITS = {
    "零": 0, "〇": 0, "一": 1, "壹": 1, "二": 2, "贰": 2, "两": 2,
    "三": 3, "叁": 3, "四": 4, "肆": 4, "五": 5, "伍": 5,
    "六": 6, "陆": 6, "七": 7, "柒": 7, "八": 8, "捌": 8,
    "九": 9, "玖": 9,
}
_CN_SMALL = {"十": 10, "拾": 10, "百": 100, "佰": 100,
             "千": 1000, "仟": 1000}
_CN_BIG = {"万": 10000, "萬": 10000, "亿": 100000000, "億": 100000000}
_CN_NUM_RUN = re.compile(
    r"[零〇一二三四五六七八九十百千万亿两壹贰叁肆伍陆柒捌玖拾佰仟萬億]+")
_AR_NUM_RUN = re.compile(r"\d+(?:[.,]\d+)*")
_BIG_UNIT = {"万": 10000.0, "萬": 10000.0,
             "亿": 100000000.0, "億": 100000000.0}


def _cn_number(text: str) -> Optional[float]:
    """中文数字 → 数值。无法解析返回 None（如单独的「万」）。"""
    total = section = number = 0
    got = False
    for ch in text:
        if ch in _CN_DIGITS:
            number = _CN_DIGITS[ch]
            got = True
        elif ch in _CN_SMALL:
            unit = _CN_SMALL[ch]
            if number == 0:
                number = 1
            section += number * unit
            number = 0
            got = True
        elif ch in _CN_BIG:
            if not got:
                return None
            unit = _CN_BIG[ch]
            section = (section + number) * unit
            total += section
            section = 0
            number = 0
        else:
            return None
    if not got:
        return None
    return float(total + section + number)


def _numeric_values(text: str) -> set:
    """抽取一段文本里的全部数值（中文数字 / 万·亿 / 全角 / 空格 / 千分位）。"""
    s = unicodedata.normalize("NFKC", text or "")
    s = s.replace("\u00a0", " ")
    # 千分位逗号 + 数字间空格（`1,000` / `1 000` / `3 0`）
    s = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", s)
    s = re.sub(r"(?<=\d)[ \t\u3000]+(?=\d)", "", s)
    vals = set()
    for m in _AR_NUM_RUN.finditer(s):
        try:
            v = float(m.group(0).replace(",", ""))
        except ValueError:
            continue
        j = m.end()
        while j < len(s) and s[j].isspace():
            j += 1
        unit = _BIG_UNIT.get(s[j:j + 1])
        if unit:
            v *= unit
        vals.add(v)
    for m in _CN_NUM_RUN.finditer(s):
        v = _cn_number(m.group(0))
        if v is None:
            continue
        j = m.end()
        while j < len(s) and s[j].isspace():
            j += 1
        unit = _BIG_UNIT.get(s[j:j + 1])
        if unit:
            v *= unit
        vals.add(v)
    return vals


def _same_number(a: float, b: float) -> bool:
    return a == b or abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))


def _numeric_hit(anchor: str, answer: str) -> bool:
    """题面数字锚是否在答案里**以同值**出现（不是子串）。"""
    vals = _numeric_values(anchor)
    if len(vals) != 1:                      # 解析不了 ⇒ 退回旧子串判据
        return anchor in (answer or "")
    target = next(iter(vals))
    return any(_same_number(target, v) for v in _numeric_values(answer))


def key_tokens(question: str) -> Dict[str, list]:
    """从题面抽锚：数字（去年份）、英文缩写、中文词块。"""
    nums = [n for n in _NUM.findall(question or "") if not _year(n)]
    abbrs = [a for a in _ABBR.findall(question or "")
             if not a.isdigit() and a.lower() not in _STOP_EN]
    cj = [c for c in _CJK.findall(question or "")
          if c not in _STOP and len(c) >= 2]
    return {"nums": nums, "abbrs": abbrs, "cjk": cj}


def question_kind(question: str) -> str:
    """题型：numeric（问数值）/ entity（问定义或实体）/ unknown。

    ★ 「表示什么」优先于「多少」：像「HTTP 431 表示什么，最多几个头」这种
      混合问法，主问是定义 ⇒ 走实体判据。
    """
    q = question or ""
    if _DEF_Q.search(q):
        return "entity"
    if _NUMERIC_Q.search(q):
        return "numeric"
    return "unknown"


def relevance(question: str, answer: str) -> Dict[str, Any]:
    """答案是否针对本题。返回 {verdict, reason, anchor, kind}。

    verdict:
      · `ok`      —— 命中题目锚 / 数值题给出了数
      · `suspect` —— 明显没针对本题（可用作降级依据）
      · `weak`    —— 无法判断（证据不足，**必须放行**）
      · `empty`   —— 答案为空
    """
    ans = answer or ""
    kind = question_kind(question)
    if not ans.strip():
        return {"verdict": "empty", "reason": "答案为空", "anchor": "", "kind": kind}

    if kind == "numeric":
        ok = bool(_DIGIT.search(ans))
        return {"verdict": "ok" if ok else "suspect",
                "reason": "数值题：答案%s给出数值" % ("已" if ok else "未"),
                "anchor": "digit", "kind": kind}

    tokens = key_tokens(question)
    nums = tokens["nums"]
    if nums:
        anchor = max(nums, key=len)
        hit = _numeric_hit(anchor, ans)
        return {"verdict": "ok" if hit else "suspect",
                "reason": "数字锚 %r %s答案（数值归一比较）"
                          % (anchor, "命中" if hit else "未命中"),
                "anchor": anchor, "kind": kind}

    abbrs = [a for a in tokens["abbrs"] if len(a) >= 3]
    if abbrs:
        anchor = abbrs[0]
        hit = anchor.lower() in ans.lower()
        return {"verdict": "ok" if hit else "suspect",
                "reason": "缩写锚 %r %s答案" % (anchor, "命中" if hit else "未命中"),
                "anchor": anchor, "kind": kind}

    cjk = tokens["cjk"]
    if cjk:
        anchor = max(cjk, key=len)[:4]
        hit = anchor in ans
        # 中文锚太弱：命不中只算 weak，不判 suspect
        return {"verdict": "ok" if hit else "weak",
                "reason": "中文锚 %r %s答案（弱判据，未命中不放行降级）"
                          % (anchor, "命中" if hit else "未命中"),
                "anchor": anchor, "kind": kind}

    return {"verdict": "weak", "reason": "题面无可用锚", "anchor": "", "kind": kind}


_REL_Q = re.compile(r"关系|如何理解|本质")
_REL_SUBQ = re.compile(r"^\s*子问题\s*\d+\s*[：:]")


def relation_focus(question: str, answer: str) -> Dict[str, Any]:
    """关系类问题是否给出了综合答案，而不是子问题清单。

    只抓明确形态：题目问关系/如何理解，答案却以「子问题N：」开头。
    这是盲评实测的 A/B 缺陷；不判语义对错。
    """
    q = str(question or "")
    a = str(answer or "")
    if not _REL_Q.search(q):
        return {"verdict": "n/a", "reason": "非关系类问题"}
    if _REL_SUBQ.search(a):
        return {"verdict": "blocked",
                "reason": "答案是子问题清单，不是关系综合答案"}
    return {"verdict": "ok", "reason": "未命中子问题清单形态"}


def agreement(tri_alpha: Optional[float]) -> Dict[str, Any]:
    """跨视角一致性够不够格。返回 {verdict, reason, alpha}。

    ★ 只做「够不够格」的判断，不解释 α 低的原因 —— 三层真实认知分歧
      本来就是这套系统要的东西，但**它必须影响「这条答案可不可信」**。
    """
    if tri_alpha is None:
        return {"verdict": "unknown", "reason": "无 α 读数", "alpha": None}
    try:
        a = float(tri_alpha)
    except (TypeError, ValueError):
        return {"verdict": "unknown", "reason": "α 非数值", "alpha": None}
    if a != a:                                  # NaN
        return {"verdict": "unknown", "reason": "α 为 NaN", "alpha": None}
    if a >= ALPHA_STRONG:
        return {"verdict": "ok", "reason": "α=%.3f ≥ %.3f" % (a, ALPHA_STRONG),
                "alpha": a}
    if a >= ALPHA_ACCEPT:
        return {"verdict": "tentative",
                "reason": "α=%.3f 在 [%.3f, %.3f)：只能算暂定"
                          % (a, ALPHA_ACCEPT, ALPHA_STRONG), "alpha": a}
    return {"verdict": "low",
            "reason": "α=%.3f < %.3f（低于 Krippendorff 下限）" % (a, ALPHA_ACCEPT),
            "alpha": a}


def evaluate(question: str, answer: str, tri_alpha: Optional[float] = None,
             qtype: str = "") -> Dict[str, Any]:
    """一次算完两道门。返回值直接进产物（`quality.answer_gates`）。

    ★★ 阻断权只有 `relevance` 有。`agreement`（α 低）**只做警示不阻断**：
       α 低是三层**真实认知分歧**（这套系统本来就要对撞），它不等于答案错。
       实测把 α 低直接算 blocked 会误杀 108 个正确答案（黄河长度 5464 千米、
       HTTP 404 Not Found 都对）。**拿不出来的证据不能当降级依据。**

    综合判定：
      · `blocked` —— relevance 明确不过（答案未针对本题 / 空）。有实证支撑。
      · `caveat`  —— 只有弱证据（答案未提中文锚、α 低、α 缺失）⇒ 放行但标记。
      · `pass`    —— 两道门都清楚通过。
    """
    rel = relevance(question, answer)
    agr = agreement(tri_alpha)
    focus = relation_focus(question, answer)
    if rel["verdict"] in ("suspect", "empty"):
        verdict = "blocked"
    elif focus["verdict"] == "blocked":
        verdict = "blocked"
    elif rel["verdict"] == "weak" or agr["verdict"] in ("low", "tentative",
                                                        "unknown"):
        verdict = "caveat"
    else:
        verdict = "pass"
    return {
        "schema": "dgtf.answer_gates.v1",
        "verdict": verdict,
        "relevance": rel,
        "agreement": agr,
        "focus": focus,
        "qtype": qtype or "",
        # ★ 被评估文本指纹：出口据此与最终答案对齐（不改判定）。
        "answer_sha": answer_digest(answer),
        "answer_chars": len(str(answer or "")),
    }


def should_block(gates: Dict[str, Any]) -> bool:
    """这门是否要求把 answer_ready 降级（调用方按配置决定要不要用）。"""
    return str((gates or {}).get("verdict")) == "blocked"


def block_reason(gates: Dict[str, Any]) -> str:
    """降级原因（写进 answer_ready_reason，便于审计）。"""
    g = gates or {}
    rel = (g.get("relevance") or {})
    agr = (g.get("agreement") or {})
    parts = []
    if rel.get("verdict") in ("suspect", "empty"):
        parts.append("答案未针对本题（%s）" % rel.get("reason", ""))
    _focus = g.get("focus") or {}
    if _focus.get("verdict") == "blocked":
        parts.append(str(_focus.get("reason") or "关系答案未综合"))
    if agr.get("verdict") == "low":
        parts.append("跨视角一致性不足（%s）" % agr.get("reason", ""))
    return "；".join(parts) or "答案门未通过"


def align_final_answer(result: dict, at: str = "final_answer_frozen",
                       logger=None) -> Dict[str, Any]:
    """最终答案定型后重算答案门，并把两枚指纹写进产物。

    ★ 为什么需要：`answer_summary` 在打包之后仍会被 `restore_early_answer`
      / `answer_at_stop` / 契约修复改写。门禁若在改写前评估，产物就会出现
      「正文含锚，却记 relevance=suspect」的时序错位（2026-12-01 经济真跑）。
    ★ 只重算**读数**：判定规则、阈值、block 语义都不变；不把 blocked 改
      pass，也不撤销打包阶段已经发生的降级。是否降级仍由
      `quality.answer_gates_block`（打包阶段登记的配置）决定。
    ★ 副作用：原地更新 `result` 的 4 个读数键，其余字段只读。
    """
    if not isinstance(result, dict):
        return {}
    q = result.get("quality")
    # 门禁被显式关闭（打包阶段既不写 gates 也不写开关）⇒ 出口不补算，
    # 保持 `output.answer_gates.enabled=false` 的既有语义。
    if not isinstance(q, dict) or ("answer_gates" not in q
                                   and "answer_gates_block" not in q):
        return {"skipped": "answer_gates_not_enabled"}
    asum = result.get("answer_summary")
    if not isinstance(asum, dict):
        asum = q.get("answer_summary") if isinstance(
            q.get("answer_summary"), dict) else {}
    if not isinstance(asum, dict):
        asum = {}
    final_text = str(asum.get("answer") or "")
    final_sha = answer_digest(final_text)
    prev = q.get("answer_gates")
    if not isinstance(prev, dict):
        prev = {}
    prev_sha = str(prev.get("answer_sha") or "")
    _sha_src = "answer_gates" if prev_sha else ""
    if not prev_sha:
        prev_sha = str((result.get("early_solve") or {}).get("answer_sha") or "")
        _sha_src = "early_solve" if prev_sha else ""
    new = evaluate(str(result.get("question") or ""), final_text,
                   q.get("tri_alpha"), str(asum.get("question_type") or ""))
    _prev_rel = prev.get("relevance") if isinstance(
        prev.get("relevance"), dict) else {}
    align = {
        "schema": "dgtf.answer_gates_alignment.v1",
        "at": str(at or "final_answer_frozen"),
        "question_sha": answer_digest(str(result.get("question") or "")),
        "evaluated_sha": prev_sha,
        "evaluated_sha_source": _sha_src,
        "evaluated_chars": int(prev.get("answer_chars") or 0),
        "final_sha": final_sha,
        "final_chars": len(final_text),
        "aligned": bool(final_sha and prev_sha and final_sha == prev_sha),
        "evaluated_at": str(q.get("answer_gates_recomputed_at") or ""),
        "previous_verdict": str(prev.get("verdict") or ""),
        "previous_relevance": str(_prev_rel.get("verdict") or ""),
        "previous_reason": str(_prev_rel.get("reason") or ""),
        "final_verdict": str(new.get("verdict") or ""),
        "final_relevance": str((new.get("relevance") or {}).get("verdict") or ""),
        "final_reason": str((new.get("relevance") or {}).get("reason") or ""),
        "verdict_changed": (str(prev.get("verdict") or "")
                            != str(new.get("verdict") or "")),
        "recomputed": True,
    }
    result["answer_gates_alignment"] = align
    q["answer_gates_alignment"] = dict(align)
    q["answer_gates"] = new
    q["answer_gates_recomputed_at"] = str(at or "final_answer_frozen")
    # block 配置下的最终降级：沿用打包阶段写入的开关，不新增阈值。
    if bool(q.get("answer_gates_block")) and should_block(new):
        _why = block_reason(new)
        asum["answer_ready"] = False
        q["answer_ready"] = False
        q["answer_ready_reason"] = _why
        asum["answer_ready_reason"] = _why
        _dt = result.get("decision_trace")
        if isinstance(_dt, dict):
            _dt["answer_ready"] = False
            _dt["answer_ready_reason"] = _why
        align["blocked_at_final"] = True
    if logger is not None:
        try:
            logger.info(
                "[答案门·对齐] 评估=%s(%s) 最终=%s aligned=%s verdict %s→%s",
                prev_sha or "-", _sha_src or "-", final_sha or "-",
                align["aligned"], align["previous_verdict"] or "-",
                align["final_verdict"] or "-")
        except Exception:  # noqa: BLE001
            pass
    return align
