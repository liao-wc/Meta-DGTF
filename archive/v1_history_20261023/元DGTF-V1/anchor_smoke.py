# -*- coding: utf-8 -*-
"""离线验证 V1.19：对撞/元的输入锚定问题 + 对撞读修行和研究的池。

用户 2026-09-25 定案（推翻蓝图 §十「对撞不读池」）：
1. 对撞 DGTF 和元 DGTF 的**输入都要锚定问题**。
2. 对撞 DGTF 要**读修行和研究的池**。
"""
import importlib.util
import inspect
import sys

spec = importlib.util.spec_from_file_location("m", "元DGTF-V1.20.2.py")
m = importlib.util.module_from_spec(spec)
sys.modules["m"] = m
spec.loader.exec_module(m)

cfg = dict(m.DEFAULT_CONFIG)
cfg["output"] = dict(m.DEFAULT_CONFIG["output"])
cfg["output"]["verbose"] = False
cfg["memory"] = dict(m.DEFAULT_CONFIG.get("memory", {}))


class Rec:
    def __init__(self):
        self.calls = []
        self.total_calls = 0
        self.total_tokens = 0
        self.default_model = "f"
        self.reasoner_model = "fr"
        self.last_truncated = False

    def call(self, system, user, *a, **k):
        self.calls.append((system, user))
        return ""

    @staticmethod
    def parse_json(raw):
        return None


def mk_dgtf(entry):
    d = m.DGTF(entry, Rec(), dict(cfg))
    d.verbose = False
    return d


QUESTION = "为什么有些团队在资源更少的情况下反而产出更高？"

v0 = m.View(entry="0")
v0.anchor = QUESTION
v0.suspensions = [{"target": "修行决定不碰的", "status": "active"}]
v1 = m.View(entry="1")
v1.anchor = QUESTION
v1.deferrals = [{"sub_question": "研究延迟的", "revisit_condition": "当有数据时",
                 "status": "deferred"}]
vb = m.View(entry="both")
vb.anchor = QUESTION

p0 = m.Pool()
p0.suspensions = [{"target": "修行决定不碰的", "status": "active"}]
p0.amps = [{"desc": "修行的&", "type": "logical"}]
p1 = m.Pool()
p1.deferrals = [{"sub_question": "研究延迟的", "revisit_condition": "当有数据时",
                 "status": "deferred"}]
pb = m.Pool()
pb.duel_suspensions = [{"target": "对撞悬置的", "status": "active", "quadrant": "③"}]

print("== 1. 对撞读修行和研究的池 ==")
d = mk_dgtf("both")
d._expand_from_views([v0, v1], m.Pool(), QUESTION, (), "", [p0, p1])
usr = "\n".join(x[1] for x in d.llm.calls)
assert "修行层针对本问题的沉淀" in usr, usr[:400]
assert "研究层针对本问题的沉淀" in usr
# 池里的东西真的进来了（不是只有标题）
assert "修行决定不碰的" in usr and "研究延迟的" in usr
assert "当有数据时" in usr
print("   ✅ 对撞展开拿到修行池 + 研究池的形状（悬置 / 债务 + 回访条件）")

print("\n== 2. 输入锚定问题：锚点在最前，材料在后 ==")
assert "本层锚点（透传，不重写）" in usr
i_anchor = usr.index("本层锚点")
i_views = usr.index("上游的 view")
i_pool = usr.index("上游层的池")
assert i_anchor < i_views < i_pool, (i_anchor, i_views, i_pool)
assert QUESTION in usr[:i_views]
assert "同一个问题" in usr[:i_views]
assert "不改写问题" in usr[:i_views]
print("   ✅ 锚点块在最前，且明写「都是同一个问题的不同切面，不改写问题」")

print("\n== 3. 元层同样锚定问题 + 读三池 ==")
d2 = mk_dgtf("all")
d2._expand_from_views([v0, v1, vb], m.Pool(), QUESTION, (), "", [p0, p1, pb])
usr2 = "\n".join(x[1] for x in d2.llm.calls)
assert "本层锚点（透传，不重写）" in usr2
assert usr2.index("本层锚点") < usr2.index("上游的 view") < usr2.index("上游层的池")
for tag in ("修行层", "研究层", "对撞层"):
    assert f"{tag}针对本问题的沉淀" in usr2, tag
assert "对撞悬置的" in usr2
print("   ✅ 元层锚定问题 + 三池（修行/研究/对撞）都进来了")

print("\n== 4. 调度：对撞的 Input 真的带 upstream_pools ==")
src = inspect.getsource(m.MetaDGTF.run)
i_duel = src.find("def _inp_duel")
body = src[i_duel:i_duel + 1200]
assert "upstream_pools=[self.pools[\"0\"], self.pools[\"1\"]]" in body, body
print("   ✅ _inp_duel 传 upstream_pools=[修行池, 研究池]（顺序与 views 对齐）")

print("\n全部断言通过")
