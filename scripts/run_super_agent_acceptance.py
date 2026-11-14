# -*- coding: utf-8 -*-
"""统一 Super Agent 实机验收套件：顺序运行关键端到端检查并汇总结果。"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "super_agent_acceptance_latest.json"

_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))
import _acceptance_gate as _gate  # noqa: E402

API_SUITES = [
    ("local_sa_e2e", ["scripts/local_sa_e2e_check.py"], 300),
    ("batch_stress", ["scripts/super_agent_batch_check.py"], 480),
    ("v2_chain", ["scripts/super_agent_v2_check.py"], 180),
    ("v2_auto_route", ["scripts/super_agent_v2_auto_check.py"], 300),
    ("unified_route", ["scripts/super_agent_route_check.py"], 120),
    ("timeline_aggregation", ["scripts/super_agent_timeline_check.py"], 420),
    ("local_priority", ["scripts/super_agent_priority_check.py"], 120),
    # 拆分：核心（无团队）与团队各一段，避免单套件 30+ 分钟被并发重启打断
    ("unified_control_core", ["scripts/super_agent_unified_core_check.py"], 1800),
    ("unified_control_team", ["scripts/super_agent_unified_team_check.py"], 2400),
    ("unified_cancel", ["scripts/super_agent_cancel_check.py"], 120),
    ("unified_retry", ["scripts/super_agent_retry_check.py"], 180),
    ("restart_recovery", ["scripts/super_agent_restart_recovery_check.py"], 180),
    ("goal_control_sync", ["scripts/dsh_goal_control_check.py"], 120),
    ("goal_rearm", ["scripts/dsh_goal_rearm_check.py"], 120),
    ("self_heal", ["scripts/super_agent_self_heal.py"], 120),
    # 通用能力评测（统一 KEY 语义题 + v2 工具链），AGI 定位回归项
    ("general_eval", ["scripts/super_agent_general_eval.py", "--timeout", "90"], 180),
]
UI_SUITES = [
    ("full_audit", ["scripts/app_full_check.py"], 240),
    ("perf_ux", ["scripts/app_performance_ux_check.py"], 180),
]


def _clear_local_jobs():
    """Cancel leftover test jobs between suites so queues/slots do not leak."""
    import ssl as _ssl
    import urllib.request as _url
    ctx = _ssl._create_unverified_context()
    tok = (ROOT / "dgtf_memory" / ".access_token").read_text().strip()
    base = "https://127.0.0.1:8765"
    for _ in range(25):
        try:
            with _url.urlopen(base + "/api/agent/local/jobs?t=" + tok,
                              context=ctx, timeout=10) as r:
                jobs = json.loads(r.read().decode()).get("jobs") or []
        except Exception:
            return
        if not jobs:
            return
        for j in jobs:
            sid = str(j.get("local_session_id") or "")
            if not sid:
                continue
            # 只回收久未收尾的残留任务；并发的其他验收套件刚起的任务不能被误杀。
            age = 0.0
            try:
                with _url.urlopen(
                        base + "/api/agent/local/chat/status?local_session_id="
                        + sid + "&t=" + tok, context=ctx, timeout=10) as _r2:
                    _ent = (json.loads(_r2.read().decode()) or {}).get("entry") or {}
                age = time.time() - float(_ent.get("ts") or 0)
            except Exception:
                age = 0.0
            if age < 240:
                continue
            try:
                req = _url.Request(base + "/api/agent/local/chat/cancel?t=" + tok,
                                   data=json.dumps({"local_session_id": sid}).encode(),
                                   headers={"Content-Type": "application/json"},
                                   method="POST")
                _url.urlopen(req, context=ctx, timeout=20).read()
            except Exception:
                pass
        time.sleep(1.0)


def _wait_health(deadline_s=120):
    """等待 App 恢复健康（重启/自愈窗口内不把套件判失败）。"""
    import ssl as _ssl
    import urllib.request as _url
    ctx = _ssl._create_unverified_context()
    tok = (ROOT / "dgtf_memory" / ".access_token").read_text().strip()
    end = time.time() + max(5, int(deadline_s))
    while time.time() < end:
        try:
            with _url.urlopen("https://127.0.0.1:8765/api/health?t=" + tok,
                              context=ctx, timeout=5) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(2.0)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--with-ui", action="store_true",
                    help="额外运行浏览器 UI 套件（可能占用浏览器/调试端口）")
    ap.add_argument("--only", default="",
                    help="只运行逗号分隔的套件名")
    ap.add_argument("--lock-wait", type=float, default=300.0,
                    help="等待验收单飞锁的秒数（0=立即返回 busy）")
    args = ap.parse_args()
    _lock = _gate.acquire(wait_s=float(args.lock_wait), tag="run_super_agent_acceptance")
    if not _lock.get("ok"):
        _gate.skip_exit("acceptance_busy")
    _gate.acquire_ready_or_exit(180)
    started = time.time()
    suites = list(API_SUITES)
    if args.with_ui:
        suites = list(UI_SUITES) + suites
    if str(args.only or "").strip():
        _wanted = {x.strip() for x in str(args.only).split(",")
                   if x.strip()}
        suites = [s for s in suites if s[0] in _wanted]
        if not suites:
            print("ABORT: --only 未匹配任何套件")
            raise SystemExit(2)
    # 先确认用户正在使用的 App 实例健康；绝不由验收脚本重启/占用 8765。
    try:
        import ssl as _ssl
        import urllib.request as _url
        _ctx = _ssl._create_unverified_context()
        _tok = (ROOT / "dgtf_memory" / ".access_token").read_text().strip()
        with _url.urlopen("https://127.0.0.1:8765/api/health?t=" + _tok,
                          context=_ctx, timeout=8) as _r:
            if _r.status != 200:
                raise RuntimeError("health status " + str(_r.status))
    except Exception as _exc:  # noqa: BLE001
        print("ABORT: App 8765 不可用，未启动/未占用端口：" + str(_exc)[:200])
        raise SystemExit(2)
    rows = []
    for name, cmd, timeout in suites:
        _clear_local_jobs()
        t0 = time.time()
        row = {"name": name, "ok": False, "elapsed_s": 0,
               "returncode": None, "tail": ""}
        attempts = 0
        for _attempt in range(2):
            attempts += 1
            if not _wait_health(90):
                print("[" + name + "] App 未恢复健康，继续尝试下一项", flush=True)
                break
            try:
                _env = dict(os.environ)
                # 子进程统一 UTF-8：避免中文/箭头字符在 GBK 控制台里打印崩掉。
                _env["PYTHONIOENCODING"] = "utf-8"
                _env["PYTHONUTF8"] = "1"
                p = subprocess.run([sys.executable] + cmd, cwd=str(ROOT),
                                   capture_output=True, text=True,
                                   encoding="utf-8", errors="replace",
                                   env=_env, timeout=timeout)
                row["returncode"] = p.returncode
                row["elapsed_s"] = round(time.time() - t0, 1)
                text = (p.stdout or "") + (p.stderr or "")
                row["tail"] = text[-1600:]
                row["ok"] = (p.returncode == 0)
                if row["ok"]:
                    break
                time.sleep(2.0)
            except subprocess.TimeoutExpired as exc:
                row["elapsed_s"] = round(time.time() - t0, 1)
                row["tail"] = "TIMEOUT: " + str(exc)[:300]
                break
            except Exception as exc:  # noqa: BLE001
                row["elapsed_s"] = round(time.time() - t0, 1)
                row["tail"] = "ERROR: " + str(exc)[:300]
                break
        row["attempts"] = attempts
        rows.append(row)
        print("[" + ("PASS" if row["ok"] else "FAIL") + "] " + name
              + " · " + str(row["elapsed_s"]) + "s", flush=True)
        if not row["ok"] and row.get("tail"):
            print(row["tail"][-700:], flush=True)
    result = {
        "ok": all(x["ok"] for x in rows),
        "started": started,
        "elapsed_s": round(time.time() - started, 1),
        "suites": rows,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("ok", "elapsed_s")},
                     ensure_ascii=False))
    print("report=" + str(out))
    _gate.release()
    raise SystemExit(0 if result["ok"] else 1)


if __name__ == "__main__":
    main()
