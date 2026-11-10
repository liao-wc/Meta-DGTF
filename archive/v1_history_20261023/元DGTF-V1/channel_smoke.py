# -*- coding: utf-8 -*-
"""离线验证 V1.17 三通道记忆（不调真实 API）。

三件事分别验证，对应 msg 116 §九 / §十 / msg 119 §十四：

  1. content：没选 → 池不给（「历史只在被选择回来时参与」）
  2. context：只喂 both / all，不喂 0 / 1
  3. self  ：按**层**累积，不按行；每块的 [层] 标签跟着自己那一块走
            自我通道关掉时，system prompt 里不留任何残留

外加：
  4. 通道名校验（错名直接抛，不静默忽略）
"""
import importlib.util
import sys

spec = importlib.util.spec_from_file_location("m", "元DGTF-V1.20.2.py")
m = importlib.util.module_from_spec(spec)
sys.modules["m"] = m
spec.loader.exec_module(m)

cfg = m.DEFAULT_CONFIG
cfg["output"]["verbose"] = False
MC = m.MemoryChannel

# ══ 1. 通道校验 ══════════════════════════════════════════════
print("── 1. 通道名校验")
try:
    m.DGTF("0", None, {**cfg, "memory": {"channels": ["bogus"]}})
    raise AssertionError("应当抛错但没有")
except ValueError as e:
    print(f"   ValueError: {e}")
    assert "content, context, self" in str(e)

# ══ 2. content 通道 ══════════════════════════════════════════
print("\n── 2. content 通道")


class StubLLM:
    total_calls = 0
    total_tokens = 0
    default_model = "fake"
    reasoner_model = "fake-r"
    last_truncated = False

    def call(self, *a, **k):
        return "测试输出"

    @staticmethod
    def parse_json(raw):
        import json
        try:
            return json.loads(raw)
        except Exception:
            return None


def dgtf(chans):
    c = dict(cfg)
    c["memory"] = dict(cfg.get("memory", {}))
    c["memory"]["channels"] = list(chans)
    return m.DGTF("0", StubLLM(), c)


pool = m.Pool()
pool.merge([{"desc": "某条 &"}], [{"desc": "某条线头"}], [], [])

d_on = dgtf(m.CHANNELS)
d_off = dgtf(("context", "self"))

on_txt = d_on._pool_text(pool)
off_txt = d_off._pool_text(pool)
assert "某条 &" in on_txt, "content 开了却没读到池"
assert "（内容通道未开" in off_txt, off_txt
print(f"   开: {on_txt.strip()[:40]}…")
print(f"   关: {off_txt.strip()}")

# ══ 3. self 通道 ═════════════════════════════════════════════
print("\n── 3. self 通道")


class FakeView:
    def __init__(self, manifest):
        self.manifest = manifest


scfg = {"self_layers": 4, "shape_chars": 900}
blocks = []
for layer, man in [
    ("0", "第一段第一行\n第一段第二行\n第一段第三行"),
    ("1", "研究层第一行\n研究层第二行"),
    ("both", "对撞层只有一行"),
    ("all", "元层"),
]:
    blocks = MC.accumulate_self(blocks, layer, FakeView(man), scfg)

assert len(blocks) == 4
for i, b in enumerate(blocks):
    assert b.startswith("["), f"第 {i} 块丢了标签: {b[:30]!r}"
tags = [b.split("]")[0] + "]" for b in blocks]
print(f"   标签: {tags}")
assert tags == ["[修行层]", "[研究层]", "[对撞层]", "[元层]"], tags
assert blocks[0].count("\n") == 2, "第一段的正文行被打散了"
print("   ✅ keep=4 留的是 4 层，不是 4 行；每块标签都在")

# 超出上限后，丢的是最旧的一层，且剩下的仍各自带标签
blocks = MC.accumulate_self(blocks, "0", FakeView("又一层"), scfg)
assert len(blocks) == 4
assert blocks[0].startswith("[研究层]"), blocks[0][:20]
assert blocks[-1] == "[修行层] 又一层"
print("   ✅ 溢出时整块出队，不切碎")

# 「（此处未生）」不进自我通道
n = len(MC.accumulate_self(blocks, "0", FakeView("（此处未生）"), scfg))
assert n == len(blocks), "空显形不该占一层"
print("   ✅ 「（此处未生）」不累积（允许空）")

# 渲染
txt = MC.self_text_of(blocks)
assert txt.count("[") == 4
print(f"   渲染后共 {len(txt)} 字、{txt.count(chr(10)+chr(10))+1} 块")

# 关掉自我通道时不留残留
d_noself = dgtf(("content", "context"))
d_noself.self_memory = MC.self_text_of(blocks)
assert d_noself._self_block() == "", d_noself._self_block()
print("   ✅ self 通道关闭 → system prompt 里不留任何残留")

d_self = dgtf(m.CHANNELS)
d_self.self_memory = MC.self_text_of(blocks)
blk = d_self._self_block()
assert "【你上一次是谁】" in blk and "[修行层]" in blk
print("   ✅ self 通道开启 → 注入块含全部层的标签")

# ══ 4. context 只喂 both / all ═══════════════════════════════
print("\n── 4. context 通道")
src = open("元DGTF-V1.20.2.py", encoding="utf-8").read()
assert "context=self._context_if_on()" in src
c2 = dict(cfg)
c2["memory"] = {**cfg.get("memory", {}), "channels": ["content"]}
d = m.MetaDGTF(c2)
assert d._context_if_on() == "", "context 没选却给了背景"
print("   ✅ context 未选 → _context_if_on() 返回空")

c3 = dict(cfg)
c3["memory"] = {**cfg.get("memory", {}), "channels": ["content", "context"]}
d3 = m.MetaDGTF(c3)
d3._results = {"0": None}
assert isinstance(d3._context_if_on(), str)
print("   ✅ context 已选 → 返回字符串（0 层给空串，因为它没有背景）")

# ══ 5. 上游池进 both / all 的展开（v1.17.1，msg 98） ═══════════════
print("\n── 5. 上游池进展开（msg 98「三个 view + 三池」）")

CAPTURED = []


class CaptureLLM(StubLLM):
    def call(self, system, user, *a, **k):
        CAPTURED.append(user)
        return "- [concept] 测试候选甲\n- [concept] 测试候选乙"


def mk_dgtf(entry, chans):
    c = dict(cfg)
    c["memory"] = dict(cfg.get("memory", {}))
    c["memory"]["channels"] = list(chans)
    d = m.DGTF(entry, CaptureLLM(), c)
    d.verbose = False
    return d


up_v = [m.View(entry=k, anchor="锚点", manifest="某某形状的显形")
        for k in ("0", "1", "both")]
up_p = []
for k, mk in zip(("0", "1", "both"), ("修行层的&", "研究层的&", "对撞层的&")):
    p = m.Pool()
    p.merge([{"desc": mk}], [{"desc": mk + "的线头"}], [], [])
    up_p.append(p)

d5 = mk_dgtf("all", m.CHANNELS)
CAPTURED.clear()
d5._expand_from_views(up_v, m.Pool(), "锚点", seeds=(), context="",
                      upstream_pools=up_p)
# V1.19 起块标题改为「【上游层的池 · 同一问题下的各自沉淀】」，层标签改为
# 「[X层针对本问题的沉淀]」（强调与锚点是同一个问题），断言跟到当前措辞。
hit = [u for u in CAPTURED if "【上游层的池" in u]
assert hit, "上游池没进 all 的展开 prompt"
for mk in ("修行层的&", "研究层的&", "对撞层的&"):
    assert mk in hit[0], f"{mk} 没出现在 prompt 里"
for tag in ("[修行层针对本问题的沉淀]", "[研究层针对本问题的沉淀]",
            "[对撞层针对本问题的沉淀]"):
    assert tag in hit[0], f"{tag} 标签缺失"
print(f"   ✅ 三个上游池各自带层标签进了 all 的展开（{len(hit)} 次调用）")

# content 关掉 → 上游池整块不给（同 _pool_text 的阅门）
d6 = mk_dgtf("all", ("context", "self"))
CAPTURED.clear()
d6._expand_from_views(up_v, m.Pool(), "锚点", seeds=(), context="",
                      upstream_pools=up_p)
assert CAPTURED and all("【上游层的池" not in u for u in CAPTURED)
assert all("（内容通道未开" in u for u in CAPTURED)
print("   ✅ content 未选 → 上游池整块不给，本层池同步沉默")

# both 层同样生效（两个上游）
d7 = mk_dgtf("both", m.CHANNELS)
CAPTURED.clear()
d7._expand_from_views(up_v[:2], m.Pool(), "锚点", seeds=(), context="",
                      upstream_pools=up_p[:2])
assert any("【上游层的池" in u for u in CAPTURED)
assert not any("对撞层针对本问题的沉淀" in u for u in CAPTURED), "both 不该看到对撞池"
print("   ✅ both 层只拿到两个上游池，看不到下游的")

# 上游池为空时不留占位
CAPTURED.clear()
d5._expand_from_views(up_v, m.Pool(), "锚点", seeds=(), context="",
                      upstream_pools=[])
assert all("【上游层的池" not in u for u in CAPTURED)
print("   ✅ 上游池为空 → 不留占位")

# _expand 这条调用链要真的把 upstream_pools 传下去（防又掉回空转）
import inspect
assert "inp.upstream_pools" in inspect.getsource(m.DGTF._expand)
print("   ✅ `_expand` 已把 upstream_pools 传给展开（不再是空转字段）")

print("\n全部断言通过")
