# -*- coding: utf-8 -*-
"""判据：省 Token 兄弟臂（默认关 + 语义无损 + 真实入口 + 自带变异体）。"""
from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from dgtf_app import token_router as tr  # noqa: E402

FAILS = []


def check(cond, label):
    if not cond:
        FAILS.append(label)


def main() -> int:
    cfg = tr.config()
    check(cfg.get("enabled") is False, "default_disabled")
    check(set(tr.ARMS) >= {"baseline", "cadf", "lossless_lite", "router_lite"},
          "arms_present")

    src = ("事实：样本 12.5 万元不能确认；结论：未完成。\n"
           "依据：Qwen2.5-1.5B 与 DeepSeek-R1 均给出 0.75。\n"
           "  多余空格  与空行\n"
           "事实：样本 12.5 万元不能确认；结论：未完成。\n")
    nums = lambda t: re.findall(r"\d+(?:\.\d+)?", t)
    negs = lambda t: [w for w in ("不能", "未", "无", "否") if w in t]
    out = tr.route(src, "12.5 万元是否确认", arm="lossless_lite")
    check(out["arm"] == "lossless_lite", "arm_echo")
    check(nums(out["text"]) == nums(src), "numbers_preserved")
    check(negs(out["text"]) == negs(src), "negations_preserved")
    check("Qwen2.5-1.5B" in out["text"], "proper_noun_preserved")
    check(out["after"] <= out["before"], "no_growth")
    check(out["verdict"] in ("routed", "no_change"), "verdict_present")

    # 自带变异体：模拟「直接截前 40 字」的错误实现，判据必须能转红
    bad = src[:40]
    check(nums(bad) != nums(src), "mutant_detected_numbers")
    check("DeepSeek-R1" not in bad, "mutant_detected_noun")

    # UCB 选臂：无读数时确定性落在第一个臂
    check(tr.select_arm({}) == "baseline", "ucb_cold_start")
    old_stats = tr.STATS
    td_stats = tempfile.mkdtemp()
    tr.STATS = Path(td_stats) / "stats.json"
    try:
        rec = tr.record_outcome("selftest", "lossless_lite", 100, 80, quality=0.8)
        check(bool(rec.get("ok")), "record_outcome_ok")
        stat = tr._load_stats().get("lossless_lite") or {}
        check(int(stat.get("n") or 0) >= 1, "stats_persisted")
    finally:
        tr.STATS = old_stats
        import shutil
        shutil.rmtree(td_stats, ignore_errors=True)

    # 真实入口：App 必须把模块接到路由与只读 API
    server = (ROOT / "dgtf_app" / "server.py").read_text(encoding="utf-8")
    check("token_router" in server, "server_wiring")
    check("/api/super_agent/token_router" in server, "status_api")

    # 配置可覆盖性（证明不是恒绿）
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "cfg.json"
        p.write_text(json.dumps({"enabled": True, "arm": "router_lite"}),
                     encoding="utf-8")
        old = tr.CONFIG
        tr.CONFIG = p
        tr._CACHE["cfg"] = None
        try:
            check(tr.enabled() is True, "config_override_live")
            check(tr.select_arm({}) == "router_lite", "config_arm_live")
        finally:
            tr.CONFIG = old
            tr._CACHE["cfg"] = None

    if FAILS:
        print("FAIL:", ",".join(FAILS))
        return 1
    print("PASS: token_router 默认关/无损/UCB/真实入口/变异体 全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
