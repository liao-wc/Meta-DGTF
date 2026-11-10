# -*- coding: utf-8 -*-
"""离线验证 V1.19 修行主动悬置（docs/三层递归蓝图.md §一/§五）。"""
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
print("== 0. 字段与常量 ==")
assert hasattr(m.Pool(), "suspensions")
assert hasattr(m.View(entry="0"), "engagements")
assert hasattr(m.View(entry="0"), "reconfirmations")
assert hasattr(m.View(entry="0"), "revocations")
assert m.SUSPENSION_STATUS == ("active", "stable", "resolved", "revoked")
assert m.SUSPENSION_REASON_TYPES == ("explicit", "intuitive")
print("   ✅ Pool.suspensions / View.{engagements,suspensions,reconfirmations,revocations} 就位")
print(f"   spiral 配置: {SP}")

print("\n== 1. 生命周期：新增 → 确认 → 转稳 ==")
pool = m.Pool()


def layer_view(layer, *, susp=None, reconf=None, revoke=None, eng=None, idle=False):
    v = m.View(entry="0")
    v.suspensions = susp or []
    v.reconfirmations = reconf or []
    v.revocations = revoke or []
    v.engagements = eng or []
    v.idle = idle
    return v


# 第1层：提出两条悬置
st = m.update_suspensions(pool, layer_view(1, susp=[
    {"target": "责任归属如何切分", "reason": "会把问题收窄", "reason_type": "explicit"},
    {"target": "时间轴这个维度", "reason": "", "reason_type": "intuitive"},
]), 1, SP)
assert st["new"] == 2, st
assert all(s["status"] == "active" for s in pool.suspensions)
assert pool.suspensions[1]["reason_type"] == "intuitive"
print(f"   第1层 → 新增 {st['new']} 条，全 active")

# 第2层：确认
s1 = pool.suspensions[0]["id"]
st = m.update_suspensions(pool, layer_view(2, reconf=[
    {"suspension_id": s1, "reason": "理由仍成立"}]), 2, SP)
assert st["confirmed"] >= 1
assert pool.suspensions[0]["last_confirmed_layer"] == 2
print(f"   第2层 → 确认 {st['confirmed']} 条，last_confirmed_layer=2")

# 第3层：继续确认
st = m.update_suspensions(pool, layer_view(3, reconf=[
    {"suspension_id": s1, "reason": "仍成立"}]), 3, SP)
assert pool.suspensions[0]["last_confirmed_layer"] == 3
assert st["stable"] == 0, "连续层里第 1 层那批（2 条）和后两层那批（1 条）不是同一批"
print("   第3层 → 继续确认（1/2 两条悬置里只有 1 条被持续确认，批次已变 → 不转稳）")

# 第4层：确认 → [2,3,4] 连续三层都是同一批（只有 s1 被重新决定）→ 转 stable
st = m.update_suspensions(pool, layer_view(4, reconf=[
    {"suspension_id": s1, "reason": "仍成立"}]), 4, SP)
assert st["stable"] == 1, st
assert pool.suspensions[0]["status"] == "stable"
print(f"   第4层 → 转稳 {st['stable']} 条（连续 3 层同一批决定）")

print("\n== 2. 撤回 / 解决 ==")
s2 = pool.suspensions[1]["id"]
st = m.update_suspensions(pool, layer_view(5, revoke=[
    {"suspension_id": s2, "reason": "时间轴其实是核心，理由不成立"}]), 5, SP)
assert st["revoked"] == 1
assert pool.suspensions[1]["status"] == "revoked"
assert pool.suspensions[1]["revoked_at"] == 5
assert "核心" in pool.suspensions[1]["revoke_reason"]
print("   ✅ 撤回：status=revoked + 记 revoke_reason（可被反驳）")

# 解决：本层碰了一个仍 active 的 target
pool2 = m.Pool()
m.update_suspensions(pool2, layer_view(1, susp=[
    {"target": "成本归属问题", "reason": "先不碰", "reason_type": "explicit"}]), 1, SP)
st = m.update_suspensions(pool2, layer_view(2, eng=[
    {"target": "成本归属问题", "how": "这层碰了它"}]), 2, SP)
assert st["resolved"] == 1
assert pool2.suspensions[0]["status"] == "resolved"
print("   ✅ 解决： engagements 碰到 → status=resolved（悬置自然结束）")

print("\n== 3. 去重：同一 target 不重复悬置 ==")
pool3 = m.Pool()
m.update_suspensions(pool3, layer_view(1, susp=[
    {"target": "责任归属如何切分", "reason": "x", "reason_type": "explicit"}]), 1, SP)
st = m.update_suspensions(pool3, layer_view(2, susp=[
    {"target": "责任归属如何切分", "reason": "y", "reason_type": "explicit"}]), 2, SP)
assert st["new"] == 0 and len(pool3.suspensions) == 1
print("   ✅ 去重生效（0.85 相似）")

print("\n== 4. 不打分：悬置里不含任何分数 ==")
keys = set()
for s in pool.suspensions:
    keys |= set(s.keys())
assert not any("score" in k or "quality" in k or "weight" in k for k in keys), keys
print(f"   字段：{sorted(keys)}")
print("   ✅ 只有状态流转字段，没有任何质量分（蓝图 §六 底线）")

print("\n== 5. 探针阶段解析四个新列表 ==")


class ProbeLLM:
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
                "probes": [{"question": "这一层该先碰哪个点",
                            "link": "回到原问题", "expected_gain": 0.6}],
                "engagements": [{"target": "判据外化", "how": "这层碰了"}],
                "suspensions": [{"target": "时间轴", "reason": "", "reason_type": "intuitive"}],
                "reconfirmations": [{"suspension_id": "s_001", "reason": "仍成立"}],
                "revocations": [{"suspension_id": "s_002", "reason": "理由不成立"}],
            }, ensure_ascii=False)
        return ""


c = dict(cfg)
c["memory"] = dict(cfg.get("memory", {}))
d = m.DGTF("0", ProbeLLM(), c)
d.verbose = False
v = m.View(entry="0")
v.anchor = "锚点"
v.amps = [{"desc": "某条&", "type": "logical", "source": "0"}]
v.untouched = [{"desc": "判据外化", "source": "judge"}]
pool4 = m.Pool()
probes = d._phase_probe(v, m.Input(question="q", key_terms=["前端"]), pool4)
assert probes and probes[0]["question"] == "这一层该先碰哪个点"
assert v.engagements and v.engagements[0]["target"] == "判据外化"
assert v.suspensions and v.suspensions[0]["reason_type"] == "intuitive"
assert v.reconfirmations and v.reconfirmations[0]["suspension_id"] == "s_001"
assert v.revocations and v.revocations[0]["suspension_id"] == "s_002"
assert not v.idle
print(f"   ✅ engagements/suspensions/reconfirmations/revocations 全部解析到位")

print("\n== 6. 空转标记 ==")


class EmptyLLM(ProbeLLM):
    def call(self, system, user, *a, **k):
        if "探针" in system:
            return json.dumps({"probes": [], "engagements": [],
                               "suspensions": [], "reconfirmations": [],
                               "revocations": []})
        return ""


d2 = m.DGTF("0", EmptyLLM(), c)
d2.verbose = False
v2 = m.View(entry="0")
v2.anchor = "锚点"
v2.amps = [{"desc": "某条&", "type": "logical", "source": "0"}]
d2._phase_probe(v2, m.Input(question="q"), m.Pool())
assert v2.idle
print("   ✅ 没碰、没新悬置、没探针 → view.idle=True（喂给'连续空转'停止条件）")

print("\n全部断言通过")
