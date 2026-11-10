# -*- coding: utf-8 -*-
"""真实路径冒烟：**不联网**，但走真实的 `MetaDGTF.run()` → `DGTF.run()`。

为什么要单独有它
----------------
2026-09-25 在 `DGTF.run()` 里写错一个变量名
（`_spiral_for(self.config, entry)`，应为 `self.entry`），
另外 9 个冒烟测试**全绿**——因为它们都用假 DGTF
（`FakeDGTF.run` 直接造 View），**真实 run() 一行都没执行**。
只有跑真 LLM 才暴露，代价是一次全链路崩在半路。

所以：用**打桩的 LLM**（返回结构合法的万能 JSON / 文本）驱动真实的
`MetaDGTF.run()`，四个入口全走一遍。不求产物质量，只求
「真实路径不崩 + 落盘能写出」——它拦的正是上面那类 NameError / 属性错。

用法: python realpath_smoke.py
"""
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("m", ROOT / "元DGTF-V1.20.2.py")
m = importlib.util.module_from_spec(spec)
sys.modules["m"] = m
spec.loader.exec_module(m)

FAILS = []


def check(ok, msg):
    print(("✔ " if ok else "✘ ") + msg)
    if not ok:
        FAILS.append(msg)


# ---------------------------------------------------------------- 打桩 LLM
_TOPICS = ["协调成本", "选择效应", "度量口径", "成本转移", "成员质量",
           "聚焦机制", "沟通链路", "记录缺失", "时序倒置", "授权动作",
           "样本偏差", "指标失真", "边界补写", "责任归属", "排班在场"]


class StubLLM:
    """结构合法的万能返回。

    只保证"能被解析、能让流程走完"，不保证质量——它替代的是网络，
    不是判断力。所有阶段的解析都是 `data.get(...)` + 兜底，
    所以一份含全部 key 的 JSON 够四层共用。
    """

    def __init__(self, config):
        self.default_model = "stub"
        self.reasoner_model = "stub"
        self.max_retries = 0
        self.backoff = 1
        self.total_calls = 0
        self.total_tokens = 0
        self.last_finish = "stop"
        self.last_truncated = False
        self.calls = []

    # ---- 文本阶段（展开 / ing / manifest 等）----
    @staticmethod
    def _prose():
        lines = [f"- [event] 第 {i} 条候选：{t}这一处需要被拆开看，"
                 f"它此刻还只是一个横截面印象。"
                 for i, t in enumerate(_TOPICS, 1)]
        body = ("这是一段用于走通流程的说明文本。它不承担质量责任，"
                "只保证长度与形状够后续步骤解析。") * 6
        return "\n".join(lines) + "\n" + body

    # ---- JSON 阶段（锚点 / 判断 / 沉淀 / 探针 / 分解 / 清算）----
    @staticmethod
    def _payload():
        return {
            "anchor": "锚点：这个测试问题此刻被重述成的样子，方向不变。",
            "untouched": ["还没被触及的方面甲", "还没被触及的方面乙"],
            "sub_questions": [
                {"question": "子问题一：能不能被判定？",
                 "decidability": "partial", "weight": 0.5},
                {"question": "子问题二：边界在哪？",
                 "decidability": "decidable", "weight": 0.5},
            ],
            "judgments": [
                {"idx": i, "attribute": "0" if i % 2 else "1",
                 "position": "1" if i % 3 else "0",
                 "yin": "0", "yang": "1",
                 "why_attribute": "打桩：属性维示例理由",
                 "why_position": "打桩：位置维示例理由",
                 "is_amp_candidate": i % 4 == 0}
                for i in range(1, 25)
            ],
            "amps": [{"desc": "打桩 & 印记：这一处撞不动，两侧都绕开",
                      "type": "ontological"}],
            "threads": ["打桩线头：还没走完的一个方向"],
            "meta": ["打桩元反思：这一圈的动作本身说明了一件事"],
            "probes": [{"question": "打桩自问：这条路还没走完？",
                        "link": "回到原始问题", "expected_gain": 0.5}],
            "suspensions": [{"target": "打桩悬置对象",
                             "reason": "打桩理由：看清了、可以碰、决定不碰",
                             "reason_type": "explicit"}],
            "deferrals": [{"sub_id": "q1", "sub_question": "子问题一：能不能被判定？",
                           "reason": "打桩理由：要先确定产出单位与记录者",
                           "revisit_condition": "当产出单位被明确指定后"}],
            "duel_suspensions": [{"target": "打桩张力：两侧对同一件事看法不同",
                                  "reason": "打桩理由：先不解决这个分歧",
                                  "quadrant": "③"}],
            "engagements": [{"target": "打桩对象：这一层确实碰了它",
                             "how": "打桩：从记录侧碰"}],
            "settlements": [{"sub_id": "q1", "status": "handled",
                             "reason": "打桩：这一项已经交代过了"}],
            "suspicious_candidates": [],
        }

    def call(self, system, user, temperature=0.6, max_tokens=3000,
             json_mode=False, model=None):
        self.total_calls += 1
        self.total_tokens += 100
        self.last_finish = "stop"
        self.last_truncated = False
        self.calls.append({"sys": str(system)[:40], "json": json_mode})
        if json_mode:
            return json.dumps(self._payload(), ensure_ascii=False)
        return self._prose()

    parse_json = staticmethod(m.LLM.parse_json)


# ---------------------------------------------------------------- 跑真实路径
def main():
    cfg = json.loads(json.dumps(m.DEFAULT_CONFIG))
    cfg["output"]["verbose"] = False

    real_llm = m.LLM
    m.LLM = StubLLM          # MetaDGTF.__init__ 里 LLM(config) 拿到的就是它
    try:
        meta = m.MetaDGTF(cfg)
        stub = meta.llm
        check(isinstance(stub, StubLLM), "MetaDGTF 用的是打桩 LLM（没联网）")
        res = meta.run("为什么有些团队在资源更少的情况下反而产出更高？",
                       route=["0", "1", "both", "all"], rounds=3)
        with tempfile.TemporaryDirectory() as d:
            p = m.save_result(res, save_dir=d)
            md = Path(p).read_text(encoding="utf-8")
    finally:
        m.LLM = real_llm

    check(stub.total_calls > 0, f"真实路径确实调了 LLM（打桩）{stub.total_calls} 次")

    # 1. 四个入口都跑出了 view（真实 run_layer 全程）
    views = res.get("views") or {}
    for e in ("0", "1", "both", "all"):
        v = views.get(e)
        check(bool(v), f"入口 {e} 跑出了 view（真实 DGTF.run 走通）")

    # 2. 真实 run() 才有的字段——假 DGTF 不会产出这些
    v0 = views.get("0") or {}
    check(v0.get("rounds_run", 0) >= 1,
          f"修行层 rounds_run={v0.get('rounds_run')}（真实螺旋控制器在跑）")
    check(bool(v0.get("round_log")),
          f"修行层 round_log 有 {len(v0.get('round_log') or [])} 条（每圈推进留痕）")
    check("rehashed" in v0,
          "修行层带 rehashed 字段（入池前挡「翻回老地方」的落点）")

    # 3. 上游池真的进了对撞 / 元（F 组读写边界）
    vboth = views.get("both") or {}
    v1 = views.get("1") or {}
    check(bool(v1), "研究层有 view（对撞的上游之一）")
    check(bool(vboth.get("collision")), "对撞层真实产出了 ing 对撞文本")

    # 4. 落盘：四个层标题 + 新增的几段留痕都写出来了
    for e, label in (("0", "修行"), ("1", "研究"), ("both", "对撞"),
                     ("all", "元")):
        check(f"## {e}" in md, f"落盘里有 {label}层标题（## {e}）")
    check("实际走了" in md, "落盘写了「实际走了 N 圈」")
    check("**螺旋停止**" in md or "**体力耗尽**" in md
          or "螺旋停止" in md, "落盘写了停止理由")
    check("| 圈 | 角色 |" in md, "落盘写了每圈推进表（round_log）")

    # 5. 不会崩在"翻回老地方"那段（池为空时不该误挡）
    total_rehash = sum(len((views.get(e) or {}).get("rehashed") or [])
                       for e in ("0", "1", "both", "all"))
    check(isinstance(total_rehash, int),
          f"四层被挡条目合计 {total_rehash} 条（没崩在 drop_rehashes）")

    print()
    if FAILS:
        print(f"✘ {len(FAILS)} 条失败：")
        for f in FAILS:
            print("   -", f)
        sys.exit(1)
    print("全部断言通过（真实路径 · 不联网）")


if __name__ == "__main__":
    main()
