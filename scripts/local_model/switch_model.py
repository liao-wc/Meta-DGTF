# -*- coding: utf-8 -*-
"""本地推理服务的模型切换（含失败自动回滚）。

为什么需要它
------------
6GB 卡上两个模型**不能同时驻留**：0.5B(2815 MiB) + 1.5B(3946 MiB) > 6144。
所以「用哪个模型」只能靠**切换**，而切换必须满足三件事才算稳定：

  1. 精确停旧实例（按端口找 PID，不用 kill 全量 python）；
  2. 起新实例后**轮询到 ready 才算成功**（不靠 sleep 猜）；
  3. **失败自动回滚**到生产配置（0.5B + 4 adapter），绝不留下空窗。

实测（2026-11-25，GTX 1660 Ti 6GB / TU116）：

  | 配置 | 显存 | ms/token | adapter | 结构化 JSON |
  |---|---|---|---|---|
  | 0.5B fp32（生产） | 2815 | 28 | ✅ 4 个 | 弱（元层产不出决策） |
  | 1.5B fp16 | 3946 | 89 | ❌ 尺寸不匹配 | 强（5s 出合格 JSON） |
  | 1.5B int8 | 1702 | 287 | ❌ | 强（但 dequant 拖累，比 fp16 慢 3.2x） |

用法
----
    python scripts/local_model/switch_model.py --status
    python scripts/local_model/switch_model.py --to 1.5b     # 1.5B fp16，无 adapter
    python scripts/local_model/switch_model.py --to 0.5b     # 生产配置（默认）
    python scripts/local_model/switch_model.py --to 1.5b --no-rollback

★ 换 1.5B 会丢掉 4 个 LoRA adapter（0.5B 训的，hidden 4864 vs 8960）。
  通用 JSON 能力够用，但 route / self_check / dual_judge 这些**专用 stage 未验证**，
  所以生产默认仍是 0.5B；1.5B 只建议用于「需要强结构化输出」的重任务（如元层）。
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VENV_PY = ROOT / "local_model" / "envs" / "dgtf_llm_env" / "Scripts" / "python.exe"
MODELS = ROOT / "local_model" / "models"
PORT = 8772

PROFILES = {
    "0.5b": {"model": "Qwen2.5-0.5B-Instruct", "dtype": "fp32",
             "why": "生产配置：4 个 LoRA adapter 全支持，28ms/token"},
    "1.5b": {"model": "Qwen2.5-1.5B-Instruct", "dtype": "fp16",
             "why": "强结构化输出：无 adapter，89ms/token；建议只用于重任务"},
    "r1":   {"model": "DeepSeek-R1-Distill-Qwen-1.5B", "dtype": "fp16",
             "why": "推理模型（CoT），JSON 支持弱于 Instruct；仅备选"},
}


def _health(timeout=3.0):
    try:
        with urllib.request.urlopen(
                "http://127.0.0.1:%d/health" % PORT, timeout=timeout) as r:
            return json.load(r)
    except Exception:  # noqa: BLE001
        return None


def _pids_on_port() -> list:
    """按端口找监听 PID（Windows netstat）。不 kill 全量 python。"""
    out = []
    try:
        s = subprocess.run(["netstat", "-ano"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=20).stdout
        for line in (s or "").splitlines():
            if (":%d" % PORT) in line and "LISTENING" in line.upper():
                parts = line.split()
                if parts and parts[-1].isdigit():
                    out.append(int(parts[-1]))
    except Exception:  # noqa: BLE001
        pass
    return sorted(set(out))


def _kill_port() -> int:
    n = 0
    for pid in _pids_on_port():
        try:
            subprocess.run(["taskkill", "/F", "/PID", str(pid)],
                           capture_output=True, timeout=20)
            n += 1
        except Exception:  # noqa: BLE001
            pass
    # 等端口真的释放（比 sleep 固定值可靠）
    for _ in range(20):
        if not _pids_on_port():
            break
        time.sleep(0.5)
    return n


def _spawn(profile: str) -> int:
    p = PROFILES[profile]
    cmd = [str(VENV_PY), "-m", "dgtf_local_llm.service", "--port", str(PORT),
           "--model", str(MODELS / p["model"]), "--dtype", p["dtype"]]
    log = (ROOT / "outputs" / ("_svc_%s.log" % profile)).open(
        "a", encoding="utf-8", errors="replace")
    flags = int(getattr(subprocess, "CREATE_NO_WINDOW", 0))
    proc = subprocess.Popen(cmd, cwd=str(ROOT), stdout=log, stderr=subprocess.STDOUT,
                            creationflags=flags)
    return proc.pid


def _wait_ready(limit_s=180.0):
    t0 = time.time()
    last = None
    while time.time() - t0 < limit_s:
        h = _health()
        if h:
            last = h
            st = str(h.get("status") or "")
            if st == "ready":
                return True, h, round(time.time() - t0, 1)
            if st == "error":
                return False, h, round(time.time() - t0, 1)
        time.sleep(2.0)
    return False, last, round(time.time() - t0, 1)


def _report(h):
    if not h:
        print("  服务无响应")
        return
    print("  status=%s model=%s" % (h.get("status"),
                                    str(h.get("model") or "").split(os.sep)[-1]))
    print("  adapter=%s gpu=%s MiB" % (h.get("adapter"), h.get("gpu_mem_mb")))
    if h.get("error"):
        print("  error=%s" % str(h.get("error"))[:200])


def switch(profile: str, rollback=True) -> int:
    cur = _health()
    cur_model = str((cur or {}).get("model") or "").split(os.sep)[-1]
    if cur_model == PROFILES[profile]["model"] and (cur or {}).get("status") == "ready":
        print("已经是 %s，无需切换" % profile)
        return 0

    print("→ 切到 %s（%s）" % (profile, PROFILES[profile]["why"]))
    n = _kill_port()
    print("  停旧实例：%d 个进程" % n)
    pid = _spawn(profile)
    print("  起新实例：pid=%d，等待 ready…" % pid)
    ok, h, sec = _wait_ready()
    if ok:
        print("✅ 切换成功（%.1fs）" % sec)
        _report(h)
        return 0

    print("❌ 切换失败（%.1fs）" % sec)
    _report(h)
    if not rollback:
        return 1
    print("↩︎ 自动回滚到生产配置 0.5b …")
    _kill_port()
    _spawn("0.5b")
    ok2, h2, sec2 = _wait_ready()
    print(("✅ 回滚成功（%.1fs）" % sec2) if ok2 else ("❌ 回滚也失败（%.1fs）" % sec2))
    _report(h2)
    return 2 if ok2 else 3


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--to", choices=sorted(PROFILES), default="")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--no-rollback", action="store_true")
    a = ap.parse_args(argv)

    if a.status or not a.to:
        h = _health()
        cur = str((h or {}).get("model") or "").split(os.sep)[-1]
        print("当前 8772：")
        _report(h)
        for k, v in PROFILES.items():
            mark = " ← 当前" if cur == v["model"] else ""
            print("  %-5s %-30s dtype=%-4s%s" % (k, v["model"], v["dtype"], mark))
            print("        %s" % v["why"])
        return 0
    return switch(a.to, rollback=not a.no_rollback)


if __name__ == "__main__":
    raise SystemExit(main())
