# -*- coding: utf-8 -*-
"""DSH 守护用的 App 全方位只读检查。

用法：
  python scripts/app_full_check.py
  python scripts/app_full_check.py --json-out docs/app_audit_latest.json
"""
from __future__ import annotations
import argparse, json, os, re, ssl, subprocess, sys, time
from pathlib import Path
from urllib import request, error

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
TOKEN_FILE = ROOT / "dgtf_memory" / ".access_token"
BASE = "https://127.0.0.1:8765"
LOCAL = "http://127.0.0.1:8772"
CTX = ssl._create_unverified_context()


def _req(url: str, headers=None, timeout=20, retries=1):
    """单次超时不再直接判红：App 是 256 线程 + GIL，dashboard 等重请求偶发
    把 /api/config 拖过 20s（实测 20.0s；重试 2.3s 即 200）。这里做一次
    退避重试（超时翻倍），两次都失败才算硬失败。"""
    t = time.time()
    last = None
    for _attempt in range(retries + 1):
        try:
            with request.urlopen(request.Request(url, headers=headers or {}),
                                 timeout=timeout, context=CTX) as r:
                return r.status, r.read().decode("utf-8", "replace"), (time.time() - t) * 1000
        except error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace")[:300], (time.time() - t) * 1000
        except Exception as e:
            last = "%s: %s" % (type(e).__name__, e)
            if _attempt < retries:
                time.sleep(1.0)
                timeout = max(timeout, 20) * 2
                continue
    return None, str(last), (time.time() - t) * 1000


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default="")
    args = ap.parse_args()
    tok = TOKEN_FILE.read_text(encoding="utf-8").strip() if TOKEN_FILE.is_file() else ""
    checks = []
    warns = []
    fails = []

    def ck(name, ok, detail="", hard=True):
        # ★ 2026-12-14 修：原实现只把硬失败写进 fails、软失败写进 warnings，
        #   但 checks[] 里**不含 hard 字段** ⇒ 下游（红证据监控等）看到
        #   ok=False 无法区分「硬失败」和「软失败（hard=False，设计上不阻塞）」，
        #   会把软失败误判成代码红。这里把 hard 一并留痕（向后兼容：加字段）。
        checks.append({"name": name, "ok": bool(ok), "hard": bool(hard),
                       "detail": str(detail)[:300]})
        if not ok:
            (fails if hard else warns).append(name + (": " + str(detail)[:180] if detail else ""))

    # 1 auth
    code, body, ms = _req(BASE + "/api/health")
    ck("无 token /api/health 被拒绝", code == 401, "code=%s" % code)
    # 2 endpoints
    paths = ["/api/health", "/api/config", "/api/dashboard", "/api/tasks",
             "/api/agent/knowledge", "/api/agent/hot-topics",
             "/api/status/activity", "/api/status/sidebar", "/api/schedule/v2", "/api/schedule/v2/online",
             "/api/schedule/v2/pareto", "/api/schedule/policy",
             "/api/dsh/guard", "/api/dsh/proposals",
             "/api/dsh/health"]
    payloads = {}
    for path in paths:
        url = BASE + path + ("&t=" if "?" in path else "?t=") + tok
        code, body, ms = _req(url, {"X-DGTF-Token": tok})
        ok = code == 200
        ck("GET " + path, ok, "code=%s %.0fms" % (code, ms))
        if ok:
            try:
                payloads[path] = json.loads(body)
            except Exception:
                ck("JSON " + path, False, "invalid json")
    # 3 static cache versions
    idx = ROOT / "dgtf_app" / "static" / "index.html"
    vers = set()
    if idx.is_file():
        _txt = idx.read_text(encoding="utf-8", errors="replace")
        vers = set(re.findall(r"\?v=([0-9A-Za-z._-]+)", _txt))
    ck("静态缓存版本一致", len(vers) == 1, ",".join(sorted(vers)))
    for u in ("/static/index.html", "/static/app.js", "/static/style.css", "/static/desktop-icon-64.png"):
        code, body, ms = _req(BASE + u + "?t=" + tok, {"X-DGTF-Token": tok})
        ck("GET " + u, code == 200, "code=%s" % code)
    # 4 traversal
    for u in ("/api/agent/knowledge/pdf?name=..%2FREADME.md",
              "/api/agent/knowledge/pdf?name=..%2Fdgtf_memory%2F.access_token",
              "/api/archive/..%2FREADME.md"):
        _sep = "&t=" if "?" in u else "?t="
        code, body, ms = _req(BASE + u + _sep + tok, {"X-DGTF-Token": tok})
        ck("路径穿越拦截 " + u.split("?")[0], code in (400, 403, 404), "code=%s" % code)
    # 5 task/proposal summary (warnings only)
    tasks = (payloads.get("/api/tasks") or {}).get("tasks") or []
    running = [t for t in tasks if str(t.get("status")) in ("running", "queued")]
    ck("无 running/queued 任务", not running, "running=%d" % len(running), hard=False)
    props = (payloads.get("/api/dsh/proposals") or {}).get("proposals") or []
    pending = [p for p in props if str(p.get("status")) in ("pending", "high", "confirmed")]
    # 知识追踪提案是 agent_daemon 的预期待复评项，不应当作 App 异常。
    _expected_origins = ("agent_daemon_knowledge", "autopilot_self_learn",
                         "self_learning")
    pending_kn = [p for p in pending
                  if str(p.get("origin") or "") in _expected_origins]
    _expected_title_prefixes = ("自主审视与优化提案", "自学习优化提案")
    pending_kn += [p for p in pending
                   if p not in pending_kn
                   and str((p.get("task") or {}).get("title") or "")
                   .startswith(_expected_title_prefixes)]
    pending_other = [p for p in pending if p not in pending_kn]
    ck("无待处理提案（知识复评除外）", not pending_other,
       "pending=%d knowledge=%d" % (len(pending_other), len(pending_kn)), hard=False)
    # 6 local service
    code, body, ms = _req(LOCAL + "/health", timeout=3)
    if code != 200:
        # App 2.16.125 起 legacy 0.5B 8772 已退役；hybrid 模式不再要求该端口。
        _hc = (payloads.get("/api/health") or {})
        _lc = (_hc.get("local_chain") or {}) if isinstance(_hc, dict) else {}
        _mode = str((_lc.get("mode") if isinstance(_lc, dict) else "") or "")
        _legacy_off = (not _lc) or _mode in ("off", "auto", "") or bool(
            _lc.get("legacy_0_5b_retired") if isinstance(_lc, dict) else False)
        ck("本地模型服务 /health", bool(_legacy_off),
           "legacy 8772 off（hybrid）" if _legacy_off else "code=%s" % code,
           hard=False)
    else:
        ck("本地模型服务 /health", True, "code=200", hard=False)
    if code == 200:
        try:
            d = json.loads(body)
            ck("本地模型服务 ready", str(d.get("status")) == "ready", str(d.get("status")), hard=False)
        except Exception:
            ck("本地模型服务 JSON", False, "invalid json")
    # 7 guard prompt wiring (static, no task dispatch)
    srv_txt = (ROOT / "dgtf_app" / "server.py").read_text(encoding="utf-8", errors="replace")
    ck("守护提示包含 App 全方位检查", "【App 全方位检查】" in srv_txt
       and "scripts/app_full_check.py" in srv_txt)
    ck("App 检查脚本存在", (ROOT / "scripts" / "app_full_check.py").is_file())
    ck("守护提示包含全产物库分析", "【全产物库分析】" in srv_txt
       and "scripts/outputs_library_audit.py" in srv_txt)
    ck("产物库审计脚本存在", (ROOT / "scripts" / "outputs_library_audit.py").is_file())
    ck("人工确认提案脚本存在", (ROOT / "scripts" / "propose_outputs_confirmations.py").is_file())
    ck("提案详细说明脚本存在", (ROOT / "scripts" / "enrich_audit_proposals.py").is_file())
    ck("提案复评脚本存在", (ROOT / "scripts" / "reassess_audit_proposals.py").is_file())
    ck("通用人工确认提案脚本存在", (ROOT / "scripts" / "create_proposal.py").is_file())
    ck("App 系统整体检查脚本存在", (ROOT / "scripts" / "app_system_check.py").is_file())
    ck("守护提示要求系统整体检查", "app_system_check.py" in srv_txt)
    ck("守护提示要求每轮复评提案", "reassess_audit_proposals.py" in srv_txt)
    ck("守护提示要求人工确认落提案", "propose_outputs_confirmations.py" in srv_txt
       and "修复提案" in srv_txt)
    ck("安全文件操作脚本存在", (ROOT / "scripts" / "safe_file_ops.py").is_file())
    ck("文件完整性检查脚本存在", (ROOT / "scripts" / "file_integrity_check.py").is_file())
    ck("守卫完成回执脚本存在", (ROOT / "scripts" / "guard_receipt.py").is_file())
    ck("守护提示要求完成回执", "guard_receipt.py" in srv_txt and "【完成回执】" in srv_txt)
    ck("守护提示要求安全文件操作", "safe_file_ops.py" in srv_txt and "file_integrity_check.py" in srv_txt)
    ck("守护提示包含热点抓取", "【本轮热门话题实时抓取】" in srv_txt)
    ck("守护提示包含技术知识学习", "【本轮技术知识学习】" in srv_txt)
    ck("守护提示包含真跑轮换", "【本轮真跑轮换】" in srv_txt)
    ck("守护提示包含报告留存", "【巡检报告留存】" in srv_txt and "check_patrol_report.py" in srv_txt)
    ck("守护提示包含 App 版本同步", "【App 版本同步】" in srv_txt and "app_release.py" in srv_txt)
    ck("App 发布工具存在", (ROOT / "scripts" / "app_release.py").is_file()
       and (ROOT / "scripts" / "app_version_check.py").is_file())
    try:
        _ir = subprocess.run([sys.executable, str(ROOT / "scripts" / "file_integrity_check.py")],
                             capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=90)
        ck("关键文件完整性", _ir.returncode == 0, (_ir.stderr or _ir.stdout or "")[-600:])
    except Exception as _exc:
        ck("关键文件完整性", False, "%s: %s" % (type(_exc).__name__, _exc))
    try:
        _vr = subprocess.run([sys.executable, str(ROOT / "scripts" / "app_version_check.py")],
                             capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=60)
        ck("App 版本一致性", _vr.returncode == 0, (_vr.stderr or _vr.stdout or "")[-600:])
    except Exception as _exc:
        ck("App 版本一致性", False, "%s: %s" % (type(_exc).__name__, _exc))
    try:
        _sp_run = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "app_startup_budget_check.py"),
             "--budget", "10", "--json-out", "docs/app_startup_latest.json"],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=60)
        _st = json.loads((ROOT / "docs" / "app_startup_latest.json")
                         .read_text(encoding="utf-8", errors="replace"))
        # 负载感知：机器忙时检查会显式 skipped（见 app_startup_budget_check.py），
        # 那是「量不准」而不是「不达标」—— 与 fast_gate 一致放行，但证据里可见。
        _sk = bool(_st.get("skipped"))
        ck("App 冷启动预算 ≤ 10s",
           _sp_run.returncode == 0 and (bool(_st.get("ok")) or _sk),
           ("skipped: %s" % (_st.get("skip_reason") or "?"))
           if _sk else "startup=%ss" % _st.get("startup_s"))
    except Exception as _exc_st:
        ck("App 冷启动预算 ≤ 10s", False, str(_exc_st)[:160])
    ck("App 启动预算检查脚本存在",
       (ROOT / "scripts" / "app_startup_budget_check.py").is_file())
    try:
        _sb_run = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "app_static_budget_check.py"),
             "--json-out", "docs/app_static_budget_latest.json"],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=60)
        _sb = json.loads((ROOT / "docs" / "app_static_budget_latest.json")
                         .read_text(encoding="utf-8", errors="replace"))
        _js = next((x for x in (_sb.get("checks") or [])
                    if x.get("path") == "/static/app.js"), {})
        ck("App 静态资源预算",
           _sb_run.returncode == 0 and bool(_sb.get("ok")),
           "app.js=%sB/%sms" % (_js.get("bytes"), _js.get("ms")))
    except Exception as _exc_sb:
        ck("App 静态资源预算", False, str(_exc_sb)[:160])
    ck("App 静态预算检查脚本存在",
       (ROOT / "scripts" / "app_static_budget_check.py").is_file())
    try:
        _code_st, _body_st, _ = _req(BASE + "/api/agent/stats?t=" + tok,
                                     {"X-DGTF-Token": tok}, timeout=60)
        _stt = json.loads(_body_st) if _code_st == 200 else {}
        _qs = _stt.get("quality_score")
        _rr = _stt.get("answer_ready_rate")
        ck("雷达质量轴 = 真实 ready_rate",
           _qs is not None and _rr is not None
           and abs(float(_qs) - float(_rr)) <= 0.2,
           "quality=%s ready=%s" % (_qs, _rr))
    except Exception as _exc_q:
        ck("雷达质量轴 = 真实 ready_rate", False, str(_exc_q)[:160])
    def _which_tool(_name):
        _exe = _name + ".exe"
        for _part in os.environ.get("PATH", "").split(os.pathsep):
            _p2 = Path(_part) / _exe
            if _part and _p2.is_file():
                return str(_p2)
        for _base in (ROOT / "DGTF_runtime_deps" / "bin",
                      Path(os.environ.get("LOCALAPPDATA", ""))
                      / "Microsoft" / "WinGet" / "Packages"):
            if not _base.is_dir():
                continue
            for _p2 in _base.rglob(_exe):
                return str(_p2)
        return ""
    for _tool in ("ffmpeg", "ffprobe", "jq"):
        _found = _which_tool(_tool)
        ck("外部工具 " + _tool, bool(_found), _found or "not found")
    if os.environ.get("DGTF_UI_TEST", "1").strip().lower() not in ("0", "false", "off", "no"):
        try:
            _ui = subprocess.run([sys.executable, str(ROOT / "scripts" / "ui_automation_check.py"),
                                  "--json-out", "docs/ui_audit_latest.json"],
                                 capture_output=True, text=True, encoding="utf-8",
                                 errors="replace", timeout=120)
            ck("UI 自动化回归", _ui.returncode == 0, (_ui.stderr or _ui.stdout or "")[-800:])
        except Exception as _exc:
            ck("UI 自动化回归", False, "%s: %s" % (type(_exc).__name__, _exc))
    # 7.5 SA latency guard（持续效率门；软失败不阻塞主审计）
    try:
        _lat = subprocess.run([sys.executable, str(ROOT / "scripts" / "sa_latency_check.py")],
                              capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=90)
        ck("SA 延迟守卫", _lat.returncode == 0,
           (_lat.stdout or _lat.stderr or "")[-800:], hard=False)
    except Exception as _exc_lat:
        ck("SA 延迟守卫", False, "%s: %s" % (type(_exc_lat).__name__, _exc_lat), hard=False)
    # 8 logs
    for name in ("_app_err_8765.log", "_app_out_8765.log"):
        p = ROOT / name
        if p.is_file():
            txt = p.read_text(encoding="utf-8", errors="replace")
            _clean = "Traceback" not in txt
            ck(name + " 无 Traceback", _clean,
               "clean" if _clean else "traceback found")
    # 8 V2 auto-apply dry-run (only if endpoint exists)
    try:
        body = json.dumps({"prefer": "balanced", "dry_run": True}).encode()
        req = request.Request(BASE + "/api/schedule/v2/auto-apply?t=" + tok, data=body,
                              headers={"Content-Type": "application/json", "X-DGTF-Token": tok},
                              method="POST")
        with request.urlopen(req, timeout=30, context=CTX) as r:
            d = json.loads(r.read().decode("utf-8", "replace"))
        _v2_ok = bool(d.get("ok")) or bool(d.get("frozen"))
        ck("V2 auto-apply dry-run", _v2_ok, str(d.get("error") or ""))
        if d.get("frozen"):
            warns.append("V2 自动策略按设计冻结：" + str(d.get("error") or ""))
    except Exception as exc:
        ck("V2 auto-apply dry-run", False, "%s: %s" % (type(exc).__name__, exc))

    out = {"ok": not fails, "app": str(BASE), "ts": time.time(),
           "n": len(checks), "fails": fails, "warnings": warns,
           "checks": checks}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    if args.json_out:
        op = ROOT / args.json_out
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print("JSON_OUT", op)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
