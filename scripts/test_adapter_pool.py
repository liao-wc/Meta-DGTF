# -*- coding: utf-8 -*-
"""判据：LoRA 适配器池（真实目录扫描 + 角色选臂 + 变异体）。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from dgtf_app import adapter_pool as ap  # noqa: E402

FAILS = []


def check(cond, label):
    if not cond:
        FAILS.append(label)


def main() -> int:
    items = ap.scan()
    check(len(items) >= 3, "real_adapters_found")
    for x in items:
        check(Path(x["path"]).is_dir(), "path_exists")
        check(bool(x["base_model"]) or bool(x["rank"]), "config_fields")
        check(int(x["weight_bytes"]) > 0, "weights_nonempty")

    judge = ap.select("judge")
    selfcheck = ap.select("selfcheck")
    check(bool(judge.get("ok")), "judge_selected")
    check(bool(selfcheck.get("ok")), "selfcheck_selected")
    check(judge["selected"]["role"] == "judge", "judge_role")
    check(selfcheck["selected"]["role"] == "selfcheck", "selfcheck_role")

    # 自带变异体：不存在的角色必须判红（不是恒绿）
    bad = ap.select("__no_such_role__")
    check(bad.get("ok") is False, "mutant_bad_role")
    check(bad.get("error") == "no_adapter_for_role", "mutant_error")

    # 确定性：同样读数下重复选择一致
    stats = {}
    check(ap.select("judge", stats)["selected"]["id"]
          == ap.select("judge", stats)["selected"]["id"], "deterministic")

    server = (ROOT / "dgtf_app" / "server.py").read_text(encoding="utf-8")
    check("/api/super_agent/adapter_pool" in server, "status_api")

    if FAILS:
        print("FAIL:", ",".join(FAILS))
        return 1
    print("PASS: adapter_pool 真实扫描/角色选臂/确定性/变异体 全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
