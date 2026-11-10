# -*- coding: utf-8 -*-
"""离线验证 V1.19 对撞层悬置张力（docs/三层递归蓝图.md §三）。"""
import importlib.util
import json
import sys

spec = importlib.util.spec_from_file_location("m", "元DGTF-V1.20.2.py")
m = importlib.util.module_from_spec(spec)
sys.modules["m"] = m
spec.loader.exec_module(m)

cfg = m.DEFAULT_CONFIG
cfg["output"]["verbose"] = False
SP = cfg["spiral"]


def layer_view(**kw):
    v = m.View(entry="both")
    for k, val in kw.items():
        setattr(v, k, val)
    return v


print("== 0. 字段与常量 ==")
assert hasattr(m.Pool(), "duel_suspensions")
assert hasattr(m.Pool(), "duel_alignment")
assert hasattr(m.Pool(), "engagements")
assert hasattr(m.View(entry="both"), "adjudications")
assert hasattr(m.View(entry="both"), "duel_suspensions")
assert set(m.DUEL_QUADRANT) == {"both", "rhythm", "stance", "nature"}
print("   ✅ Pool.{duel_suspensions,duel_alignment,engagements} / "
      "View.{adjudications,duel_suspensions} 就位")

print("\n== 1. 四象限对齐 ==")
pp = m.Pool()
pp.suspensions = [
    {"target": "责任归属如何切分", "status": "active"},
    {"target": "时间轴这个维度", "status": "active"},
]
pp.engagements = [
    {"target": "成本归属问题", "how": "碰了"},
    {"target": "流程复杂度", "how": "碰了"},
]
rp = m.Pool()
rp.sub_questions = [
    {"id": 1, "question": "成本归属问题", "weight": 1.0,
     "decidability": "decidable", "status": "answered"},
    {"id": 2, "question": "时间轴这个维度", "weight": 1.0,
     "decidability": "decidable", "status": "answered"},
    {"id": 3, "question": "责任归属如何切分", "weight": 1.0,
     "decidability": "decidable", "status": "open"},
    {"id": 4, "question": "流程复杂度", "weight": 1.0,
     "decidability": "decidable", "status": "open"},
]
rp.deferrals = [
    {"sub_id": 3, "sub_question": "责任归属如何切分", "status": "deferred"},
    {"sub_id": 4, "sub_question": "流程复杂度", "status": "deferred"},
]
al = m._align_suspensions_and_deferrals(pp, rp, SP)
assert al["quality"] == "ok", al
assert al["match_rate"] == 1.0, al
by_quadrant = {q["quadrant"]: q for q in al["quadrants"]}
assert set(by_quadrant) == {"both", "rhythm", "stance", "nature"}, by_quadrant
assert by_quadrant["stance"]["aspect"] == "时间轴这个维度"     # 悬置/碰 → ③
assert by_quadrant["nature"]["aspect"] == "责任归属如何切分"   # 悬置/拖 → ④
assert by_quadrant["rhythm"]["aspect"] == "流程复杂度"          # 碰/拖 → ②
assert by_quadrant["both"]["aspect"] == "成本归属问题"          # 碰/碰 → ①
# ③ 最尖锐优先：排在最前
assert al["quadrants"][0]["quadrant"] == "stance", al["quadrants"]
print(f"   匹配率 {al['match_rate']:.0%}，四象限齐，③ 姿态张力排最前")

print("\n== 2. 匹配率过低 → unaligned（未对齐是合法结果，不硬凑假分歧）==")
empty_p = m.Pool()
empty_r = m.Pool()
al2 = m._align_suspensions_and_deferrals(empty_p, empty_r, SP)
# v1.20.2：原档位名 "failed" 会把"两种不同性质的判断"写成"故障"，
#   用户 2026-09-25 定案改为 unaligned。
assert al2["quality"] == "unaligned", al2
assert al2["match_rate"] == 0.0
print(f"   空对齐 → {al2['quality']}（回退纯语义对撞）")

print("\n== 3. 张力悬置生命周期：新增带 quadrant → 裁决消解 ==")
pool = m.Pool()
st = m.update_duel_suspensions(pool, layer_view(duel_suspensions=[
    {"tension": "两个 view 对成本归属的立场相反", "quadrant": "③",
     "reason": "", "reason_type": "intuitive"},
]), 1, SP)
assert st["new"] == 1, st
assert pool.duel_suspensions[0]["status"] == "active"
assert pool.duel_suspensions[0]["quadrant"] == "③"
assert pool.duel_suspensions[0]["reason_type"] == "intuitive"
# 裁决了它 → resolved
st = m.update_duel_suspensions(pool, layer_view(adjudications=[
    {"tension": "两个 view 对成本归属的立场相反", "polarity": "1", "how": "必须碰"},
]), 2, SP)
assert st["resolved"] == 1, st
assert st["adjudicated"] == 1
assert pool.duel_suspensions[0]["status"] == "resolved"
assert pool.duel_suspensions[0]["resolved_at"] == 2
print("   ✅ 新增（quadrant=③）→ 裁决（极性=1）→ resolved")

print("\n== 4. 撤回 / 确认 ==")
pool2 = m.Pool()
m.update_duel_suspensions(pool2, layer_view(duel_suspensions=[
    {"tension": "节奏上的分歧", "quadrant": "②", "reason": "先挂", "reason_type": "explicit"},
]), 1, SP)
tid = pool2.duel_suspensions[0]["id"]
st = m.update_duel_suspensions(pool2, layer_view(reconfirmations=[
    {"suspension_id": tid, "reason": "仍成立"}]), 2, SP)
assert st["confirmed"] == 1
st = m.update_duel_suspensions(pool2, layer_view(revocations=[
    {"suspension_id": tid, "reason": "其实不是分歧"}]), 3, SP)
assert st["revoked"] == 1
assert pool2.duel_suspensions[0]["status"] == "revoked"
print("   ✅ 确认 → 撤回（悬置可被反驳）")

print("\n== 5. 对撞探针解析（极性/悬置两个独立字段）==")


class DuelLLM:
    total_calls = 0
    total_tokens = 0
    default_model = "f"
    reasoner_model = "fr"
    last_truncated = False

    @staticmethod
    def parse_json(raw):
        try:
            return json.loads(raw)
        except Exception:
            return None

    def call(self, system, user, *a, **k):
        if "探针" in system:
            return json.dumps({
                "probes": [{"question": "让两端换支点再撞一次",
                            "link": "重排对撞顺序", "expected_gain": 0.6}],
                "adjudications": [{"tension": "成本归属分歧", "polarity": "1",
                                   "how": "必须碰"}],
                "duel_suspensions": [{"tension": "节奏分歧", "quadrant": "②",
                                      "reason": "先挂", "reason_type": "explicit"}],
                "reconfirmations": [{"suspension_id": "t_001", "reason": "仍成立"}],
                "revocations": [{"suspension_id": "t_002", "reason": "不是分歧"}],
            }, ensure_ascii=False)
        return ""


c = dict(cfg)
c["memory"] = dict(cfg.get("memory", {}))
d = m.DGTF("both", DuelLLM(), c)
d.verbose = False
v = m.View(entry="both")
v.anchor = "锚点"
v.amps = [{"desc": "某条&", "type": "logical", "source": "both"}]
p5 = m.Pool()
p5.duel_alignment = {"quality": "ok", "match_rate": 0.5,
                     "quadrants": [{"quadrant": "stance", "aspect": "成本归属分歧",
                                    "practice": "悬置", "research": "碰"}]}
probes = d._phase_probe(v, m.Input(question="q", key_terms=["前端"]), p5)
assert probes and probes[0]["question"] == "让两端换支点再撞一次"
assert v.adjudications and v.adjudications[0]["polarity"] == "1"
assert v.duel_suspensions and v.duel_suspensions[0]["quadrant"] == "②"
assert v.reconfirmations and v.reconfirmations[0]["suspension_id"] == "t_001"
assert v.revocations and v.revocations[0]["suspension_id"] == "t_002"
assert not v.idle
print("   ✅ 对撞探针：adjudications（极性）/ duel_suspensions（quadrant）/ "
      "reconfirmations / revocations 全解析到位")

print("\n== 6. 硬约束：无裁决无悬置 → idle（无新张力）==")


class EmptyDuelLLM(DuelLLM):
    def call(self, system, user, *a, **k):
        if "探针" in system:
            return json.dumps({"probes": [], "adjudications": [],
                               "duel_suspensions": [], "reconfirmations": [],
                               "revocations": []})
        return ""


d2 = m.DGTF("both", EmptyDuelLLM(), c)
d2.verbose = False
v2 = m.View(entry="both")
v2.anchor = "锚点"
v2.amps = [{"desc": "某条&", "type": "logical", "source": "both"}]
p6 = m.Pool()
p6.duel_alignment = {"quality": "ok", "match_rate": 0.5,
                     "quadrants": [{"quadrant": "nature", "aspect": "x",
                                    "practice": "悬置", "research": "拖"}]}
d2._phase_probe(v2, m.Input(question="q"), p6)
assert v2.idle
print("   ✅ 没裁决、没悬置、没探针 → idle=True（喂给'无新张力/材料耗尽'停止）")

print("\n全部断言通过")
