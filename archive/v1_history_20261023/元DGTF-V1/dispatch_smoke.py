# -*- coding: utf-8 -*-
"""离线验证 V1.19 调度：四个入口并列 + 元 DGTF 可调度（顺序/圈数/依赖留痕）。"""
import importlib.util
import sys

spec = importlib.util.spec_from_file_location("m", "元DGTF-V1.20.2.py")
m = importlib.util.module_from_spec(spec)
sys.modules["m"] = m
spec.loader.exec_module(m)

cfg = m.DEFAULT_CONFIG
cfg["output"]["verbose"] = False

print("== 1. 四个入口并列：_ENTRIES 与依赖 ==")
assert m._ENTRIES == ("0", "1", "both", "all"), m._ENTRIES
assert m._ENTRY_DEPS["both"] == ("0", "1")
assert m._ENTRY_DEPS["0"] == () and m._ENTRY_DEPS["1"] == ()
assert m._ENTRY_DEPS["all"] == ()          # 元层不绑定特定上游，只要求 ≥2 个
assert m._ENTRY_MIN_UPSTREAM["all"] == 2
print("   ✅ 依赖是**数据依赖**（对撞要 0/1 的 view；元层要 ≥2 上游），不是层级")

print("\n== 2. 顺序由调度定：route 给什么顺序就按什么排 ==")
meta = m.MetaDGTF(dict(cfg))
p = meta._plan_dispatch(["1", "0", "both", "all"])
assert p["order"] == ["1", "0", "both", "all"], p
print("   ✅ 1 → 0 → both → all：先研究后修行也被尊重")

print("\n== 3. 依赖不满足 → 挑出来写原因，不静默、不偷偷改顺序 ==")
p = meta._plan_dispatch(["both", "0", "1"])
assert p["order"] == ["0", "1"], p
assert p["skipped"] and p["skipped"][0]["entry"] == "both"
assert "上游" in p["skipped"][0]["reason"]
print(f"   ✅ both 排在 0/1 之前 → 跳过，原因：{p['skipped'][0]['reason']}")

p = meta._plan_dispatch(["all"])
assert p["order"] == [], p
assert "至少 2 个上游" in p["skipped"][0]["reason"]
print(f"   ✅ 只跑 all → 跳过，原因：{p['skipped'][0]['reason']}")

p = meta._plan_dispatch(["0", "x"])
assert p["order"] == ["0"] and p["skipped"][0]["entry"] == "x"
print("   ✅ 未知入口 → 跳过并写原因")

print("\n== 4. 每层圈数可分别给 ==")
rp = meta._rounds_plan("0:2,1:3,both:2,all:1")
assert rp["0"] == 2 and rp["1"] == 3 and rp["both"] == 2 and rp["all"] == 1, rp
print(f"   ✅ '0:2,1:3,both:2,all:1' → {rp}")

rp = meta._rounds_plan(4)
assert all(v == 4 for v in rp.values()), rp
print("   ✅ int 4 → 全体 4 圈")

rp = meta._rounds_plan(0)
hard = cfg["spiral"]["hard_max"]
assert all(v == hard for v in rp.values()), rp
print(f"   ✅ 0 → 全体取 spiral.hard_max({hard})，默认开螺旋")

rp = meta._rounds_plan({"1": 5})
assert rp["1"] == 5 and rp["0"] == hard, rp
print("   ✅ dict 只给 1 → 其余回落到 hard_max（四层并列，不必同圈）")

print("\n== 5. 调度留痕进 result ==")
import inspect
src = inspect.getsource(m.MetaDGTF.run)
assert '"dispatch": dispatch' in src
assert "self._plan_dispatch(route)" in src
assert "builders[entry], rounds[entry]" in src
print("   ✅ result['dispatch'] = {requested, order, skipped}")

print("\n全部断言通过")
