# -*- coding: utf-8 -*-
"""训练防错训守卫判据（Round 118，零 GPU/零 API）。

L1：out 名含 05b 但 base 模型非 0.5B ⇒ 训练脚本拒绝（exit 2）。
L2：显式 --allow-model-mismatch 时 dry-run 可继续（DRY_RUN_OK）。
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

# Windows 控制台默认 GBK：本测试输出含 ⇒ 等非 ASCII 字符，先切 UTF-8 防 print 崩溃。
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

ROOT = Path(__file__).resolve().parent.parent.parent
PY = ROOT / "local_model" / "envs" / "dgtf_llm_env" / "Scripts" / "python.exe"
TRAIN = ROOT / "scripts" / "local_model" / "train_dgtf_stage_lora.py"
PY = PY if PY.exists() else Path(sys.executable)

P, F = [], []


def ck(n, ok, info=""):
    (P if ok else F).append(n)
    print(("PASS " if ok else "FAIL ") + n + (" :: " + str(info) if not ok else ""))


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _subproc_safe import run_safe  # noqa: E402


def _run(args, timeout=180):
    env = dict(__import__("os").environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    # ★ 用带进程树终止的 run_safe：普通 subprocess.run 超时后若孙进程持有管道
    #   会二次阻塞（实测挂 30 分钟并持有串行锁）。
    return run_safe([str(PY), "-u", str(TRAIN)] + args, cwd=ROOT, env=env,
                    timeout=timeout)


def main() -> int:
    out = "llm_sft/adapter_dgtf_selfcheck_05b_guardtest"
    code, txt = _run(["--stage", "self_check", "--variant", "min",
                      "--out", out, "--dry-run"])
    ck("L1 05b 输出 + 非 0.5B base ⇒ 拒绝（exit 2）",
       code == 2 and "拒绝训练" in txt, (code, txt[-160:]))

    code2, txt2 = _run(["--stage", "self_check", "--variant", "min",
                        "--out", out, "--dry-run",
                        "--allow-model-mismatch"])
    ck("L2 --allow-model-mismatch ⇒ dry-run 通过",
       code2 == 0 and "DRY_RUN_OK" in txt2, (code2, txt2[-160:]))

    print("\nTOTAL PASS %d / FAIL %d" % (len(P), len(F)))
    return 0 if not F else 1


if __name__ == "__main__":
    raise SystemExit(main())
