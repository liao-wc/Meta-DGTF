# -*- coding: utf-8 -*-
"""离线验证 V1.19 按蓝图 §一/§三 回改的两处：

- #4 悬置稳定 = 连续 N 层**同一批** target 相似的悬置决定（不是"活够 N 层"）
- #5 对撞极性判据从语义层挪到决策层
- #1 四象限进对撞**展开**（不只进探针）
- #2 研究债务必须有理由
"""
import importlib.util
import sys

spec = importlib.util.spec_from_file_location("m", "元DGTF-V1.20.2.py")
m = importlib.util.module_from_spec(spec)
sys.modules["m"] = m
spec.loader.exec_module(m)

cfg = m.DEFAULT_CONFIG
cfg["output"]["verbose"] = False
SP = cfg["spiral"]


def layer_view(susp=(), reconf=(), revok=()):
    v = m.View(entry="0")
    v.suspensions = list(susp)
    v.reconfirmations = list(reconf)
    v.revocations = list(revok)
    return v


print("== 1. 转稳：连续 3 层都重新做出同一批决定 → stable ==")
pool = m.Pool()
m.update_suspensions(pool, layer_view(
    susp=[{"target": "这个价值判断的排序", "reason": "排序取决于立场",
           "reason_type": "explicit"}]), 1, SP)
assert pool.suspensions[0]["status"] == "active"
# 第 2 层：主动确认（沉默不算保持）
m.update_suspensions(pool, layer_view(
    reconf=[{"suspension_id": "s_001"}]), 2, SP)
assert pool.suspensions[0]["status"] == "active", "才 2 层，不该转稳"
# 第 3 层：再确认 → 连续 [1,2,3] 三层同一批 → stable
st = m.update_suspensions(pool, layer_view(
    reconf=[{"suspension_id": "s_001"}]), 3, SP)
assert st["stable"] == 1, st
assert pool.suspensions[0]["status"] == "stable"
assert pool.suspensions[0]["confirmed_layers"] == [1, 2, 3]
print(f"   ✅ 连续 3 层同一批 → stable（confirmed_layers={pool.suspensions[0]['confirmed_layers']}）")

print("\n== 2. 断一层（第 3 层沉默）→ 不转稳 ==")
pool = m.Pool()
m.update_suspensions(pool, layer_view(
    susp=[{"target": "这个价值判断的排序", "reason": "排序取决于立场"}]), 1, SP)
m.update_suspensions(pool, layer_view(reconf=[{"suspension_id": "s_001"}]), 2, SP)
m.update_suspensions(pool, layer_view(), 3, SP)            # 沉默
st = m.update_suspensions(pool, layer_view(reconf=[{"suspension_id": "s_001"}]), 4, SP)
assert st["stable"] == 0, st
assert pool.suspensions[0]["status"] == "active"
print("   ✅ 中间断一层 → 不算「连续」，沉默不是保持")

print("\n== 3. 同一条被确认，但批次变了 → 不转稳（'同一批'生效）==")
pool = m.Pool()
m.update_suspensions(pool, layer_view(
    susp=[{"target": "这个价值判断的排序", "reason": "排序取决于立场"}]), 1, SP)
m.update_suspensions(pool, layer_view(reconf=[{"suspension_id": "s_001"}]), 2, SP)
# 第 3 层：确认旧的 + 又冒出 3 条全新悬置 → 这批和前两层那批不是同一批
st = m.update_suspensions(pool, layer_view(
    reconf=[{"suspension_id": "s_001"}],
    susp=[{"target": "成本口径要不要统一", "reason": "口径未定"},
          {"target": "样本外推的边界", "reason": "边界不清"},
          {"target": "要不要引入第三方数据", "reason": "来源存疑"}]), 3, SP)
assert st["stable"] == 0, st
assert pool.suspensions[0]["status"] == "active"
print("   ✅ 批与批不再相似 → 姿态没静止，不转稳")

print("\n== 4. 对撞悬置沿用同一判据（update_duel_suspensions）==")
pool = m.Pool()
v = m.View(entry="both")
v.duel_suspensions = [{"tension": "效率与严谨谁让路", "reason": "两边都成立",
                       "quadrant": "③"}]
m.update_duel_suspensions(pool, v, 1, SP)
for l in (2, 3):
    v2 = m.View(entry="both")
    v2.reconfirmations = [{"suspension_id": "t_001"}]
    m.update_duel_suspensions(pool, v2, l, SP)
assert pool.duel_suspensions[0]["status"] == "stable", pool.duel_suspensions[0]
print("   ✅ 对撞 duel_suspensions 转 stable 用的是同一条「连续 N 层同一批」判据")

print("\n== 5. 四象限进对撞展开（不只进探针）==")
al = {"quality": "ok", "match_rate": 0.4, "consumed": False,
      "quadrants": [{"aspect": "成本口径", "quadrant": "rhythm",
                     "practice": "碰", "research": "拖"}]}
txt = m._quadrant_text(al)
assert "成本口径" in txt and "②" in txt, txt
assert m._quadrant_text(dict(al, consumed=True)) == "", "后续轮不再机械对齐"
un = m._quadrant_text({"quality": "unaligned", "match_rate": 0.0,
                       "consumed": False,
                       "quadrants": [{"aspect": "x", "quadrant": "stance",
                                      "practice": "悬置", "research": "碰"}]})
assert "不硬凑假分歧" in un
# v1.20.2：措辞不能写得像故障——未对齐是"两侧判的是两种不同性质的判断"
assert "不是故障" in un and "两种判断" in un, un
# 展开的源码里真的把四象限拼进了 user（不是只在探针里）
src = __import__("inspect").getsource(m.DGTF._expand_from_views)
assert "q_block" in src and "_quadrant_text" in src
assert 'f"{q_block}"' in src
print("   ✅ 四象限文本 + 展开源码确实消费（q_block），后续轮 consumed 后置空")

print("\n== 6. 对撞极性判据：决策层（不该碰/必须碰/视条件）==")
spec_text = m.PHASE_DUEL.dual_spec
for kw in ("不该碰", "必须碰", "视条件", "决策层"):
    assert kw in spec_text, kw
assert "已对齐 / 未对齐" in spec_text      # 保留，但是作为**被挪走**的说明
print("   ✅ dual_spec 用决策层判据，并注明语义层判据已被蓝图 §三 挪走")

print("\n== 7. 研究债务必须有理由（vs 修行允许 intuitive）==")
p = m.Pool()
p.sub_questions = [{"id": 1, "question": "子问题1", "weight": 1.0,
                    "decidability": "decidable", "status": "open"}]
v = m.View(entry="1")
v.deferrals = [{"sub_id": 1, "reason": "", "revisit_condition": "当有新证据时"}]
st = m.update_deferrals(p, v, 1, SP)
assert st["new"] == 0 and st["invalid"] == 1, st
# 修行侧对照：intuitive（无理由）**合法**
p2 = m.Pool()
v2 = m.View(entry="0")
v2.suspensions = [{"target": "这个直觉上就不该碰", "reason": "",
                   "reason_type": "intuitive"}]
m.update_suspensions(p2, v2, 1, SP)
assert len(p2.suspensions) == 1
assert p2.suspensions[0]["reason_type"] == "intuitive"
print("   ✅ 研究无理由 → 不入池；修行 intuitive 无理由 → 合法（分界守住）")

print("\n全部断言通过")
