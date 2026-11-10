# -*- coding: utf-8 -*-
"""离线验证 V1.19 元层：读三子层悬置 + all池=总池（蓝图 §五 / 推翻 msg 94）。"""
import importlib.util
import sys

spec = importlib.util.spec_from_file_location("m", "元DGTF-V1.20.2.py")
m = importlib.util.module_from_spec(spec)
sys.modules["m"] = m
spec.loader.exec_module(m)

cfg = m.DEFAULT_CONFIG
cfg["output"]["verbose"] = False


def dgtf(entry="all"):
    c = dict(cfg)
    c["memory"] = dict(cfg.get("memory", {}))
    d = m.DGTF(entry, _FakeLLM(), c)
    d.verbose = False
    return d


class _FakeLLM:
    total_calls = 0
    total_tokens = 0
    default_model = "f"
    reasoner_model = "fr"
    last_truncated = False

    def call(self, *a, **k):
        return ""

    @staticmethod
    def parse_json(raw):
        return None


print("== 0. shape_of 带出三子层悬置 ==")
v0 = m.View(entry="0")
v0.anchor = "a"
v0.suspensions = [{"target": "修行悬置的", "reason": "", "status": "active"}]
v1 = m.View(entry="1")
v1.anchor = "a"
v1.deferrals = [{"sub_question": "研究延迟的", "revisit_condition": "当有数据时",
                 "status": "deferred"}]
vb = m.View(entry="both")
vb.anchor = "a"
vb.adjudications = [{"tension": "对撞裁决的", "polarity": "1"}]
vb.duel_suspensions = [{"target": "对撞悬置的", "quadrant": "③", "status": "active"}]

s0 = m.View.shape_of(v0)
s1 = m.View.shape_of(v1)
sb = m.View.shape_of(vb)
assert "修行悬置的" in s0
assert "研究延迟的" in s1 and "当有数据时" in s1
assert "对撞裁决的" in sb and "→ 1" in sb
assert "对撞悬置的" in sb and "③" in sb
print("   ✅ shape_of 把 suspensions / deferrals / adjudications / duel_suspensions 都带出来")

print("\n== 1. _pool_shape 带出延迟债务与张力悬置 ==")
p1 = m.Pool()
p1.deferrals = [{"sub_question": "研究延迟的", "revisit_condition": "当有数据时",
                 "status": "deferred"}]
pb = m.Pool()
pb.duel_suspensions = [{"target": "对撞悬置的", "quadrant": "④", "status": "active"}]
d = dgtf("all")
s_p1 = d._pool_shape(p1, "[研究层]")
s_pb = d._pool_shape(pb, "[对撞层]")
assert "研究延迟的" in s_p1 and "当有数据时" in s_p1
assert "对撞悬置的" in s_pb and "④" in s_pb
print("   ✅ _pool_shape 把 deferrals / duel_suspensions 喂进上游池形状")

print("\n== 2. all池 = 总池（_totalize_all_pool）==")
meta = m.MetaDGTF(dict(cfg))
meta.pools["0"].suspensions = [{"target": "修行悬置的", "status": "active"}]
meta.pools["0"].amps = [{"desc": "修行&", "type": "logical"}]
meta.pools["1"].deferrals = [{"sub_question": "研究延迟的", "status": "deferred",
                              "sub_id": 1}]
meta.pools["1"].escalations = [{"sub_id": 2, "question": "x"}]
meta.pools["both"].duel_suspensions = [{"target": "对撞悬置的", "status": "active",
                                        "quadrant": "③"}]
meta.pools["all"].amps = [{"desc": "元&", "type": "structural"}]
meta._totalize_all_pool()
ap = meta.pools["all"]
assert len(ap.amps) == 2, ap.amps          # 元& + 修行&
assert len(ap.suspensions) == 1            # 修行悬置
assert len(ap.deferrals) == 1              # 研究延迟
assert len(ap.escalations) == 1            # 研究升级
assert len(ap.duel_suspensions) == 1       # 对撞悬置
print("   ✅ all 池合并 0/1/both 三池（各字段并集），成为总池")

print("\n== 3. 去重：不重复并入 ==")
meta2 = m.MetaDGTF(dict(cfg))
meta2.pools["0"].suspensions = [{"target": "同一件事", "status": "active"}]
meta2.pools["all"].suspensions = [{"target": "同一件事", "status": "active"}]
meta2._totalize_all_pool()
assert len(meta2.pools["all"].suspensions) == 1
print("   ✅ 语义去重（0.85 相似）不重复")

print("\n== 4. 元层有自己的 view 段式（六段，不是通用一段）==")


class _Rec(m._FakeLLM if hasattr(m, "_FakeLLM") else object):
    calls = []

    def __init__(self):
        self.total_calls = 0
        self.total_tokens = 0
        self.default_model = "f"
        self.reasoner_model = "fr"
        self.last_truncated = False

    def call(self, system, user, *a, **k):
        _Rec.calls.append((system, user))
        return ""

    @staticmethod
    def parse_json(raw):
        return None


_Rec.calls = []
d_all = m.DGTF("all", _Rec(), dict(cfg))
d_all.verbose = False
vall = m.View(entry="all")
vall.anchor = "a"
vall.candidates = [{"desc": "整体与局部"}]
vall.collision = "撞过了"
vall.suspensions = [{"target": "成本口径这类张力", "reason": "结构性",
                     "reason_type": "explicit"}]
vall.meta_closure = {"clean": False, "unsettled": 1, "total": 2,
                     "uncovered": ["成本口径"]}
d_all._manifest(vall, m.Input())
sys_all = "\n".join(c[0] for c in _Rec.calls)
usr_all = "\n".join(c[1] for c in _Rec.calls)
assert "严格按六段写" in sys_all, sys_all[:200]
assert "我决定不消解哪类张力" in sys_all
assert "与「完整」相处的方式" in sys_all
assert "整体 ≠ 局部之和" in sys_all
# 措辞：元层说"决定不消解"，不说"决定不碰"
assert "决定不消解（元决策" in usr_all, usr_all[:300]
assert "决定不碰" not in usr_all
assert "闭环清算" in usr_all and "成本口径" in usr_all
print("   ✅ 元层六段式 + 「决定不消解」措辞 + 闭环清算进 view 原料")

print("\n== 5. 闭环清算：对撞张力必须被元层交代 ==")
meta3 = m.MetaDGTF(dict(cfg))
meta3.pools["both"].duel_suspensions = [
    {"target": "成本口径的分歧", "status": "active", "quadrant": "②"},
    {"target": "长期与短期的分歧", "status": "active", "quadrant": "③"},
]
clo = meta3._settle_meta()
assert clo["total"] == 2 and clo["unsettled"] == 2 and not clo["clean"], clo
print(f"   两条张力都没交代 → unsettled={clo['unsettled']}")

meta3.pools["all"].engagements = [{"target": "成本口径的分歧如何处理", "how": "裁决消解"}]
meta3.pools["all"].suspensions = [{"target": "长期与短期的分歧", "status": "active"}]
clo = meta3._settle_meta()
assert clo["clean"] and clo["unsettled"] == 0, clo
print("   一条被裁决消解 + 一条被决定不消解 → clean=True")

print("\n== 6. 闭环判在 _apply_keep 之前（留存策略不改判清算）==")
import inspect
src = inspect.getsource(m.MetaDGTF.run)
i_keep = src.find("self._apply_keep(self.pools[entry]")
i_meta = src.find("self._settle_meta()")
assert i_meta != -1 and i_keep != -1 and i_meta < i_keep, (i_meta, i_keep)
print("   ✅ _settle_meta() 在 _apply_keep() 之前")

print("\n全部断言通过")
