# -*- coding: utf-8 -*-
"""离线验证 V1.19 研究层延迟债务（docs/三层递归蓝图.md §二）。"""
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


def mk_pool(subs):
    p = m.Pool()
    p.sub_questions = subs
    return p


def sub(i, decid="decidable", status="open", w=1.0, q=None):
    return {"id": i, "question": q or f"子问题{i}", "weight": w,
            "decidability": decid, "status": status}


def layer_view(**kw):
    v = m.View(entry="1")
    for k, val in kw.items():
        setattr(v, k, val)
    return v


print("== 0. 字段与常量 ==")
assert hasattr(m.Pool(), "sub_questions")
assert hasattr(m.Pool(), "deferrals")
assert hasattr(m.Pool(), "escalations")
assert hasattr(m.View(entry="1"), "deferrals")
assert hasattr(m.View(entry="1"), "resolutions")
assert hasattr(m.View(entry="1"), "escalations")
assert hasattr(m.View(entry="1"), "settlement")
assert m.DEFERRAL_STATUS == ("deferred", "handled", "escalated", "dropped")
print("   ✅ Pool.{sub_questions,deferrals,escalations} / View.{deferrals,resolutions,escalations,settlement} 就位")

print("\n== 1. revisit_condition 有效性（'以后''稍后'无效）==")
assert m._valid_revisit("当数据到达后")
assert m._valid_revisit("当 X 的结论被证伪时")
assert not m._valid_revisit("以后")
assert not m._valid_revisit("稍后再说")
assert not m._valid_revisit("看情况吧")
assert not m._valid_revisit("待定")
assert not m._valid_revisit("")          # 空
assert not m._valid_revisit("哦")        # 太短
print("   ✅ 无回访条件的'甩锅'被识别，有效条件通过")

print("\n== 2. 新增债务：只有有效回访条件 + 有理由 才入池（蓝图 §二 硬分界）==")
pool = mk_pool([sub(1), sub(2), sub(3)])
st = m.update_deferrals(pool, layer_view(deferrals=[
    {"sub_id": 1, "reason": "需要先等数据", "revisit_condition": "当数据到达后"},
    {"sub_id": 2, "reason": "不想管了", "revisit_condition": "以后"},   # 无效回访 → 丢
    {"sub_id": 3, "reason": "", "revisit_condition": "当有新证据时"},   # 没理由 → 丢
]), 1, SP)
assert st["new"] == 1, st
assert st["invalid"] == 2, st
assert len(pool.deferrals) == 1
assert pool.deferrals[0]["status"] == "deferred"
assert pool.deferrals[0]["revisit_condition"] == "当数据到达后"
assert pool.deferrals[0]["sub_id"] == 1
print(f"   有效入池 1 条（sub 1）；sub 2（无回访条件）/ sub 3（无理由）被丢"
      f" → 新增 {st['new']}，无效 {st['invalid']}")
# 研究**必须**有理由（vs 修行允许 intuitive 无理由）
assert not m.update_deferrals(
    mk_pool([sub(1)]), layer_view(deferrals=[
        {"sub_id": 1, "reason": "嗯", "revisit_condition": "当有新证据时"}]),
    1, SP)["new"]
print("   ✅ 研究层无理由的延迟不入池（修行才允许 intuitive）")

print("\n== 3. 清偿：resolutions → handled ==")
st = m.update_deferrals(pool, layer_view(resolutions=[
    {"deferral_id": "d_001", "how": "数据到了，已算清"}]), 2, SP)
assert st["handled"] == 1, st
assert pool.deferrals[0]["status"] == "handled"
assert pool.deferrals[0]["resolved_at"] == 2
assert pool.deferrals[0]["resolution_reason"] == "数据到了，已算清"
print("   ✅ 债务清偿 → handled + 记 resolved_at + 留 resolution_reason")

print("\n== 4. escalation：立刻挪、单向、名下债务一起升级 ==")
pool = mk_pool([sub(3)])
# 先在 sub 3 上挂一条债务
m.update_deferrals(pool, layer_view(deferrals=[
    {"sub_id": 3, "reason": "先放一放", "revisit_condition": "当有新证据时"}]), 1, SP)
assert pool.deferrals[0]["status"] == "deferred"
# 第 2 层发现 sub 3 其实不可判定 → 立刻挪 + 名下债务一起升级
st = m.update_deferrals(pool, layer_view(escalations=[
    {"sub_id": 3, "reason": "这个子问题本质上是价值判断，不可判定"}]), 2, SP)
assert st["escalated"] == 1, st
assert pool.sub_questions[0]["decidability"] == "undecidable"
assert pool.deferrals[0]["status"] == "escalated"      # 名下债务一起升级
assert len(pool.escalations) == 1
assert pool.escalations[0]["to"] == "undecidable"
assert pool.escalations[0]["note"] == "立刻挪、单向不可逆（蓝图 §二）"
# 单向：再 escalation 一次，已经是 undecidable → 跳过
st2 = m.update_deferrals(pool, layer_view(escalations=[
    {"sub_id": 3, "reason": "再试一次"}]), 3, SP)
assert st2["escalated"] == 0
print("   ✅ 立刻挪（decidable→undecidable）+ 名下债务升级 + 单向不可逆")

print("\n== 5. 回答：engagements 的 sub_id → answered ==")
pool = mk_pool([sub(1), sub(2)])
st = m.update_deferrals(pool, layer_view(engagements=[
    {"sub_id": 1, "target": "子问题1", "how": "直接算了"}]), 1, SP)
assert st["answered"] == 1, st
assert pool.sub_questions[0]["status"] == "answered"
print("   ✅ engagements 碰到子问题 → 该 sub status=answered")

print("\n== 6. 覆盖率：deferred 给 0.2 部分分 ==")
pool = mk_pool([
    sub(1, status="answered"),                       # 全额 1
    sub(2, decid="undecidable"),                      # 不计分母
    sub(3),                                           # open 0
])
m.update_deferrals(pool, layer_view(deferrals=[
    {"sub_id": 3, "reason": "先放一放，等证据", "revisit_condition": "当有证据时"}]), 1, SP)
cov = m.coverage_of(pool, SP)
# 分母只有 decidability=="decidable" 的 sub1+sub3（sub2 是 undecidable）
# sub1 answered=1.0，sub3 deferred=0.2 → (1+0.2)/2 = 0.6
assert abs(cov - 0.6) < 1e-6, cov
print(f"   覆盖率 {cov:.0%}（sub1 全额 + sub3 部分 0.2，sub2 不可判定不入分母）")

print("\n== 7. 终局清算：残留 deferred → dropped ==")
pool = mk_pool([sub(1)])
m.update_deferrals(pool, layer_view(deferrals=[
    {"sub_id": 1, "reason": "一直拖着", "revisit_condition": "当有证据时"}]), 1, SP)
assert pool.deferrals[0]["status"] == "deferred"
stl = m.settle_deferrals(pool, 6)
assert stl["clean"] is False
assert stl["leftover"] == 1
assert pool.deferrals[0]["status"] == "dropped"
assert "未清算" in pool.deferrals[0]["resolution_reason"]
print("   ✅ 研究停止前不留悬案：残留债务标 dropped 并如实写理由")

print("\n== 8. 探针阶段解析研究版 JSON ==")


class ResearchLLM:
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
                "probes": [{"question": "这个子问题该先算哪个",
                            "link": "带回原问题", "expected_gain": 0.7}],
                "engagements": [{"sub_id": 1, "how": "这层直接算了"}],
                "deferrals": [{"sub_id": 2, "reason": "先算别的",
                               "revisit_condition": "当子问题1有结果后"}],
                "reconfirmations": [{"deferral_id": "d_001", "reason": "仍不满足"}],
                "resolutions": [{"deferral_id": "d_002", "how": "已清偿"}],
                "escalations": [{"sub_id": 3, "reason": "其实是价值判断"}],
            }, ensure_ascii=False)
        return ""


c = dict(cfg)
c["memory"] = dict(cfg.get("memory", {}))
d = m.DGTF("1", ResearchLLM(), c)
d.verbose = False
v = m.View(entry="1")
v.anchor = "锚点"
v.amps = [{"desc": "某条&", "type": "logical", "source": "1"}]
p8 = mk_pool([sub(1), sub(2), sub(3)])
probes = d._phase_probe(v, m.Input(question="q", key_terms=["前端"]), p8)
assert probes and probes[0]["question"] == "这个子问题该先算哪个"
assert v.engagements and v.engagements[0]["sub_id"] == 1
assert v.deferrals and v.deferrals[0]["sub_id"] == 2
assert v.deferrals[0]["revisit_condition"] == "当子问题1有结果后"
assert v.reconfirmations and v.reconfirmations[0]["deferral_id"] == "d_001"
assert v.resolutions and v.resolutions[0]["deferral_id"] == "d_002"
assert v.escalations and v.escalations[0]["sub_id"] == 3
assert not v.idle
print("   ✅ 研究版探针：engagements/deferrals/reconfirmations/resolutions/escalations 全部解析到位")

print("\n全部断言通过")
