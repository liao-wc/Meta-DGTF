# -*- coding: utf-8 -*-
"""离线验证 V1.19 修订：soft_max_unsettled / 反躺平 / structural_amps /
仅首轮对齐 / 元层次级悬置（蓝图 §二/§三/§十）。"""
import importlib.util
import json
import sys

spec = importlib.util.spec_from_file_location("m", "元DGTF-V1.20.2.py")
m = importlib.util.module_from_spec(spec)
sys.modules["m"] = m
spec.loader.exec_module(m)

cfg = m.DEFAULT_CONFIG
cfg["output"]["verbose"] = False


class FakeLLM:
    total_calls = 0
    total_tokens = 0
    default_model = "f"
    reasoner_model = "fr"
    last_truncated = False

    def __init__(self, handler=None):
        self.handler = handler or (lambda system, user: "")
        self.user_seen = []

    def call(self, system, user, *a, **k):
        self.user_seen.append(user)
        return self.handler(system, user)

    @staticmethod
    def parse_json(raw):
        try:
            return json.loads(raw)
        except Exception:
            return None


def dgtf(entry, llm):
    c = dict(cfg)
    c["memory"] = dict(cfg.get("memory", {}))
    d = m.DGTF(entry, llm, c)
    d.verbose = False
    return d


print("== 1. deferred_ratio_of（反躺平分母）==")
p = m.Pool()
p.sub_questions = [
    {"id": 1, "decidability": "decidable", "status": "open"},
    {"id": 2, "decidability": "decidable", "status": "open"},
    {"id": 3, "decidability": "decidable", "status": "open"},
    {"id": 4, "decidability": "undecidable", "status": "open"},
]
p.deferrals = [
    {"sub_id": 1, "status": "deferred"},
    {"sub_id": 2, "status": "deferred"},
]
ratio = m.deferred_ratio_of(p)
assert abs(ratio - 2 / 3) < 1e-9, ratio
assert m.deferred_ratio_of(m.Pool()) == 0.0
print(f"   占比 {ratio:.0%}（分母只算 decidable，分子=deferred 数）")

print("\n== 2. structural_amps 也算推进（不判空转）==")


def empty_research(system, user):
    if "探针" in system:
        return json.dumps({"probes": [], "engagements": [], "deferrals": [],
                           "reconfirmations": [], "resolutions": [],
                           "escalations": []})
    return ""


d1 = dgtf("1", FakeLLM(empty_research))
v1 = m.View(entry="1")
v1.anchor = "a"
v1.amps = [{"desc": "结构性结论", "type": "structural", "source": "1"}]
p1 = m.Pool()
p1.sub_questions = [{"id": 1, "question": "子问题1", "weight": 1.0,
                     "decidability": "decidable", "status": "open"}]
d1._probe_research(v1, m.Input(question="q"), p1)
assert not v1.idle, "有 structural &，不该判空转"
print("   ✅ 本层只产出了 structural &，不算空转")

# 对照：没有 structural &，则判空转
v1b = m.View(entry="1")
v1b.anchor = "a"
v1b.amps = [{"desc": "普通&", "type": "logical", "source": "1"}]
p1b = m.Pool()
p1b.sub_questions = [{"id": 1, "question": "子问题1", "weight": 1.0,
                      "decidability": "decidable", "status": "open"}]
d1._probe_research(v1b, m.Input(question="q"), p1b)
assert v1b.idle
print("   ✅ 对照：只有普通 & 没推进，仍判空转")

print("\n== 3. 终局清算：LLM 逐项三选一 + 遗留标 soft_max_unsettled ==")


def settle_handler(system, user):
    if "终局清算" in system:
        return json.dumps({"settlements": [
            {"deferral_id": "d_001", "decision": "handled", "reason": "现在算清"},
            {"deferral_id": "d_003", "decision": "escalated", "reason": "不可判定"},
        ]}, ensure_ascii=False)
    return ""


meta = m.MetaDGTF(dict(cfg))
meta.llm = FakeLLM(settle_handler)
meta.pools["1"].deferrals = [
    {"id": "d_001", "sub_id": 1, "sub_question": "X", "status": "deferred",
     "reason": "", "revisit_condition": "当有数据"},
    {"id": "d_002", "sub_id": 2, "sub_question": "Y", "status": "deferred",
     "reason": "", "revisit_condition": "当有数据"},
    {"id": "d_003", "sub_id": 3, "sub_question": "Z", "status": "deferred",
     "reason": "", "revisit_condition": "当有数据"},
]
meta.pools["1"].sub_questions = [
    {"id": 1, "question": "X", "decidability": "decidable", "status": "open"},
    {"id": 2, "question": "Y", "decidability": "decidable", "status": "open"},
    {"id": 3, "question": "Z", "decidability": "decidable", "status": "open"},
]
stl = meta._settle_research(5)
assert stl["clean"] is False, stl
assert stl["leftover"] == 1, stl          # d_002 LLM 没交代 → 遗留
assert meta.pools["1"].deferrals[0]["status"] == "handled"
assert meta.pools["1"].deferrals[1]["status"] == "deferred"  # 保持，遗留
assert meta.pools["1"].deferrals[2]["status"] == "escalated"
print(f"   ✅ LLM 交代 2 条、遗留 {stl['leftover']} 条 → 停止理由将标 soft_max_unsettled")

print("\n== 4. 仅首轮对齐（consumed 标志）==")


def duel_probe_handler(system, user):
    if "探针" in system:
        return json.dumps({"probes": [], "adjudications": [
            {"tension": "X", "polarity": "1", "how": "裁决"}],
            "duel_suspensions": [], "reconfirmations": [],
            "revocations": []})
    return ""


def make_duel(pool, consumed):
    llm = FakeLLM(duel_probe_handler)
    d = dgtf("both", llm)
    v = m.View(entry="both")
    v.anchor = "a"
    v.amps = [{"desc": "x", "type": "logical", "source": "both"}]
    d._probe_duel(v, m.Input(question="q"), pool)
    return llm.user_seen


p4a = m.Pool()
p4a.duel_alignment = {"quality": "ok", "consumed": False, "match_rate": 0.5,
                      "quadrants": [{"quadrant": "stance", "aspect": "张力A",
                                     "practice": "悬置", "research": "碰"}]}
seen_first = make_duel(p4a, consumed=False)
assert any("张力A" in u for u in seen_first), "首轮应展示四象限"
p4b = m.Pool()
p4b.duel_alignment = {"quality": "ok", "consumed": True, "match_rate": 0.5,
                      "quadrants": [{"quadrant": "stance", "aspect": "张力A",
                                     "practice": "悬置", "research": "碰"}]}
seen_later = make_duel(p4b, consumed=True)
assert not any("张力A" in u for u in seen_later), "后续轮不应再展示四象限"
print("   ✅ 首轮展示四象限，后续轮（consumed=True）不再展示")

print("\n== 5. 元层 _probe_meta：次级张力悬置 ==")


def meta_handler(system, user):
    if "探针" in system:
        return json.dumps({
            "probes": [],
            "engagements": [{"target": "带宽类张力", "how": "裁决：不消解"}],
            "suspensions": [{"target": "带宽类张力", "reason": "结构性不可消解",
                             "reason_type": "explicit"}],
            "reconfirmations": [], "revocations": [],
        }, ensure_ascii=False)
    return ""


d5 = dgtf("all", FakeLLM(meta_handler))
v5 = m.View(entry="all")
v5.anchor = "a"
v5.amps = [{"desc": "x", "type": "logical", "source": "all"}]
both_v = m.View(entry="both")
both_v.duel_suspensions = [{"target": "带宽类张力", "quadrant": "③",
                            "status": "active", "reason": ""}]
inp5 = m.Input(question="q", upstream_views=[both_v])
p5 = m.Pool()
probes = d5._phase_probe(v5, inp5, p5)   # entry=="all" → 分派 _probe_meta
assert v5.suspensions and v5.suspensions[0]["target"] == "带宽类张力"
assert not v5.idle
# 验证 prompt 里喂了对撞的未消解张力
seen_meta = d5.llm.user_seen
assert any("带宽类张力" in u for u in seen_meta)
print("   ✅ 元层悬置对象='要不要消解某类张力'，读对撞未消解张力，解析到位")

print("\n全部断言通过")
