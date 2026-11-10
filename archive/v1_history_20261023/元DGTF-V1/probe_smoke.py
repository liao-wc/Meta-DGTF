# -*- coding: utf-8 -*-
"""离线验证 V1.16 探针回归的两处数据流（不调真实 API）：

  1. 过滤：无 link 的探针被丢、增益低于阈值的探针被丢、剩下按增益排序
  2. 回流：第 1 圈生发出来的探针，必须出现在第 2 圈阴阳展开的 prompt 里

绕开 ing / view 生成（那两步走 reasoner + 续跑路径），只测探针这条新增链路。
"""
import importlib.util
import json
import sys

spec = importlib.util.spec_from_file_location("m", "元DGTF-V1.20.2.py")
m = importlib.util.module_from_spec(spec)
sys.modules["m"] = m
spec.loader.exec_module(m)

CAPTURED = []

PROBE_JSON = json.dumps({
    "probes": [
        {"question": "这一圈带不走的那处累，具体卡在哪一个词上没错开",
         "link": "它卡的正是锚点说的没来得及被认出来的那一处",
         "expected_gain": 0.8},
        {"question": "换一种度量：抛开判断，只描述当下最吃力的那一步",
         "link": "把探索从归因拉回锚点说的此刻处境",
         "expected_gain": 0.65},
        {"question": "一个没有 link 的笼统追问",
         "link": "",
         "expected_gain": 0.9},
        {"question": "明知推不动还要硬推的一条",
         "link": "有 link",
         "expected_gain": 0.1},
    ]
}, ensure_ascii=False)


class FakeLLM:
    total_calls = 0
    total_tokens = 0
    default_model = "fake-chat"
    reasoner_model = "fake-reasoner"

    @staticmethod
    def _is_reasoner(name):
        return False

    @staticmethod
    def parse_json(raw):
        try:
            return json.loads(raw)
        except Exception:
            return None

    def call(self, system, user, temperature=0.6, max_tokens=3000, **kw):
        FakeLLM.total_calls += 1
        CAPTURED.append((system, user))
        if "探针" in system:
            return PROBE_JSON
        if "阴" in system or "阳" in system:
            return "- [concept] 测试候选甲\n- [concept] 测试候选乙"
        return "测试输出"


cfg = m.DEFAULT_CONFIG
cfg["output"]["verbose"] = False
cfg["probe"]["min_gain"] = 0.3

llm = FakeLLM()
d = m.DGTF("0", llm, cfg)

# ── 1. 过滤 ────────────────────────────────────────────────
v = m.View(entry="0", anchor="此刻：明明什么都没做，却已经这么累了。")
v.amps = [{"desc": "描述与判决在同一句话里混着", "type": "logical"}]
v.threads = [{"desc": "0 的来源这轮未分，可作下一入口"}]
pool = m.Pool()

probes = d._phase_probe(v, inp=m.Input(question="为什么明明什么都没做却这么累"),
                        pool=pool)
print(f"── 过滤：输入 4 条 → 保留 {len(probes)} 条")
for p in probes:
    print(f"   gain={p['expected_gain']}  {p['question'][:34]}…")
    print(f"        ↩ {p['link'][:34]}…")
assert len(probes) == 2, f"应保留 2 条，实际 {len(probes)}"
assert all(p["expected_gain"] >= 0.3 and p["link"] for p in probes)
assert [p["expected_gain"] for p in probes] == [0.8, 0.65], "应按增益降序"
print("✅ 无 link 的被丢、增益 <0.3 的被丢、其余按增益降序")

# ── 2. 允许空 ──────────────────────────────────────────────
empty_view = m.View(entry="0", anchor="锚点")
empty = d._phase_probe(empty_view, m.Input(question="x"), m.Pool())
assert empty == [], "无 & 无线头时应直接返回空（此处无自问可回归）"
print("✅ 无 residue 时一步都不问 LLM，直接返回空（msg 135 动作 4 允许空）")

# ── 3. 回流到下一圈的展开 prompt ───────────────────────────
CAPTURED.clear()
v.probes = probes
pool.merge([], [], [], probes)
assert len(pool.probes) == 2

d._expand_from_question("为什么明明什么都没做却这么累", pool, v.anchor,
                        seeds=list(pool.probes))
hits = [u for s, u in CAPTURED if "【上一圈没带走的自问】" in u]
print(f"\n── 回流：第 2 圈展开 prompt 命中 {len(hits)} 次")
assert hits, "探针没进第 2 圈的展开 prompt"
seg = hits[0].split("【上一圈没带走的自问】")[1].split("【池】")[0].strip()
print(seg)
assert probes[0]["question"] in hits[0], "第 1 圈的自问原文没出现在 prompt 里"
print("\n✅ 探针从第 1 圈回到了第 2 圈的展开输入（位置侧角度）")

# ── 4. 形状 / 渲染 ────────────────────────────────────────
assert "还没带走的自问" in m.View.shape_of(v)
r = d._render(v, m.Input(question="x"))
assert "【探针回归】" in r
print("✅ 探针进 view 形状（shape_of）与渲染（_render）")

# ── 5. 质量线索 ───────────────────────────────────────────
v2 = m.View(entry="0", anchor="a", amps=[{"desc": "某条 &", "type": "logical"}],
            threads=[{"desc": "某条线头"}], probes=[])
v2.candidates = []
flags = d._quality_check(v2, m.Pool())
assert "probe_return_empty" in flags, flags
print("✅ 有 residue 却无可用探针 → probe_return_empty｜"
      + d._quality_verdict(flags))

print("\n全部断言通过")
