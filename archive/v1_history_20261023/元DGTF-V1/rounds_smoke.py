"""V1.20 多轮机制冒烟测试（不调 LLM）。

用户 2026-09-25 定案：
  1. 探针 —— 先生发，再筛（三标准三入口，≤3，不足不凑）
  2. 默认跑到停止条件触发，或 hard_max = 12
  3. 停止条件两套并存：圈间（连续 2 轮无新 & 或 无线头，近似算无新增）
     + 层末三条（产物相似 / 悬置稳定 / 空转）
  4. 三轮各有形状：摊开 / 深入 / 收束
  5. 最终 view = 全轮次候选 / & / 线头合并去重

跑法：把 `DGTF` 换成假的（不调 LLM），按脚本产 & / 线头 / 探针，
看调度器怎么停、怎么筛、怎么合并。
"""
import importlib.util
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "dgtf", str(Path(__file__).with_name("元DGTF-V1.20.2.py")))
m = importlib.util.module_from_spec(spec)
sys.modules["dgtf"] = m
spec.loader.exec_module(m)

CALLS = []      # 每一圈：{"role","rno","seeds"}
SCRIPT = {}     # {圈号: {"amps":[], "threads":[], "probes":[], "cands":[]}}


class FakeDGTF:
    """假 DGTF：不调 LLM，按 SCRIPT 产出，并照常 merge 进池。"""

    def __init__(self, entry, llm, config):
        self.entry = entry
        self.config = config or m.DEFAULT_CONFIG

    def _decompose_question(self, question):
        # 研究层前置会调它；测试里给两个固定子问题，避免走 LLM
        return [{"id": "q1", "question": "子问题一", "decidability": "partial",
                 "weight": 0.5},
                {"id": "q2", "question": "子问题二", "decidability": "partial",
                 "weight": 0.5}]

    def run(self, inp, pool):
        n = len(CALLS) + 1
        CALLS.append({"role": inp.round_role, "rno": inp.round_no,
                      "seeds": list(inp.seed_probes or [])})
        s = SCRIPT.get(n, {})
        v = m.View(entry=self.entry)
        v.anchor = "锚点：一个待展开的问题"
        # 每圈的显形必须**真的不同**，否则层末"产物相似"会误触发
        v.manifest = s.get("manifest") or (
            ["这一圈看清了账本边界是被补写动作造出来的，不是被发现的。",
             "这一圈撞出人头在账内消失、账外不出现，分母始终没有闭合处。",
             "这一圈把削减与入账的先后次序钉成书写次序，不是事件次序。"][(n - 1) % 3]
        )
        v.idle = False
        for i, d in enumerate(s.get("cands", [])):
            v.candidates.append({"desc": d, "kind": "concept",
                                 "attribute": "0", "position": "0"})
        amps = [{"desc": d, "type": "ontological"} for d in s.get("amps", [])]
        threads = [{"desc": d} for d in s.get("threads", [])]
        probes = [{"question": q, "link": "回到原始问题",
                   "expected_gain": 0.6} for q in s.get("probes", [])]
        v.amps = amps
        v.threads = threads
        v.probes = probes
        # v1.20.1：补丁 B 判"有新增但无推进"时会看生命周期有没有动作，
        # 所以脚本要能造出悬置动作，否则"跑满"类的用例永远被拦下。
        for d in s.get("susp", []):
            v.suspensions.append({"target": d, "reason": "测试用理由",
                                  "reason_type": "explicit"})
        # v1.20.2：真实 run() 在 & 沉淀之后、入池**之前**挡「翻回老地方」
        #   （`drop_rehashes`）。假 DGTF 必须走同一步，否则测不到下沉后的行为
        #   ——只测停止理由会以为是"补丁 B① 还在"，其实判据已经挪到入池前。
        sp = m._spiral_for(self.config, self.entry)
        amps, drop_a = m.drop_rehashes(amps, pool.amps, sp)
        threads, drop_t = m.drop_rehashes(threads, pool.threads, sp)
        v.rehashed = ([dict(d, kind="&") for d in drop_a]
                      + [dict(d, kind="线头") for d in drop_t])
        v.amps = amps
        v.threads = threads
        pool.merge(amps, threads, [], probes)
        return v


def fresh_meta(rounds=3):
    CALLS.clear()
    SCRIPT.clear()
    cfg = m.json.loads(m.json.dumps(m.DEFAULT_CONFIG))
    cfg["output"]["verbose"] = False
    cfg["output"]["self_check"] = False
    meta = m.MetaDGTF(cfg)
    meta.verbose = False
    return meta, cfg, rounds


def check(cond, msg):
    if not cond:
        print(f"✘ {msg}")
        sys.exit(1)
    print(f"✔ {msg}")


# ── 1. 配置默认值 ────────────────────────────────────────────
sp = m.DEFAULT_CONFIG["spiral"]
check(sp["hard_max"] == 12, f"hard_max = 12（默认跑到停止条件触发）→ {sp['hard_max']}")
check(sp["round_idle_limit"] == 2, f"圈间：连续 {sp['round_idle_limit']} 轮无新增 → 停")
check(sp["new_item_similarity"] == 0.75,
      f"近似阈值 {sp['new_item_similarity']}（& / 线头近似也算无新增）")
check(m.DEFAULT_CONFIG["probe"]["select_n"] == 3, "探针默认筛 3 条")

# ── 2. 探针筛选：先生发，再筛 ───────────────────────────────
pool = m.Pool()
pool.amps = [{"desc": "账本边界的补写时刻不可读"}]
pool.threads = [{"desc": "老线头：谁有权限切换产出尺度"}]
probes = [
    {"question": "账本边界的补写时刻能不能被反推出来？", "link": "回到问题",
     "expected_gain": 0.7},                        # ← 最有张力（贴 & ）
    {"question": "资源更少的情况下产出更高由谁来量？", "link": "回到问题",
     "expected_gain": 0.6},                        # ← 最贴近问题（含 key_terms）
    {"question": "书写者的署名位置在哪里？", "link": "回到问题",
     "expected_gain": 0.5},                        # ← 没被问过（与历史都不像）
    {"question": "账本边界的补写时刻不可读这件事本身", "link": "回到问题",
     "expected_gain": 0.4},
]
sel = m.select_probe_focus(
    pool, probes, [], ["资源", "产出", "团队"], "资源更少为何产出更高",
    m.DEFAULT_CONFIG)
check(len(sel) == 3, f"三入口各推一条，凑齐 3 条 → 实得 {len(sel)} 条")
texts = " ".join(s["question"] for s in sel)
check("补写时刻" in texts, "入口①（最有张力）选中了贴着 & 的那条")
check("由谁来量" in texts or "资源更少" in texts,
      "入口②（最贴近问题）选中了贴着问题关键词的那条")

# 入口③单独测（把 ①② 的原料清空，只剩"新鲜度"这一个维度在起作用）
pool3 = m.Pool()
pool3.threads = [{"desc": "老线头：产出尺度由谁切换"}]
sel3 = m.select_probe_focus(
    pool3,
    [{"question": "产出尺度由谁切换，再问一遍", "link": "x",
      "expected_gain": 0.5},
     {"question": "书写者的署名位置在哪里", "link": "x",
      "expected_gain": 0.5}],
    [], [], "", m.DEFAULT_CONFIG)
check(len(sel3) == 1 and "书写者" in sel3[0]["question"],
      "入口③（没被问过）选中了与历史最不相像的那条")

# 不足不凑
few = m.select_probe_focus(pool, probes[:1], [], ["资源"], "锚点",
                           m.DEFAULT_CONFIG)
check(len(few) == 1, f"只有 1 条就只给 1 条，不凑 → {len(few)}")
# select_n = 0 → 不筛
cfg0 = m.json.loads(m.json.dumps(m.DEFAULT_CONFIG))
cfg0["probe"]["select_n"] = 0
alls = m.select_probe_focus(pool, probes, [], ["资源"], "锚点", cfg0)
check(len(alls) == 4, f"select_n=0 → 不筛，全进（{len(alls)} 条）")

# ── 3. 圈间停止 + 三轮角色 + 跨圈合并 ───────────────────────
m.DGTF = FakeDGTF
try:
    meta, cfg, _ = fresh_meta()
    # 第 1 圈产出 & A（新）→ 第 2、3 圈重复 A（近似，不算新）→ 连续 2 轮无新 &
    for n in (1, 2, 3, 4):
        SCRIPT[n] = {
            "amps": ["账本边界的补写时刻不可读"],
            "threads": [f"第{n}圈的新线头方向"],
            "probes": [f"第{n}圈的自问一", f"第{n}圈的自问二"],
            "cands": [f"第{n}圈的候选"],
        }
    res = meta.run("为什么有些团队在资源更少的情况下反而产出更高？",
                   route=["0"], rounds=6)
    v = res["views"]["0"]
    check("无新 &" in (v.get("stop_reason") or ""),
          f"圈间停止触发：{v.get('stop_reason')}")
    check(len(CALLS) == 3,
          f"第 1 圈新增 → 第 2、3 圈无新 & → 第 3 圈停（实跑 {len(CALLS)} 圈）")

    # 三轮角色
    roles = [c["role"] for c in CALLS]
    check(roles[:3] == ["摊开", "深入", "收束"],
          f"三轮各有形状 → {roles}")

    # 探针筛选：第 1 圈生发 2 条 → 第 2 圈拿到 ≤3 条重点
    check(len(CALLS[0]["seeds"]) == 0, "第 1 圈没有上一圈的重点（摊开轮）")
    check(0 < len(CALLS[1]["seeds"]) <= 3,
          f"第 2 圈带着筛出的重点：{len(CALLS[1]['seeds'])} 条（≤3）")

    # 跨圈合并
    cands = v.get("candidates") or []
    check(len(cands) == 3,
          f"最终 view 装**所有轮次**的候选（去重后 {len(cands)} 条，覆盖 3 圈）")
    descs = " ".join(c.get("desc", "") for c in cands)
    check(all(f"第{n}圈的候选" in descs for n in (1, 2, 3)),
          "三圈的候选都在最终 view 里，不是只剩最后一圈")

    # ── 4. 跑满 hard_max 要留痕（实测发现的缺口）──
    meta2, _, _ = fresh_meta()
    SCRIPT.clear()
    # 三圈的 & 必须**真的不同**（近似不算新增），否则会被圈间停止拦下
    amps = ["账本边界的补写时刻不可读",
            "人头去向在账本内外断裂成两截",
            "削减决定与入账的先后次序无法从事件推断"]
    threads = ["录入动作算不算进账本，没人认领",
               "同一批人头是否同时出现在两本账上",
               "外部材料由谁去找、找到什么算数"]
    # v1.20.1：每圈还要**真有推进**（这里给一条新悬置），否则补丁 B
    #   "有新增但无推进"会把它拦下 —— 那正是补丁 B 该做的，不是跑满的用例。
    susps = ["短窗口与长窗口的切换点在哪里",
             "资源充裕团队的内部结构开销怎么记账",
             "裁定更高的人站在哪个团队里"]
    for n in range(1, 4):
        SCRIPT[n] = {"amps": [amps[n - 1]],
                     "threads": [threads[n - 1]],
                     "susp": [susps[n - 1]],
                     "probes": [], "cands": [f"第{n}圈的候选"]}
    res2 = meta2.run("另一个问题", route=["0"], rounds=3)
    v2 = res2["views"]["0"]
    check("体力耗尽" in (v2.get("stop_reason") or ""),
          f"跑满硬上限留痕：{v2.get('stop_reason')}")

    # ── 5. v1.20.1 补丁 B：有新增但无推进 → 停 ──────────────
    #   每圈都长新 & / 新线头（旧判据下"永远有新增"），但生命周期一动不动
    #   ——这正是实测二里研究层跑满 12 圈的样子。
    meta3, _, _ = fresh_meta()
    SCRIPT.clear()
    #   & / 线头每圈都**真的不同**（否则先被"无新增"拦下，测不到补丁 B），
    #   但生命周期一动不动（不给 susp）。
    for n in range(1, 5):
        SCRIPT[n] = {"amps": [amps[(n - 1) % 3]],
                     "threads": [threads[(n - 1) % 3]],
                     "probes": [], "cands": [f"第{n}圈的候选"]}
    res3 = meta3.run("第三个问题", route=["0"], rounds=12)
    v3 = res3["views"]["0"]
    check("无推进" in (v3.get("stop_reason") or ""),
          f"有新增但无推进 → 停：{v3.get('stop_reason')}")
    check(v3.get("rounds_run", 12) < 12,
          f"没跑满 12 圈（实际 {v3.get('rounds_run')} 圈）")

    # ── 5b. v1.20.1 每圈推进留痕（事后对账"怎么停的"只能靠它）────
    log = v3.get("round_log") or []
    check(len(log) == v3.get("rounds_run"),
          f"round_log 条数 = 实际圈数（{len(log)}）")
    check(all({"round", "role", "new_amps", "new_threads",
               "idle_stall"} <= set(g) for g in log) and log,
          "round_log 每条都带 圈号/角色/新增/连续无推进")
    check(any(g.get("idle_stall", 0) > 0 for g in log),
          "round_log 里看得到'从哪一圈开始不推进'")
    check([g.get("role") for g in log] == ["摊开", "深入"][:len(log)],
          f"round_log 记下各圈角色：{[g.get('role') for g in log]}")

    # ── 6. v1.20.2 「翻回老地方」下沉到 & 沉淀（入池前就挡）───
    #   第 4、5 圈各把**第 1 圈**那处断口换个说法再说一遍。
    #   它们该在**入池前**就被挡掉：不进池、不进跨圈合并，
    #   只在 view.rehashed 留痕。症状因此表现为"无新 &"→ 圈间停止。
    meta4, _, _ = fresh_meta()
    SCRIPT.clear()
    A = "人头去向在账内消失、账外不出现的两截断裂"
    SCRIPT[1] = {"amps": [A], "threads": ["录入动作由谁认领没有定论"],
                 "susp": ["补写时刻能否被反推"], "probes": [], "cands": ["c1"]}
    SCRIPT[2] = {"amps": ["削减决定与入账的先后次序无法从事件顺序里推断出来"],
                 "threads": ["两本账上是否同时出现同一批人头"],
                 "susp": ["削减与入账的先后能否从事件推断"],
                 "probes": [], "cands": ["c2"]}
    SCRIPT[3] = {"amps": ["裁定产出更高的人站在哪个团队里，这个位置没有被标记"],
                 "threads": ["分发产出口径的人自己有没有被记录"],
                 "susp": ["裁定者位置能否被标出"],
                 "probes": [], "cands": ["c3"]}
    SCRIPT[4] = {"amps": ["人头去向这件事，在账内消失也在账外不出现，于是断成了两截"],
                 "threads": ["认领录入动作的人没有被记下来，无从判定"],
                 "susp": ["断裂的两截能否接回同一条链"],
                 "probes": [], "cands": ["c4"]}
    SCRIPT[5] = {"amps": ["人头在账内消失、账外不出现，断成两截"],
                 "threads": ["录入动作归谁认领，这一层仍然定不下来"],
                 "susp": ["两截断裂的接回点在哪里"],
                 "probes": [], "cands": ["c5"]}
    res4 = meta4.run("第四个问题", route=["0"], rounds=12)
    v4 = res4["views"]["0"]
    rh = v4.get("rehashed") or []
    check(rh, f"换说法的条目被挡下并留痕（{len(rh)} 条）")
    check(any("人头" in (r.get("same_as") or "") for r in rh),
          "留痕指明了'与池中哪条重复'")
    check(all(r.get("kind") in ("&", "线头") for r in rh),
          "留痕标了类型（& / 线头）")
    pool_amps = [a.get("desc", "") for a in res4["pools"]["0"]["amps"]]
    check(not any(m._similar("人头在账内消失、账外不出现，断成两截", x, 0.85)
                  for x in pool_amps),
          "被挡的那条**确实没进池**（不是只记了账）")
    check(v4.get("rounds_run", 12) < 12,
          f"没跑满 12 圈（实际 {v4.get('rounds_run')} 圈）"
          f"：{v4.get('stop_reason')}")

    # ── 7. v1.20.1 清算与停止分开（元层不以"吸收完"为终）─────
    meta5, _, _ = fresh_meta()
    SCRIPT.clear()
    for n in range(1, 4):
        SCRIPT[n] = {"amps": [f"第{n}圈的印记"], "threads": [f"第{n}圈的线头"],
                     "susp": [f"第{n}圈决定不碰的东西"],
                     "probes": [], "cands": [f"第{n}圈的候选"]}
    res5 = meta5.run("第五个问题", route=["0", "1", "both", "all"], rounds=2)
    v5 = res5["views"].get("all")
    check(v5 is not None, "元层跑出了 view")
    check(not (v5.get("stop_reason") or "").startswith("meta_unsettled"),
          f"meta_unsettled 不再占着「螺旋停止」：{v5.get('stop_reason')!r}")
    check("meta_unsettled" in (v5.get("closure_reason") or "")
          or v5.get("closure_reason") == "",
          f"清算结果单列在 closure_reason：{v5.get('closure_reason')!r}")
finally:
    pass

print("\n全部断言通过")
