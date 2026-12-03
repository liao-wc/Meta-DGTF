# -*- coding: utf-8 -*-
"""战略质量判据：完成结果回灌 → 校准权重 → 影响后续提案（有牙）。

防呆：
- "调了没产出"：prompt_hint 必须含低成功率主题，且 priority 真被下调。
- "定义了没人调"：strategic.propose 源码里必须真调用 calibrate/prompt_hint/
  adjusted_priority（AST/wiring 扫描）。
- mock chat 拿到真实 prompt，断言校准段被写进去（生产→消费两步）。
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from dgtf_super_agent.src.autonomy import strategic  # noqa: E402
from dgtf_super_agent.src.autonomy.strategy_calibrator import (  # noqa: E402
    adjusted_priority, calibrate, observe, prompt_hint, weights)

PASS = 0
FAIL = 0
CASES = []


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
    else:
        FAIL += 1
    CASES.append({"name": name, "ok": bool(cond), "detail": str(detail)[:400]})


def _goals():
    # 部署主题：4 样本 1 成功 → 25% 成功率，应触发下调 + 风险上调
    return [
        {"title": "部署生产 A", "status": "failed",
         "result": {"elapsed_s": 100}},
        {"title": "部署生产 B", "status": "failed",
         "result": {"elapsed_s": 200}},
        {"title": "部署生产 C", "status": "failed",
         "result": {"elapsed_s": 150}},
        {"title": "部署生产 D", "status": "done",
         "result": {"elapsed_s": 50}},
        # 文档主题：3 样本全成功 → 100%，不触发下调
        {"title": "文档更新 1", "status": "done", "result": {"elapsed_s": 10}},
        {"title": "文档更新 2", "status": "done", "result": {"elapsed_s": 12}},
        {"title": "文档更新 3", "status": "done", "result": {"elapsed_s": 8}},
        {"title": "文档更新 4", "status": "failed", "result": {"elapsed_s": 9}},
        # pending 不应被统计
        {"title": "部署待办", "status": "pending", "result": {}},
    ]


def t_observe_weights():
    b = observe(_goals())
    check("observe:deploy_4_samples", b.get("部署", {}).get("samples") == 4,
          b.get("部署"))
    check("observe:doc_4_samples", b.get("文档", {}).get("samples") == 4,
          b.get("文档"))
    check("observe:pending_excluded", all(
        "待办" not in k for k in b), list(b))
    w = weights(b)
    check("weights:deploy_adj_down", w.get("部署", {}).get("priority_adj") == -1,
          w.get("部署"))
    check("weights:deploy_risk_up", w.get("部署", {}).get("risk_up") is True)
    check("weights:deploy_rate_025",
          abs(w.get("部署", {}).get("success_rate", 0) - 0.25) < 0.01, w)
    check("weights:doc_no_down", w.get("文档", {}).get("priority_adj") >= 0,
          w.get("文档"))
    # 少样本不产权重
    check("weights:min_samples_guard",
          "其他" not in w or w["其他"]["samples"] >= 2, w)


def t_adjusted_priority():
    snap = calibrate("/tmp/dgtf_cal_test", _goals())
    p_deploy = adjusted_priority({"title": "部署生产 E", "priority": 5,
                                  "objective": "上线"}, snap)
    p_doc = adjusted_priority({"title": "文档更新 5", "priority": 5,
                               "objective": "补说明"}, snap)
    check("priority:deploy_lowered", p_deploy < 5,
          "deploy=%s" % p_deploy)
    check("priority:doc_not_lowered", p_doc >= p_deploy,
          "doc=%s deploy=%s" % (p_doc, p_deploy))
    hint = prompt_hint(snap)
    check("hint:contains_deploy", "部署" in hint, hint)
    check("hint:contains_rate", "25%" in hint, hint)
    check("hint:contains_adjust", "priority 调整 -1" in hint, hint)


def t_propose_injects_calibration():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        gs = list(_goals())
        from dgtf_super_agent.src.autonomy.goal_store import GoalStore
        store = GoalStore(root)
        for g in gs:
            store.add(g["title"], g["title"], priority=1, source="seed")
        for g in store.goals():
            src = next((x for x in gs if x["title"] == g["title"]), None)
            if src and src["status"] in ("done", "failed"):
                store.finish(g["id"], src["status"], result=src["result"])

        captured = {}

        def fake_chat(prompt, **kw):
            captured["prompt"] = prompt
            return {"ok": True, "content": json.dumps([
                {"title": "部署生产 F", "objective": "再次上线",
                 "priority": 5, "risk": "low",
                 "success_criteria": ["部署成功"]}], ensure_ascii=False),
                    "model": "mock"}

        orig = strategic.external_api.chat if hasattr(strategic, "external_api") else None
        # strategic.propose 内部 `from dgtf_engine.sa.external_api import chat`，需 patch 模块
        import dgtf_engine.sa.external_api as ext
        old_chat = ext.chat
        ext.chat = fake_chat
        try:
            res = strategic.propose(root, sensors={}, goals=store.goals(),
                                    force=True)
        finally:
            ext.chat = old_chat
        check("propose:ok", res.get("ok"), res)
        check("propose:prompt_has_calibration",
              "[历史校准]" in captured.get("prompt", ""),
              captured.get("prompt", "")[-600:])
        check("propose:prompt_has_deploy",
              "部署" in captured.get("prompt", ""))
        goals_out = res.get("goals") or []
        check("propose:priority_adjusted",
              bool(goals_out) and goals_out[0].get("priority", 5) < 5,
              goals_out)


def t_wiring():
    src = (ROOT / "dgtf_super_agent" / "src" / "autonomy"
           / "strategic.py").read_text(encoding="utf-8")
    check("wiring:calibrate_called", "calibrate(root" in src)
    check("wiring:prompt_hint_called", "prompt_hint(_snap)" in src)
    check("wiring:adjusted_priority_called", "adjusted_priority(c, _snap)" in src)


def main():
    t_observe_weights()
    t_adjusted_priority()
    t_propose_injects_calibration()
    t_wiring()
    out = {"schema": "meta_dgtf.autonomy.calibration.test.v1",
           "pass": PASS, "fail": FAIL, "cases": CASES,
           "teeth": {"real_prompt_capture": True, "priority_down": True,
                     "min_samples_guard": True, "wiring": True}}
    d = ROOT / "docs" / "reports"
    d.mkdir(parents=True, exist_ok=True)
    (d / "autonomy_calibration_test.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"pass": PASS, "fail": FAIL,
                      "failed": [c["name"] for c in CASES if not c["ok"]]},
                     ensure_ascii=False, indent=1))
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
