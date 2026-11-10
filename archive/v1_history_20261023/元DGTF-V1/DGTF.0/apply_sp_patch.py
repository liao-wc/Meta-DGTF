#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DGTF v6.71 → v6.71-SP 补丁
新增：第二视角系统（跨视角置信度调节 + 差异回流）
重构：run() 复用 _spiral_core，所有螺旋共享一条代码路径

用法：
    python apply_sp_patch.py "DGTF v6.71.py"
"""
import re
import sys
import shutil
from pathlib import Path


# ============================================================
# 新配置块（插入到 "output": { 之前）
# ============================================================
NEW_CONFIG = '''    "second_perspective": {
        "enabled": True,
        "trigger": "after_main_all",
        "max_layers": 3,
        "perspective": "buddhist",
        "align_model": "",
        "align_temperature": 0.3,
        "align_max_tokens": 1500,
        "perspectives": {
            "daoist": {
                "name": "道家",
                "language_boundary": (
                    "本视角的语域倾向：自然、无为、反者道之动、"
                    "柔弱胜刚强、大巧若拙。"
                    "不必先想'这属于哪个领域'。让词在说出时自然出现。"
                ),
                "ing_flavor": (
                    "六步对撞时，像观察四季更替一样观察 0/1 的转化。"
                    "不催促，不强行融合。反者道之动。"
                ),
            },
            "buddhist": {
                "name": "佛家",
                "language_boundary": (
                    "本视角的语域倾向：缘起、无常、苦、集、灭、道、"
                    "执取与放下。"
                    "不必先想'这属于哪个领域'。让词在说出时自然出现。"
                ),
                "ing_flavor": (
                    "六步对撞时，注意哪些是执取，哪些是放下。"
                    "苦的止息不在对撞里，在对撞的止息里。"
                ),
            },
            "scientific": {
                "name": "科学",
                "language_boundary": (
                    "本视角的语域倾向：可观测、可证伪、机制、因果、量。"
                    "不必先想'这属于哪个领域'。让词在说出时自然出现。"
                ),
                "ing_flavor": (
                    "六步对撞时，问：哪一步可观测？哪一步可证伪？"
                    "不可观测的，标为悬空线头。"
                ),
            },
            "engineering": {
                "name": "工程",
                "language_boundary": (
                    "本视角的语域倾向：输入、输出、约束、权衡、可复现、"
                    "迭代、失效模式。"
                    "不必先想'这属于哪个领域'。让词在说出时自然出现。"
                ),
                "ing_flavor": (
                    "六步对撞时，问：这一步的输入是什么？输出是什么？"
                    "什么条件下会失效？"
                ),
            },
            "poetic": {
                "name": "诗学",
                "language_boundary": (
                    "本视角的语域倾向：意象、节奏、留白、隐喻、"
                    "不可言说之处。"
                    "不必先想'这属于哪个领域'。让词在说出时自然出现。"
                ),
                "ing_flavor": (
                    "六步对撞时，注意哪些东西一说就破，"
                    "哪些东西只能靠近、不能抵达。"
                ),
            },
            "zen": {
                "name": "禅宗",
                "language_boundary": (
                    "本视角的语域倾向：直指、不立文字、公案、机锋、"
                    "当下。"
                    "不必先想'这属于哪个领域'。让词在说出时自然出现。"
                ),
                "ing_flavor": (
                    "六步对撞时，不绕路，不装饰。"
                    "若对撞本身是多余，那就撞破它。"
                ),
            },
        },
    },
'''


# ============================================================
# 新方法代码
# ============================================================

NEW_EXPAND_YIN = '''    def _expand_yin_view(self, original_question: str, seed_text: str,
                          relevant: dict,
                          perspective_cfg: Optional[dict] = None) -> str:
        cfg = self.config["phases"]["yin_view"]
        model = cfg.get("model") or self.default_model

        parts = [
            f"【原始问题（锚点）】\\n{original_question}",
            f"【本层种子】\\n{seed_text}",
        ]
        if relevant["zeros"]:
            parts.append("【相关的 0（阴）】")
            for z in relevant["zeros"]:
                k = KINDS.get(z.get("kind", "concept"), "概念")
                parts.append(f"- [{k}] {z.get('desc', '')}")
        if relevant["ones"]:
            parts.append("【相关的 1（阳）】")
            for o in relevant["ones"]:
                k = KINDS.get(o.get("kind", "concept"), "概念")
                parts.append(f"- [{k}] {o.get('desc', '')}")

        system = \'\'\'你处于【0 · 阴视角】。

【核心】0 是"尚未显形"的那一面。

不问它属于哪个领域。
不问用什么语言说它。
它就是"还没出来"本身。

你看到的一切"未定"，不管它穿着什么外衣——
  是"未观测"，还是"未启示"，
  是"未落笔"，还是"未承认"，
  是"未发生"，还是"未成形"，
  是"还没问"，还是"还没答"，
它都是 0。

【对偶原则】你只从阴视角看。
问自己：从种子里看出去，
- 哪些面向还没显形？
- 哪些还没出来？
- 这段对话里，什么是空、缺、待填的位置？

【螺旋原则】所有展开最终都要回到原始问题。

【语言的边界】
不必先选语言。
不必先想"这属于哪个领域"。
让词在你说出的时候自己出现——
如果那个未显形的东西需要科学词，就用科学词；
需要诗，就用诗；
需要日常白话，就用日常白话。
不问出处，只求说出。

【重要】0 可以是：
  概念 / 事件 / 人 / 物品 / 新起点 / 悬空线头 / 探针问题 / 任何未定之物

输出格式：`- [kind] 描述`，每行一条
  kind 从：concept/event/person/object/startpoint/question/thread/other
  描述 20-80 字，必须语义完整

【质量规则】
- 提 4-8 条
- 每条都要和【原始问题】有可追溯的关联
- 与已知 0 重复的跳过
- 禁止乱码、无意义符号
\'\'\'
        if perspective_cfg and perspective_cfg.get("language_boundary"):
            system += "\\n\\n【本视角的语域倾向】\\n" + perspective_cfg["language_boundary"]

        return self._call(system, "\\n\\n".join(parts),
                          cfg["temperature"], cfg["max_tokens"], model=model)
'''

NEW_EXPAND_YANG = '''    def _expand_yang_view(self, original_question: str, seed_text: str,
                           relevant: dict,
                           external_facts: Optional[List[dict]] = None,
                           perspective_cfg: Optional[dict] = None) -> str:
        cfg = self.config["phases"]["yang_view"]
        model = cfg.get("model") or self.default_model

        parts = [
            f"【原始问题（锚点）】\\n{original_question}",
            f"【本层种子】\\n{seed_text}",
        ]
        if relevant["zeros"]:
            parts.append("【相关的 0（阴）】")
            for z in relevant["zeros"]:
                k = KINDS.get(z.get("kind", "concept"), "概念")
                parts.append(f"- [{k}] {z.get('desc', '')}")
        if relevant["ones"]:
            parts.append("【相关的 1（阳）】")
            for o in relevant["ones"]:
                k = KINDS.get(o.get("kind", "concept"), "概念")
                parts.append(f"- [{k}] {o.get('desc', '')}")

        if external_facts:
            parts.append("【外部事实（联网获取 · 供参考，不必须采纳）】")
            for i, r in enumerate(external_facts, 1):
                title = r.get("title", "")
                snippet = r.get("snippet", "")
                url = r.get("url", "")
                parts.append(f"[{i}] {title}\\n    {snippet}\\n    来源：{url}")

        system = \'\'\'你处于【1 · 阳视角】。

【核心】1 是"已经显形"的那一面。

不问它属于哪个领域。
不问用什么语言说它。
它就是"已经出来"本身。

你看到的一切"已定"，不管它穿着什么外衣——
  是"已证实"，还是"已应许"，
  是"已落笔"，还是"已承认"，
  是"已发生"，还是"已成形"，
  是"已经问"，还是"已经答"，
它都是 1。

【对偶原则】你只从阳视角看。
问自己：从种子里看出去，
- 哪些面向已经显形？
- 哪些已经出来？
- 这段对话里，什么是实、有、已成形的位置？

【螺旋原则】所有展开最终都要回到原始问题。

【语言的边界】
不必先选语言。
不必先想"这属于哪个领域"。
让词在你说出的时候自己出现——
如果那个已显形的东西需要科学词，就用科学词；
需要诗，就用诗；
需要日常白话，就用日常白话。
不问出处，只求说出。

【重要】1 可以是：
  概念 / 事件 / 人 / 物品 / 新起点 / 已确立的线头 / 探针 / 任何已成型之物

输出格式：`- [kind] 描述`，每行一条
  kind 从：concept/event/person/object/startpoint/question/thread/other
  描述 20-80 字，必须语义完整

【质量规则】
- 提 4-8 条
- 每条都要和【原始问题】有可追溯的关联
- 与已知 1 重复的跳过
- 禁止乱码、无意义符号
- 若有【外部事实】，可以作为"已确立事实"的参考，但不要直接抄，要化为你的表达
\'\'\'
        if perspective_cfg and perspective_cfg.get("language_boundary"):
            system += "\\n\\n【本视角的语域倾向】\\n" + perspective_cfg["language_boundary"]

        return self._call(system, "\\n\\n".join(parts),
                          cfg["temperature"], cfg["max_tokens"], model=model)
'''

NEW_PHASE_ING = '''    def _phase_ing(self, original_question: str, seed_text: str,
                    relevant: dict, full_pool: dict,
                    short: bool = False,
                    perspective_cfg: Optional[dict] = None) -> str:
        cfg = self.config["phases"]["ing"]
        model = cfg.get("model") or self.default_model

        z_list = relevant["zeros"] if not short else full_pool["zeros"][-8:]
        o_list = relevant["ones"] if not short else full_pool["ones"][-8:]

        zeros_text = "\\n".join(
            f"- [{KINDS.get(z.get('kind','concept'),'?')}] {z.get('desc','')}"
            for z in z_list
        ) or "（无）"
        ones_text = "\\n".join(
            f"- [{KINDS.get(o.get('kind','concept'),'?')}] {o.get('desc','')}"
            for o in o_list
        ) or "（无）"

        parts = [
            f"【原始问题（锚点）】\\n{original_question}",
            f"【本层种子】\\n{seed_text}",
            f"【0 · 阴 · 相关片段】\\n{zeros_text}",
            f"【1 · 阳 · 相关片段】\\n{ones_text}",
        ]
        if relevant["amp"] and not short:
            amp_text = "\\n".join(
                f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}"
                for a in relevant["amp"][:8]
            )
            parts.append(f"【& 印记】\\n{amp_text}")

        system = \'\'\'你处于【ing · 修行对撞】。
ing 是修行进行态——顿悟发生处。

【螺旋原则】
你正在为回答【原始问题】而对撞。

按六步展开：
一、让 0 和 1 各把话说完：在哪里交错，在哪里错过。
二、各推到极端：纯 0 走向哪里？纯 1 走向哪里？
三、找反转点：什么条件下 0 转 1，1 转 0？
四、让对撞生成新东西：不是折中，是生成。
五、标出撞不动的地方：用 '&' 显式标记。
    用 '...' 标记可继续的方向。用 '/' 标记正在进入的转化。
六、回到原始问题：
    这一步的对撞，对【原始问题】意味着什么？

【重要】必须输出完整的六步。
语气：像修行者，不煽情、不客服、不故作高深。
不必先选语言，不必先想领域。
让词在你说出的时候自己出现——
需要什么词，就用什么词。
\'\'\'
        if perspective_cfg and perspective_cfg.get("ing_flavor"):
            system += "\\n\\n【本视角的对撞气质】\\n" + perspective_cfg["ing_flavor"]

        return self._call(system, "\\n\\n".join(parts), 0.7,
                          cfg["max_tokens"], model=model)
'''

NEW_SPIRAL_CORE = '''    def _spiral_core(self,
                      question: str,
                      mode_cfg: dict,
                      origin: str = "zero",
                      perspective_cfg: Optional[dict] = None,
                      search_enabled: bool = False,
                      web_search: Optional["WebSearch"] = None,
                      verbose: bool = True,
                      show_dual_judge: bool = True,
                      on_layer_pause: Optional[Any] = None,
                      on_soft_max_reached: Optional[Any] = None,
                      ) -> dict:
        """唯一的螺旋实现。所有调用方（主系统 / 第二视角）共用。"""
        soft_max = int(mode_cfg["soft_max"])
        hard_max = int(mode_cfg["hard_max"])

        pool: Dict[str, Any] = {
            "zeros": [], "ones": [], "both": [],
            "amp": [], "threads": [], "meta": [], "external": [],
        }
        layers_data: List[dict] = []
        prev_products: List[dict] = []
        growth_history: List[dict] = []
        saturation_streak = 0
        seed_text = question
        stop_reason = ""
        stop_kind = "max"

        def vp(*args, **kwargs):
            if verbose:
                print(*args, **kwargs)

        layer = 1
        while True:
            while True:
                if layer > hard_max:
                    stop_reason = f"已达硬上限 {hard_max} 层"
                    stop_kind = "hard_max"
                    vp(f"\\n🌙 {stop_reason}")
                    break

                top_k = self.config["pool"].get("retrieve_top_k", 15)
                retrieve_seed = f"{question}\\n{seed_text}"
                relevant = self._retrieve_relevant(pool, retrieve_seed, top_k)
                pool_stats_before = self._pool_health(pool)

                vp(f"\\n🌀 ══════ 第 {layer} 层 · 螺旋 ══════")
                vp(f"   原始问题: {question[:60]}"
                   f"{'...' if len(question) > 60 else ''}")
                vp(f"   本层种子: {seed_text[:80]}"
                   f"{'...' if len(seed_text) > 80 else ''}")
                vp(f"   池: 0有{pool_stats_before['zeros']} "
                   f"1有{pool_stats_before['ones']} "
                   f"both有{pool_stats_before['both']} "
                   f"| &{pool_stats_before['amp']} "
                   f"| 线头{pool_stats_before['threads']} "
                   f"| 外部{pool_stats_before['external']}")

                # 联网
                external_facts: List[dict] = []
                if search_enabled and web_search:
                    query = WebSearch.build_query(question, seed_text)
                    vp(f"\\n🌐 [联网] 查询：{query}")
                    external_facts = web_search.search(query)
                    vp(f"   ✓ 获取 {len(external_facts)} 条外部事实")
                    for i, r in enumerate(external_facts[:3], 1):
                        vp(f"   [{i}] {r.get('title', '')[:60]}")
                    for r in external_facts:
                        url = r.get("url", "")
                        if not url:
                            continue
                        if any(x.get("url") == url for x in pool["external"]):
                            continue
                        pool["external"].append({
                            "title": r.get("title", ""),
                            "url": url,
                            "snippet": r.get("snippet", ""),
                            "layer": layer,
                        })

                # 展开
                vp(f"\\n🌌 [展开] 阴阳两视角各自看种子...")

                if origin == "one":
                    r_yang = self._expand_yang_view(
                        question, seed_text, relevant,
                        external_facts, perspective_cfg)
                    vp(f"\\n☀️ [阳视角]\\n{r_yang}\\n")
                    candidates_yang = self._extract_items(r_yang)
                    r_yin = self._expand_yin_view(
                        question, seed_text, relevant, perspective_cfg)
                    vp(f"\\n💧 [阴视角]\\n{r_yin}\\n")
                    candidates_yin = self._extract_items(r_yin)
                elif origin == "all":
                    all_seed = f"【all 起点】从全息看：{seed_text}"
                    r_yin = self._expand_yin_view(
                        question, all_seed, relevant, perspective_cfg)
                    vp(f"\\n💧 [阴视角]\\n{r_yin}\\n")
                    candidates_yin = self._extract_items(r_yin)
                    r_yang = self._expand_yang_view(
                        question, all_seed, relevant,
                        external_facts, perspective_cfg)
                    vp(f"\\n☀️ [阳视角]\\n{r_yang}\\n")
                    candidates_yang = self._extract_items(r_yang)
                else:
                    r_yin = self._expand_yin_view(
                        question, seed_text, relevant, perspective_cfg)
                    vp(f"\\n💧 [阴视角]\\n{r_yin}\\n")
                    candidates_yin = self._extract_items(r_yin)
                    r_yang = self._expand_yang_view(
                        question, seed_text, relevant,
                        external_facts, perspective_cfg)
                    vp(f"\\n☀️ [阳视角]\\n{r_yang}\\n")
                    candidates_yang = self._extract_items(r_yang)

                all_candidates = []
                seen_descs: List[str] = []
                for c in candidates_yin + candidates_yang:
                    d = c.get("desc", "")
                    if any(d == s or d in s or s in d for s in seen_descs):
                        continue
                    seen_descs.append(d)
                    all_candidates.append(c)

                vp(f"   📋 两组展开共 {len(all_candidates)} 条候选")

                # 对偶判断
                vp(f"\\n🔮 [对偶判断] 从阴阳两面各看一次...")
                judged = self._dual_judge(question, seed_text, all_candidates)

                for i, j in enumerate(judged, 1):
                    pol = j.get("polarity", "both")
                    pol_label = {"0": "0（阴）", "1": "1（阳）",
                                  "both": "both（阴阳同具）"}[pol]
                    k = KINDS.get(j.get("kind", "concept"), "?")
                    d = j.get("desc", "")
                    vp(f"   [{i}] [{k}][{pol_label}] {d}")
                    if show_dual_judge:
                        w0 = j.get("why_0", "")
                        w1 = j.get("why_1", "")
                        if w0:
                            vp(f"       阴视：{w0}")
                        if w1:
                            vp(f"       阳视：{w1}")

                z_items = [j for j in judged if j.get("polarity") == "0"]
                o_items = [j for j in judged if j.get("polarity") == "1"]
                b_items = [j for j in judged if j.get("polarity") == "both"]

                az = self._merge_into_pool(pool, z_items, "zeros", "expand", layer)
                ao = self._merge_into_pool(pool, o_items, "ones", "expand", layer)
                ab = self._merge_into_pool(pool, b_items, "both", "expand", layer)
                vp(f"   ➕ 对偶判断归入：0 增 {az} | 1 增 {ao} | both 增 {ab}")

                # ing
                vp(f"\\n🌀 [ing · 修行对撞]...")
                ring = self._phase_ing(
                    question, seed_text, relevant, pool, short=False,
                    perspective_cfg=perspective_cfg)
                ring = self._check_and_retry_ing(
                    ring, question, seed_text, relevant, pool)
                if not ring or len(ring.strip()) < 100:
                    logger.error("ing 重试仍失败")
                    ring = f"（本层 ing 未生成，种子停留）\\n\\n{seed_text}"
                    vp(f"   ⚠️ ing 重试仍失败，本层标记未生成")
                vp(f"\\n   🔥 [ing·修行]\\n{ring}\\n")

                # he
                vp(f"🧘 [& · 融合] 融合出「一个」新产物...")
                product = self._phase_he(question, seed_text, ring, relevant)
                pdesc = product.get("desc", "")
                preason = product.get("reason", "")
                plink = product.get("link_to_question", "")
                vp(f"\\n   ✨ [融合产物（未定极性）]")
                vp(f"      描述：{pdesc}")
                vp(f"      理由：{preason}")
                vp(f"      归问：{plink}")

                vp(f"\\n💬 [产物大白话]...")
                product_plain = self._explain_product(question, product)
                if product_plain:
                    vp(f"   → {product_plain}")
                product["plain_explain"] = product_plain

                # 产物 + 线头对偶判断
                threads_raw = product.get("threads", [])
                thread_candidates = []
                for t in threads_raw:
                    if isinstance(t, dict):
                        td = str(t.get("desc", "")).strip()
                        if td:
                            thread_candidates.append({
                                "desc": td,
                                "kind": str(t.get("kind", "concept")).lower(),
                            })

                combined_candidates = [{"desc": pdesc, "kind": "startpoint"}]
                combined_candidates.extend(thread_candidates)

                vp(f"\\n🔮 [对偶判断 · 产物"
                   f"{' + 线头' if thread_candidates else ''}]...")
                combined_judged = self._dual_judge(
                    question, seed_text, combined_candidates)
                product_judgment = (combined_judged[0] if combined_judged
                                     else {"polarity": "both",
                                           "why_0": "", "why_1": ""})
                thread_judged = (combined_judged[1:]
                                  if len(combined_judged) > 1 else [])

                ppol = product_judgment.get("polarity", "both")
                pol_label = {"0": "0（阴）", "1": "1（阳）",
                              "both": "both（阴阳同具）"}[ppol]
                vp(f"   → 产物极性：{pol_label}")
                if show_dual_judge:
                    vp(f"      阴视：{product_judgment.get('why_0','')}")
                    vp(f"      阳视：{product_judgment.get('why_1','')}")

                if thread_candidates:
                    new_threads = []
                    for i, t in enumerate(thread_candidates):
                        if i < len(thread_judged):
                            j = thread_judged[i]
                            new_threads.append({
                                "desc": t["desc"],
                                "kind": t["kind"],
                                "polarity": j.get("polarity", "both"),
                                "why": (f"阴视：{j.get('why_0','')[:40]}；"
                                        f"阳视：{j.get('why_1','')[:40]}"),
                            })
                    product["threads"] = new_threads
                    for i, t in enumerate(new_threads, 1):
                        tpol = t["polarity"]
                        vp(f"   [{i}][{tpol}] {t['desc']}")

                # 回流
                vp(f"\\n♻️  [回流]...")
                stats = self._recycle(pool, product, product_judgment, layer)
                vp(f"   → 产物回流：归0 {stats['fusion_to_0']} | "
                   f"归1 {stats['fusion_to_1']} | "
                   f"归both {stats['fusion_to_both']}")
                vp(f"   → & 印记（he 提炼）：{stats['amp_added']}")
                vp(f"   → 线头 归0:{stats['threads_to_0']} "
                   f"归1:{stats['threads_to_1']} "
                   f"暂留:{stats['threads_stay']}")

                ing_stats = self._recycle_ing_materials(pool, ring, layer)
                vp(f"   → ing 原材料：& {ing_stats['amps']} | "
                   f"... {ing_stats['threads']} | "
                   f"/ {ing_stats['transitions']}")

                # 压缩
                compress_every = self.config["pool"].get("compress_every_n", 1)
                if layer % compress_every == 0:
                    before = self._pool_health(pool)
                    self._compress_pool(pool)
                    after = self._pool_health(pool)
                    vp(f"\\n🗜️  [压缩] 0: {before['zeros']}→{after['zeros']} | "
                       f"1: {before['ones']}→{after['ones']} | "
                       f"both: {before['both']}→{after['both']}")

                pool_stats_after = self._pool_health(pool)
                growth = {
                    "layer": layer,
                    "total": (pool_stats_after["total"]
                              - pool_stats_before["total"]),
                    "zeros": pool_stats_after["zeros"],
                    "ones": pool_stats_after["ones"],
                    "both": pool_stats_after["both"],
                }
                growth_history.append(growth)

                vp(f"   📊 池累计：0有{pool_stats_after['zeros']} "
                   f"1有{pool_stats_after['ones']} "
                   f"both有{pool_stats_after['both']} "
                   f"| &{pool_stats_after['amp']} "
                   f"| 线头{pool_stats_after['threads']} "
                   f"| 外部{pool_stats_after['external']}")
                vp(f"   📈 本层增长：{growth['total']:+d}")

                # all 判据
                vp(f"\\n🔍 [all 判据]...")
                all_check = self._check_all(
                    question, seed_text, product, product_judgment,
                    pool, prev_products, growth_history,
                    soft_max=soft_max,
                )
                vp(f"   → is_all={all_check['is_all']} | "
                   f"conf={all_check['confidence']:.2f} | "
                   f"aq={all_check.get('answer_quality', 0.0):.2f}")
                vp(f"   → {all_check['why']}")

                product_with_pol = dict(product)
                product_with_pol["polarity"] = ppol
                product_with_pol["why_0"] = product_judgment.get("why_0", "")
                product_with_pol["why_1"] = product_judgment.get("why_1", "")

                layers_data.append({
                    "layer": layer,
                    "seed": seed_text,
                    "external_facts_count": len(external_facts),
                    "expand_yin_raw": r_yin,
                    "expand_yang_raw": r_yang,
                    "candidates": all_candidates,
                    "judged": judged,
                    "ing": ring,
                    "product": product_with_pol,
                    "product_judgment": product_judgment,
                    "all_check": all_check,
                    "recycle_stats": stats,
                    "growth": growth,
                    "probes": [],
                })
                prev_products.append(product_with_pol)

                # 收敛
                if all_check["is_all"]:
                    stop_reason = (f"第 {layer} 层：产物已回答原始问题"
                                   f"（conf={all_check['confidence']:.2f}, "
                                   f"aq={all_check.get('answer_quality', 0.0):.2f}）")
                    vp(f"\\n🌈 {stop_reason}")
                    vp(f"🌈 收敛为一个确定的 1：{pdesc}")
                    stop_kind = "all"
                    break

                # 饱和
                eps = self.config["pool"].get("growth_epsilon", 5)
                sat_streak = self.config["pool"].get("saturation_streak", 2)
                if growth["total"] < eps:
                    saturation_streak += 1
                    vp(f"\\n   💤 池子增长低于 {eps}，"
                       f"饱和 {saturation_streak}/{sat_streak}")
                    if saturation_streak >= sat_streak:
                        stop_reason = (f"第 {layer} 层：连续 {sat_streak} "
                                       f"层池子饱和，自然安住")
                        vp(f"🌙 {stop_reason}")
                        stop_kind = "saturated"
                        break
                else:
                    saturation_streak = 0

                # 层间暂停
                if on_layer_pause is not None:
                    try:
                        decision = on_layer_pause(
                            layer, pool_stats_after,
                            product_with_pol, all_check,
                        )
                    except Exception as e:
                        logger.warning("层间暂停 callback 异常：%s", e)
                        decision = "continue"
                    if decision == "stop":
                        stop_reason = f"第 {layer} 层：用户选择安住"
                        vp(f"\\n🌙 {stop_reason}")
                        stop_kind = "user"
                        break

                # 软上限
                if layer >= soft_max:
                    last_all = layers_data[-1].get("all_check", {})
                    last_conf = last_all.get("confidence", 0.0)
                    if last_conf >= 0.5:
                        stop_reason = (f"第 {layer} 层：软上限 {soft_max} 到"
                                       f"（all 置信度 {last_conf:.2f}，接近收敛）")
                    else:
                        stop_reason = (f"第 {layer} 层：软上限 {soft_max} 到"
                                       f"（未达 all）")
                    vp(f"\\n🌙 {stop_reason}")
                    stop_kind = "soft_max"
                    break

                # 探针
                vp(f"\\n🌱 [探针 · 自问]...")
                relevant_for_probe = self._retrieve_relevant(
                    pool, retrieve_seed, top_k)
                probe_data = self._phase_probe(
                    question, seed_text, relevant_for_probe,
                    product_with_pol, product_judgment,
                )
                probes = probe_data.get("probes", [])
                if not probes:
                    vp("   ⚠️ 探针生成失败，用产物作为种子")
                    seed_text = (f"【上一层产物】[{ppol}] {pdesc}\\n"
                                 f"归问：{plink}")
                else:
                    vp(f"   🌱 生发 {len(probes)} 个探针，进入对偶判断...")
                    probe_candidates = [{"desc": p["desc"], "kind": "question"}
                                         for p in probes]
                    probe_judged = self._dual_judge(
                        question, seed_text, probe_candidates)
                    for i, p in enumerate(probes):
                        if i < len(probe_judged):
                            p["polarity"] = probe_judged[i].get(
                                "polarity", "both")
                            p["why_0"] = probe_judged[i].get("why_0", "")
                            p["why_1"] = probe_judged[i].get("why_1", "")

                    for i, pr in enumerate(probes, 1):
                        pol = pr.get("polarity", "both")
                        pol_label = {"0": "0（阴）", "1": "1（阳）",
                                      "both": "both"}[pol]
                        vp(f"      [{i}] [{pol_label}] {pr['desc']}")
                        vp(f"          为何：{pr['why'][:60]}")
                        if pr.get("link"):
                            vp(f"          归问：{pr['link'][:60]}")
                        if show_dual_judge:
                            w0 = pr.get("why_0", "")
                            w1 = pr.get("why_1", "")
                            if w0:
                                vp(f"          阴视：{w0}")
                            if w1:
                                vp(f"          阳视：{w1}")

                    probe_zeros = [p for p in probes
                                    if p.get("polarity") == "0"]
                    probe_ones = [p for p in probes
                                   if p.get("polarity") == "1"]
                    probe_both = [p for p in probes
                                   if p.get("polarity") == "both"]
                    pz = self._merge_into_pool(
                        pool, probe_zeros, "zeros", "probe", layer)
                    po = self._merge_into_pool(
                        pool, probe_ones, "ones", "probe", layer)
                    pb = self._merge_into_pool(
                        pool, probe_both, "both", "probe", layer)
                    vp(f"   ♻️ 探针回流：0增{pz} 1增{po} both增{pb}")

                    first_probe = probes[0]
                    seed_text = (
                        f"【上一层产物】[{ppol}] {pdesc}\\n"
                        f"【归问】{plink}\\n\\n"
                        f"【自问探针 · {first_probe.get('polarity','?')}】\\n"
                        f"{first_probe['desc']}\\n\\n"
                        f"【探针归问】{first_probe.get('link', '')}"
                    )

                layers_data[-1]["probes"] = probes
                vp(f"\\n   .. 万物回流 → 产物 + & + 线头 + 探针 已入池")
                vp(f"   ... 螺旋递归 → 第 {layer + 1} 层（仍锚于原始问题）")
                layer += 1

            # 出内层
            if stop_kind in ("all", "user"):
                break

            if on_soft_max_reached is None:
                break

            try:
                new_soft = on_soft_max_reached(
                    layer, soft_max, hard_max, prev_products,
                )
            except Exception as e:
                logger.warning("续跑 callback 异常：%s", e)
                new_soft = None

            if new_soft is None:
                stop_reason = f"第 {layer} 层：用户选择停止（未达 all）"
                vp(f"\\n🌙 {stop_reason}")
                stop_kind = "user"
                break

            vp(f"\\n📈 用户选择继续：软上限 {soft_max} → {new_soft}")
            soft_max = new_soft
            if new_soft > hard_max:
                vp(f"   ⚠️ 硬上限 {hard_max} → {new_soft}（自动提高）")
                hard_max = new_soft
            saturation_streak = 0
            layer += 1

        return {
            "layers_data": layers_data,
            "pool": pool,
            "prev_products": prev_products,
            "growth_history": growth_history,
            "stop_reason": stop_reason,
            "stop_kind": stop_kind,
        }
'''


# ============================================================
# 第二视角方法组（插入到 _phase_he 之前）
# ============================================================

NEW_SP_METHODS = '''    def _run_second_perspective(self, question: str,
                                 main_layers: int) -> Optional[dict]:
        """跑第二视角系统。复用 _spiral_core，无交互、少打印。"""
        sp_cfg = self.config.get("second_perspective", {})
        if not sp_cfg.get("enabled"):
            return None

        perspective_key = sp_cfg.get("perspective", "buddhist")
        perspectives = sp_cfg.get("perspectives", {})
        perspective_cfg = perspectives.get(perspective_key)
        if not perspective_cfg:
            logger.warning("未找到第二视角配置：%s", perspective_key)
            return None

        max_layers = int(sp_cfg.get("max_layers", 3))
        second_max = max(1, min(main_layers, max_layers))

        mode_cfg = {
            "label": f"第二视角 · {perspective_cfg.get('name', perspective_key)}",
            "description": f"跨视角复核（上限 {second_max} 层）",
            "soft_max": second_max,
            "hard_max": second_max,
        }

        print(f"\\n🔭 ══════ 第二视角系统 · "
              f"{perspective_cfg.get('name', perspective_key)} ══════")
        print(f"   上限 {second_max} 层 | 判据不变：是否回答了原始问题")
        print(f"   ⚠️ 第二视角没有否决权，只提供置信度调节与差异回流")

        core = self._spiral_core(
            question=question,
            mode_cfg=mode_cfg,
            origin="zero",
            perspective_cfg=perspective_cfg,
            search_enabled=False,
            web_search=None,
            verbose=False,
            show_dual_judge=False,
            on_layer_pause=None,
            on_soft_max_reached=None,
        )

        layers_data = core["layers_data"]
        if not layers_data:
            return None

        last_check = layers_data[-1].get("all_check", {})
        is_all = bool(last_check.get("is_all", False))
        confidence = float(last_check.get("confidence", 0.0))
        aq = float(last_check.get("answer_quality", 0.0))

        all_view = self._render_all_view(
            question, layers_data, core["pool"], core["stop_reason"],
            perspective_cfg=perspective_cfg,
        )

        print(f"\\n🔭 第二视角：is_all={is_all} | "
              f"conf={confidence:.2f} | aq={aq:.2f}")
        print(f"   安住：{core['stop_reason']}")

        return {
            "perspective": perspective_key,
            "perspective_name": perspective_cfg.get("name", perspective_key),
            "layers_data": layers_data,
            "pool": core["pool"],
            "stop_reason": core["stop_reason"],
            "stop_kind": core["stop_kind"],
            "is_all": is_all,
            "confidence": confidence,
            "answer_quality": aq,
            "all_view": all_view,
            "prev_products": core["prev_products"],
        }

    def _align_views(self, question: str, all_a: str, all_b: str,
                      name_a: str = "主视角", name_b: str = "第二视角") -> dict:
        """跨视角对齐判定。只问：两个回答是否指向同一方向。"""
        sp_cfg = self.config.get("second_perspective", {})
        model = sp_cfg.get("align_model") or self.reasoner_model
        temperature = float(sp_cfg.get("align_temperature", 0.3))
        max_tokens = int(sp_cfg.get("align_max_tokens", 1500))

        system = f\'\'\'你是【跨视角对齐判定】。

【唯一任务】
判断两个回答是否指向同一个方向。
不评价哪个对。不评价谁更好。只判断对齐状态。

【五种对齐状态】
- same：指向同一方向，几乎同义
- subset：一个包含另一个，小的那个是大的子集
- complementary：互相补充，不冲突，各说一面
- divergent：指向不同方向，可能冲突
- orthogonal：不可通约，各说各的，无共同语言

【关键约束】
- 不引入新判据
- 不评价正确性、逻辑、结构、像不像
- 若不确定，优先选 complementary 或 orthogonal，不选 same
- diff_points 要具体到"差异点是什么"

严格 JSON：
{{
  "align": "same|subset|complementary|divergent|orthogonal",
  "explain": "80字内",
  "shared_points": ["两个回答共同指向的点，最多3条"],
  "diff_points": [
    {{
      "point": "差异点",
      "side_a": "{name_a}怎么说（30字内）",
      "side_b": "{name_b}怎么说（30字内）"
    }}
  ]
}}
\'\'\'
        user = (
            f"【原始问题】\\n{question}\\n\\n"
            f"【{name_a}的回答】\\n{all_a}\\n\\n"
            f"【{name_b}的回答】\\n{all_b}\\n"
        )

        try:
            raw = self._call(
                system=system, user=user,
                temperature=temperature, max_tokens=max_tokens,
                json_mode=True, model=model,
            )
        except Exception as e:
            logger.error("跨视角对齐判定失败：%s", e)
            return {
                "align": "unknown",
                "explain": f"判定失败：{e}",
                "shared_points": [],
                "diff_points": [],
            }

        data = self._parse_json_safe(raw)
        if not isinstance(data, dict):
            return {
                "align": "unknown",
                "explain": "JSON 解析失败",
                "shared_points": [],
                "diff_points": [],
            }

        align = str(data.get("align", "unknown")).lower()
        if align not in ("same", "subset", "complementary",
                          "divergent", "orthogonal"):
            align = "unknown"

        shared = data.get("shared_points", [])
        if not isinstance(shared, list):
            shared = []
        diffs = data.get("diff_points", [])
        if not isinstance(diffs, list):
            diffs = []

        return {
            "align": align,
            "explain": str(data.get("explain", ""))[:200],
            "shared_points": [str(s)[:120] for s in shared[:3]],
            "diff_points": [
                {
                    "point": str(d.get("point", ""))[:120],
                    "side_a": str(d.get("side_a", ""))[:120],
                    "side_b": str(d.get("side_b", ""))[:120],
                }
                for d in diffs[:5] if isinstance(d, dict)
            ],
        }

    @staticmethod
    def _adjust_confidence(conf_a: float, align: str) -> float:
        """置信度调节。只调，不翻转 is_all。"""
        if align == "same":
            return min(1.0, conf_a + 0.1)
        if align == "subset":
            return conf_a
        if align == "complementary":
            return conf_a
        if align == "divergent":
            return conf_a * 0.9
        if align == "orthogonal":
            return conf_a * 0.85
        return conf_a * 0.95

    def _recycle_cross_view_diff(self, pool: dict, align_result: dict,
                                   layer: int) -> dict:
        """把跨视角差异回流为 & 印记 / 悬空线头。"""
        stats = {"amp": 0, "threads": 0}
        align = align_result.get("align", "unknown")
        diffs = align_result.get("diff_points", [])

        if not diffs:
            return stats

        for d in diffs:
            point = str(d.get("point", "")).strip()
            side_a = str(d.get("side_a", "")).strip()
            side_b = str(d.get("side_b", "")).strip()
            if not point:
                continue

            desc = (f"跨视角差异：{point}｜主视角：{side_a}｜"
                    f"第二视角：{side_b}")

            if align in ("complementary", "orthogonal"):
                if not any(_similar(desc, x.get("desc", ""), 0.8)
                           for x in pool["amp"]):
                    pool["amp"].append({
                        "type": "ontological",
                        "desc": desc,
                        "source": "cross_view",
                        "layer": layer,
                    })
                    stats["amp"] += 1

            if align in ("divergent", "orthogonal"):
                thread_desc = f"跨视角分歧：{point}"
                if not any(_similar(thread_desc, t.get("desc", ""), 0.8)
                           for t in pool["threads"]):
                    pool["threads"].append({
                        "desc": thread_desc,
                        "kind": "thread",
                        "polarity": "both",
                        "why": f"主视角：{side_a}；第二视角：{side_b}",
                        "source": "cross_view",
                        "layer": layer,
                    })
                    stats["threads"] += 1

        return stats

    def _append_cross_view_section(self, all_view: str,
                                     sp_result: Optional[dict],
                                     align_result: Optional[dict],
                                     conf_before: float,
                                     conf_after: float) -> str:
        """在 all_view 末尾追加第四段：跨视角差异。"""
        if not sp_result:
            return all_view

        name = sp_result.get("perspective_name", "第二视角")
        is_all = sp_result.get("is_all", False)

        lines = [all_view, ""]
        lines.append(f"## 四、跨视角差异（第二视角：{name}）")
        lines.append("")

        if not is_all:
            lines.append(f"- 对齐状态：**单视角收敛**（第二视角未达 all）")
            lines.append(f"- 第二视角安住原因：{sp_result.get('stop_reason', '')}")
            lines.append(f"- 处理：主视角 all 仍然成立，不作降级")
            return "\\n".join(lines)

        if align_result is None:
            lines.append(f"- 对齐状态：未知（对齐判定失败）")
            return "\\n".join(lines)

        align = align_result.get("align", "unknown")
        align_label = {
            "same": "same（指向同一方向）",
            "subset": "subset（一个包含另一个）",
            "complementary": "complementary（互补）",
            "divergent": "divergent（分歧）",
            "orthogonal": "orthogonal（不可通约）",
            "unknown": "unknown",
        }.get(align, align)

        lines.append(f"- 对齐状态：{align_label}")
        if align_result.get("explain"):
            lines.append(f"- 判定说明：{align_result['explain']}")
        lines.append(f"- 置信度：{conf_before:.2f} → {conf_after:.2f}")
        lines.append(f"- 第二视角安住原因：{sp_result.get('stop_reason', '')}")

        shared = align_result.get("shared_points", [])
        if shared:
            lines.append("")
            lines.append("- **共同指向**：")
            for s in shared:
                lines.append(f"  - {s}")

        diffs = align_result.get("diff_points", [])
        if diffs:
            lines.append("")
            lines.append("- **差异点**（不消解，作为 & 或悬空线头保留）：")
            for d in diffs:
                lines.append(f"  - {d.get('point', '')}")
                lines.append(f"    - 主视角：{d.get('side_a', '')}")
                lines.append(f"    - 第二视角：{d.get('side_b', '')}")

        return "\\n".join(lines)

    def _run_cross_view_check(self, question: str, main_layers_data: List[dict],
                               main_all_view: str) -> dict:
        """总入口：跑第二视角 + 对齐判定 + 差异回流 + 追加第四段。"""
        main_layer_count = len(main_layers_data)
        last_check = main_layers_data[-1].get("all_check", {})
        conf_before = float(last_check.get("confidence", 0.0))

        sp_result = self._run_second_perspective(question, main_layer_count)
        if not sp_result:
            return {
                "sp_result": None, "align": None,
                "conf_before": conf_before, "conf_after": conf_before,
                "new_all_view": main_all_view, "recycle_stats": {},
            }

        align_result = None
        conf_after = conf_before * 0.95
        recycle_stats = {}

        if sp_result.get("is_all"):
            align_result = self._align_views(
                question, main_all_view, sp_result["all_view"],
                name_a="主视角", name_b=sp_result["perspective_name"],
            )
            conf_after = self._adjust_confidence(
                conf_before, align_result.get("align", "unknown")
            )

        new_all_view = self._append_cross_view_section(
            main_all_view, sp_result, align_result, conf_before, conf_after
        )

        return {
            "sp_result": sp_result,
            "align": align_result,
            "conf_before": conf_before,
            "conf_after": conf_after,
            "new_all_view": new_all_view,
            "recycle_stats": recycle_stats,
        }
'''


# ============================================================
# 替换方法
# ============================================================

NEW_RENDER_ALL_VIEW = '''    def _render_all_view(self, question, layers_data, pool, stop_reason,
                          perspective_cfg: Optional[dict] = None) -> str:
        products_text = []
        for ld in layers_data:
            n = ld["layer"]
            p = ld.get("product", {})
            j = ld.get("product_judgment", {})
            link = p.get("link_to_question", "")
            pol = j.get("polarity", "?")
            products_text.append(
                f"第 {n} 层 · [{pol}] {p.get('desc','')}"
                + (f"【归问：{link}】" if link else "")
            )

        amp_text = "\\n".join(
            f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}"
            for a in pool["amp"][-15:]
        ) or "（无 & 印记）"

        both_threads = [t for t in pool["threads"] if t.get("polarity") == "both"]
        threads_text = "\\n".join(
            f"- {t.get('desc','')}" for t in both_threads[-8:]
        ) or "（无线头悬空）"

        ext_text = ""
        if pool.get("external"):
            lines = []
            for r in pool["external"][-8:]:
                t = r.get("title", "")
                s = r.get("snippet", "")[:120]
                lines.append(f"- {t}：{s}")
            ext_text = "\\n".join(lines)

        extra_section = ""
        if ext_text:
            extra_section = f"\\n【外部事实（联网获取 · 供参考）】\\n{ext_text}\\n"

        prompt = f"""你是 DGTF 的 (all) 生成者。

经过 {len(layers_data)} 层螺旋展开，现在要生成对原始问题的最终回答。

【原始问题（必须正面回答）】
{question}

【安住原因】
{stop_reason}

【每层产物（带极性与归问）】
{chr(10).join(products_text)}

【& 印记】
{amp_text}

【both 线头】
{threads_text}
{extra_section}
════════════════════════════════════════════════════════════
严格三段输出：

## 一、直接回答
3-5 句话，直接回答原始问题。这是一个确定的 1。
若答案本身是分层的，标明每一层。
若答案本身是空集，说明为什么空集。

## 二、从问到答的螺旋轨迹
3-5 条：第N层：[极性] 产物 → 对原始问题推进了什么

## 三、& 张力与悬空线头
- 逐条列出 & 印记：它是什么、为什么不能消解、与之相处
- 3-5 条悬空线头：是什么、可能通向何处

【长度约束】三段必须齐全，总计不超过 1500 字。
每段不超过 300 字。宁可每段短，也不要只有一段超长。

语气：直接、清醒、克制、不煽情。允许以"……"结尾。
════════════════════════════════════════════════════════════
"""

        render_cfg = self.config["phases"].get("render_all", {})
        max_tokens = int(render_cfg.get("max_tokens", 8000))

        system_base = "你是 DGTF 的 (all) 生成者。给出对原始问题的正面回答。"
        if perspective_cfg and perspective_cfg.get("language_boundary"):
            system_base += ("\\n\\n【本视角的语域倾向】\\n"
                             + perspective_cfg["language_boundary"])

        result = ""
        try:
            result = self._call(
                system=system_base,
                user=prompt,
                temperature=0.4,
                max_tokens=max_tokens,
                model=self.reasoner_model,
            )
        except Exception as e:
            logger.warning("(all) reasoner 失败，回退到默认模型：%s", e)
            try:
                result = self._call(
                    system=system_base,
                    user=prompt,
                    temperature=0.4,
                    max_tokens=max_tokens,
                    model=self.default_model,
                )
            except Exception as e2:
                logger.error("(all) 生成失败: %s", e2)
                return "（(all) 生成失败）"

        if not self._is_all_view_complete(result):
            logger.warning("(all) 输出不完整（长度=%d），用紧凑 prompt 重试",
                           len(result or ""))
            print(f"   ⚠️ (all) 输出疑似截断（长度={len(result or '')}），重试...")

            compact_products = []
            for ld in layers_data:
                p = ld.get("product", {})
                j = ld.get("product_judgment", {})
                compact_products.append(
                    f"第{ld['layer']}层 · [{j.get('polarity','?')}] {p.get('desc','')}"
                )

            compact_amp = "\\n".join(
                f"- [{AMP_TYPES.get(a.get('type',''),'?')}] {a.get('desc','')}"
                for a in pool.get("amp", [])[-8:]
            ) or "（无 & 印记）"

            compact_prompt = f"""你是 DGTF 的 (all) 生成者。

【原始问题】
{question}

【每层产物】
{chr(10).join(compact_products)}

【& 印记（最近8条）】
{compact_amp}

════════════════════════════════════════════════════════════
【长度约束】三段必须齐全，总计不超过 1000 字。宁可每段短，不可丢段。

## 一、直接回答
3-4 句话。这是一个确定的 1。

## 二、从问到答的螺旋轨迹
每层一行：第N层：[极性] 产物 → 对原始问题的推进。

## 三、& 张力与悬空线头
列出 3-5 条 & 印记，每条一句话。再列 2-3 条悬空线头。
════════════════════════════════════════════════════════════
"""
            try:
                result2 = self._call(
                    system="你是 DGTF 的 (all) 生成者。简洁、完整、不省略任何段落。",
                    user=compact_prompt,
                    temperature=0.4,
                    max_tokens=6000,
                    model=self.reasoner_model,
                )
                if self._is_all_view_complete(result2):
                    return result2
                if len(result2 or "") > len(result or ""):
                    return result2
            except Exception as e3:
                logger.error("(all) 紧凑重试失败：%s", e3)

        return result
'''

NEW_RUN = '''    def run(self, question: str) -> str:
        start = time.time()
        original_question = question

        if self.config["interaction"].get("show_philosophy", True):
            print(PHILOSOPHY)

        interaction_enabled = self.config["interaction"].get("enabled", True)

        # 1. 搜索模式
        search_cfg_from_user = {"enabled": False, "provider": "", "api_key": ""}
        if (interaction_enabled
                and self.config["interaction"].get("ask_mode_search", True)):
            search_cfg_from_user = Interaction.ask_search_mode()
        self.search_enabled = search_cfg_from_user["enabled"]

        if self.search_enabled:
            scfg = dict(self.config.get("search", {}))
            scfg["provider"] = search_cfg_from_user["provider"]
            scfg["api_key"] = search_cfg_from_user["api_key"]
            self.web_search = WebSearch(scfg)

        # 2. 模式
        if interaction_enabled:
            self.mode_cfg = Interaction.ask_mode(self)
        else:
            self.mode_cfg = dict(self.config["modes"]["flow"])

        # 3. 起点
        if (interaction_enabled
                and self.config["interaction"].get("ask_origin", True)):
            origin = Interaction.ask_origin()
        else:
            origin = "zero"

        # 头部打印
        print(f"\\n{'=' * 64}")
        print(f"🤔 原始问题（锚点）: {original_question}")
        print(f"{'=' * 64}")
        print(f"   节奏: {self.mode_cfg['label']} | "
              f"软 {self.mode_cfg['soft_max']} | "
              f"硬 {self.mode_cfg['hard_max']} | "
              f"起点: {origin}")
        if self.search_enabled:
            print(f"   模式: 联网辅助（{search_cfg_from_user['provider']}）")
        else:
            print(f"   模式: 纯内部")
        print(f"   ★ 螺旋回归 + 对偶判断 + 归用结晶")

        # 4. 构造交互 callback
        verbose = self.config["output"].get("verbose", True)
        show_dual = self.config["interaction"].get("show_dual_judge", True)

        def on_layer_pause(layer, pool_stats, product, all_check):
            if not interaction_enabled:
                return "continue"
            try:
                return Interaction.ask_stop_or_continue(
                    layer,
                    pool_stats["zeros"], pool_stats["ones"],
                    pool_stats["both"], pool_stats["amp"],
                    pool_stats["threads"], pool_stats["external"],
                    product,
                )
            except Exception as e:
                logger.warning("层间暂停失败：%s", e)
                return "continue"

        def on_soft_max_reached(layer, soft_max, hard_max, prev_products):
            if not interaction_enabled:
                return None
            extend_timeout = self.config["interaction"].get(
                "extend_timeout", 15)
            try:
                return Interaction.ask_extend_or_stop(
                    layer=layer,
                    soft_max=soft_max,
                    hard_max=hard_max,
                    last_products=prev_products,
                    timeout=extend_timeout,
                )
            except Exception as e:
                logger.warning("续跑询问失败：%s", e)
                return None

        # 5. 跑螺旋
        core = self._spiral_core(
            question=original_question,
            mode_cfg=self.mode_cfg,
            origin=origin,
            perspective_cfg=None,
            search_enabled=self.search_enabled,
            web_search=self.web_search,
            verbose=verbose,
            show_dual_judge=show_dual,
            on_layer_pause=on_layer_pause,
            on_soft_max_reached=on_soft_max_reached,
        )

        layers_data = core["layers_data"]
        pool = core["pool"]
        prev_products = core["prev_products"]
        growth_history = core["growth_history"]
        stop_reason = core["stop_reason"]
        stop_kind = core["stop_kind"]

        # 6. 收尾打印
        elapsed = time.time() - start
        print(f"\\n{'=' * 64}")
        print(f"✨ 螺旋完成 | 耗时 {elapsed:.1f}s | 共 {len(layers_data)} 层")
        print(f"🌙 安住原因: {stop_reason}")
        print(f"📊 {self.total_calls} 次 LLM | {self.total_tokens} tokens")
        if self.pool_evictions:
            print(f"🗑️  池淘汰: {self.pool_evictions} 条（超上限）")
        print(f"{'=' * 64}")

        if prev_products:
            print("\\n🔗 产物链（每层极性与归问）：")
            for i, p in enumerate(prev_products, 1):
                link = p.get("link_to_question", "")
                pol = p.get("polarity", "?")
                pexp = p.get("plain_explain", "")
                print(f"   第 {i} 层 → [{pol}] {p.get('desc','')}")
                if link:
                    print(f"           归问：{link}")
                if pexp:
                    print(f"           大白话：{pexp}")

        print(f"\\n📦 此刻池子：")
        print(f"   0（阴）{len(pool['zeros'])} 条 | "
              f"1（阳）{len(pool['ones'])} 条 | "
              f"both {len(pool['both'])} 条 | "
              f"外部 {len(pool['external'])} 条")

        for target, label in [("ones", "1（阳）· 已确立"),
                                ("zeros", "0（阴）· 潜藏"),
                                ("both", "both · 阴阳同具")]:
            if pool[target]:
                print(f"\\n   【{label}（最近 8 条）】")
                for i, item in enumerate(pool[target][-8:], 1):
                    k = KINDS.get(item.get("kind", "concept"), "?")
                    d = item.get("desc", "")
                    print(f"     {i}. [{k}] {d}")
                    if show_dual and item.get("why_0"):
                        print(f"          阴视：{item.get('why_0', '')[:60]}")
                    if show_dual and item.get("why_1"):
                        print(f"          阳视：{item.get('why_1', '')[:60]}")

        if pool["amp"]:
            total_amp = len(pool["amp"])
            show_last = 10
            print(f"\\n🧘 & 印记（共 {total_amp} 条，"
                  f"显示最近 {min(total_amp, show_last)} 条）：")
            for i, a in enumerate(pool["amp"][-show_last:], 1):
                src = a.get("source", "")
                tag = " [ing]" if src == "ing" else ""
                print(f"     {i}. [{AMP_TYPES.get(a.get('type',''),'?')}]"
                      f"{tag} {a.get('desc','')}")
            if total_amp > show_last:
                print(f"     ... 还有 {total_amp - show_last} 条"
                      f"（详见保存的 Markdown/JSON）")

        both_threads = [t for t in pool["threads"]
                         if t.get("polarity") == "both"]
        if both_threads:
            print(f"\\n🌊 both 线头（……）：")
            for i, t in enumerate(both_threads, 1):
                print(f"     {i}. {t.get('desc', '')}")

        if pool["external"]:
            print(f"\\n🌐 外部事实（最近 5 条）：")
            for i, r in enumerate(pool["external"][-5:], 1):
                print(f"     {i}. {r.get('title', '')[:70]}")
                print(f"        来源：{r.get('url', '')}")

        # 7. all 生成
        all_view = ""
        cross_view_result: Optional[dict] = None
        if layers_data:
            print("\\n🎯 生成 (all) · 对原始问题的回答...")
            all_view = self._render_all_view(
                original_question, layers_data, pool, stop_reason)
            print(f"\\n{'=' * 64}\\n🎯 对原始问题的回答\\n{'=' * 64}")
            print(all_view)
            print(f"{'=' * 64}\\n")

            # 7.1 第二视角系统
            last_check = layers_data[-1].get("all_check", {})
            sp_enabled = self.config.get(
                "second_perspective", {}).get("enabled", False)
            if sp_enabled and last_check.get("is_all"):
                try:
                    cross_view_result = self._run_cross_view_check(
                        original_question, layers_data, all_view
                    )
                    if cross_view_result.get("sp_result"):
                        sp = cross_view_result["sp_result"]
                        align = cross_view_result.get("align")
                        conf_before = cross_view_result.get("conf_before", 0.0)
                        conf_after = cross_view_result.get("conf_after", 0.0)

                        if align:
                            print(f"\\n🔭 [跨视角对齐] {align.get('align', '?')}")
                            if align.get("explain"):
                                print(f"   {align['explain']}")
                            print(f"   置信度：{conf_before:.2f} → "
                                  f"{conf_after:.2f}")

                            stats = self._recycle_cross_view_diff(
                                pool, align, len(layers_data)
                            )
                            cross_view_result["recycle_stats"] = stats
                            print(f"   差异回流：& 增 {stats['amp']} | "
                                  f"悬空线头增 {stats['threads']}")
                        else:
                            print(f"\\n🔭 [跨视角] 第二视角未判 all，"
                                  f"标注'单视角收敛'")

                        all_view = cross_view_result["new_all_view"]

                        print(f"\\n{'=' * 64}\\n"
                              f"🎯 对原始问题的回答（含跨视角）\\n"
                              f"{'=' * 64}")
                        print(all_view)
                        print(f"{'=' * 64}\\n")
                except Exception as e:
                    logger.exception("第二视角系统失败：%s", e)
                    print(f"\\n⚠️ 第二视角系统失败：{e}")

        # 8. 结晶
        crystal: Dict[str, Any] = {}
        if all_view and layers_data:
            crystal_modes: Tuple[str, ...] = ()

            cmd_crystal = self.config.get("_cmd_crystal", "")
            if cmd_crystal:
                if cmd_crystal == "none":
                    crystal_modes = ()
                elif cmd_crystal == "all":
                    crystal_modes = ("plain", "steps", "code", "insight")
                elif cmd_crystal in CRYSTAL_LABELS:
                    crystal_modes = (cmd_crystal,)
            else:
                ask_crystal = self.config["interaction"].get(
                    "ask_crystallize", True)
                if interaction_enabled and ask_crystal:
                    crystal_modes = Interaction.ask_crystallize()
                else:
                    auto = self.config.get("crystal", {}).get(
                        "auto_modes", []) or []
                    crystal_modes = tuple(
                        m for m in auto if m in CRYSTAL_LABELS)

            if crystal_modes:
                crystallizer = Crystallizer(self)
                crystal = crystallizer.run(
                    original_question, all_view, pool, layers_data,
                    modes=crystal_modes,
                )
                self._print_crystal(crystal)

        # 9. 保存
        self._save(original_question, layers_data, pool, stop_reason,
                    all_view, growth_history,
                    search_cfg_from_user, crystal,
                    cross_view_result=cross_view_result)

        return prev_products[-1].get("desc", "") if prev_products else ""
'''


# ============================================================
# 补丁应用逻辑
# ============================================================

def replace_class_method(text: str, name: str, new_code: str) -> str:
    """替换类方法：从 '    def name(' 到下一个同级方法或顶层 def。"""
    pat = re.compile(
        rf"^    def {re.escape(name)}\(.*?(?=^    def |^def |^\n\nif |\Z)",
        re.DOTALL | re.MULTILINE,
    )
    m = pat.search(text)
    if not m:
        raise RuntimeError(f"找不到方法：{name}")
    return text[:m.start()] + new_code + text[m.end():]


def insert_before(text: str, anchor: str, code: str) -> str:
    idx = text.find(anchor)
    if idx == -1:
        raise RuntimeError(f"找不到锚点：{anchor[:60]!r}")
    return text[:idx] + code + text[idx:]


def insert_after_method_end(text: str, name: str, code: str) -> str:
    """在某个方法结束后插入新方法。"""
    pat = re.compile(
        rf"^(    def {re.escape(name)}\(.*?)(?=^    def |^def |^\n\nif |\Z)",
        re.DOTALL | re.MULTILINE,
    )
    m = pat.search(text)
    if not m:
        raise RuntimeError(f"找不到方法：{name}")
    insert_at = m.end()
    return text[:insert_at] + "\n" + code + text[insert_at:]


def main():
    if len(sys.argv) < 2:
        print("用法：python apply_sp_patch.py <原文件路径>")
        print("例如：python apply_sp_patch.py 'DGTF v6.71.py'")
        sys.exit(1)

    src = Path(sys.argv[1])
    if not src.exists():
        print(f"❌ 文件不存在：{src}")
        sys.exit(1)

    bak = src.with_name(src.stem + src.suffix + ".bak")
    shutil.copy2(src, bak)
    print(f"✓ 已备份：{bak}")

    try:
        text = src.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        text = src.read_text(encoding="gbk")
        print("  （使用 GBK 编码读取）")

    steps = [
        ("插入配置块 second_perspective", lambda t: insert_before(
            t, '    "output": {', NEW_CONFIG)),
        ("替换 _expand_yin_view", lambda t: replace_class_method(
            t, "_expand_yin_view", NEW_EXPAND_YIN)),
        ("替换 _expand_yang_view", lambda t: replace_class_method(
            t, "_expand_yang_view", NEW_EXPAND_YANG)),
        ("替换 _phase_ing", lambda t: replace_class_method(
            t, "_phase_ing", NEW_PHASE_ING)),
        ("插入 _spiral_core", lambda t: insert_after_method_end(
            t, "_check_and_retry_ing", NEW_SPIRAL_CORE)),
        ("插入第二视角方法组", lambda t: insert_after_method_end(
            t, "_spiral_core", NEW_SP_METHODS)),
        ("替换 _render_all_view", lambda t: replace_class_method(
            t, "_render_all_view", NEW_RENDER_ALL_VIEW)),
        ("替换 run", lambda t: replace_class_method(
            t, "run", NEW_RUN)),
    ]

    for label, fn in steps:
        try:
            text = fn(text)
            print(f"  ✓ {label}")
        except Exception as e:
            print(f"  ✗ {label} 失败：{e}")
            print("\n⚠️ 原文件已备份，未修改源文件。")
            sys.exit(2)

    # ---- 补丁 9：修改 _save 签名与内容 ----
    text = text.replace(
        "    def _save(self, question, layers_data, pool, stop_reason, all_view,\n"
        "              growth_history, search_cfg, crystal=None):",
        "    def _save(self, question, layers_data, pool, stop_reason, all_view,\n"
        "              growth_history, search_cfg, crystal=None,\n"
        "              cross_view_result: Optional[dict] = None):",
    )
    print("  ✓ _save 签名")

    text = text.replace(
        '                    "all_view": all_view,\n'
        '                    "crystal": crystal,',
        '                    "all_view": all_view,\n'
        '                    "crystal": crystal,\n'
        '                    "cross_view": cross_view_result,',
    )
    print("  ✓ JSON 导出新增 cross_view 字段")

    # 在 "## 嵌套层" 之前写入第二视角段落
    sp_section = '''
            if cross_view_result and cross_view_result.get("sp_result"):
                sp = cross_view_result["sp_result"]
                align = cross_view_result.get("align")
                f.write("## 第二视角系统\\n\\n")
                f.write(f"**视角**: {sp.get('perspective_name', '')}\\n\\n")
                f.write(f"**层数**: {len(sp.get('layers_data', []))}\\n\\n")
                f.write(f"**安住原因**: {sp.get('stop_reason', '')}\\n\\n")
                f.write(f"**is_all**: {sp.get('is_all')} | "
                        f"conf={sp.get('confidence', 0):.2f} | "
                        f"aq={sp.get('answer_quality', 0):.2f}\\n\\n")
                f.write(f"**置信度调节**: "
                        f"{cross_view_result.get('conf_before', 0):.2f} → "
                        f"{cross_view_result.get('conf_after', 0):.2f}\\n\\n")
                if sp.get("all_view"):
                    f.write("### 第二视角 · all\\n\\n")
                    f.write(sp["all_view"] + "\\n\\n")
                if align:
                    f.write("### 跨视角对齐判定\\n\\n")
                    f.write(f"- 对齐状态：{align.get('align', 'unknown')}\\n")
                    f.write(f"- 说明：{align.get('explain', '')}\\n")
                    if align.get("shared_points"):
                        f.write("- 共同指向：\\n")
                        for s in align["shared_points"]:
                            f.write(f"  - {s}\\n")
                    if align.get("diff_points"):
                        f.write("- 差异点：\\n")
                        for d in align["diff_points"]:
                            f.write(f"  - {d.get('point', '')}\\n")
                            f.write(f"    - 主视角：{d.get('side_a', '')}\\n")
                            f.write(f"    - 第二视角：{d.get('side_b', '')}\\n")
                    f.write("\\n")
                f.write("### 第二视角 · 各层详情\\n\\n")
                for ld in sp.get("layers_data", []):
                    f.write(f"#### 第二视角 · 第 {ld['layer']} 层\\n\\n")
                    f.write(f"**种子**\\n\\n{ld['seed']}\\n\\n")
                    f.write(f"**【阴视角展开】**\\n\\n{ld.get('expand_yin_raw','')}\\n\\n")
                    f.write(f"**【阳视角展开】**\\n\\n{ld.get('expand_yang_raw','')}\\n\\n")
                    f.write(f"**【对偶判断】**\\n\\n")
                    for i, j in enumerate(ld.get("judged", []), 1):
                        pol = j.get("polarity", "?")
                        f.write(f"{i}. [{pol}] {j.get('desc','')}\\n")
                    f.write("\\n")
                    f.write(f"**【ing】**\\n\\n{ld['ing']}\\n\\n")
                    p = ld.get("product", {})
                    j = ld.get("product_judgment", {})
                    f.write(f"**【融合产物】**\\n\\n")
                    f.write(f"- 描述：{p.get('desc','')}\\n")
                    f.write(f"- 归问：{p.get('link_to_question','')}\\n")
                    f.write(f"- 极性：{j.get('polarity','?')}\\n\\n")
                    ac = ld["all_check"]
                    f.write(f"**【all 判据】** is_all={ac['is_all']} "
                            f"conf={ac['confidence']} — {ac['why']}\\n\\n")
                    f.write("---\\n\\n")

            f.write("## 嵌套层\\n\\n")'''

    text = text.replace('            f.write("## 嵌套层\\n\\n")', sp_section)
    print("  ✓ Markdown 新增第二视角段落")

    # ---- 补丁 10：main() 加 --sp 参数 ----
    text = text.replace(
        '    parser.add_argument("--crystal", default="",\n'
        '                        choices=["", "plain", "steps", "code", "insight",\n'
        '                                 "all", "none"],\n'
        '                        help="归用 · 结晶模式。空=交互询问；all=全部；none=跳过")',
        '    parser.add_argument("--crystal", default="",\n'
        '                        choices=["", "plain", "steps", "code", "insight",\n'
        '                                 "all", "none"],\n'
        '                        help="归用 · 结晶模式。空=交互询问；all=全部；none=跳过")\n'
        '    parser.add_argument("--sp", default="",\n'
        '                        choices=["", "on", "off", "daoist", "buddhist",\n'
        '                                 "scientific", "engineering", "poetic", "zen"],\n'
        '                        help="第二视角系统。空=用配置；on=默认视角；off=关闭")',
    )

    text = text.replace(
        '    if args.crystal:\n'
        '        engine.config["_cmd_crystal"] = args.crystal\n'
        '        engine.config["interaction"]["ask_crystallize"] = False',
        '    if args.crystal:\n'
        '        engine.config["_cmd_crystal"] = args.crystal\n'
        '        engine.config["interaction"]["ask_crystallize"] = False\n'
        '\n'
        '    if args.sp == "off":\n'
        '        engine.config["second_perspective"]["enabled"] = False\n'
        '    elif args.sp == "on":\n'
        '        engine.config["second_perspective"]["enabled"] = True\n'
        '    elif args.sp:\n'
        '        engine.config["second_perspective"]["enabled"] = True\n'
        '        engine.config["second_perspective"]["perspective"] = args.sp',
    )
    print("  ✓ main() 新增 --sp 参数")

    # 写出
    dst = src.with_name(src.stem + " (SP)" + src.suffix)
    dst.write_text(text, encoding="utf-8")
    print(f"\n✓ 已生成：{dst}")
    print(f"✓ 原文件备份：{bak}")


if __name__ == "__main__":
    main()