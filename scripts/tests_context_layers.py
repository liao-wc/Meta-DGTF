# -*- coding: utf-8 -*-
"""阶段二判据：四层上下文 + L1 pin 死 + L3 压缩。

零 LLM / 零服务 / 零外部依赖；重点验方案里的验收标准：
20 轮任务后，第 1 轮定下的约束仍逐字存在。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine" / "sa"))
import context_budget as C  # noqa: E402

FAILED = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (" | " + detail if detail else ""))
    if not cond:
        FAILED.append(name)


def main():
    # 1) 层常量与顺序
    check("四层常量齐", C.LAYER_ORDER == (C.LAYER_L1, C.LAYER_L2,
                                          C.LAYER_L3, C.LAYER_L4))
    m1 = C.make_layer(C.LAYER_L1, "永不删 outputs/")
    check("L1 默认 pinned", m1["pinned"] is True)
    m2 = C.make_layer(C.LAYER_L2, "当前任务")
    check("L2 默认不 pin", m2["pinned"] is False)

    # 2) 关键词触发 pin
    items = C.pin_constraints([
        C.make_layer(C.LAYER_L2, "必须保留这条红线"),
        C.make_layer(C.LAYER_L2, "普通描述"),
        C.make_layer(C.LAYER_L3, "不许改判据语义"),
    ])
    check("红线词触发 pin", items[0]["pinned"] is True)
    check("普通文本不 pin", items[1]["pinned"] is False)
    check("L3 里的红线也 pin", items[2]["pinned"] is True)

    # 3) L3 压缩保留结构、最近轮完整
    hist = [
        C.make_layer(C.LAYER_L3, "决策:用 pythonw\n结论:避免弹窗"),
        C.make_layer(C.LAYER_L3, "决策:加 fallback\n结论:Job 限制时降级"),
        C.make_layer(C.LAYER_L3, "决策:补全停服名单\n结论:含 ollama"),
        C.make_layer(C.LAYER_L3, "第 4 轮完整长文本 " + "x" * 500),
    ]
    out, st = C.compress_history(hist, max_chars=200, keep_recent=1)
    check("L3 压缩 ok", st.get("ok") is True, str(st))
    check("L3 压缩计数", st.get("compressed") == 3, str(st.get("compressed")))
    check("最近 1 轮未压", "x" * 500 in str(out[-1]["content"]))
    check("早期轮次有决策标记", "决策:" in str(out[0]["content"]))
    check("早期轮次有结论标记", "结论:" in str(out[0]["content"]))

    # 4) 20 轮任务：第 1 轮约束逐字保留（方案验收标准）
    constraint = "【红线】永不删除 outputs/ 与 docs/；改 dgtf_app 必须 bump 版本"
    entries = [C.make_layer(C.LAYER_L1, constraint)]
    for i in range(1, 20):
        entries.append(C.make_layer(
            C.LAYER_L3,
            "决策:第%d步方案\n执行细节:%s\n结论:第%d步完成" % (i, "y" * 300, i)))
    text, stats = C.build_layered_context(entries, max_history_chars=300,
                                          keep_recent_history=2)
    check("20 轮后 L1 逐字保留", constraint in text)
    check("20 轮后 l1_preserved", stats.get("l1_preserved") is True)
    check("20 轮后整体 ok", stats.get("ok") is True, str(stats.get("compression")))
    check("20 轮后确实压缩过", stats["compression"]["compressed"] == 17,
          str(stats["compression"].get("compressed")))
    check("输出顺序 L1 在前", text.index(constraint) < text.find("决策:第1步")
          and text.startswith("[PIN] "))

    # 5) L4 工具结果由 prune_messages 处理，不与 L1 混淆
    msgs = [
        {"role": "system", "content": constraint},
        {"role": "user", "content": "做点事"},
        {"role": "tool", "content": "z" * 5000, "tool_call_id": "t1"},
    ]
    pruned, pst = C.prune_messages(msgs, keep_recent_tool_results=0,
                                   max_tool_result_chars=300)
    check("工具结果被剪", pst.get("pruned", 0) >= 1, str(pst))
    check("system 消息不被剪", pruned[0]["content"] == constraint)

    # 6) token 预算只是观测，不静默截断 L1
    text2, st2 = C.build_layered_context(
        [C.make_layer(C.LAYER_L1, constraint)], token_limit=1)
    check("超预算被标记但不丢 L1", st2.get("over_budget") is True
          and constraint in text2)

    print("\nTOTAL %d · FAIL %d" % (20, len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
