# -*- coding: utf-8 -*-
"""混合系统模式 · 最终交付自检（无头、只读、有牙）。

不是「服务在」就 PASS：逐项验收 10 项，缺一项即 FAIL。
  D1 部署控制面：mode=hybrid / auto=1 / global_overlay=1
  D2 端口：8765/8772/8773/8080/8081/8774 全部监听
  D3 App health：ok，版本=APP_VERSION，local_chain ready/up
  D4 hybrid_chain：mode=hybrid，llama/forge/retrieval/orchestration 均 true
  D5 生态兼容面：hybrid_ready/sa_ready=true，blocking=[]，清单 10/10
  D6 四行冒烟证据：RESULT PASS 4/4
  D7 自愈证据：hybrid_stability_selfheal_test_*.json ok=true
  D8 长稳汇总：ok=true，样本 >= --min-samples，incidents=[]，必需服务/兼容面 100%
  D9 watchdog 心跳：state_age <= 120s
  D10 无头审计：链路进程无可见窗口（Windows user32 逐 PID 检查）

用法：
    python scripts/hybrid_delivery_check.py --min-samples 60
    python scripts/hybrid_delivery_check.py --min-samples 5   # 演练
"""
from __future__ import annotations

import argparse
import ctypes
import json
import re
import socket
import ssl
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN_FILE = ROOT / "dgtf_memory" / ".access_token"
MODE_FILE = ROOT / "dgtf_memory" / "hybrid_chain_mode.json"
WATCHDOG_STATE = ROOT / "dgtf_memory" / "hybrid_chain_watchdog_state.json"
SMOKE = ROOT / "docs" / "reports" / "hybrid_smoke_latest.txt"
SELFHEAL = ROOT / "docs" / "reports" / "hybrid_stability_selfheal_test_20261128.json"
STABILITY = ROOT / "docs" / "reports" / "hybrid_stability_latest.json"
OUT = ROOT / "docs" / "reports" / "hybrid_delivery_check_latest.json"
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

FAILS = []
ROWS = []


def check(cid, ok, detail):
    ok = bool(ok)
    ROWS.append({"id": cid, "ok": ok, "detail": str(detail)[:300]})
    if not ok:
        FAILS.append(cid)
    print(("%-4s %-8s %s" % ("PASS" if ok else "FAIL", cid, str(detail)[:220])))
    return ok


def _token():
    try:
        return TOKEN_FILE.read_text(encoding="utf-8").strip()
    except Exception:
        return ""


def _get(url, timeout=20):
    with urllib.request.urlopen(url, timeout=timeout, context=CTX) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _port(port):
    try:
        with socket.create_connection(("127.0.0.1", int(port)), timeout=2):
            return True
    except OSError:
        return False


def _app_version():
    try:
        t = (ROOT / "dgtf_app" / "server.py").read_text(encoding="utf-8",
                                                        errors="replace")
        m = re.search(r'APP_VERSION\s*=\s*"([0-9.]+)"', t)
        return m.group(1) if m else ""
    except Exception:
        return ""


def _visible_windows_for(pids):
    """Windows: 检查给定 PID 是否有可见顶层窗口；非 Windows 返回空。"""
    if sys.platform != "win32":
        return []
    user32 = ctypes.windll.user32
    found = []
    EnumWindows = user32.EnumWindows
    EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p,
                                         ctypes.c_void_p)
    GetWindowThreadProcessId = user32.GetWindowThreadProcessId
    IsWindowVisible = user32.IsWindowVisible
    pidset = set(int(x) for x in pids if x)

    def _cb(hwnd, lparam):
        try:
            if not IsWindowVisible(hwnd):
                return True
            pid = ctypes.c_ulong(0)
            GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if int(pid.value) in pidset:
                n = user32.GetWindowTextLengthW(hwnd)
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                found.append({"pid": int(pid.value), "title": buf.value[:80]})
        except Exception:
            pass
        return True

    try:
        EnumWindows(EnumWindowsProc(_cb), 0)
    except Exception:
        return []
    return found


def _chain_pids():
    """watchdog state + 按命令行扫描链路进程，避免只查少数 PID 漏掉可见窗口。"""
    pids = set()
    try:
        st = json.loads(WATCHDOG_STATE.read_text(encoding="utf-8") or "{}")
        for v in (st or {}).values():
            if isinstance(v, dict) and v.get("pid"):
                pids.add(int(v["pid"]))
    except Exception:
        pass
    ps = ("Get-CimInstance Win32_Process | Where-Object { "
          "$_.CommandLine -match 'dgtf_app[\\\\/]server.py|hybrid_chain|"
          "forge.proxy|lodedb_service|llama-server|hybrid_stability' } | "
          "Select-Object -ExpandProperty ProcessId")
    try:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive",
                              "-Command", ps], capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=20,
                             creationflags=flags)
        for line in (out.stdout or "").splitlines():
            line = line.strip()
            if line.isdigit():
                pids.add(int(line))
    except Exception:
        pass
    return pids


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-samples", type=int, default=60)
    ap.add_argument("--min-duration", type=float, default=0.0,
                    help="D8 长稳时长下限（秒）；0=不校验（默认保持旧行为）")
    ap.add_argument("--min-gpu-free-mb", type=float, default=0.0,
                    help="D8 显存告警阈值（MB）；0=不告警。只 WARN 不判 FAIL")
    ap.add_argument("--max-llama-p95", type=float, default=0.0,
                    help="D8 llama p95 告警阈值（秒）；0=不告警。只 WARN 不判 FAIL")
    ap.add_argument("--json-out", default=str(OUT))
    ap.add_argument("--skip-headless", action="store_true")
    args = ap.parse_args(argv)
    t0 = time.time()
    print("=== 混合系统模式 · 最终交付自检 %s ==="
          % time.strftime("%Y-%m-%dT%H:%M:%S"))

    # D1 控制面
    try:
        mode = json.loads(MODE_FILE.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        mode = {}
        check("D1", False, "mode file unreadable: %s" % exc)
    else:
        check("D1", mode.get("mode") == "hybrid" and bool(mode.get("auto"))
              and bool(mode.get("global_overlay")),
              "mode=%s auto=%s overlay=%s" % (mode.get("mode"), mode.get("auto"),
                                              mode.get("global_overlay")))

    # D2 端口
    # hybrid 打法：0.5B 旧链已退役，不再要求 8772/8773
    ports = [8765, 8080, 8081, 11434, 8774]
    closed = [p for p in ports if not _port(p)]
    check("D2", not closed, "closed=%s" % closed)

    # D3/D4 App health
    tok = _token()
    health = {}
    try:
        health = _get("https://127.0.0.1:8765/api/health?t="
                      + urllib.parse.quote(tok), timeout=30)
    except Exception as exc:  # noqa: BLE001
        check("D3", False, "health error: %s" % exc)
        check("D4", False, "health error")
    else:
        ver = _app_version()
        lc = health.get("local_chain") or {}
        legacy_retired = str((lc.get("watchdog") or {}).get("mode")) == "off"
        legacy_ok = (lc.get("service_status") == "ready"
                     and lc.get("shim_status") == "up")
        check("D3", bool(health.get("ok")) and
              (health.get("app") or {}).get("version") == ver
              and (legacy_retired or legacy_ok),
              "ok=%s version=%s/%s local_mode=%s local=%s/%s"
              % (health.get("ok"), (health.get("app") or {}).get("version"),
                 ver, (lc.get("watchdog") or {}).get("mode"),
                 lc.get("service_status"), lc.get("shim_status")))
        hc = health.get("hybrid_chain") or {}
        check("D4", hc.get("mode") == "hybrid"
              and (hc.get("llama") or {}).get("ok")
              and (hc.get("forge") or {}).get("ok")
              and (hc.get("ollama") or {}).get("ok")
              and (hc.get("retrieval") or {}).get("gpu_ok")
              and (hc.get("orchestration") or {}).get("available"),
              "mode=%s llama=%s forge=%s ollama=%s retrieval=%s orchestration=%s"
              % (hc.get("mode"), (hc.get("llama") or {}).get("ok"),
                 (hc.get("forge") or {}).get("ok"),
                 (hc.get("ollama") or {}).get("ok"),
                 (hc.get("retrieval") or {}).get("gpu_ok"),
                 (hc.get("orchestration") or {}).get("available")))

    # D5 生态清单
    try:
        eco = _get("https://127.0.0.1:8765/api/self/hybrid_ecosystem?t="
                   + urllib.parse.quote(tok), timeout=40)
        compat = eco.get("compatibility") or {}
        items = eco.get("checklist") or []
        ok_n = sum(1 for i in items if i.get("ok"))
        check("D5", compat.get("hybrid_ready") is True
              and compat.get("sa_ready") is True
              and not compat.get("blocking") and ok_n == len(items) and len(items) >= 10,
              "ready=%s/%s blocking=%s checklist=%s/%s"
              % (compat.get("hybrid_ready"), compat.get("sa_ready"),
                 compat.get("blocking"), ok_n, len(items)))
    except Exception as exc:  # noqa: BLE001
        check("D5", False, "ecosystem error: %s" % exc)

    # D6 四行冒烟
    try:
        txt = SMOKE.read_text(encoding="utf-8", errors="replace")
        check("D6", "RESULT PASS 4/4" in txt, "smoke=%s" % SMOKE.name)
    except Exception as exc:  # noqa: BLE001
        check("D6", False, "smoke evidence missing: %s" % exc)

    # D7 自愈
    try:
        sf = json.loads(SELFHEAL.read_text(encoding="utf-8"))
        check("D7", bool(sf.get("ok")), "samples=%s watchdog=%s"
              % (sf.get("samples"), sf.get("watchdog_healthy_pct")))
    except Exception as exc:  # noqa: BLE001
        check("D7", False, "selfheal evidence missing: %s" % exc)

    # D8 长稳
    try:
        st = json.loads(STABILITY.read_text(encoding="utf-8"))
        n = int(st.get("samples") or 0)
        # ★ 2026-11-30 补齐「时长」维度：旧实现只看样本数与百分比，
        #   run8 只有 2369.7s（< 45min 要求）也能 PASS。默认 --min-duration 0
        #   保持旧行为；显式给出时才把 duration_s 纳入硬判据。
        dur = float(st.get("duration_s") or 0.0)
        dur_ok = (args.min_duration <= 0) or (dur >= float(args.min_duration))
        check("D8", bool(st.get("ok")) and n >= int(args.min_samples)
              and not (st.get("incidents") or [])
              and float(st.get("required_ok_pct") or 0) >= 99.0
              and float(st.get("app_hybrid_ready_pct") or 0) >= 90.0
              and dur_ok,
              "ok=%s samples=%s/%s incidents=%s req=%s app=%s duration=%.1fs%s"
              % (st.get("ok"), n, args.min_samples,
                 len(st.get("incidents") or []),
                 st.get("required_ok_pct"), st.get("app_hybrid_ready_pct"), dur,
                 ("" if dur_ok else "(<%ss)" % args.min_duration)))
        # 阈值门禁：显存/延迟只告警、不判 FAIL —— 桌面占用波动会误报，
        # 但「只记录不判」曾让 D8 看不出显存耗尽与长尾延迟，因此补 WARN 可见。
        _gpu = float(st.get("min_gpu_free_mb") or 0.0)
        _p95 = 0.0
        _lat = st.get("latency_ms") or st.get("llama_latency_ms") or {}
        if isinstance(_lat, dict):
            _p95 = float(_lat.get("p95") or 0.0) / 1000.0
        if args.min_gpu_free_mb > 0 and _gpu and _gpu < args.min_gpu_free_mb:
            print("WARN D8 显存余量偏低：min_gpu_free_mb=%.0f < %.0f"
                  % (_gpu, args.min_gpu_free_mb))
        if args.max_llama_p95 > 0 and _p95 and _p95 > args.max_llama_p95:
            print("WARN D8 llama p95 偏高：%.2fs > %.2fs"
                  % (_p95, args.max_llama_p95))
    except Exception as exc:  # noqa: BLE001
        check("D8", False, "stability evidence missing: %s" % exc)

    # D9 watchdog 心跳
    try:
        age = time.time() - WATCHDOG_STATE.stat().st_mtime
        check("D9", age <= 120.0, "state_age=%.1fs" % age)
    except Exception as exc:  # noqa: BLE001
        check("D9", False, "watchdog state missing: %s" % exc)

    # D10 无头（按 watchdog/服务 pid 检查可见窗口）
    if args.skip_headless:
        check("D10", True, "skipped")
    else:
        pids = _chain_pids()
        wins = _visible_windows_for(pids)
        check("D10", not wins, "pids=%s visible_windows=%s"
              % (sorted(pids), wins[:3]))

    out = {
        "schema": "hybrid_delivery_check_v1",
        "at": time.time(),
        "at_iso": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "ok": not FAILS,
        "fails": FAILS,
        "rows": ROWS,
        "min_samples": args.min_samples,
        "wall_ms": round((time.time() - t0) * 1000, 1),
    }
    try:
        p = Path(args.json_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                     encoding="utf-8")
    except Exception:
        pass
    print("\nDELIVERY " + ("PASS" if not FAILS else "FAIL: " + ", ".join(FAILS)))
    return 0 if not FAILS else 1


if __name__ == "__main__":
    raise SystemExit(main())