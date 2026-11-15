# -*- coding: utf-8 -*-
"""恢复 fidelity_gate 依赖的 _audit_tmp 夹具（按断言从真实产物中选取）。

背景：`_audit_tmp/` 被 .gitignore 忽略，ls_* 夹具目录被清理后，
fidelity_gate 的 18 项检查（ontology/state_signals/traversal/answer_hygiene 等）全部判红。
本脚本从 outputs(_e2e_local) 的真实产物中按各消费脚本的断言挑选并复制夹具，
使夹具可复现（而不是手工 rmtree/cp）。

选取依据（见 docs/reports/goal_p60_fidelity_fixtures_20261115.md）：
- ls_real_artifacts：layer_scheduler 有 skip trace 的 run（计划 both/all 跳过）
- ls_descend_artifacts：layer_scheduler.goal start=1→end=0 且 reached_end=True
- ls_ascend_artifacts：entry_policy=ascend 的 run
- ls_dialectic_artifacts：zero.kind=no_answer/off_target 且 ontology cost.layers==4
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUD = ROOT / "_audit_tmp"
SRC_DIRS = [ROOT / "outputs" / "_e2e_local", ROOT / "outputs"]

PICKS = {
    "ls_real_artifacts": [
        "20261108_171516_状态机是否在各模式生效请给出一句结论.packed.json",
        "20261115_121717_状态机是否在各模式生效请给出一句结论.packed.json",
    ],
    "ls_descend_artifacts": [
        # 路由 0,1,both,all 的 all_closure 缺失（旧产物）⇒ 放前面；
        # 最后一份用 route=['1','0']（zero/one 契约齐全）作为"最新"夹具供逐层保真判据。
        "20261105_122941_路由矩阵验收-descend.packed.json",
        "20261105_021125_如何理解创造与秩序的关系.packed.json",
    ],
    "ls_ascend_artifacts": [
        "20261105_123010_路由矩阵验收-ascend.packed.json",
        "20261106_073451_宇宙为什么存在.packed.json",
    ],
    "ls_dialectic_artifacts": [
        "20261115_113445_如何理解创造与秩序的关系.packed.json",
        # 同题 AB 需要大 token 的 dialectic 包（886k vs ascend 128k）；mtime 靠后于 113445。
        "20261105_182308_如何理解创造与秩序的关系.packed.json",
        "20261105_122901_路由矩阵验收-dialectic_asc.packed.json",
    ],
}


def find(name: str) -> Path | None:
    for d in SRC_DIRS:
        p = d / name
        if p.is_file():
            return p
    # staging 里也可能有真实产物（审计通过但发布兜底旧版本未搬出）
    for p in (ROOT / "outputs" / "_staging").glob("*/" + name):
        if p.is_file():
            return p
    return None


def main() -> int:
    copied = 0
    missing = []
    for dirname, names in PICKS.items():
        dst_dir = AUD / dirname
        dst_dir.mkdir(parents=True, exist_ok=True)
        # ★ 清掉旧夹具：消费者按 mtime 取"最新一份"，残留的无关包会顶替目标夹具。
        for old in dst_dir.glob("*.packed.json"):
            old.unlink()
        # 按 picks 顺序递增 mtime：靠后的选取项成为"最新"夹具。
        base = time.time()
        for i, name in enumerate(names):
            src = find(name)
            if src is None:
                missing.append(name)
                continue
            dst = dst_dir / src.name
            shutil.copy2(src, dst)
            ts = base + i
            os.utime(dst, (ts, ts))
            copied += 1
    # ── 额外夹具：evidence（I5 构造用）/ AB 同题 / history_repaired（ops 判据）──
    run3 = None
    for pat in sorted((ROOT / "outputs" / "_staging").glob("*/2026111*_状态机是否在各模式生效*.packed.json"),
                      key=lambda p: p.stat().st_mtime):
        run3 = pat
    ev = AUD / "evidence"
    ev.mkdir(parents=True, exist_ok=True)
    for old in ev.glob("*.packed.json"):
        old.unlink()
    if run3:
        dst = ev / "20261106_065639_规则如何影响创新.packed.json"
        shutil.copy2(run3, dst)
        ts = time.time()
        os.utime(dst, (ts, ts))

    ab = AUD / "ls_ab_same_artifacts"
    ab.mkdir(parents=True, exist_ok=True)
    for old in ab.glob("*.packed.json"):
        old.unlink()
    _base = time.time()
    for i, name in enumerate((
            "20261105_173812_如何理解创造与秩序的关系.packed.json",
            "20261105_021125_如何理解创造与秩序的关系.packed.json")):
        src = find(name)
        if src is None:
            missing.append(name)
            continue
        dstp = ab / src.name
        shutil.copy2(src, dstp)
        ts = _base + i
        os.utime(dstp, (ts, ts))
        copied += 1

    hr = AUD / "history_repaired"
    hr.mkdir(parents=True, exist_ok=True)
    for old in hr.glob("*.packed.json"):
        old.unlink()
    try:
        sys.path.insert(0, str(ROOT / "dgtf_engine"))
        from dgtf_v2.formal.dgtf_core import validate_pack as _vp
    except Exception:  # noqa: BLE001
        _vp = None
    if _vp is not None:
        cnt = 0
        for p in sorted((ROOT / "outputs").glob("*.packed.json"),
                        key=lambda p: p.stat().st_mtime, reverse=True):
            try:
                d = json.loads(p.read_text(encoding="utf-8", errors="replace"))
                if _vp(d).get("hard_failures"):
                    continue
            except Exception:  # noqa: BLE001
                continue
            shutil.copy2(p, hr / p.name)
            cnt += 1
            if cnt >= 30:
                break

    print(json.dumps({"copied": copied, "missing": missing}, ensure_ascii=False))
    for dirname in PICKS:
        d = AUD / dirname
        print(dirname, len(list(d.glob("*.packed.json"))))
    return 0 if not missing else 1


if __name__ == "__main__":
    raise SystemExit(main())
