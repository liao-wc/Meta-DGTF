#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
元 DGTF · v1.0

一个 DGTF 类，四个入口。

    从 0 进入    → 修行
    从 1 进入    → 研究
    从 both 进入 → 对撞
    从 all 进入  → 元

方法唯一：阴阳展开 → 对偶判断 → ing → & → view
对象逐层变大：问题 → 两个view → 三个view

0/1 具有两个维度：
    属性  —— 它的本性偏向哪端
    位置  —— 它在此刻落在哪端
两者不一致的地方，是 & 的出生地。
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
import time
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import openai

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False

try:
    import jieba
    HAS_JIEBA = True
except ImportError:
    HAS_JIEBA = False


__version__ = "1.0"

logger = logging.getLogger("dgtf")


# ============================================================
# 常量
# ============================================================
KINDS = {
    "concept": "概念", "event": "事件", "person": "人", "object": "物品",
    "startpoint": "新起点", "question": "探针问题", "thread": "悬空线头",
    "meta": "元反思", "other": "其他",
}

AMP_TYPES = {
    "logical": "逻辑性",
    "ontological": "存在论",
    "structural": "结构性",
    "axiological": "价值性",
    "pseudo": "伪合",
}

_STOPWORDS = set(
    "的了是在和与或及之于以及为此则就也都还但而所以因为如果那么这那这些那些"
    "一种一个进行已经可以通过我们你们他们它们什么怎么如何为何哪些这个那个哪个"
)


def _tokenize(text: str) -> List[str]:
    if not text:
        return []
    text = re.sub(r"[^\u4e00-\u9fa5a-zA-Z0-9]", "", str(text))
    if not text:
        return []
    if HAS_JIEBA:
        return [t for t in jieba.cut(text) if len(t) >= 2 and t not in _STOPWORDS]
    return [text[i:i+2] for i in range(len(text) - 1)]


def _kw(text: str, top_n: int = 8) -> set:
    toks = _tokenize(text)
    if not toks:
        return set()
    from collections import Counter
    return {k for k, _ in Counter(toks).most_common(top_n * 2)}


def _similar(a: str, b: str, threshold: float = 0.75) -> bool:
    a = (a or "").strip()
    b = (b or "").strip()
    if not a or not b:
        return False
    if a == b:
        return True
    if min(len(a), len(b)) <= 8:
        return a in b or b in a
    ka, kb = _kw(a), _kw(b)
    if not ka or not kb:
        return a == b
    return len(ka & kb) / max(len(ka), len(kb)) >= threshold


# ============================================================
# 数据结构
# ============================================================
@dataclass
class Candidate:
    """候选 = 属性 + 位置。

    属性 = 本性偏向哪端
    位置 = 此刻落在哪端
    不一致时，是 & 的候选。
    """
    desc: str
    kind: str = "concept"

    attribute: str = "0"       # "0" | "1" | "both"
    position: str = "0"        # "0" | "1" | "both"

    why_attribute: str = ""
    why_position: str = ""

    @property
    def is_amp_candidate(self) -> bool:
        return self.attribute != self.position

    def to_dict(self) -> dict:
        d = asdict(self)
        d["is_amp_candidate"] = self.is_amp_candidate
        return d


@dataclass
class Amp:
    """& 印记：不可消解的对立统一。"""
    desc: str
    type: str = "ontological"
    source: str = ""           # 来自哪一层
    note: str = ""


@dataclass
class Thread:
    """悬空线头：还没走完的方向。"""
    desc: str
    kind: str = "thread"


@dataclass
class View:
    """一次 DGTF 运行的全部形状。"""
    entry: str                       # "0" | "1" | "both" | "all"
    # 过程产物
    anchor: str = ""                 # 锚点重述
    candidates: List[dict] = field(default_factory=list)
    collision: str = ""              # ing 输出
    amps: List[dict] = field(default_factory=list)
    threads: List[dict] = field(default_factory=list)
    # 终态显化
    rendered: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Pool:
    """一层的沉淀。只装这一层新增的。"""
    amps: List[dict] = field(default_factory=list)
    threads: List[dict] = field(default_factory=list)
    meta: List[str] = field(default_factory=list)

    def merge(self, amps: List[dict], threads: List[dict], meta: List[str]):
        for a in amps:
            if not any(_similar(a.get("desc", ""), x.get("desc", ""), 0.9)
                       for x in self.amps):
                self.amps.append(a)
        for t in threads:
            if not any(_similar(t.get("desc", ""), x.get("desc", ""), 0.9)
                       for x in self.threads):
                self.threads.append(t)
        for m in meta:
            if m and m not in self.meta:
                self.meta.append(m)

    def to_dict(self) -> dict:
        return {"amps": self.amps, "threads": self.threads, "meta": self.meta}


@dataclass
class Input:
    """一次 DGTF 的输入。"""
    question: Optional[str] = None            # 最底层：问题本身
    upstream_views: List[View] = field(default_factory=list)   # 上层：上游 view
    upstream_pools: List[Pool] = field(default_factory=list)   # 上层：上游池

    @property
    def is_base(self) -> bool:
        return self.question is not None


# ============================================================
# LLM 调用
# ============================================================
class LLM:
    def __init__(self, config: dict):
        api_cfg = config["api"]
        key = (os.getenv("DGTF_API_KEY") or os.getenv("OPENAI_API_KEY")
               or api_cfg.get("key") or "").strip()
        if not key:
            raise RuntimeError("未找到 API Key。请设置 DGTF_API_KEY。")
        self.client = openai.OpenAI(
            api_key=key,
            base_url=api_cfg.get("base_url", "https://api.deepseek.com/v1"),
            timeout=api_cfg.get("timeout", 180),
        )
        self.default_model = api_cfg.get("default_model", "deepseek-chat")
        self.reasoner_model = api_cfg.get("reasoner_model", "deepseek-reasoner")
        self.max_retries = int(api_cfg.get("max_retries", 3))
        self.backoff = float(api_cfg.get("retry_backoff", 1.8))
        self.total_calls = 0
        self.total_tokens = 0

    @staticmethod
    def _is_reasoner(name: str) -> bool:
        n = (name or "").lower()
        return "reasoner" in n or "-r1" in n or "reasoning" in n

    def call(self, system: str, user: str,
             temperature: float = 0.6, max_tokens: int = 3000,
             json_mode: bool = False,
             model: Optional[str] = None) -> str:
        model = model or self.default_model
        is_r = self._is_reasoner(model)
        kwargs: Dict[str, Any] = {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "max_tokens": max_tokens,
        }
        if not is_r:
            kwargs["temperature"] = temperature
            if json_mode:
                kwargs["response_format"] = {"type": "json_object"}
        if json_mode:
            system += "\n\n【重要】只输出一个合法 JSON 对象，不要任何其他文字。"
            if is_r:
                system += "\n【再次强调】必须能被 json.loads 直接解析。"
            kwargs["messages"][0]["content"] = system
        if is_r:
            kwargs["max_tokens"] = max(max_tokens, 4000)

        last_err = None
        for attempt in range(1, self.max_retries + 1):
            try:
                resp = self.client.chat.completions.create(**kwargs)
                content = resp.choices[0].message.content or ""
                usage = getattr(resp, "usage", None)
                if usage:
                    self.total_tokens += getattr(usage, "total_tokens", 0) or 0
                self.total_calls += 1
                if content.strip():
                    return content
                if attempt < self.max_retries:
                    time.sleep(self.backoff ** attempt)
                    continue
                return ""
            except Exception as e:
                last_err = e
                logger.warning("调用失败(%d/%d): %s", attempt, self.max_retries, e)
                if attempt < self.max_retries:
                    time.sleep(self.backoff ** attempt)
        raise RuntimeError(f"LLM 连续失败: {last_err}")

    @staticmethod
    def parse_json(raw: str) -> Optional[dict]:
        if not raw:
            return None
        raw = raw.strip()
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            pass
        s, e = raw.find("{"), raw.rfind("}")
        if s != -1 and e > s:
            chunk = raw[s:e+1]
            try:
                return json.loads(chunk)
            except json.JSONDecodeError:
                try:
                    fixed = re.sub(r",\s*([}\]])", r"\1", chunk)
                    return json.loads(fixed)
                except Exception:
                    return None
        return None


# ============================================================
# DGTF 核心
# ============================================================
class DGTF:
    """一次 DGTF 运行。

    方法唯一，对象逐层变大。
    entry 决定从哪一端进入。
    """

    def __init__(self, entry: str, llm: LLM, config: dict):
        assert entry in ("0", "1", "both", "all")
        self.entry = entry
        self.llm = llm
        self.config = config
        self.verbose = config["output"].get("verbose", True)
        self.show_dual = config["output"].get("show_dual_judge", True)

    def vp(self, *args):
        if self.verbose:
            print(*args)

    # ---------- 主入口 ----------
    def run(self, inp: Input, pool: Pool) -> View:
        view = View(entry=self.entry)

        # 1. 锚点重述
        anchor = self._re_anchor(inp, pool)
        view.anchor = anchor
        self.vp(f"\n🪞 [锚点] {anchor}")

        # 2. 阴阳展开
        candidates = self._expand(inp, pool, anchor)
        self.vp(f"   📋 展开候选 {len(candidates)} 条")

        # 3. 对偶判断
        candidates = self._dual_judge(candidates, inp, anchor)
        view.candidates = [c.to_dict() for c in candidates]

        amp_from_dual = [c for c in candidates if c.is_amp_candidate]
        self.vp(f"   🔮 & 候选 {len(amp_from_dual)} 条（属性≠位置）")

        # 4. ing 对撞
        collision = self._ing(candidates, inp, anchor)
        view.collision = collision
        self.vp(f"   🔥 ing 输出 {len(collision)} 字")

        # 5. & 沉淀
        amps, threads, meta = self._he(collision, amp_from_dual, pool)
        view.amps = amps
        view.threads = threads

        # 6. 显化为 view
        view.rendered = self._render(view, inp)

        # 7. 回流到池（默认全留）
        pool.merge(amps, threads, meta)

        return view

    # ---------- 锚点重述 ----------
    def _re_anchor(self, inp: Input, pool: Pool) -> str:
        if inp.is_base:
            base = inp.question
            ctx = "（第一层，池为空）"
        else:
            base = "；".join(
                f"[{v.entry}] {v.rendered[:120]}" for v in inp.upstream_views
            )
            ctx = "；".join(
                f"&{len(p.amps)} 线头{len(p.threads)}" for p in inp.upstream_pools
            ) or "（无上游池）"
        if pool.amps or pool.threads:
            ctx += f"；本层池 &{len(pool.amps)} 线头{len(pool.threads)}"

        system = (
            "你是【锚点重述者】。\n"
            "把输入重述成当下要处理的那个问题/处境。\n"
            "不改变本质，只让它成为'此刻的问题'。\n"
            "输出一句话，≤80 字，不要 JSON，不要解释。"
        )
        user = f"【输入】\n{base}\n\n【上下文】\n{ctx}"
        try:
            out = self.llm.call(system, user, 0.3, 300)
            return out.strip().split("\n")[0][:120]
        except Exception:
            return base[:120]

    # ---------- 阴阳展开 ----------
    def _expand(self, inp: Input, pool: Pool, anchor: str) -> List[Candidate]:
        if inp.is_base:
            return self._expand_from_question(inp.question, pool, anchor)
        else:
            return self._expand_from_views(inp.upstream_views, pool, anchor)

    def _expand_from_question(self, question: str, pool: Pool,
                               anchor: str) -> List[Candidate]:
        # entry 决定先让谁说话
        if self.entry == "0":
            order = [("阴", self._yin_prompt(anchor, pool)),
                     ("阳", self._yang_prompt(anchor, pool))]
        else:  # entry == "1"
            order = [("阳", self._yang_prompt(anchor, pool)),
                     ("阴", self._yin_prompt(anchor, pool))]

        pool_text = self._pool_text(pool)
        seen = []
        out: List[Candidate] = []

        for label, prompt in order:
            self.vp(f"\n💧 [{label}视角]")
            user = (
                f"【原始问题】\n{question}\n\n"
                f"【锚点重述】\n{anchor}\n\n"
                f"【池】\n{pool_text}"
            )
            try:
                raw = self.llm.call(prompt, user, 0.9, 1500)
            except Exception as e:
                logger.warning("展开失败: %s", e)
                continue
            self.vp(f"   {raw[:200]}")
            for line in raw.splitlines():
                c = self._parse_candidate_line(line)
                if not c:
                    continue
                if any(_similar(c.desc, s, 0.85) for s in seen):
                    continue
                seen.append(c.desc)
                out.append(c)
        return out

    def _expand_from_views(self, views: List[View], pool: Pool,
                            anchor: str) -> List[Candidate]:
        """对撞/元：从上游 view 之间提取关系候选。"""
        views_text = "\n\n".join(
            f"【view-{i+1}｜entry={v.entry}】\n{v.rendered}"
            for i, v in enumerate(views)
        )
        pool_text = self._pool_text(pool)

        if self.entry == "both":
            system = (
                "你处于【对撞 · 阴视角】。\n"
                "两个 view 已经给出。\n"
                "从两个 view 的**关系**里，找出还没对齐、还有张力、"
                "还不成形的部分。\n"
                "候选是'关系'，不是'立场'。\n"
                "输出 4-6 条。\n"
                "每行格式：- [kind] 描述（20-80字）"
            )
        else:  # all
            system = (
                "你处于【元 · 阴视角】。\n"
                "三个 view 已经给出，代表'全部'。\n"
                "从'全部这个整体'与'每一个局部'之间，找出还没被看见的部分。\n"
                "候选是'整体与局部的关系'，不是内容。\n"
                "输出 4-6 条。\n"
                "每行格式：- [kind] 描述（20-80字）"
            )
        user = f"【原始问题】\n{anchor}\n\n{views_text}\n\n【池】\n{pool_text}"
        try:
            raw = self.llm.call(system, user, 0.9, 1500)
        except Exception as e:
            logger.warning("展开失败: %s", e)
            return []
        return [c for c in (self._parse_candidate_line(l)
                            for l in raw.splitlines()) if c]

    def _yin_prompt(self, anchor: str, pool: Pool) -> str:
        return (
            "你处于【0 · 阴视角】。\n"
            "0 是尚未显形的那一面。\n"
            f"从锚点里看出去，找出还没显形的部分。\n"
            "输出 4-6 条。\n"
            "每行格式：- [kind] 描述（20-80字）\n"
            "kind: concept/event/person/object/startpoint/question/thread/other\n"
            "不要解释，不要标题。"
        )

    def _yang_prompt(self, anchor: str, pool: Pool) -> str:
        return (
            "你处于【1 · 阳视角】。\n"
            "1 是已经显形的那一面。\n"
            f"从锚点里看出去，找出已经显形的部分。\n"
            "输出 4-6 条。\n"
            "每行格式：- [kind] 描述（20-80字）\n"
            "kind: concept/event/person/object/startpoint/question/thread/other\n"
            "不要解释，不要标题。"
        )

    def _pool_text(self, pool: Pool) -> str:
        lines = []
        if pool.amps:
            lines.append("& 印记：")
            for a in pool.amps[-8:]:
                lines.append(f"  - {a.get('desc','')}")
        if pool.threads:
            lines.append("悬空线头：")
            for t in pool.threads[-8:]:
                lines.append(f"  - {t.get('desc','')}")
        return "\n".join(lines) or "（空）"

    @staticmethod
    def _parse_candidate_line(line: str) -> Optional[Candidate]:
        line = line.strip()
        m = re.match(r"^[-•·]\s*(?:\[(\w+)\]\s*)?(.+)$", line)
        if not m:
            return None
        kind = (m.group(1) or "concept").lower()
        if kind not in KINDS:
            kind = "concept"
        desc = re.sub(r"[。；;]+$", "", m.group(2).strip()).strip()
        if not desc or len(desc) < 5 or len(desc) > 200:
            return None
        if desc.count("?") > 2 or desc.count("...") > 1:
            return None
        return Candidate(desc=desc, kind=kind)

    # ---------- 对偶判断 ----------
    def _dual_judge(self, candidates: List[Candidate],
                     inp: Input, anchor: str) -> List[Candidate]:
        if not candidates:
            return []
        cand_text = "\n".join(
            f"{i+1}. [{c.kind}] {c.desc}" for i, c in enumerate(candidates)
        )
        system = (
            "你是【对偶判断者】。\n"
            "对每个候选，从两个维度判断：\n"
            "  属性：它的本性偏向哪端？（0/1/both）\n"
            "  位置：它此刻落在哪端？（0/1/both）\n"
            "两者可以不一致。不一致说明这个候选里有张力。\n"
            "both 表示两端对称且都不可去除。\n"
            "严格 JSON：\n"
            '{"judgments":[{"idx":1,"attribute":"0|1|both",'
            '"position":"0|1|both","why_attribute":"≤30字",'
            '"why_position":"≤30字"}]}'
        )
        user = (
            f"【原始问题/处境】\n{anchor}\n\n"
            f"【候选列表】\n{cand_text}"
        )
        try:
            raw = self.llm.call(system, user, 0.3, 3000,
                                 json_mode=True)
        except Exception as e:
            logger.warning("对偶判断失败: %s", e)
            return candidates

        data = self.llm.parse_json(raw) or {}
        judgments = data.get("judgments", [])
        jmap = {}
        for j in judgments:
            if not isinstance(j, dict):
                continue
            try:
                idx = int(j.get("idx", 0))
            except (ValueError, TypeError):
                continue
            jmap[idx] = j

        for i, c in enumerate(candidates, 1):
            j = jmap.get(i)
            if not j:
                continue
            a = str(j.get("attribute", "0")).lower()
            p = str(j.get("position", "0")).lower()
            c.attribute = a if a in ("0", "1", "both") else "0"
            c.position = p if p in ("0", "1", "both") else "0"
            c.why_attribute = str(j.get("why_attribute", ""))[:200]
            c.why_position = str(j.get("why_position", ""))[:200]

            if self.show_dual:
                self.vp(
                    f"   [{i}] {c.desc[:50]}\n"
                    f"       属性={c.attribute}（{c.why_attribute}）\n"
                    f"       位置={c.position}（{c.why_position}）"
                    + ("  ⚡&候选" if c.is_amp_candidate else "")
                )
        return candidates

    # ---------- ing 对撞 ----------
    def _ing(self, candidates: List[Candidate],
              inp: Input, anchor: str) -> str:
        if not candidates:
            return ""
        amp_cands = [c for c in candidates if c.is_amp_candidate]
        normal = [c for c in candidates if not c.is_amp_candidate]

        cand_text = "\n".join(f"- [{c.attribute}×{c.position}] {c.desc}"
                                for c in normal)
        amp_text = "\n".join(f"- {c.desc}（{c.why_attribute}｜{c.why_position}）"
                                for c in amp_cands) or "（无）"

        if inp.is_base:
            object_desc = "这个问题里的 0 和 1"
        elif self.entry == "both":
            object_desc = "两个 view 之间的张力"
        else:
            object_desc = "整体与局部之间的张力"

        system = (
            "你处于【ing · 对撞】。\n"
            f"对撞的对象是：{object_desc}\n"
            "按六步展开：\n"
            "一、让两端各自把话说完\n"
            "二、各推到极端\n"
            "三、找反转点\n"
            "四、让对撞生成新东西（不是折中，是生成）\n"
            "五、标出撞不动的地方（用 '&' 标记）\n"
            "六、回到原始问题/处境\n"
            "语气：清醒、克制，不煽情，不客服。"
        )
        user = (
            f"【原始问题/处境】\n{anchor}\n\n"
            f"【普通候选】\n{cand_text}\n\n"
            f"【& 候选（属性≠位置）】\n{amp_text}"
        )
        try:
            return self.llm.call(system, user, 0.7, 4000,
                                  model=self.llm.reasoner_model)
        except Exception as e:
            logger.warning("ing 失败: %s", e)
            return ""

    # ---------- & 沉淀 ----------
    def _he(self, collision: str, amp_candidates: List[Candidate],
             pool: Pool) -> Tuple[List[dict], List[dict], List[str]]:
        if not collision:
            return [], [], []
        existing = self._pool_text(pool)
        amp_hint = "\n".join(f"- {c.desc}" for c in amp_candidates) or "（无）"

        system = (
            "你处于【& · 阴阳结合】。\n"
            "从 ing 输出里沉淀出'撞不开'的东西。\n"
            "一、& 印记（2-4 条）：\n"
            "   每条标注类型：logical/ontological/structural/"
            "axiological/pseudo\n"
            "二、悬空线头（可选）：还没走完的方向\n"
            "三、元反思（可选）\n"
            "严格 JSON：\n"
            '{"amps":[{"desc":"≤60字","type":"ontological"}],'
            '"threads":["..."],"meta":["..."]}'
        )
        user = (
            f"【ing 输出】\n{collision}\n\n"
            f"【属性≠位置的 & 候选】\n{amp_hint}\n\n"
            f"【已存在的 & 与线头】\n{existing}"
        )
        try:
            raw = self.llm.call(system, user, 0.3, 2000, json_mode=True)
        except Exception as e:
            logger.warning("& 失败: %s", e)
            return [], [], []

        data = self.llm.parse_json(raw) or {}
        amps_in = data.get("amps", [])
        threads_in = data.get("threads", [])
        meta_in = data.get("meta", [])

        amps = []
        for a in amps_in:
            if not isinstance(a, dict):
                continue
            desc = str(a.get("desc", "")).strip()[:200]
            if not desc or len(desc) < 5:
                continue
            t = str(a.get("type", "ontological")).lower()
            if t not in AMP_TYPES:
                t = "ontological"
            amps.append({"desc": desc, "type": t, "source": self.entry})

        threads = []
        for t in threads_in:
            desc = str(t).strip()[:200]
            if not desc or len(desc) < 5:
                continue
            threads.append({"desc": desc, "kind": "thread"})

        meta = [str(m).strip()[:200] for m in meta_in if str(m).strip()]

        for a in amps:
            self.vp(f"   & [{AMP_TYPES[a['type']]}] {a['desc']}")
        for t in threads:
            self.vp(f"   ... {t['desc']}")

        return amps, threads, meta

    # ---------- 显化 ----------
    def _render(self, view: View, inp: Input) -> str:
        if inp.is_base:
            question = inp.question
        else:
            question = view.anchor

        cand_lines = []
        for c in view.candidates:
            tag = f"[{c['attribute']}×{c['position']}]"
            mark = "  ⚡&" if c.get("is_amp_candidate") else ""
            cand_lines.append(f"  {tag} {c['desc']}{mark}")

        amp_lines = [f"  - [{AMP_TYPES.get(a['type'],'?')}] {a['desc']}"
                     for a in view.amps]
        thread_lines = [f"  ... {t['desc']}" for t in view.threads]

        section_label = {
            "0": "修行",
            "1": "研究",
            "both": "对撞",
            "all": "元",
        }[view.entry]

        lines = [
            f"━━━ {section_label} · entry={view.entry} ━━━",
            "",
            f"【锚点】{view.anchor}",
            "",
            "【候选】",
            *(cand_lines or ["  （无）"]),
            "",
            "【ing 对撞】",
            view.collision or "（无）",
            "",
            "【& 印记】",
            *(amp_lines or ["  （无）"]),
            "",
            "【悬空线头】",
            *(thread_lines or ["  （无）"]),
        ]
        return "\n".join(lines)


# ============================================================
# 元 DGTF：编排
# ============================================================
class MetaDGTF:
    """元 DGTF = DGTF 的 DGTF。

    默认全走全留。
    每一步都保留用户可选。
    """

    def __init__(self, config: dict):
        self.config = config
        self.llm = LLM(config)
        self.pools: Dict[str, Pool] = {
            "0":    Pool(),
            "1":    Pool(),
            "both": Pool(),
            "all":  Pool(),
        }
        self.verbose = config["output"].get("verbose", True)

    def vp(self, *args):
        if self.verbose:
            print(*args)

    def run(self, question: str,
            route: Optional[List[str]] = None,
            keep: Optional[Dict[str, str]] = None) -> dict:
        """
        route: 走哪些入口。默认 ["0", "1", "both", "all"]
               可选如 ["0"] / ["0","1"] / ["0","1","both"]
        keep:  留哪些。默认全留。
               {"0":"all","1":"all","both":"all","all":"all"}
               也可 {"0":"none"} / {"0":"amps"} / ...
        """
        route = route or ["0", "1", "both", "all"]
        keep = keep or {k: "all" for k in route}

        results = {}

        # ---------- 第 1 层：单子 DGTF ----------
        if "0" in route:
            self.vp(f"\n{'═'*60}\n【0】修行 DGTF\n{'═'*60}")
            inp = Input(question=question)
            view = DGTF("0", self.llm, self.config).run(
                inp, self.pools["0"])
            results["0"] = view
            self._apply_keep(self.pools["0"], keep.get("0", "all"))

        if "1" in route:
            self.vp(f"\n{'═'*60}\n【1】研究 DGTF\n{'═'*60}")
            inp = Input(question=question)
            view = DGTF("1", self.llm, self.config).run(
                inp, self.pools["1"])
            results["1"] = view
            self._apply_keep(self.pools["1"], keep.get("1", "all"))

        # ---------- 第 2 层：对撞 DGTF ----------
        if "both" in route:
            if "0" in results and "1" in results:
                self.vp(f"\n{'═'*60}\n【both】对撞 DGTF\n{'═'*60}")
                inp = Input(
                    upstream_views=[results["0"], results["1"]],
                    upstream_pools=[self.pools["0"], self.pools["1"]],
                )
                view = DGTF("both", self.llm, self.config).run(
                    inp, self.pools["both"])
                results["both"] = view
                self._apply_keep(self.pools["both"], keep.get("both", "all"))
            else:
                self.vp("   ⚠️ 对撞需要修行+研究，跳过")

        # ---------- 第 3 层：元 DGTF ----------
        if "all" in route:
            upstream_views = [results[k] for k in ("0", "1", "both")
                              if k in results]
            if len(upstream_views) >= 2:
                self.vp(f"\n{'═'*60}\n【all】元 DGTF\n{'═'*60}")
                inp = Input(
                    upstream_views=upstream_views,
                    upstream_pools=[self.pools[k] for k in ("0", "1", "both")
                                    if k in results],
                )
                view = DGTF("all", self.llm, self.config).run(
                    inp, self.pools["all"])
                results["all"] = view
                self._apply_keep(self.pools["all"], keep.get("all", "all"))
            else:
                self.vp("   ⚠️ 元需要至少两个上游 view，跳过")

        return {
            "question": question,
            "route": route,
            "keep": keep,
            "views": {k: v.to_dict() for k, v in results.items()},
            "pools": {k: p.to_dict() for k, p in self.pools.items()},
            "llm_calls": self.llm.total_calls,
            "llm_tokens": self.llm.total_tokens,
        }

    @staticmethod
    def _apply_keep(pool: Pool, mode: str):
        """根据 keep 模式调整池。默认 all。"""
        if mode == "none":
            pool.amps = []
            pool.threads = []
            pool.meta = []
        elif mode == "amps":
            pool.threads = []
            pool.meta = []
        elif mode == "threads":
            pool.amps = []
            pool.meta = []
        # "all" → 不动


# ============================================================
# 保存
# ============================================================
def save_result(result: dict, save_dir: str = "outputs") -> Path:
    d = Path(save_dir)
    d.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_q = "".join(c for c in result["question"][:20]
                     if c.isalnum() or c in "，。？ ") or "question"
    md = d / f"{ts}_{safe_q}.md"

    with open(md, "w", encoding="utf-8") as f:
        f.write(f"# 元 DGTF · {result['question']}\n\n")
        f.write(f"**时间**: {datetime.now().isoformat()}\n\n")
        f.write(f"**路由**: {' → '.join(result['route'])}\n\n")
        f.write(f"**保留**: {result['keep']}\n\n")
        f.write(f"**资源**: {result['llm_calls']} 次 LLM | "
                f"{result['llm_tokens']} tokens\n\n")
        f.write("---\n\n")

        for key in ("0", "1", "both", "all"):
            v = result["views"].get(key)
            if not v:
                continue
            f.write(f"## {key}\n\n")
            f.write(f"**锚点**：{v['anchor']}\n\n")
            f.write(f"**候选**：\n")
            for c in v["candidates"]:
                tag = f"[{c['attribute']}×{c['position']}]"
                mark = " ⚡" if c.get("is_amp_candidate") else ""
                f.write(f"- {tag} {c['desc']}{mark}\n")
            f.write(f"\n**ing 对撞**：\n\n{v['collision']}\n\n")
            f.write(f"**& 印记**：\n")
            for a in v["amps"]:
                f.write(f"- [{AMP_TYPES.get(a.get('type',''),'?')}] "
                        f"{a.get('desc','')}\n")
            f.write(f"\n**悬空线头**：\n")
            for t in v["threads"]:
                f.write(f"- {t.get('desc','')}\n")
            f.write("\n---\n\n")

        f.write("## 池\n\n")
        for k, p in result["pools"].items():
            f.write(f"### {k} 池\n\n")
            f.write(f"- & 印记 {len(p['amps'])} 条\n")
            f.write(f"- 悬空线头 {len(p['threads'])} 条\n\n")

    print(f"📁 已保存: {md}")
    return md


# ============================================================
# 默认配置
# ============================================================
DEFAULT_CONFIG = {
    "api": {
        "key": "",
        "base_url": os.getenv("DGTF_BASE_URL", "https://api.deepseek.com/v1"),
        "default_model": os.getenv("DGTF_MODEL", "deepseek-chat"),
        "reasoner_model": os.getenv("DGTF_REASONER_MODEL", "deepseek-reasoner"),
        "timeout": 180, "max_retries": 3, "retry_backoff": 1.8,
    },
    "output": {
        "save_dir": "outputs",
        "verbose": True,
        "show_dual_judge": True,
    },
}


def _deep_merge(base, override):
    r = dict(base)
    for k, v in override.items():
        if k in r and isinstance(r[k], dict) and isinstance(v, dict):
            r[k] = _deep_merge(r[k], v)
        else:
            r[k] = v
    return r


def load_config(path: str) -> dict:
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if HAS_YAML and Path(path).exists():
        with open(path, "r", encoding="utf-8") as f:
            user_cfg = yaml.safe_load(f) or {}
        cfg = _deep_merge(cfg, user_cfg)
    return cfg


# ============================================================
# 主入口
# ============================================================
def main():
    parser = argparse.ArgumentParser(
        description=f"元 DGTF v{__version__}")
    parser.add_argument("question", nargs="*", help="问题")
    parser.add_argument("-c", "--config", default="dgtf_config.yaml")
    parser.add_argument("--route", default="0,1,both,all",
                        help="走哪些入口，逗号分隔。"
                             "默认 0,1,both,all")
    parser.add_argument("--keep", default="",
                        help="保留模式。如 '0:none,1:amps'。"
                             "默认全留")
    parser.add_argument("--quiet", action="store_true", help="关闭 verbose")
    parser.add_argument("--debug", action="store_true", help="调试日志")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    for n in ("httpx", "httpxcore", "openai", "urllib3"):
        logging.getLogger(n).setLevel(logging.WARNING)

    cfg = load_config(args.config)
    if args.quiet:
        cfg["output"]["verbose"] = False

    route = [x.strip() for x in args.route.split(",") if x.strip()]
    keep = {}
    if args.keep:
        for piece in args.keep.split(","):
            if ":" in piece:
                k, v = piece.split(":", 1)
                keep[k.strip()] = v.strip()

    meta = MetaDGTF(cfg)

    if args.question:
        question = " ".join(args.question)
    else:
        try:
            question = input("你问> ").strip()
        except (EOFError, KeyboardInterrupt):
            return
        if not question:
            return

    print(f"\n{'═'*60}")
    print(f"元 DGTF · {question}")
    print(f"{'═'*60}")
    print(f"路由：{' → '.join(route)}")
    if keep:
        print(f"保留：{keep}")
    print(f"{'═'*60}")

    result = meta.run(question, route=route, keep=keep)

    print(f"\n{'═'*60}")
    print(f"完成 | {result['llm_calls']} 次 LLM | "
          f"{result['llm_tokens']} tokens")
    print(f"{'═'*60}")

    save_result(result, cfg["output"]["save_dir"])


if __name__ == "__main__":
    main()
