# -*- coding: utf-8 -*-
"""App cold-start budget check (does not touch the user's 8765 instance).

Retries once so a transient full-system load spike does not produce a false red.

★ 2026-11-24 修复「环境不感知」三重缺陷（曾导致 fast_gate 挂 18 分钟并产出 6 个假红）：
  1) 解释器不再盲用 sys.executable。server.py 依赖 yaml 等第三方包，而门禁可能被
     PATH 上的精简解释器（如 managed python）拉起 —— 那种环境下 server 秒崩，门禁
     却毫无察觉。现在先选一个**真能 import yaml** 的解释器来跑 server，并把选中的
     路径写进证据（interpreter 字段，可审计）。
  2) 子进程 stderr 不再丢进 DEVNULL。崩溃原因写进 attempt_detail，看得见死因。
  3) 轮询不再死等满 120 次。每轮检查 p.poll()，进程已退出 ⇒ 立即收敛并上报。

三态：ok=true（达标）/ ok=false（真超预算）/ skipped=true（本机找不到带依赖的解释器
—— 显式跳过，不算失败；但证据里 skipped 必须可见，不冒充通过）。

★ 2026-11-28 负载感知（真事故）：预算基于「近空载冷启动」。当天另一会话释出时
  llama-server 持续推理把整机 CPU 压到 60~100%，同一份代码轻载 5.22s、忙时
  24.2s / 27.8s / 10.03s，`app_startup_budget` 假红把**所有** dgtf_app/ 提交卡死
  （`pre-commit` 会跑完整 fast_gate）。现在测量前先用 GetSystemTimes 采样整机占用：
  忙则短等；仍忙且确实测出「超预算的耗时」⇒ `skipped=true` + `verdict=skipped_busy`
  （rc=0：不判红，也不冒充通过，证据里写清 busy% 与实测值）；空闲时超预算照旧判红。
  崩溃 / 等不到 health（没测到耗时）**永远不跳过** —— 那可能是真挂死。
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _child_python import pick_python  # noqa: E402 —— 解释器解析唯一真相源

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "app_startup_latest.json"

# server.py 顶层必须 import 的第三方包；缺一个就起不来。
_REQUIRED_IMPORTS = "import yaml"


def _free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def _tail(path: str, n: int = 12) -> str:
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
        return "\n".join(lines[-n:])[:1500]
    except Exception:  # noqa: BLE001
        return ""


# ★ 2026-12-13：验收模式「零残留」判据。
#   背景：同类 bug 连出两次（2.16.631 agent_daemon、2.16.632 hybrid watchdog）
#   都是「验收开关在部分启动路径没被尊重」，而门禁没有任何判据能拦。
#   本判据测**链**：起一个带 --no-agent-daemon 的临时 server → 关掉 → 断言没留下守护。
_DAEMON_MARKERS = (
    "agent_daemon.py",
    "app_service_supervisor.py",
    "autonomy_daemon.py",
    "hybrid_chain_watchdog.py",
)


def _daemon_pids():
    """当前跑着的项目守护 PID 集合。

    ★ 只认 python*/pythonw* 解释器 + 命令行含项目路径 —— 不纯用文本匹配，
      否则会把「检查命令自身」也算进去（实测踩过：自己的 -Command 串里
      含 watchdog 字样，被一并误杀）。
    """
    if sys.platform != "win32":
        return set()
    ps = ("Get-CimInstance Win32_Process -Filter "
          "\"Name='python.exe' OR Name='pythonw.exe'\" | "
          "ForEach-Object { $_.ProcessId.ToString() + '|' + $_.CommandLine }")
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive",
                              "-Command", ps],
                             capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=30,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except Exception:  # noqa: BLE001
        return set()
    pids = set()
    for line in (out or "").splitlines():
        pid, sep, cmd = line.partition("|")
        if not sep or "Meta-DGTF" not in cmd:
            continue
        if any(m in cmd for m in _DAEMON_MARKERS):
            try:
                pids.add(int(pid.strip()))
            except ValueError:
                pass
    return pids


def _leak_pids(before, after):
    """纯函数：只算**新增**的守护 PID（纯增量，用户本来在跑 App 不算泄漏）。"""
    return sorted(set(after) - set(before))


def _app_online() -> bool:
    """用户的主 App 是否在线（默认 8765）。守护有没有主、靠它区分。"""
    try:
        with socket.create_connection(("127.0.0.1", 8765), timeout=1):
            return True
    except OSError:
        return False


def _stale_orphans(before, app_up: bool):
    """baseline 里就有的守护：App 在线 ⇒ 是用户正常开的；不在线 ⇒ 历史泄漏孤儿。

    ★ 2026-12-14：只做纯增量会漏掉「上一轮泄漏留下的守护」——
      第一次判红后，第二次 baseline 里已有那个孤儿，就再也抓不到了（恒绿）。
      这里用「守护有没有主」拆因：App 没开却有守护 = 孤儿，照样判红。
    """
    if app_up or not before:
        return []
    return sorted(set(before))


def _selfcheck_leak_detector():
    """变异体自检：证明这条判据有牙，不是恒绿。

    两档：① 纯函数喂一个「新增 PID」样本必须判泄漏；
          ② 真起一个命令行带 marker 的短命进程，枚举必须抓到它。
    任一档失手就抛错 —— 门禁判红，而不是静默放行。
    """
    if _leak_pids({101, 102}, {101, 102, 103}) != [103]:
        raise AssertionError("leak detector has no teeth: pump sample undetected")
    if _leak_pids({101, 102}, {101, 102}) != []:
        raise AssertionError("leak detector false positive on identical sets")
    # 历史孤儿：App 不在线时 baseline 里的守护必须算泄漏；在线时不算。
    if _stale_orphans({101}, False) != [101]:
        raise AssertionError("orphan detector has no teeth when App is down")
    if _stale_orphans({101}, True) != []:
        raise AssertionError("orphan detector false positive when App is up")
    if sys.platform != "win32":
        return
    import uuid
    marker = "hybrid_chain_watchdog.py"
    tag = "Meta-DGTF_" + uuid.uuid4().hex[:8]
    probe = subprocess.Popen(
        [sys.executable, "-c",
         "import time; time.sleep(8)  # %s %s" % (marker, tag)],
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        time.sleep(0.5)
        if probe.pid not in _daemon_pids():
            raise AssertionError("daemon enumerator has no teeth: live probe not seen")
    finally:
        try:
            probe.terminate(); probe.wait(timeout=5)
        except Exception:  # noqa: BLE001
            try: probe.kill()
            except Exception: pass


def _write(a, out):
    Path(a.json_out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.json_out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))


def _cpu_busy_pct(sample_s: float = 0.25):
    """整机 CPU 占用百分比（Windows，只用 stdlib；非 Windows 返回 None）。

    用 GetSystemTimes 的 idle/kernel/user 增量算 busy = 1 - idle/(kernel+user)。
    与 PowerShell 的 LoadPercentage 不同，这是**区间均值**，更适合判断
    「这次冷启动测量期间机器是否被别的推理任务占住」。
    """
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class _FT(ctypes.Structure):
            _fields_ = [("lo", wintypes.DWORD), ("hi", wintypes.DWORD)]

        def _read():
            i, k, u = _FT(), _FT(), _FT()
            if not ctypes.windll.kernel32.GetSystemTimes(
                    ctypes.byref(i), ctypes.byref(k), ctypes.byref(u)):
                raise OSError("GetSystemTimes failed")
            q = lambda f: (f.hi << 32) | f.lo  # noqa: E731
            return q(i), q(k), q(u)

        i0, k0, u0 = _read()
        time.sleep(max(0.0, float(sample_s)))
        i1, k1, u1 = _read()
        di, dk, du = i1 - i0, k1 - k0, u1 - u0
        total = dk + du
        if total <= 0:
            return None
        return round(max(0.0, min(100.0, (total - di) * 100.0 / total)), 1)
    except Exception:  # noqa: BLE001 —— 量不到负载不该让检查失败
        return None


def _wait_quiet(threshold: float, wait_s: float, log) -> float:
    """测量前等机器安静（最多 wait_s 秒）；返回等待后的 busy%（量不到为 None）。"""
    busy = _cpu_busy_pct()
    t0 = time.time()
    while busy is not None and busy >= threshold and time.time() - t0 < wait_s:
        time.sleep(min(2.0, max(0.2, wait_s - (time.time() - t0))))
        busy = _cpu_busy_pct()
    if busy is not None and busy >= threshold:
        log.append("机器忙 → 实测仍按忙处理（cpu=%.1f%% ≥ %.1f%%）"
                   % (busy, threshold))
    return busy


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=float, default=10.0)
    ap.add_argument("--attempts", type=int, default=2)
    ap.add_argument("--json-out", default=str(OUT))
    ap.add_argument("--busy-pct", type=float, default=55.0,
                    help="整机 CPU 忙阈值(%%)：达到即视为本次冷启动测量不可信")
    ap.add_argument("--busy-wait-s", type=float, default=6.0,
                    help="测量前等机器安静的最长秒数")
    a = ap.parse_args()
    env = dict(os.environ); env.update({"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})
    tok_path = ROOT / "dgtf_memory" / ".access_token"
    try:
        saved_tok = tok_path.read_bytes()
    except Exception:
        saved_tok = None

    server_py, probes = pick_python()
    if server_py is None:
        # 环境缺依赖：显式跳过，不判红，也不冒充通过。
        _write(a, {"schema": "dgtf.app_startup_budget.v1", "ok": False,
                   "skipped": True,
                   "skip_reason": "no interpreter with required deps (%s)" % _REQUIRED_IMPORTS,
                   "startup_s": None, "attempts": [], "attempt_detail": [],
                   "interpreter": None, "interpreter_probes": probes[-6:],
                   "budget_s": a.budget, "at": time.strftime("%Y-%m-%dT%H:%M:%S")})
        return 0

    busy_log = []
    busy_before = _wait_quiet(a.busy_pct, a.busy_wait_s, busy_log)

    # ★ 验收模式零残留：先做变异体自检（证明判据有牙），再采 baseline。
    _selfcheck_leak_detector()
    app_up_before = _app_online()
    daemon_before = _daemon_pids()
    stale = _stale_orphans(daemon_before, app_up_before)

    # ★ 2026-11-28 运维：临时实例的 server.py 启动时会把 --token 写进**共享**的
    #   dgtf_memory/.access_token（server.py 的「统一写入口令文件」）。
    #   旧实现给临时实例随机 token，于是每次测冷启动都会把真实口令覆盖几秒~几十秒，
    #   期间用户打开的页面与自动化脚本全部 401 —— 实测 ui_audit 的
    #   「无浏览器 SEVERE 错误 401」、app_audit 的「V2 auto-apply dry-run 401」
    #   都发生在门禁跑冷启动预算的时间窗内。
    #   改为：临时实例复用当前真实口令（同机 loopback），写入内容不变，外部客户端
    #   不再被打断；只有口令文件缺失/为空时才退回随机 token。
    real_tok = ""
    try:
        real_tok = (ROOT / "dgtf_memory" / ".access_token").read_text(
            encoding="utf-8").strip()
    except OSError:
        real_tok = ""

    attempts = []
    detail = []
    try:
        for _try in range(max(1, int(a.attempts))):
            port = _free_port()
            token = real_tok or ("startup_%d_%d" % (os.getpid(), _try))
            cmd = [server_py, "-u", str(ROOT / "dgtf_app" / "server.py"),
                   "--port", str(port), "--http", "--no-agent-daemon",
                   "--local-chain-watchdog", "off", "--token", token]
            errfile = tempfile.NamedTemporaryFile(
                prefix="dgtf_startup_err_", suffix=".log", delete=False, mode="wb")
            t0 = time.time()
            p = subprocess.Popen(cmd, cwd=str(ROOT), env=env,
                                 stdout=subprocess.DEVNULL, stderr=errfile,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            ready = None; died = False
            try:
                for _ in range(int(a.budget * 10) + 20):
                    time.sleep(0.2)
                    if p.poll() is not None:  # ★ 早退：进程已退出，不必等满预算窗
                        died = True
                        break
                    try:
                        with urllib.request.urlopen(
                                "http://127.0.0.1:%d/api/health?t=%s"
                                % (port, token), timeout=2) as r:
                            if r.status == 200:
                                ready = time.time() - t0; break
                    except Exception:
                        pass
            finally:
                try:
                    p.terminate(); p.wait(timeout=10)
                except Exception:
                    try: p.kill()
                    except Exception: pass
                errfile.close()
            tail = _tail(errfile.name)
            try:
                os.unlink(errfile.name)
            except Exception:  # noqa: BLE001
                pass
            attempts.append(round(ready, 2) if ready else None)
            entry = {"attempt": _try, "startup_s": round(ready, 2) if ready else None}
            if died:
                entry["error"] = "server exited before ready (rc=%s)" % p.returncode
                entry["stderr_tail"] = tail
            elif ready is None:
                entry["error"] = "timeout waiting /api/health"
                if tail:
                    entry["stderr_tail"] = tail
            detail.append(entry)
            if ready is not None and ready <= a.budget:
                break
            if died:
                break  # 崩溃不是抖动，重试无意义
    finally:
        # 临时 server 会写 .access_token；必须恢复主 App 的 token，避免 401。
        try:
            if saved_tok is not None:
                tok_path.write_bytes(saved_tok)
            else:
                tok_path.unlink(missing_ok=True)
        except Exception:
            pass

    # 变异体注入钩子：仅当显式设置 DGTF_TEST_LEAK_INJECT 时生效。
    # 用途：端到端证明「新增守护」能被这条链抓到（不是恒绿）。
    # 正常门禁不设这个 env，走不到这里。
    if os.getenv("DGTF_TEST_LEAK_INJECT"):
        try:
            subprocess.Popen(
                [sys.executable, "-c",
                 "import time; time.sleep(12)  # hybrid_chain_watchdog.py Meta-DGTF"],
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception:  # noqa: BLE001
            pass
    # 等一拍再采：detached 守护可能在 server 退出后才完成 spawn。
    time.sleep(1.0)
    daemon_after = _daemon_pids()
    leaked = _leak_pids(daemon_before, daemon_after)
    # App 没开却有守护 ⇒ 上一轮泄漏留下的孤儿，也要算进泄漏（否则恒绿）。
    all_leaks = sorted(set(leaked) | set(stale))

    good = [x for x in attempts if x is not None]
    best = min(good) if good else None
    busy_after = _cpu_busy_pct()
    ok = best is not None and best <= a.budget
    # 零残留是硬要求：验收模式起了守护就是 bug（2.16.631/632 同类事故）。
    # 它独立于冷启动耗时判定 —— 即便耗时达标，泄漏也要判红。
    leak_free = not all_leaks
    # 只跳过「确实测到了耗时、但测量前机器本来就忙」的情况；
    # 崩溃 / 等不到 health（best 为空）一律不跳过 —— 那可能是真挂死。
    over = best is not None and best > a.budget
    skipped_busy = bool(over and busy_before is not None
                        and busy_before >= a.busy_pct)
    verdict = ("daemon_leak" if all_leaks else
               "pass" if ok else ("skipped_busy" if skipped_busy else "over_budget"))
    out = {"schema": "dgtf.app_startup_budget.v1", "ok": ok and leak_free,
           "skipped": skipped_busy, "verdict": verdict,
           "startup_s": best, "attempts": attempts, "attempt_detail": detail,
           "interpreter": server_py, "budget_s": a.budget,
           "cpu_busy_before_pct": busy_before,
           "cpu_busy_after_pct": busy_after,
           "busy_threshold_pct": a.busy_pct,
           # 验收模式零残留审计（自带变异体自检，见 _selfcheck_leak_detector）
           "daemon_audit": {
               "markers": list(_DAEMON_MARKERS),
               "app_online_before": app_up_before,
               "before_pids": sorted(daemon_before),
               "after_pids": sorted(daemon_after),
               "new_leaked_pids": leaked,
               "stale_orphan_pids": stale,
               "leaked_pids": all_leaks,
               "leak_free": leak_free,
           },
           "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    if skipped_busy:
        out["skip_reason"] = (
            "machine_busy：测量前整机 CPU %.1f%% ≥ %.1f%%，本次冷启动 %.2fs "
            "超预算不可信（门禁放行，需空闲重测；不冒充达标）"
            % (busy_before, a.busy_pct, best))
    if busy_log:
        out["busy_log"] = busy_log[-4:]
    _write(a, out)
    return 0 if ((ok or skipped_busy) and leak_free) else 1


if __name__ == "__main__":
    raise SystemExit(main())
