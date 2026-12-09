# -*- coding: utf-8 -*-
"""开开关跑真实链路：验证「真实入口能产出」而不只是纯函数绿。

不调 LLM、不启动服务。三条真实链路：
1. Verifier.run_inferred_gates() 真跑一个快门禁（ps_syntax，秒级）
2. prune_messages(compress_turns=True) 真压一组长对话
3. orchestration_stats.record() 真写 route_stats 落盘

用法：python scripts/verify_flags_live.py
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "dgtf_engine" / "sa"))
sys.path.insert(0, str(ROOT / "dgtf_engine" / "sa" / "autonomy"))

FAILED = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (" | " + detail if detail else ""))
    if not cond:
        FAILED.append(name)


def main():
    # 真开开关（不是桩）
    os.environ["DGTF_SA_AUTO_GATE"] = "1"
    os.environ["DGTF_SA_COMPRESS_TURNS"] = "1"
    os.environ["DGTF_SA_KEEP_TURNS"] = "4"

    import runtime_flags as RF
    flags = RF.as_dict()
    print("开关状态: " + json.dumps(flags, ensure_ascii=False))
    check("auto_gate 已开", flags["auto_gate"] is True)
    check("compress_turns 已开", flags["compress_turns"] is True)

    print("\n=== 链路 1：门禁推断真跑（ps_syntax，秒级）===")
    import verifier as V
    vr = V.Verifier(str(ROOT))
    gates = V.infer_gates(["scripts/stop_app.ps1"], str(ROOT))
    check("推断出 ps_syntax", gates == ["ps_syntax"], str(gates))
    t0 = time.time()
    res = vr.run_inferred_gates(["scripts/stop_app.ps1"])
    took = round(time.time() - t0, 1)
    check("门禁真跑了", res.get("gates") == ["ps_syntax"], str(res.get("gates")))
    check("门禁结果 ok", res.get("ok") is True,
          "code=%s out=%s" % (res.get("code"), str(res.get("output"))[:120]))
    check("有真实耗时", float(res.get("elapsed_s") or 0) > 0 or took > 0,
          "elapsed=%ss wall=%ss" % (res.get("elapsed_s"), took))

    print("\n=== 链路 2：轮次压缩真跑 ===")
    import context_budget as C
    msgs = [{"role": "system", "content": "【红线】永不删 outputs/"}]
    for i in range(10):
        msgs.append({"role": "user", "content": "问题%d %s" % (i, "背景" * 300)})
        msgs.append({"role": "assistant", "content": "回答%d %s" % (i, "细节" * 300)})
    before = sum(len(str(m.get("content") or "")) for m in msgs)
    out, st = C.prune_messages(msgs, compress_turns=True, keep_recent_turns=4)
    after = sum(len(str(m.get("content") or "")) for m in out)
    check("真压缩了轮次", int(st.get("turns_compressed") or 0) > 0,
          str(st.get("turns_compressed")))
    check("字符真减少", after < before,
          "%d -> %d (省 %d)" % (before, after, before - after))
    check("红线未被压", "永不删 outputs/" in str(out[0]["content"]))
    check("最近一轮未压", "问题9" in str(out[-2]["content"]))

    print("\n=== 链路 3：route_stats 真落盘 ===")
    import orchestration_stats as O
    from route_stats import _path as rpath, aggregate as ragg
    td = ROOT / "dgtf_memory" / "autonomy" / "_verify_tmp"
    td.mkdir(parents=True, exist_ok=True)
    for i in range(2):
        O.record(td, {"mode": "native", "layers": ["1", "all"],
                      "task_class": "action",
                      "backends": ["local-35b"]}, 320.0 + i, True, tokens=500)
    p = rpath(td)
    check("route_stats 文件已生成", p.is_file(), str(p))
    agg = ragg(td, "action")
    check("落盘后有记录", int(agg.get("total_samples") or 0) >= 2,
          str(agg.get("total_samples")))
    row = (agg.get("rows") or [{}])[0]
    check("模型名被记录", row.get("model") == "local-35b", str(row.get("model")))
    check("轮数被记录", float(row.get("avg_rounds") or 0) >= 1.0,
          str(row.get("avg_rounds")))
    # 清理临时目录（只清本次自建的临时桶，不动真实数据）
    for f in td.rglob("*"):
        if f.is_file():
            f.unlink()
    for d in sorted([x for x in td.rglob("*") if x.is_dir()], reverse=True):
        d.rmdir()
    if td.is_dir() and not any(td.iterdir()):
        td.rmdir()
    check("临时目录已清理", not td.exists())

    print("\nTOTAL %d · FAIL %d" % (16, len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
