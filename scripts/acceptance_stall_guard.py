# -*- coding: utf-8 -*-
"""验收/引擎跨进程锁体检与陈旧锁回收（只处理“进程已死”的锁）。

背景：本项目多处用文件锁（引擎 EML 记忆锁 .eml.lock 写 pid:token；
验收单飞锁 runs/.locks/*.lock 用 OS 字节锁）。进程被强杀后：
  - pid:token 型锁会残留文件；引擎自身只在 mtime>stale(900s) 且 pid 已死时回收，
    期间验收/引擎写库会静默跳过或等待，表现为“跑很久没产出”。
  - OS 字节锁随进程退出自动释放，无需处理（不删文件）。

用法：
  python scripts/acceptance_stall_guard.py            # 只体检，输出 JSON
  python scripts/acceptance_stall_guard.py --clean    # 回收确认可回收的陈旧 pid 锁
  python scripts/acceptance_stall_guard.py --stall    # 附带检测长跑低 CPU 的验收进程
  python scripts/acceptance_stall_guard.py --stall --kill   # 杀掉低 CPU 长跑验收进程
退出码：0 健康；1 发现可回收/卡死项（未 clean/kill 时）。
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MEM = ROOT / "dgtf_memory"
CANDIDATE_LOCKS = [MEM / ".eml.lock"]
# ★ 不收录 probe_layer_goals / fact_corpus_batch：它们大部分时间在等引擎/LLM，
#   父进程与子进程 CPU 都可能很低，按 CPU 判卡死再 --kill 会误杀合法长跑
#   （实测两次：case both 跑到 18-20 分钟被外部终止，证据丢失）。
#   这两类跑次的健康度用「case 墙钟 + 产物落盘」判断，不用 kill。
STALL_NAMES = ("fast_gate.py", "final_acceptance.py", "run_super_agent_acceptance.py",
               "super_agent_acceptance_matrix.py", "run_v2_tests.py",
               "tests_acceptance_semantics.py")


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        if os.name == "nt":
            import subprocess
            r = subprocess.run(["tasklist", "/FI", "PID eq %d" % pid, "/NH"],
                               capture_output=True, text=True, timeout=10, encoding="utf-8", errors="replace")
            return str(pid) in (r.stdout or "")
        os.kill(pid, 0)
        return True
    except Exception:
        return False


def _check_pid_lock(path: Path, stale_s: float) -> dict:
    info = {"path": str(path), "exists": path.is_file()}
    if not info["exists"]:
        return info
    try:
        st = path.stat()
        info["age_s"] = round(time.time() - st.st_mtime, 1)
        raw = path.read_text(encoding="utf-8", errors="replace").strip()
        info["content"] = raw[:80]
        pid = int(raw.split(":", 1)[0]) if ":" in raw else 0
        info["pid"] = pid
        info["pid_alive"] = _pid_alive(pid)
        info["stale"] = bool(info["age_s"] > stale_s)
        info["removable"] = bool(info["stale"] and not info["pid_alive"])
    except Exception as exc:  # noqa: BLE001
        info["error"] = "%s: %s" % (type(exc).__name__, exc)
    return info


def _proc_snapshot() -> dict:
    """pid -> (cpu_seconds, cmdline) for python processes."""
    out = {}
    try:
        import subprocess
        ps = ("Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
              "Select-Object ProcessId,ParentProcessId,CommandLine | ConvertTo-Json -Compress")
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                           capture_output=True, text=True, timeout=30,
                           encoding="utf-8", errors="replace")
        data = json.loads(r.stdout or "[]")
        if isinstance(data, dict):
            data = [data]
        for row in data:
            pid = int(row.get("ProcessId") or 0)
            if pid:
                out[pid] = {"cmd": str(row.get("CommandLine") or ""),
                            "ppid": int(row.get("ParentProcessId") or 0),
                            "cpu": None}
        try:
            import ctypes  # noqa: F401
        except Exception:  # noqa: BLE001
            pass
        # CPU via Get-Process
        r2 = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "Get-Process python -ErrorAction SilentlyContinue | "
             "Select-Object Id,CPU | ConvertTo-Json -Compress"],
            capture_output=True, text=True, timeout=30,
                           encoding="utf-8", errors="replace")
        cpus = json.loads(r2.stdout or "[]")
        if isinstance(cpus, dict):
            cpus = [cpus]
        for row in cpus:
            pid = int(row.get("Id") or 0)
            if pid in out:
                out[pid]["cpu"] = float(row.get("CPU") or 0.0)
    except Exception:  # noqa: BLE001
        pass
    return out


def _tree_cpu(snap: dict, pid: int) -> float:
    """pid + 全部子孙进程的累计 CPU 秒数。

    ★ 长跑器（probe_layer_goals / fact_corpus_batch）自身 CPU 很低，真正干活的是
      它拉起的引擎子进程。只看父进程 CPU 会把「子进程正满载」误判成卡死并 --kill。
    """
    children = {}
    for cpid, crow in snap.items():
        ppid = int((crow or {}).get("ppid") or 0)
        children.setdefault(ppid, []).append(cpid)
    total = 0.0
    seen = set()
    stack = [pid]
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.add(cur)
        row = snap.get(cur) or {}
        try:
            total += float(row.get("cpu") or 0.0)
        except (TypeError, ValueError):
            pass
        stack.extend(children.get(cur) or [])
    return total


def _stall_check(window_s: float = 20.0, cpu_eps: float = 1.0) -> list:
    first = _proc_snapshot()
    time.sleep(max(1.0, window_s))
    second = _proc_snapshot()
    stalls = []
    for pid, row in second.items():
        cmd = row.get("cmd") or ""
        if not any(n in cmd for n in STALL_NAMES):
            continue
        c1 = _tree_cpu(first, pid)
        c2 = _tree_cpu(second, pid)
        if c1 is None or c2 is None:
            continue
        delta = max(0.0, c2 - c1)
        if delta < cpu_eps:
            stalls.append({"pid": pid, "cpu_delta": round(delta, 2),
                           "cmd": cmd[:160]})
    return stalls


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clean", action="store_true")
    ap.add_argument("--stall", action="store_true")
    ap.add_argument("--kill", action="store_true")
    ap.add_argument("--stale-s", type=float, default=900.0)
    ap.add_argument("--window-s", type=float, default=20.0)
    args = ap.parse_args()
    out = {"schema": "dgtf.acceptance_stall_guard.v1",
           "ts": time.strftime("%Y-%m-%d %H:%M:%S"), "locks": [], "stalls": []}
    bad = 0
    for p in CANDIDATE_LOCKS:
        info = _check_pid_lock(p, args.stale_s)
        out["locks"].append(info)
        if info.get("removable"):
            bad += 1
            if args.clean:
                try:
                    p.unlink(missing_ok=True)
                    info["cleaned"] = True
                    bad -= 1
                except Exception as exc:  # noqa: BLE001
                    info["clean_error"] = "%s: %s" % (type(exc).__name__, exc)
    if args.stall:
        stalls = _stall_check(args.window_s)
        out["stalls"] = stalls
        bad += len(stalls)
        if args.kill and stalls:
            import subprocess
            for s in stalls:
                try:
                    subprocess.run(["taskkill", "/F", "/T", "/PID", str(s["pid"])],
                                   capture_output=True, timeout=20)
                    s["killed"] = True
                    bad -= 1
                except Exception as exc:  # noqa: BLE001
                    s["kill_error"] = "%s: %s" % (type(exc).__name__, exc)
    out["ok"] = (bad == 0)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
