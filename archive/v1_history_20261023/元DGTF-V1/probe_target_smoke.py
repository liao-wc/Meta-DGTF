# -*- coding: utf-8 -*-
"""离线验证探针强制目标软方向（V1.18 引入，现对齐 V1.20.2；不调真实 API）。

V1.19 起 `View.ignored_targets` / `Pool.ignored` 已升级为完整的 `suspensions`
（蓝图 §五：带 id/status/生命周期），本文件的对应断言随之改指 suspensions。
"""
import importlib.util
import json
import sys

spec = importlib.util.spec_from_file_location("m", "元DGTF-V1.20.2.py")
m = importlib.util.module_from_spec(spec)
sys.modules["m"] = m
spec.loader.exec_module(m)

cfg = m.DEFAULT_CONFIG
cfg["output"]["verbose"] = False

print("== 1. 数据字段 ==")
v = m.View(entry="0")
assert hasattr(v, "untouched")
p = m.Pool()
# V1.19 起 ignored_targets → suspensions（带 id/status/生命周期，蓝图 §五）
assert hasattr(p, "suspensions")
i = m.Input()
assert hasattr(i, "key_terms") and hasattr(i, "upstream_untouched")
assert m.PHASES["0"].target_hardness == "soft"
assert m.PHASES["1"].target_hardness == "hard"
assert m.PHASES["both"].target_hardness == "mixed"
print("   ✅ 字段齐 + 三套硬度 soft/hard/mixed 就位")

print("\n== 2. _target_text 按层软/硬/mixed ==")


class LLM0:
    total_calls = 0
    total_tokens = 0
    default_model = "fake"
    reasoner_model = "fake-r"
    last_truncated = False

    def call(self, *a, **k):
        return ""

    @staticmethod
    def parse_json(raw):
        try:
            return json.loads(raw)
        except Exception:
            return None


def dgtf(entry):
    c = dict(cfg)
    c["memory"] = dict(cfg.get("memory", {}))
    d = m.DGTF(entry, LLM0(), c)
    d.verbose = False
    return d


view = m.View(entry="0")
view.untouched = [{"desc": "本层未触及甲", "source": "judge"}]
inp = m.Input(key_terms=["前端", "设计"])

t_soft = dgtf("0")._target_text(view, inp)
t_hard = dgtf("1")._target_text(view, inp)
print("   soft:", t_soft.split("\n")[0][:30])
print("   hard:", t_hard.split("\n")[0][:30])
assert "可参考" in t_soft and "至少涉及其中一项" in t_hard
assert "前端" in t_soft and "设计" in t_soft, "关键词底裤没进"

# mixed：对撞层，上游 0 侧软化、1 侧硬化
up_v = [m.View(entry="0"), m.View(entry="1")]
inp2 = m.Input(key_terms=[],
               upstream_views=up_v,
               upstream_untouched=[
                   [{"desc": "修行侧未触及", "source": "judge"}],
                   [{"desc": "研究侧未触及", "source": "judge"}],
               ])
t_mixed = dgtf("both")._target_text(m.View(entry="both"), inp2)
assert "来自修行侧的未触及" in t_mixed and "可参考" in t_mixed
assert "来自研究侧的未触及" in t_mixed and "至少涉及其中一项" in t_mixed
print("   mixed:", t_mixed.split("\n")[0][:30], "/", t_mixed.split("\n")[4][:30])
print("   ✅ 软/硬/mixed 措辞与分来源都对")

print("\n== 3. 主动悬置进 pool（第 6 个参数 suspensions）==")
pool = m.Pool()
pool.merge([], [], [], [],
           [{"target": "成本归属", "status": "active", "reason": "本层不碰"},
            {"target": "成本归属", "status": "active", "reason": "重复"}])
assert len(pool.suspensions) == 1, "同一 target 已有未结束悬置 → 不重复入池"
assert "suspensions" in pool.to_dict()
print("   ✅ 主动悬置入池 + 同 target 去重 + to_dict")

print("\n== 4. _re_anchor 返回 (anchor, untouched) 元组 ==")


class AnchorLLM(LLM0):
    def call(self, system, user, *a, **k):
        if "锚点重述者" in system:
            return json.dumps(
                {"anchor": "此刻该先让哪一端说话",
                 "untouched": ["谁在听", "时间词此刻"]},
                ensure_ascii=False)
        return ""


c0 = dict(cfg)
c0["memory"] = dict(cfg.get("memory", {}))
d0 = m.DGTF("0", AnchorLLM(), c0)
d0.verbose = False
anchor, untouched = d0._re_anchor(m.Input(question="此刻该先让哪一端说话"),
                                  m.Pool())
assert anchor == "此刻该先让哪一端说话"
assert "谁在听" in untouched and "时间词此刻" in untouched
# both/all 透传：返回 (root_question, [])
d_both = m.DGTF("both", LLM0(), c0)
d_both.verbose = False
a2, u2 = d_both._re_anchor(
    m.Input(upstream_views=[m.View(entry="0")], root_question="原问题"),
    m.Pool())
assert a2 == "原问题" and u2 == []
print("   ✅ 0 层返回 untouched，both 层透传返回空")

print("\n== 5. 研究层覆盖率观察 flag ==")
v1 = m.View(entry="1")
v1.untouched = [{"desc": "责任归属", "source": "judge"}]
v1.probes = [{"question": "AI 做前端时责任怎么切", "link": "回到原问题",
              "expected_gain": 0.6}]
v1.candidates = []
v1.amps = []
v1.threads = []
v1.meta = []
flags = dgtf("1")._quality_check(v1, m.Pool())
assert "probe_no_target_covered" in flags, flags
print("   ✅ 探针没沾到未触及 → 研究层报 probe_no_target_covered")

print("\n全部断言通过")
