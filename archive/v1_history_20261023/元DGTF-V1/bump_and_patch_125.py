#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bump_and_patch_125.py — 生成元DGTF v1.21.25，不覆盖源文件。

用法：
  python bump_and_patch_125.py 元DGTF-V1.21.24.py

对应 v1.21.25 改动：
  评估（默认双路）：
    fix-17 外部评估前置（只存不打印）；0 层跑完后跑池评估；双路合成后打印
    fix-18 _assess_decidability_from_pool：从 0 池读评估
    fix-19 _print_decidability：两路并置显示
    fix-20 配置加 decidability_source: pool / external / pool_only
    fix-21 _merge_decidability：并置两路，不取平均不修补
  分解（方案 Y：彻底独立）：
    fix-22 _decompose_from_pool：从 0 池内部分解
           配置加 decompose_source: pool（默认）/ external
           route 不含 0 时一律退回 external
"""

import re
import sys
import py_compile
from pathlib import Path


def bump_patch(ver: str) -> str:
    parts = ver.split(".")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        raise ValueError(f"不认识的版本号格式: {ver!r}（期望 X.Y.Z）")
    parts[2] = str(int(parts[2]) + 1)
    return ".".join(parts)


def new_filename(src: Path, old_ver: str, new_ver: str) -> Path:
    stem = src.stem
    if old_ver in stem:
        new_stem = stem.replace(old_ver, new_ver)
    else:
        new_stem = f"{stem}_v{new_ver}"
    return src.parent / f"{new_stem}{src.suffix}"


PATCHES = []


# ---------- fix-20 + fix-22 配置 ----------
PATCHES.append((
    "fix-20/22 DEFAULT_CONFIG 加 decidability_source + decompose_source",
    r'''    # v1.21.14 [fixes16] 每个动作可开关
    "actions": {
        "assess_decidability": True,
        "decompose_question": True,''',
    r'''    # v1.21.14 [fixes16] 每个动作可开关
    "actions": {
        "assess_decidability": True,
        "decompose_question": True,
        # v1.21.25 可判定性评估的来源
        #   "pool"      = 默认。双路并行——0 池为主（展开的产物），
        #                 外部评估为辅（提供外部视角）。两路并置。
        #   "external"  = 仅外部评估（不看 0 池）
        #   "pool_only" = 仅 0 池评估（无外部辅助）
        # 若 route 不含 "0"，无论此项为何，都退回 "external"。
        "decidability_source": "pool",
        # v1.21.25 子问题分解的来源（方案 Y：彻底独立）
        #   "pool"     = 默认。从 0 层池产物内部分解。评估结果完全不参与。
        #                若 0 池无产物，退回 "external"。
        #   "external" = 从外部评估走三条路径（原路径）
        # 若 route 不含 "0"，无论此项为何，都退回 "external"。
        "decompose_source": "pool",''',
))


# ---------- fix-17a：删除原内联评估代码块 ----------
PATCHES.append((
    "fix-17a 删除原内联评估代码块",
    r'''        # v1.21 [P0-1] 全局可判定性评估（调度器职责）
        if _action_on(self.config, "assess_decidability"):
            self.vp(f"\n{'─'*60}\n🧭 全局可判定性评估 ...")
            self.decidability_result = self._assess_decidability(question)
        else:
            self.decidability_result = {
                "decidability": "decidable", "reason": "动作已关闭",
                "features": [], "decidable_aspects": [],
                "undecidable_aspects": []}
            self.vp(f"\n{'─'*60}\n🧭 全局可判定性评估：已关闭（默认 decidable）")
        status = self.decidability_result.get("decidability", "decidable")
        status_label = {
            "decidable": "✓ 以可判定为主",
            "partial": "◐ 双通道并行",
            "undecidable": "⚠️ 以不可判定为主",
        }.get(status, status)
        self.vp(f"   {status_label}")
        self.vp(f"   理由：{self.decidability_result.get('reason', '')}")
        for a in self.decidability_result.get("decidable_aspects", []):
            self.vp(f"   📗 可判定：{a}")
        for a in self.decidability_result.get("undecidable_aspects", []):
            self.vp(f"   📘 不可判定：{a}")

        results: Dict[str, View] = {}
        self._results = results

        key_terms = sorted(_kw(question, top_n=6))''',
    r'''        # v1.21.25 评估延后——双路时外部评估先跑（只存不打印），
        #   池评估要等 0 层跑完。合成后统一打印（见下方）。
        results: Dict[str, View] = {}
        self._results = results

        key_terms = sorted(_kw(question, top_n=6))''',
))


# ---------- fix-17b：dispatch 之后插入双路评估调度 ----------
PATCHES.append((
    "fix-17b dispatch 之后插入双路评估调度",
    r'''        dispatch = self._plan_dispatch(route)
        self.vp(f"\n{'─'*60}\n🎛 调度："
                f"{' → '.join(_LAYER_LABEL[e] for e in dispatch['order']) or '（空）'}"
                f"　圈数上限 "
                + ", ".join(f"{_LAYER_LABEL[e]}{rounds[e]}"
                            for e in dispatch["order"]))
        for sk in dispatch["skipped"]:
            self.vp(f"   ⚠️ 跳过 {sk['entry']}：{sk['reason']}")

        for entry in dispatch["order"]:
            self.vp(f"\n{'═'*60}\n【{entry}】{_LAYER_LABEL[entry]} DGTF"
                    f"（螺旋上限 {rounds[entry]} 圈）\n{'═'*60}")
            results[entry] = run_layer(entry, builders[entry], rounds[entry])''',
    r'''        dispatch = self._plan_dispatch(route)

        # v1.21.25 决定评估路径
        source_cfg = self.config.get("actions", {}).get(
            "decidability_source", "pool")
        assess_on = _action_on(self.config, "assess_decidability")
        has_zero = "0" in dispatch["order"]

        use_pool = assess_on and has_zero and source_cfg in ("pool", "pool_only")

        if use_pool and dispatch["order"][0] != "0":
            order_wo0 = [e for e in dispatch["order"] if e != "0"]
            dispatch["order"] = ["0"] + order_wo0

        self.vp(f"\n{'─'*60}\n🎛 调度："
                f"{' → '.join(_LAYER_LABEL[e] for e in dispatch['order']) or '（空）'}"
                f"　圈数上限 "
                + ", ".join(f"{_LAYER_LABEL[e]}{rounds[e]}"
                            for e in dispatch["order"]))
        for sk in dispatch["skipped"]:
            self.vp(f"   ⚠️ 跳过 {sk['entry']}：{sk['reason']}")

        # 外部评估前置（只存不打印）
        ext_res: Optional[dict] = None
        if assess_on and source_cfg in ("pool", "external"):
            ext_res = self._assess_decidability(question)

        # 若不用池评估，现在打印
        if not use_pool:
            if assess_on:
                self.decidability_result = ext_res or {
                    "decidability": "decidable", "reason": "",
                    "features": [], "decidable_aspects": [],
                    "undecidable_aspects": []}
                self._print_decidability(source="external")
            else:
                self.decidability_result = {
                    "decidability": "decidable", "reason": "动作已关闭",
                    "features": [], "decidable_aspects": [],
                    "undecidable_aspects": []}
                self._print_decidability(source="off")

        # 主循环
        for entry in dispatch["order"]:
            if entry == "0" and use_pool:
                # 0 层特殊：跑完后立即做池评估、合成、打印
                self.vp(f"\n{'═'*60}\n【0】修行 DGTF"
                        f"（螺旋上限 {rounds['0']} 圈）\n{'═'*60}")
                results["0"] = run_layer("0", builders["0"], rounds["0"])
                pool_res = self._assess_decidability_from_pool(
                    question, self.pools["0"], results["0"])
                if source_cfg == "pool" and ext_res is not None:
                    self.decidability_result = self._merge_decidability(
                        pool_res, ext_res)
                    self._print_decidability(source="pool+external")
                else:
                    self.decidability_result = pool_res
                    self._print_decidability(source="pool_only")
                continue
            self.vp(f"\n{'═'*60}\n【{entry}】{_LAYER_LABEL[entry]} DGTF"
                    f"（螺旋上限 {rounds[entry]} 圈）\n{'═'*60}")
            results[entry] = run_layer(entry, builders[entry], rounds[entry])''',
))


# ---------- fix-22a：run_layer 里分解调用改双来源 ----------
PATCHES.append((
    "fix-22a run_layer 分解调用改双来源",
    r'''            # 研究层前置：问题分解
            if (entry == "1"
                    and not self.pools["1"].sub_questions
                    and _action_on(self.config, "decompose_question")):
                d0 = DGTF("1", self.llm, self.config)
                d0.verbose = False
                d0.decidability_result = self.decidability_result
                subs = d0._decompose_question(question)
                self.pools["1"].sub_questions = subs
                if subs:
                    self.vp(f"   🧩 研究层分解出 {len(subs)} 个子问题"
                            f"（可判定 "
                            f"{sum(1 for s in subs if s['decidability'] == 'decidable')}"
                            f" / 不可判定 "
                            f"{sum(1 for s in subs if s['decidability'] == 'undecidable')}）")''',
    r'''            # 研究层前置：问题分解
            if (entry == "1"
                    and not self.pools["1"].sub_questions
                    and _action_on(self.config, "decompose_question")):
                d0 = DGTF("1", self.llm, self.config)
                d0.verbose = False
                d0.decidability_result = self.decidability_result

                # v1.21.25 [fix-22] 决定分解来源（方案 Y：默认内部）
                dec_src = self.config.get("actions", {}).get(
                    "decompose_source", "pool")
                zero_view = self._results.get("0")
                zero_pool = self.pools.get("0")
                has_zero_prod = (
                    zero_view is not None
                    and self._has_pool_content(zero_pool, zero_view)
                )
                use_internal = (dec_src == "pool" and has_zero_prod)

                if use_internal:
                    subs = d0._decompose_from_pool(
                        question, zero_pool, zero_view)
                    src_label = "修行池内部"
                else:
                    subs = d0._decompose_question(question)
                    src_label = "外部评估"

                self.pools["1"].sub_questions = subs
                if subs:
                    n_dec = sum(1 for s in subs
                                if s["decidability"] == "decidable")
                    n_und = sum(1 for s in subs
                                if s["decidability"] == "undecidable")
                    self.vp(f"   🧩 研究层从{src_label}分解出 {len(subs)} "
                            f"个子问题（可判定 {n_dec} / 不可判定 {n_und}）")''',
))


# ---------- fix-22b/18/19/21：MetaDGTF 加 4 个方法（合并补丁块） ----------
PATCHES.append((
    "fix-22b/18/19/21 MetaDGTF 加 _has_pool_content + 池评估 + 打印 + 合成",
    r'''    def _assess_decidability(self, question: str) -> dict:
        """v1.21 [P0-1] 全局可判定性评估（调度器职责）。"""
        d = DGTF("1", self.llm, self.config)
        d.verbose = False
        return d._assess_decidability(question)''',
    r'''    @staticmethod
    def _has_pool_content(pool: Optional[Pool],
                          view: Optional[View]) -> bool:
        """v1.21.25 [fix-22] 判断 0 层是否留下了可用产物。

        用于决定是否走内部分解。空池 → 退回外部。
        """
        if pool is not None:
            if (pool.probes or pool.amps or pool.suspensions
                    or pool.threads or pool.meta):
                return True
        if view is not None and (view.candidates or view.collision):
            return True
        return False

    def _assess_decidability(self, question: str) -> dict:
        """v1.21 [P0-1] 全局可判定性评估（调度器职责）。

        v1.21.25 保留为外部评估路径。默认模式下它与池评估并跑，
        结果由 _merge_decidability 合成。
        """
        d = DGTF("1", self.llm, self.config)
        d.verbose = False
        return d._assess_decidability(question)

    # ---------- v1.21.25 [fix-18] 从 0 层池读评估 ----------
    def _assess_decidability_from_pool(
            self, question: str, pool: Pool,
            view: Optional[View]) -> dict:
        """从修行层产物读可判定性。

        输入是 0 层展开留下的形状，不是原问题。
        这是 DGTF 机制下的正确顺序：判定是展开的产物。

        每条 aspects 带 evidence 追溯来源。
        """
        cand_lines = []
        if view and view.candidates:
            for i, c in enumerate(view.candidates[:20], 1):
                pos = c.get("position", "?")
                attr = c.get("attribute", "?")
                desc = str(c.get("desc", ""))[:80]
                amp = " [&候选]" if c.get("is_amp_candidate") else ""
                cand_lines.append(f"  {i}. [{attr}×{pos}]{amp} {desc}")
        cand_text = "\n".join(cand_lines) or "（无候选）"

        amp_lines = [
            f"  - [{a.get('type', '?')}] {str(a.get('desc', ''))[:80]}"
            for a in (pool.amps or [])[:10]
        ] or ["（无 & 印记）"]

        susp_lines = [
            f"  - {str(s.get('target', ''))[:80]}"
            f"（{str(s.get('reason', ''))[:40]}）"
            for s in (pool.suspensions or [])
            if s.get("status") in ("active", "stable")
        ][:10] or ["（无主动悬置）"]

        thread_lines = [
            f"  - {str(t.get('desc', ''))[:80]}"
            for t in (pool.threads or [])[:10]
        ] or ["（无线头）"]

        ing_text = ""
        if view and view.collision:
            ing_text = str(view.collision)[:1500]

        system = (
            "你是一个可判定性的**观察者**。\n"
            "\n"
            "你不看原始问题本身去判断它是否可判定，\n"
            "而是**读修行层留下来的形状**，从形状里读出可判定性。\n"
            "\n"
            "【你看到的产物】\n"
            "- 候选的 position 分布：判得明确（0 或 1）说明锚点能触及；\n"
            "  position=both 或大量同值说明这一处判不出\n"
            "- & 候选（attribute != position）：从一面长出、另一面读出不同结果，\n"
            "  这是\"两面给不出同一答案\"的结构\n"
            "- 主动悬置：修行层\"看清了、可以碰、决定不碰\"的点，是已知硬边界\n"
            "- ing 输出：撞出第三者说明有可对撞结构；写了\"此处未生\"\n"
            "  说明这一面撞不动\n"
            "- 悬空线头：未走完的方向\n"
            "\n"
            "【从这些产物读出三态之一】\n"
            "- decidable：候选普遍能判出 0/1，& 候选少，悬置少，\n"
            "  ing 撞出了第三者\n"
            "- partial：有明显可判的方向，同时有明显判不出的位置\n"
            "- undecidable：大部分候选判不出（position 大量 both），\n"
            "  或悬置密集，或 ing 普遍未生\n"
            "\n"
            "【★ 关键】\n"
            "每一条 decidable_aspects / undecidable_aspects 必须能追溯到\n"
            "池里的具体产物。在 evidence 字段里给出追溯来源。\n"
            "\n"
            "严格 JSON：\n"
            "{\n"
            '  "decidability": "decidable|partial|undecidable",\n'
            '  "reason": "<=100字，说明从池里读到了什么",\n'
            '  "features": ["命中的特征，<=3条"],\n'
            '  "decidable_aspects": ["<=5条，每条<=40字"],\n'
            '  "undecidable_aspects": ["<=5条，每条<=40字"],\n'
            '  "evidence": [\n'
            '    {"aspect": "...", "source": "候选3 / amp1 / suspension2"}\n'
            "  ]\n"
            "}\n"
        )
        user = (
            f"【原始问题】\n{question}\n\n"
            f"【修行层候选（attribute×position）】\n{cand_text}\n\n"
            f"【& 印记】\n" + "\n".join(amp_lines) + "\n\n"
            f"【主动悬置】\n" + "\n".join(susp_lines) + "\n\n"
            f"【悬空线头】\n" + "\n".join(thread_lines) + "\n\n"
            f"【ing 输出】\n{ing_text or '（此处未生）'}"
        )

        try:
            raw = self.llm.call(system, user, 0.3, 1200, json_mode=True)
        except Exception as e:
            logger.warning("从池读可判定性失败: %s", e)
            return {
                "decidability": "decidable", "reason": "池评估失败",
                "features": [], "decidable_aspects": [],
                "undecidable_aspects": [], "evidence": [],
                "_source": "pool_failed",
            }

        data = self.llm.parse_json(raw) or {}
        status = str(data.get("decidability", "decidable")).lower()
        if status not in ("decidable", "partial", "undecidable"):
            status = "decidable"

        def _list(key):
            v = data.get(key, [])
            if not isinstance(v, list):
                return []
            return [str(x)[:120] for x in v[:5]]

        evidences = data.get("evidence", [])
        if not isinstance(evidences, list):
            evidences = []
        return {
            "decidability": status,
            "reason": str(data.get("reason", ""))[:200],
            "features": _list("features"),
            "decidable_aspects": _list("decidable_aspects"),
            "undecidable_aspects": _list("undecidable_aspects"),
            "evidence": evidences[:8],
            "_source": "pool",
        }

    # ---------- v1.21.25 [fix-21] 合成两路评估 ----------
    def _merge_decidability(self, pool_res: dict,
                            ext_res: Optional[dict]) -> dict:
        """合并池评估与外部评估。

        规则（诚实原则）：
        - status 以池评估为准（池是展开的产物，DGTF 一等公民）
        - 外部评估的 status 单独记在 _ext_status，不覆盖主判据
        - aspects 两路并置，外部项加 [外] 标记
        - 分叉时明确标记 _divergent=True，不强行统一
        - evidence 只来自池评估
        """
        if ext_res is None:
            return pool_res

        pool_status = pool_res.get("decidability", "decidable")
        ext_status = ext_res.get("decidability", "decidable")

        dec_aspects = list(pool_res.get("decidable_aspects", []))
        for a in ext_res.get("decidable_aspects", []):
            a_str = str(a).strip()
            if not a_str:
                continue
            if not any(_similar(a_str, x, 0.7) for x in dec_aspects):
                dec_aspects.append(f"[外] {a_str}")

        und_aspects = list(pool_res.get("undecidable_aspects", []))
        for a in ext_res.get("undecidable_aspects", []):
            a_str = str(a).strip()
            if not a_str:
                continue
            if not any(_similar(a_str, x, 0.7) for x in und_aspects):
                und_aspects.append(f"[外] {a_str}")

        merged = dict(pool_res)
        merged["decidable_aspects"] = dec_aspects[:8]
        merged["undecidable_aspects"] = und_aspects[:8]
        merged["_ext_status"] = ext_status
        merged["_ext_reason"] = str(ext_res.get("reason", ""))[:200]
        merged["_ext_features"] = list(ext_res.get("features", []))[:5]
        merged["_divergent"] = (pool_status != ext_status)
        merged["_source"] = "pool+external"
        return merged

    # ---------- v1.21.25 [fix-19] 评估打印 ----------
    def _print_decidability(self, source: str = "external") -> None:
        """打印评估结果，标注来源。

        source: pool+external / pool_only / external / off
        """
        if source == "off":
            self.vp(f"\n{'─'*60}\n🧭 全局可判定性评估：已关闭"
                    f"（默认 decidable）")
            return

        source_label = {
            "pool+external": "池 + 外部",
            "pool_only": "仅修行池",
            "external": "外部评估",
        }.get(source, source)
        self.vp(f"\n{'─'*60}\n🧭 全局可判定性评估（{source_label}）")

        status_label = {
            "decidable": "✓ 以可判定为主",
            "partial": "◐ 双通道并行",
            "undecidable": "⚠️ 以不可判定为主",
        }

        pool_status = self.decidability_result.get("decidability", "decidable")
        ext_status = self.decidability_result.get("_ext_status")
        divergent = bool(self.decidability_result.get("_divergent"))

        if ext_status is not None:
            self.vp(f"   池判：{status_label.get(pool_status, pool_status)}")
            self.vp(f"   外判：{status_label.get(ext_status, ext_status)}")
            if divergent:
                self.vp("   ⚠️ 两路分叉：以池判为准"
                        "（DGTF 机制下池是展开的产物）")
                ext_reason = self.decidability_result.get("_ext_reason", "")
                if ext_reason:
                    self.vp(f"      外判理由：{ext_reason}")
        else:
            self.vp(f"   {status_label.get(pool_status, pool_status)}")

        self.vp(f"   池理由：{self.decidability_result.get('reason', '')}")
        for a in self.decidability_result.get("decidable_aspects", []):
            self.vp(f"   📗 可判定：{a}")
        for a in self.decidability_result.get("undecidable_aspects", []):
            self.vp(f"   📘 不可判定：{a}")

        evidences = self.decidability_result.get("evidence") or []
        if evidences:
            self.vp("   📎 追溯来源：")
            for ev in evidences[:5]:
                if isinstance(ev, dict):
                    aspect = str(ev.get("aspect", ""))[:40]
                    src = str(ev.get("source", ""))[:60]
                    self.vp(f"      · {aspect}  ← {src}")''',
))


# ---------- fix-22c：DGTF 加 _decompose_from_pool ----------
PATCHES.append((
    "fix-22c DGTF 加 _decompose_from_pool",
    r'''    @staticmethod
    def _parse_subs(raw: str, default_decidability="decidable") -> List[dict]:
        data = DGTF._parse_json_safe(raw) or {}
        subs = data.get("sub_questions", [])''',
    r'''    # ---------- v1.21.25 [fix-22] 从 0 层池内部分解子问题（方案 Y） ----------
    def _decompose_from_pool(self, question: str, pool: Pool,
                             view: Optional[View]) -> List[dict]:
        """从修行层池产物生发子问题。

        方案 Y：彻底独立——评估结果完全不参与。
        输入只有 0 层的产物：
          - probes（还没带走的自问——最直接的研究对象）
          - amps（& 印记——撞不动的结构）
          - suspensions（决定不碰的——已知硬边界）
          - threads（悬空线头——未走完的方向）
          - candidates（position 分布）
          - ing 输出

        每条子问题必须能追溯到上面的某条产物（source 字段）。
        """
        probe_lines = [
            f"  P{i+1}. {str(p.get('question', ''))[:100]}"
            f"（回来：{str(p.get('link', ''))[:60]}）"
            for i, p in enumerate((pool.probes or [])[:10])
        ] or ["  （无探针）"]

        amp_lines = [
            f"  A{i+1}. [{a.get('type', '?')}] "
            f"{str(a.get('desc', ''))[:100]}"
            for i, a in enumerate((pool.amps or [])[:10])
        ] or ["  （无 & 印记）"]

        susp_lines = [
            f"  S{i+1}. {str(s.get('target', ''))[:80]}"
            f"（{str(s.get('reason', ''))[:40]}）"
            for i, s in enumerate([
                x for x in (pool.suspensions or [])
                if x.get("status") in ("active", "stable")
            ][:10])
        ] or ["  （无主动悬置）"]

        thread_lines = [
            f"  T{i+1}. {str(t.get('desc', ''))[:100]}"
            for i, t in enumerate((pool.threads or [])[:10])
        ] or ["  （无线头）"]

        cand_lines = []
        if view and view.candidates:
            for i, c in enumerate(view.candidates[:15], 1):
                pos = c.get("position", "?")
                attr = c.get("attribute", "?")
                desc = str(c.get("desc", ""))[:80]
                amp = " [&候选]" if c.get("is_amp_candidate") else ""
                cand_lines.append(f"  C{i}. [{attr}×{pos}]{amp} {desc}")
        cand_text = "\n".join(cand_lines) or "  （无候选）"

        ing_text = ""
        if view and view.collision and view.collision != "（此处未生）":
            ing_text = str(view.collision)[:1500]

        system = (
            "你是【从展开产物里生发子问题的人】。\n"
            "\n"
            "你不从原始问题重新拆解——那会把修行层白跑一遍。\n"
            "你从修行层留下的形状里读出：研究该追什么。\n"
            "\n"
            "【输入：修行层的产物】\n"
            "- P#：探针。还没带走的自问——最直接的研究对象\n"
            "- A#：& 印记。撞不动的结构——不可判定子问题的种子\n"
            "- S#：主动悬置。决定不碰的——已知硬边界\n"
            "- T#：悬空线头。未走完的方向\n"
            "- C#：候选。position 分布反映哪些判得明确、哪些判不出\n"
            "- ing 输出：撞出第三者处可对撞；\"此处未生\"处是硬边界\n"
            "\n"
            "【任务】\n"
            "生发 3-6 个子问题。每个标注 decidability\n"
            "（decidable = 可通过实验/基准判定；\n"
            " undecidable = 定义/制度/物理反馈等不可判定的结构）。\n"
            "\n"
            "【★ 硬约束】\n"
            "1. 每条子问题必须能追溯到上面的某条产物。\n"
            "   在 source 字段给出追溯编号（如 \"P1\"、\"A2\"、\"S1\"、\n"
            "   \"T3\"、\"C4\"、\"ing\"）。\n"
            "2. 探针是最直接的研究对象——不要忽略它们。\n"
            "   探针本身就是修行层未消化的东西。\n"
            "3. 若某项产物为空，不要硬凑。宁可子问题少，也不要凑数。\n"
            "4. 不要从原始问题重新拆一遍——从产物里长。\n"
            "\n"
            "严格 JSON：\n"
            "{\n"
            '  "sub_questions": [\n'
            "    {\n"
            '      "id": 1,\n'
            '      "question": "...",\n'
            '      "weight": 0.5,\n'
            '      "decidability": "decidable|undecidable",\n'
            '      "source": "P1 / A2 / S1 / T3 / C4 / ing"\n'
            "    }\n"
            "  ]\n"
            "}\n"
            + ANTI_PRETTY
            + self._self_block()
        )
        user = (
            f"【原始问题】\n{question}\n\n"
            f"【修行层 · 探针】\n" + "\n".join(probe_lines) + "\n\n"
            f"【修行层 · & 印记】\n" + "\n".join(amp_lines) + "\n\n"
            f"【修行层 · 主动悬置】\n" + "\n".join(susp_lines) + "\n\n"
            f"【修行层 · 悬空线头】\n" + "\n".join(thread_lines) + "\n\n"
            f"【修行层 · 候选】\n{cand_text}\n\n"
            f"【修行层 · ing 输出】\n{ing_text or '（此处未生）'}"
        )

        try:
            raw = self.llm.call(system, user, 0.3, 1600, json_mode=True)
        except Exception as e:
            logger.warning("内部分解失败: %s", e)
            return []

        data = self.llm.parse_json(raw) or {}
        subs = data.get("sub_questions", [])
        if not isinstance(subs, list):
            return []

        out: List[dict] = []
        for sq in subs:
            if not isinstance(sq, dict):
                continue
            q = str(sq.get("question", "")).strip()
            if not q or len(q) < 4:
                continue
            try:
                sid = int(sq.get("id", len(out) + 1))
            except (ValueError, TypeError):
                sid = len(out) + 1
            try:
                w = float(sq.get("weight", 0.5))
            except (ValueError, TypeError):
                w = 0.5
            w = max(0.0, min(1.0, w))
            dec = str(sq.get("decidability", "decidable")).lower()
            if dec not in ("decidable", "undecidable"):
                dec = "decidable"
            src = str(sq.get("source", "")).strip()[:60]
            out.append({
                "id": sid, "question": q[:200], "weight": w,
                "decidability": dec, "status": "open",
                "depth": 1.0,
                "source": src,
            })
            if len(out) >= 7:
                break

        for s in out:
            self.vp(f"      · [{s['decidability']}] {s['question'][:50]}"
                    f"  ← {s.get('source', '?')}")

        return out

    @staticmethod
    def _parse_subs(raw: str, default_decidability="decidable") -> List[dict]:
        data = DGTF._parse_json_safe(raw) or {}
        subs = data.get("sub_questions", [])''',
))


# ============================================================
# 版本号 + docstring 更新
# ============================================================
def make_version_patches(old_ver: str, new_ver: str):
    patches = []

    old_header = (
        f'元 DGTF · v{old_ver}\n\n'
        f'v{old_ver} 相对 v1.21.23 的改动（停止条件精确化）：'
    )
    new_header = (
        f'元 DGTF · v{new_ver}\n\n'
        f'v{new_ver} 相对 v{old_ver} 的改动'
        f'（双路评估 + 内部分解）：\n'
        '\n'
        '  评估（默认双路）：\n'
        '    [fix-17] 外部评估前置（只存不打印）；0 层跑完后跑池评估；\n'
        '             双路合成后一起打印。route 不含 0 时退回仅外部。\n'
        '    [fix-18] _assess_decidability_from_pool：从 0 池读评估。\n'
        '             每条 aspects 带 evidence 追溯来源。\n'
        '    [fix-19] _print_decidability：两路并置显示。\n'
        '    [fix-20] decidability_source: pool / external / pool_only\n'
        '    [fix-21] _merge_decidability：status 取池（展开产物优先），\n'
        '             aspects 两路并置（外部项加 [外] 标记），\n'
        '             分叉时标 _divergent=True。不取平均，不修补。\n'
        '\n'
        '  分解（方案 Y：彻底独立）：\n'
        '    [fix-22] _decompose_from_pool：从 0 池内部分解子问题。\n'
        '             输入只有 0 层产物：探针 / & 印记 / 主动悬置 /\n'
        '             悬空线头 / 候选分布 / ing 输出。\n'
        '             评估结果完全不参与。每条子问题带 source 追溯。\n'
        '             配置 decompose_source: pool（默认）/ external。\n'
        '             若 0 池无产物，退回 external。\n'
        '\n'
        f'v{old_ver} 相对 v1.21.23 的改动（停止条件精确化）：'
    )
    patches.append(("版本号 docstring 头部更新", old_header, new_header))

    old_v = f'__version__ = "{old_ver}"'
    new_v = f'__version__ = "{new_ver}"'
    patches.append((f"__version__ {old_ver} → {new_ver}", old_v, new_v))

    return patches


# ============================================================
# 主流程
# ============================================================
def main():
    if len(sys.argv) < 2:
        print("用法: python bump_and_patch_125.py <源文件>")
        print("例如: python bump_and_patch_125.py 元DGTF-V1.21.24.py")
        sys.exit(1)

    src = Path(sys.argv[1])
    if not src.exists():
        print(f"✗ 源文件不存在: {src}")
        sys.exit(1)

    text = src.read_text(encoding="utf-8")

    m = re.search(r'^__version__\s*=\s*["\']([\d.]+)["\']',
                  text, re.MULTILINE)
    if not m:
        print("✗ 未找到 __version__ 定义")
        sys.exit(1)
    old_ver = m.group(1)
    new_ver = bump_patch(old_ver)
    print(f"源文件: {src}")
    print(f"版本:   {old_ver} → {new_ver}")

    dst = new_filename(src, old_ver, new_ver)
    if dst.exists():
        print(f"\n✗ 目标文件已存在: {dst}")
        print("   请删除或重命名后重试（不覆盖任何文件）")
        sys.exit(1)
    print(f"输出:   {dst}")
    print()

    all_patches = make_version_patches(old_ver, new_ver) + PATCHES

    failed = []
    for i, (name, old, new) in enumerate(all_patches, 1):
        n = text.count(old)
        if n == 0:
            failed.append((i, name, "未找到匹配"))
            print(f"✗ [{i:02d}] {name} — 未找到匹配")
            continue
        if n > 1:
            failed.append((i, name, f"匹配 {n} 次（预期 1 次）"))
            print(f"✗ [{i:02d}] {name} — 匹配 {n} 次（预期 1 次）")
            continue
        text = text.replace(old, new, 1)
        print(f"✓ [{i:02d}] {name}")

    if failed:
        print("\n" + "=" * 60)
        print("以下补丁块失败，未写出任何文件：")
        for i, name, reason in failed:
            print(f"  ✗ [{i:02d}] {name}: {reason}")
        print("=" * 60)
        print("\n请确认源文件是 元DGTF-V1.21.24 的原始未改动版本。")
        print("源文件保持原样，未做任何写入。")
        sys.exit(1)

    dst.write_text(text, encoding="utf-8")
    print(f"\n已写出新文件: {dst}")

    try:
        py_compile.compile(str(dst), doraise=True)
        print("✓ 语法校验通过")
    except py_compile.PyCompileError as e:
        dst.unlink()
        print(f"\n✗ 语法校验失败，已删除新文件：{e}")
        print("   源文件未受影响。")
        sys.exit(1)

    print("\n" + "=" * 60)
    print(f"✅ 完成：{src.name} → {dst.name}")
    print(f"   源文件未被修改")
    print("=" * 60)
    print("\n下一步：")
    print(f"  python {dst.name}")
    print("\n冒烟测试观察点（默认：评估双路 + 分解内部）：")
    print("  · route 含 0 时：0 层先跑")
    print("  · 评估标注「池 + 外部」，显示池判/外判两行")
    print("  · 分解标注「从修行池内部」，每条子问题带 ← 追溯编号")
    print("  · 单子模式 --route 1：评估退回「外部评估」，")
    print("    分解退回「外部评估」")
    print("  · --route 1 时行为与 v1.21.24 一致")


if __name__ == "__main__":
    main()