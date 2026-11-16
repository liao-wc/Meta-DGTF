# -*- coding: utf-8 -*-
"""追加第十七批工作记录（append-only）。"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent
P = ROOT / ".workbuddy" / "memory" / "2026-11-16.md"

NOTE = """

## 第十七批：修 route_kernel 两条 false-red 判据（App 2.11.273）

- **先分类型再动手**：不是实现回归。实现里 `_fixed_subroute_reason()` 与 `state→fixed` 子路由/回退逐行都在；关掉前置分支后两条判据立刻过。根因是内核后来新增 `AnswerPolicy/AdvancedPolicy/ProductionPolicy` 前置执行器选择，调用在到 StatePolicy 之前被截走 → `policy=answer`。
- 修法**隔离被测路径、不放宽断言**：两条老判据加 `STATE_ROUTE_ONLY`（关 `answer_llm / advanced_auto / autonomy_enabled / production_engine / all_on_profile`），原断言一字不改。
- ★ **并登记新行为**：加 `test_answer_policy_preempts_state_when_enabled`，否则老判据被隔离后就没人证明前置路由仍在工作（"查过了"的错觉）。桩按真实返回结构打，断言 AnswerPolicy 真被调用且结果成为快照。
- ★ 判据有牙：变异体 **3/3 杀死** —— 去掉任一条隔离 → 对应老判据红；新判据的 `answer_llm=True` 改 False → 新判据红。
- 判据：`test_route_kernel` 4/4；SA 套件 **173/173**（此前 170/172）；`fast_gate` 32/0；`app_version_check` 0；snapshot 23/0；`sync_readme_numbers --check` OK。
- ★ 诊断脚本第一版自己有 bug：把 COMMON 参数合并进"原样"那组，导致误判第 1 条本来就通过。修诊断时才发现两条其实都是前置路由截流 —— **判据的读数脚本本身也要对照验证**。
"""


def main() -> int:
    before = P.read_bytes()
    with P.open("a", encoding="utf-8", newline="") as f:
        f.write(NOTE)
    after = P.read_bytes()
    assert len(after) > len(before) and after.startswith(before), "必须是 append-only"
    print("[ok] 追加 %d 字节" % (len(after) - len(before)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
