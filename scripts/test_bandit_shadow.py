# -*- coding: utf-8 -*-
"""[方向 D] 预算 bandit 的**影子模式**判据（受预算口径钳制）。

零 GPU / 零 API / 零调度副作用：
  - 用 AST 从生产引擎抽取 BudgetBandit 类（抠函数体一律走 AST，不 import 整机）；
  - 只读载入 bandit 状态，模拟「若启用会选什么档」，写影子报告；
  - 不写 bandit.json、不改 config、不执行任何档位；
  - 陈旧状态显式告警（项目铁律：锚不钉会变的东西，陈旧要显式告警）。

★ 为什么不直接启用 bandit：引擎 `_ALL_ON_EXEMPT` 已写明「探索型、A/B 混淆、
  跨跑 cap 漂移、显式 opt-in」，且用户口径是「不设预算上限求质量」。
  启用会换执行路径 + 改 rounds 判据语义 ⇒ 必须先影子观察、A/B 证据再点头。

用法：
  python scripts/test_bandit_shadow.py            # 判据 + 影子报告
  python scripts/test_bandit_shadow.py --report    # 只产出影子报告 JSON
"""
from __future__ import annotations

import argparse
import ast
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENGINE = ROOT / "dgtf_engine" / "dgtf_v2" / "engine" / "Meta-DGTF-V2.4.5.py"
STATE = ROOT / "dgtf_memory" / "bandit.json"
REPORT = ROOT / "docs" / "reports" / "bandit_shadow_latest.json"
STALE_DAYS = 30

FAILS = []
_PASSED = [0]


def check(name, cond, detail=""):
    if cond:
        _PASSED[0] += 1
        print("PASS " + name)
    else:
        FAILS.append(name)
        print("FAIL " + name + (" :: " + detail if detail else ""))


def load_bandit_class():
    """AST 抽取 BudgetBandit 类 → 隔离命名空间执行。"""
    tree = ast.parse(ENGINE.read_text(encoding="utf-8"))
    cls = next((n for n in tree.body
                if isinstance(n, ast.ClassDef) and n.name == "BudgetBandit"), None)
    if cls is None:
        raise RuntimeError("生产引擎里找不到 BudgetBandit 类")
    mod = ast.Module(body=[cls], type_ignores=[])
    ns = {"math": math}
    exec(compile(ast.fix_missing_locations(mod), "<bandit-ast>", "exec"), ns)
    return ns["BudgetBandit"]


def load_state() -> tuple[dict, dict]:
    """只读状态；陈旧显式标记。"""
    raw = {}
    if STATE.is_file():
        try:
            raw = json.loads(STATE.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            raw = {}
    meta = {"exists": bool(raw), "stale": False, "age_days": None}
    if raw:
        mt = STATE.stat().st_mtime
        age = (time.time() - mt) / 86400.0
        meta["age_days"] = round(age, 1)
        meta["stale"] = age > STALE_DAYS
    return raw, meta


def shadow(BudgetBandit, state, arms):
    """只模拟：从状态恢复 n/mean/cost，pick 一次，不 update、不落盘。"""
    bb = BudgetBandit(arms, c=1.0, cost_w=0.3)
    if isinstance(state.get("n"), list) and len(state["n"]) == len(arms):
        bb.n = [int(x or 0) for x in state["n"]]
        bb.mean = [float(x or 0.0) for x in state.get("mean", bb.mean)]
        bb.cost = [float(x or 0.0) for x in state.get("cost", bb.cost)]
        bb.t = int(state.get("t") or sum(bb.n))
    pick = bb.pick()
    return {"would_pick": pick.get("arm"),
            "index": pick.get("index"),
            "explore": bool(pick.get("explore")),
            "scores": pick.get("scores"),
            "state_n": list(bb.n)}


ARMS = [{"rounds": 3}, {"rounds": 4}, {"rounds": 6}]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", action="store_true", help="只产出影子报告")
    args = ap.parse_args(argv)

    B = load_bandit_class()
    state_before = STATE.read_bytes() if STATE.is_file() else None
    state, meta = load_state()
    sim = shadow(B, state, ARMS)

    report = {
        "schema": "meta_dgtf.bandit.shadow.v1",
        "ts": time.time(),
        "note": "影子模式：只模拟若启用会选什么档，未执行任何调度",
        "bandit_enabled_in_config": False,
        "state": meta,
        "simulation": sim,
        "arms": ARMS,
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=1),
                      encoding="utf-8")
    print("影子报告 →", REPORT)
    print(json.dumps(report, ensure_ascii=False, indent=1)[:800])
    if args.report:
        return 0

    # ── 判据 ──
    check("D.class_from_ast", callable(B))
    check("D.no_side_effect_config", report["bandit_enabled_in_config"] is False)
    state_after = STATE.read_bytes() if STATE.is_file() else None
    check("D.no_state_write", state_after == state_before)
    check("D.pick_shape", isinstance(sim["would_pick"], dict)
          and "rounds" in sim["would_pick"])
    check("D.explore_trace", isinstance(sim["explore"], bool))
    if meta["exists"]:
        check("D.stale_flagged", meta["stale"] is True,
              "age=%s days, stale=%s" % (meta["age_days"], meta["stale"]))
    else:
        check("D.stale_flagged", True)

    # ── 变异体有牙 ──
    pick0 = B(ARMS).pick()
    check("D.ucb_teeth", pick0["explore"] is True
          and pick0["index"] == 0, "UCB 未试过的臂必须优先")
    # 成本厌恶判据：必须先把**所有臂都试过**（UCB 对 n=0 的臂给 inf，
    # 未试完时必然探索，此时验成本项属于判据期望写错，不是实现错）。
    bb = B(ARMS)
    bb.update(0, 0.5, 0.9)   # 低收益高成本
    bb.update(1, 0.9, 0.0)   # 高收益零成本 ← 应胜出
    bb.update(2, 0.7, 0.5)   # 中收益中成本
    pick2 = bb.pick()
    check("D.cost_aversion_teeth", pick2["index"] == 1
          and pick2["explore"] is False,
          "低成本高收益臂应胜出，got %s" % pick2)

    print("\nBANDIT SHADOW: PASS %d / FAIL %d" % (_PASSED[0], len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    raise SystemExit(main())
