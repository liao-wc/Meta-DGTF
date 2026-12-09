# -*- coding: utf-8 -*-
"""门禁闭环真实自愈验证：造错 → 推断 → 真跑 → 失败 → 诊断 → 修复 → 重跑。

用临时探针文件 scripts/_sa_gate_probe.ps1（用完即删），不碰任何真实脚本。
验的是「闭环能自愈」这件事本身，不是模型能力。

用法：python scripts/verify_gate_loop_live.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "dgtf_engine" / "sa" / "autonomy"))

PROBE = ROOT / "scripts" / "_sa_gate_probe.ps1"
FAILED = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (" | " + str(detail)[:200] if detail else ""))
    if not cond:
        FAILED.append(name)


# 坏内容：含 -NoNewWindow，会被 check_ps_syntax 的 BAD_PS1 抓到
BAD = """# probe (intentionally broken)
$p = Start-Process -FilePath "x" -NoNewWindow
"""

# 修好后的内容
GOOD = """# probe (fixed)
$p = Start-Process -FilePath "x" -WindowStyle Hidden
"""


def main():
    if PROBE.exists():
        PROBE.unlink()
    PROBE.write_bytes(BAD.encode("utf-8").replace(b"\n", b"\r\n"))
    print("探针已写入: %s (%d bytes)" % (PROBE.name, PROBE.stat().st_size))

    try:
        import verifier as V
        vr = V.Verifier(str(ROOT))

        # 1) 推断
        changed = ["scripts/_sa_gate_probe.ps1"]
        gates = V.infer_gates(changed, str(ROOT))
        check("探针推断出 ps_syntax", gates == ["ps_syntax"], str(gates))

        # 2) 真跑一次，应当红（传 files 走定向扫描，不扫全量）
        first = vr.run_gate("ps_syntax", files=changed)
        check("首轮真跑判红", first.get("ok") is False,
              "code=%s out=%s" % (first.get("code"), str(first.get("output"))[:140]))
        check("定向扫描只查探针",
              '"scanned": 1' in str(first.get("output") or ""),
              str(first.get("output"))[:90])
        check("失败原因指向控制台共享",
              "后台服务不应共享控制台" in str(first.get("output") or "")
              or "WindowStyle Hidden" in str(first.get("output") or ""),
              str(first.get("output"))[:140])

        # 3) 结构化诊断
        diag = V.structure_gate_failure("ps_syntax", first, changed)
        check("诊断含 gate 名", diag.get("gate") == "ps_syntax")
        check("诊断含关键错误行",
              any(("-WindowStyle Hidden" in d) or ("后台服务" in d)
                  or ("_sa_gate_probe" in d)
                  for d in (diag.get("diagnostics") or [])),
              str(diag.get("diagnostics"))[:140])

        # 4) 闭环：失败 → fix_fn 真修文件 → 重跑通过
        state = {"fixes": 0, "seen": None}

        def fix_fn(d, rd):
            state["fixes"] += 1
            state["seen"] = d
            # 真修：把 -NoNewWindow 换成 -WindowStyle Hidden
            PROBE.write_bytes(GOOD.encode("utf-8").replace(b"\n", b"\r\n"))
            return True

        res = vr.verify_and_retry(changed, max_rounds=3, fix_fn=fix_fn)
        check("闭环最终通过", res.get("ok") is True, str(res.get("reason")))
        check("闭环用了 2 轮", len(res.get("rounds") or []) == 2,
              "rounds=%d" % len(res.get("rounds") or []))
        check("fix_fn 被调用一次", state["fixes"] == 1, str(state["fixes"]))
        check("fix_fn 拿到的是结构化诊断",
              isinstance(state["seen"], dict)
              and state["seen"].get("gate") == "ps_syntax",
              str(state["seen"].get("gate") if isinstance(state["seen"], dict) else None))

        # 5) 修复后再次独立跑，确认真的绿了（不是闭环自欺）
        after = vr.run_gate("ps_syntax", files=changed)
        check("修复后独立复跑为绿", after.get("ok") is True,
              "code=%s" % after.get("code"))

    finally:
        if PROBE.exists():
            PROBE.unlink()
        check("探针已清理", not PROBE.exists())

    print("\nTOTAL %d · FAIL %d" % (12, len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
