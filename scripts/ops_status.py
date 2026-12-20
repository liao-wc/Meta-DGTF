# -*- coding: utf-8 -*-
"""App 运行状态一键巡检（只读）：把 OPERATIONS_RUNBOOK §6 的清单变成一条命令。

    python scripts/ops_status.py            # 人读
    python scripts/ops_status.py --json     # 机读

退出码：0 = 全部 PASS（允许 WARN）；1 = 有 FAIL。
本脚本只读：不改 App、不写证据、不重启任何东西；所有子进程都加 CREATE_NO_WINDOW
（与项目「命令无头」约定一致）。
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import shutil
import socket
import ssl
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN_FILE = ROOT / "dgtf_memory" / ".access_token"
GUARD = ROOT / "dgtf_memory" / "autonomy" / "guard.json"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

PORTS = {
    8765: "App 工作台",
    8771: "RAG embedding",
    8774: "lodedb 检索",
    8788: "TSA LAN",
    8081: "forge.proxy",
    11434: "ollama",
}


def _llm_backend_port():
    """★ 2026-12-13：LLM 后端端口从 dgtf_config.yaml 的 api.base_url 读，
    不再硬编码 8080。

    原 PORTS 写死 8080:llama-server，但 base_url 是**配置项**（可指向 8773 的
    0.5B 链路、或换成别的本地端口）。改配置后巡检仍只盯 8080 ⇒ 假红
    「未监听」，而真正在用的端口没人看。这属于「锚不钉会变的东西」。
    返回 (port, label) 或 None（非回环地址/读不到时不检查）。
    """
    try:
        import urllib.parse as _up
        import yaml as _yaml
        cfg = ROOT / "dgtf_config.yaml"
        if not cfg.is_file():
            return None
        d = _yaml.safe_load(cfg.read_text(encoding="utf-8", errors="replace")) or {}
        base = str(((d.get("api") or {}) if isinstance(d, dict) else {}).get("base_url") or "")
        u = _up.urlparse(base)
        host = (u.hostname or "").lower()
        if host not in ("127.0.0.1", "localhost", "::1"):
            return None  # 云端后端：没有本地端口要探
        port = u.port or (443 if u.scheme == "https" else 80)
        model = str(((d.get("api") or {})).get("default_model") or "")
        return int(port), ("LLM 后端(%s)" % (model or "config"))
    except Exception:  # noqa: BLE001
        return None


CHAIN_PORTS = {8772: "本地推理", 8773: "OpenAI 适配"}


def _dsh_gui_port() -> int:
    """DSH Web GUI 端口是每次启动动态分配的：优先读 DSH_WEB_URL，其次读 App
    持久化的 dgtf_memory/dsh_web_url.txt（App 探测到新端口会写这里），
    都没有才回落老的 63262。"""
    url = (os.environ.get("DSH_WEB_URL") or "").strip()
    if not url:
        try:
            _p = ROOT / "dgtf_memory" / "dsh_web_url.txt"
            if _p.is_file():
                url = _p.read_text(encoding="utf-8", errors="replace").strip()
        except Exception:
            url = ""
    m = re.search(r":(\d{2,5})/?$", url)
    return int(m.group(1)) if m else 63262
TASKS = ("DGTF-BrowserE2E", "DGTF_CleanC_Temp", "DGTF-CleanOrphans",
         "DGTF-EmGC", "DGTF-CleanEditBaks",
         # ★ 2026-12-13 补：原清单漏了这一个（2026-11-30 一次性硬重启脚本被误注册、
         #   带控制台、0xC000013A）。2026-12-16 已重写为带证据门槛的守卫脚本并重新
         #   安装：每 60 分钟只探测，确认 DSH 宿主卡死才硬重启（30 分钟冷却）。
         #   保留在清单中是为了继续可见其 Last Result。
         "DGTF_DSH_HardRestart")
PROCS = {
    "app_server": r"dgtf_app[\\/]server\.py",
    "app_supervisor": r"app_service_supervisor\.py",
    "agent_daemon": r"agent_daemon\.py",
    "autonomy_guard": r"autonomy_daemon\.py",
    # ★ 2026-12-13 补：原清单漏了它。watchdog 挂了不会立刻有症状，
    #   但 8080/8081/8774 会逐渐掉且不再自愈 —— 判据范围不够比没判据更危险。
    "chain_watchdog": r"hybrid_chain_watchdog\.py",
}
# guard 的「已知噪声」：设计内读数或释出流程外部重启导致，只 WARN 不判红。
KNOWN_WARN = {
    "local_chain_degraded", "local_llm_down", "llm_shim_down",
    "app_restart_hot", "headless_automation", "selenium_automation",
    "worker_down", "external_automation_unresolved", "evidence_stale",
    # ★ 2026-12-17：外部自动化动作（含本会话的发版/验收操作）在 ecosystem.py
    #   已是 exempt；app_flapping 也有独立「重启频率」判据，别在这里重复报未归类。
    "external_automation_action", "app_flapping",
}

rows = []

#: App 是否未启动（check_health 落定）。为 True 时，配套端口/进程缺失属预期。
APP_NOT_RUNNING = False
HEALTH_WARNINGS = []


def add(name, status, detail=""):
    rows.append({"name": name, "status": status, "detail": str(detail)[:400]})


def _token() -> str:
    try:
        return TOKEN_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def check_health() -> dict:
    tok = _token()
    if not tok:
        add("App /api/health", "FAIL", "缺少 dgtf_memory/.access_token")
        return {}
    try:
        with urllib.request.urlopen(
                "https://127.0.0.1:8765/api/health?t=" + tok, timeout=20,
                context=ssl._create_unverified_context()) as r:
            d = json.loads(r.read().decode("utf-8", "replace"))
    except Exception as exc:  # noqa: BLE001
        # ★ 2026-12-13：「App 没开」是**合法状态**（用户按需起、用完就停），
        #   不是故障。判 FAIL 会让人（和 AI）误以为要去修 —— 实测因此误判过
        #   一次「服务全挂=运维缺口」。这里降为 WARN 并明确说清。
        #   但若 App 端口在听却连不通，那才是真故障，仍 FAIL。
        _port_up = False
        try:
            with socket.create_connection(("127.0.0.1", 8765), timeout=2):
                _port_up = True
        except OSError:
            _port_up = False
        global APP_NOT_RUNNING
        APP_NOT_RUNNING = not _port_up
        if APP_NOT_RUNNING:
            add("App /api/health", "WARN",
                "App 未启动（端口 8765 空闲）。按需手动起："
                "scripts\\start_app.ps1；不用时应保持停着")
        else:
            add("App /api/health", "FAIL",
                "端口在听但 health 失败：%s: %s"
                % (type(exc).__name__, exc))
        return {}
    ok = d.get("ok") is True
    ver = (d.get("app") or {}).get("version")
    warn = d.get("warnings") or []
    global HEALTH_WARNINGS
    HEALTH_WARNINGS = list(warn)
    add("App /api/health", "PASS" if ok else "FAIL",
        "ok=%s ver=%s warnings=%s" % (ok, ver, warn))
    return d


def check_ports():
    bad = []
    ports = dict(PORTS)
    # LLM 后端端口按配置走（不钉 8080）
    _llm = _llm_backend_port()
    if _llm is not None:
        ports[_llm[0]] = _llm[1]
    else:
        # 读不到配置或云端后端时，仍探一下 8080（默认档），但不作为硬要求
        ports[8080] = "llama-server(默认档)"
    # ★ 2026-12-20：DSH GUI 是「App 内实际用到时按需拉起」的可选依赖
    #   （见 App 启动日志「DSH 端口守护：关闭」）。它未运行不应把整体巡检判 FAIL，
    #   单列为可选端口 WARN；其余端口仍硬要求。
    _dsh_port = _dsh_gui_port()
    opt_bad = []
    for port, label in ports.items():
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=2):
                pass
        except OSError:
            bad.append("%s:%s" % (port, label))
    try:
        with socket.create_connection(("127.0.0.1", _dsh_port), timeout=2):
            pass
    except OSError:
        opt_bad.append("%s:DSH GUI(按需)" % _dsh_port)
    # ★ App 未启动时，配套服务不在是预期，不判红（见 check_health 的说明）。
    if bad and APP_NOT_RUNNING:
        add("端口监听", "WARN",
            "App 未启动，未监听（预期）: " + ", ".join(bad))
        return
    if bad:
        add("端口监听", "FAIL",
            "未监听: " + ", ".join(bad)
            + (("；可选未运行: " + ", ".join(opt_bad)) if opt_bad else ""))
    elif opt_bad:
        add("端口监听", "WARN", "核心端口在线；可选未运行: " + ", ".join(opt_bad))
    else:
        add("端口监听", "PASS", "全部在线")


def check_procs():
    if os.name != "nt":
        add("核心进程", "WARN", "非 Windows，跳过")
        return
    pattern = "|".join(PROCS.values())
    ps = ("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match '%s' } | "
          "ForEach-Object { $_.CommandLine }" % pattern)
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=30, creationflags=NO_WINDOW).stdout
    except Exception as exc:  # noqa: BLE001
        add("核心进程", "FAIL", "%s: %s" % (type(exc).__name__, exc))
        return
    got = {k: bool([ln for ln in out.splitlines() if re.search(pat, ln, re.I)])
           for k, pat in PROCS.items()}
    missing = [k for k, v in got.items() if not v]
    if missing and APP_NOT_RUNNING:
        add("核心进程", "WARN",
            "App 未启动，以下进程不在（预期）: " + ", ".join(missing))
        return
    add("核心进程", "PASS" if not missing else "FAIL",
        ("全部在跑" if not missing else "缺失: " + ", ".join(missing)))


def check_tasks():
    if os.name != "nt":
        add("计划任务", "WARN", "非 Windows，跳过")
        return
    # 不用 schtasks 文本输出：它的键名会随语言/管道变化（实测管道下是中文键、
    # GBK 编码），改用 ScheduledTasks 模块拿对象再转 JSON，与语言无关。
    # ★ 用 [long] 不是 [int]：失败的 HRESULT（如 0xC000013A=3221225786）
    #   超出 int32 范围，[int] 转换会抛错、该任务整个进不了 $o，于是被误判成
    #   「任务不存在」而静默丢掉 —— 实测漏掉 DGTF_DSH_HardRestart 的执行失败。
    ps = ("$o=@(); foreach($n in @('" + "','".join(TASKS) + "')){ "
          "$i=Get-ScheduledTaskInfo -TaskName $n -ErrorAction SilentlyContinue; "
          "if($i){ $o += [pscustomobject]@{ name=$n; last=[long]$i.LastTaskResult } } }; "
          "$o | ConvertTo-Json -Compress")
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=30, creationflags=NO_WINDOW).stdout.strip()
        data = json.loads(out) if out else []
        if isinstance(data, dict):
            data = [data]
    except Exception as exc:  # noqa: BLE001
        add("计划任务", "FAIL", "%s: %s" % (type(exc).__name__, exc))
        return
    got = {str(x.get("name")): int(x.get("last") or 0) for x in data}
    absent, bad, warns = [], [], []
    for name in TASKS:
        if name not in got:
            # ★ 2026-12-13：「任务不存在」= 自启/维护任务未安装，是**可选部署**
            #   （用户选择按需手动起，见 OPERATIONS_RUNBOOK §4）。不判红。
            absent.append(name)
            continue
        rc = got[name]
        if rc == 0:
            continue
        if rc == 267009:          # 0x41301 正在运行
            warns.append(name + "(正在运行)")
        elif rc == 0xFFFD0000:
            # ★ 2026-12-13：这个码不是标准退出码，实测 DGTF-BrowserE2E /
            #   DGTF-CleanOrphans 长期是这个值，且对应任务「依赖未就绪就起不来」
            #   （BrowserE2E 日志停在 12-06，之后每天 9:00 无任何输出）。
            #   含义不确定，不判红；但要显式说出来，不能当 0。
            warns.append("%s(rc=0xFFFD0000 任务未正常完成，需人工确认)" % name)
        else:
            # 任务**装了但跑失败**才是真问题。
            bad.append("%s(rc=%s/0x%X)" % (name, rc, rc & 0xFFFFFFFF))
    # ★ bad 与 absent 可能同时存在：不能因为 bad 非空就把 absent 吞掉
    #   （原实现只打 bad，会掩盖「还有任务没装」这层信息）。
    parts = []
    if bad:
        parts.append("执行失败: " + ", ".join(bad))
    if absent:
        parts.append("未安装（按需模式，可选）: " + ", ".join(absent))
    if warns:
        parts.append(", ".join(warns))
    if bad:
        status = "FAIL"
    elif absent or warns:
        status = "WARN"
    else:
        status = "PASS"
    add("计划任务", status, "; ".join(parts) or "全部任务 Last Result=0")


def check_startup():
    if os.name != "nt":
        add("登录启动项", "WARN", "非 Windows，跳过")
        return
    folder = Path(os.path.expandvars(
        r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"))
    need = ["DGTF-后台守护.vbs", "Meta-DGTF-后台服务.lnk"]
    missing = [n for n in need if not (folder / n).is_file()]
    # ★ 2026-12-13：登录自启**未安装是用户的有意选择**（不用时不起进程，
    #   见 OPERATIONS_RUNBOOK §4）。文案说清「重启后需手动起」，但不判红，
    #   否则会让人/AI 误以为要去补装自启 —— 实测因此误判过。
    add("登录启动项", "WARN" if missing else "PASS",
        ("未安装（有意选择，按需手动起）：" + ", ".join(missing)
         + "；重启后需手动 scripts\\start_app.ps1")
        if missing else "齐全")


def check_disk():
    bad = []
    for drive, floor in (("C:\\", 5.0), ("D:\\", 5.0)):
        try:
            free = shutil.disk_usage(drive).free / 1073741824
        except OSError as exc:
            bad.append("%s(%s)" % (drive, exc))
            continue
        if free < floor:
            bad.append("%s 仅剩 %.1fGB" % (drive, free))
    add("磁盘余量", "PASS" if not bad else "FAIL",
        "C/D 均 >5GB" if not bad else "; ".join(bad))


def check_git():
    locks = [p for p in (ROOT / ".git" / "index.lock",
                         ROOT / "dgtf_memory" / ".fast_gate.lock") if p.exists()]
    if os.name == "nt" and (ROOT / ".git").is_dir():
        try:
            head = subprocess.run(
                ["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"],
                capture_output=True, text=True, encoding="utf-8",
                errors="replace", timeout=20, creationflags=NO_WINDOW
            ).stdout.strip()
        except Exception:  # noqa: BLE001
            head = ""
        add("git 状态", "WARN" if locks else "PASS",
            ("HEAD=%s；存在锁: %s" % (head, ", ".join(p.name for p in locks)))
            if locks else ("HEAD=" + (head or "?")))


def check_guard():
    try:
        d = json.loads(GUARD.read_text(encoding="utf-8"))
    except OSError:
        add("guard 异常", "WARN", "guard.json 不存在（App 未装/未跑）")
        return
    anomalies = [a for a in (d.get("project_anomalies") or [])]
    unknown = sorted({a for a in anomalies if a not in KNOWN_WARN})
    # ★ 2026-12-21：app_health_degraded 若仅由 dsh_web 告警派生（DSH 按需未运行），
    #   与「DSH GUI 可选端口」同口径，不再报未归类；其它健康告警仍照常暴露。
    if unknown == ["app_health_degraded"] and set(HEALTH_WARNINGS or []) <= {"dsh_web"}:
        add("guard 异常", "WARN",
            "仅已知噪声: app_health_degraded(dsh_web 按需未运行)")
        return
    if unknown:
        add("guard 异常", "WARN", "未归类: " + ", ".join(unknown))
    elif anomalies:
        add("guard 异常", "WARN", "仅已知噪声: " + ", ".join(sorted(set(anomalies))))
    else:
        add("guard 异常", "PASS", "无异常")


def check_config():
    """配置可解析：dgtf_config.yaml 坏了 App 会静默退回默认值，没人会发现。"""
    try:
        import yaml
        doc = yaml.safe_load((ROOT / "dgtf_config.yaml").read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        add("配置", "FAIL", "dgtf_config.yaml 解析失败: %s: %s"
            % (type(exc).__name__, exc))
        return
    if not isinstance(doc, dict) or not doc:
        add("配置", "FAIL", "dgtf_config.yaml 不是有效字典")
        return
    detail = "dgtf_config.yaml %d 键" % len(doc)
    user = ROOT / "dgtf_config.user.yaml"
    if user.is_file():
        try:
            ud = yaml.safe_load(user.read_text(encoding="utf-8"))
            detail += "；user 覆盖 %d 键" % (len(ud) if isinstance(ud, dict) else 0)
        except Exception as exc:  # noqa: BLE001
            add("配置", "WARN", "user 覆盖解析失败: %s: %s"
                % (type(exc).__name__, exc))
            return
    add("配置", "PASS", detail)


def check_tls():
    """App 的 HTTPS 是本地自签名证书：到期浏览器会报警、自动化会 401/拒连。"""
    p = ROOT / "dgtf_memory" / "tls" / "server-chain.pem"
    try:
        from cryptography import x509
        cert = x509.load_pem_x509_certificate(p.read_bytes())
        not_after = cert.not_valid_after_utc
        now = datetime.datetime.now(datetime.timezone.utc)
        days = (not_after - now).total_seconds() / 86400.0
    except Exception as exc:  # noqa: BLE001
        add("HTTPS 证书", "WARN", "读取失败: %s: %s" % (type(exc).__name__, exc))
        return
    status = "FAIL" if days < 7 else ("WARN" if days < 30 else "PASS")
    add("HTTPS 证书", status,
        "到期 %s（剩 %.0f 天）" % (not_after.date().isoformat(), days))


def check_restarts():
    """重启频率：释出流程会主动重启 App 换代码，但 1h 超过 10 次属 flapping，
    运维要看见（>30 次判红）。每次重启还会轮换访问口令，旧页面会 401。"""
    try:
        d = json.loads(GUARD.read_text(encoding="utf-8"))
    except OSError:
        add("重启频率", "WARN", "无 guard 数据")
        return
    try:
        changes = int(d.get("app_pid_changes_1h") or 0)
        outages = int(d.get("app_outages_1h") or 0)
    except (TypeError, ValueError):
        add("重启频率", "WARN", "guard 字段异常")
        return
    if changes > 30:
        st = "FAIL"
    elif changes > 10:
        st = "WARN"
    else:
        st = "PASS"
    add("重启频率", st, "近 1h：%d 次重启 / %d 次中断" % (changes, outages))


def check_secrets():
    """深度：仓库跟踪文件里不应有密钥（scripts/secret_scan.py）。"""
    try:
        p = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "secret_scan.py")],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=300, creationflags=NO_WINDOW)
    except Exception as exc:  # noqa: BLE001
        add("密钥扫描", "WARN", "%s: %s" % (type(exc).__name__, exc))
        return
    out = ((p.stdout or "") + (p.stderr or "")).strip()
    hit = "tracked_secret_hits=0" in out
    add("密钥扫描", "PASS" if (p.returncode == 0 and hit) else "FAIL",
        "tracked_secret_hits=0" if hit else out[-200:])


def check_git_fsck():
    """深度：git 对象完整性（悬空对象正常，missing/broken 才是问题）。"""
    try:
        p = subprocess.run(
            ["git", "-C", str(ROOT), "fsck", "--connectivity-only", "--no-progress"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=300, creationflags=NO_WINDOW)
    except Exception as exc:  # noqa: BLE001
        add("git 完整性", "WARN", "%s: %s" % (type(exc).__name__, exc))
        return
    out = (p.stdout or "") + (p.stderr or "")
    bad = [ln for ln in out.splitlines() if re.search(r"missing|broken", ln, re.I)]
    dangling = len([ln for ln in out.splitlines()
                    if "dangling" in ln.lower() or "悬空" in ln])
    add("git 完整性", "FAIL" if bad else "PASS",
        ("missing/broken=%d" % len(bad)) if bad
        else ("无缺失对象（悬空 %d 条属正常）" % dangling))


def check_data_integrity():
    """深度：运行时 JSON/JSONL 可解析（崩溃后的半行写入会被这里发现）。"""
    skip = {"edit_backups", "repair_mirror_250.git",
            "security_sanitized_checkout",
            "git_backup_pre_repair_20261116_0820", "browser_profile"}
    mem = ROOT / "dgtf_memory"
    checked, bad = 0, []
    for dirpath, dirnames, filenames in os.walk(mem):
        dirnames[:] = [d for d in dirnames if d not in skip]
        for fn in filenames:
            p = Path(dirpath) / fn
            if p.suffix.lower() not in (".json", ".jsonl", ".ndjson"):
                continue
            try:
                if p.stat().st_size > 120 * 1024 * 1024:
                    continue
                checked += 1
                txt = p.read_text(encoding="utf-8", errors="replace")
                if p.suffix.lower() == ".json":
                    json.loads(txt)
                else:
                    for ln in txt.splitlines():
                        if ln.strip():
                            json.loads(ln)
            except Exception as exc:  # noqa: BLE001
                bad.append("%s(%s)" % (p.name, type(exc).__name__))
        if checked >= 1500:
            break
    add("运行时数据完整性", "WARN" if bad else "PASS",
        ("扫描 %d 个文件，坏 %d 个: %s" % (checked, len(bad),
                                          ", ".join(bad[:5]))) if bad
        else ("扫描 %d 个 JSON/JSONL，全部可解析" % checked))


def check_evidence_freshness():
    """★ 2026-12-13：证据新鲜度（只 WARN，不判红）。

    背景：`docs/acceptance_latest.json` 曾 9 天未更新，而 README 的数字就引自
    它 —— 记忆里「证据层会让门禁恒绿」的典型形态：门禁读存量证据，证据不刷新，
    被测物再坏也能显示绿。
    不判红的原因：`final_acceptance --with-service` 要 30 分钟且依赖本地服务，
    用户是「按需起、用完就停」，长期不跑是合理选择。但**陈旧必须可见**。
    """
    import time as _t
    limits = {
        "docs/fast_gate_latest.json": 24.0,
        "docs/fidelity_gate_latest.json": 72.0,
        "docs/app_selftest_latest.json": 72.0,
        "docs/v2_tests_latest.json": 72.0,
        "docs/acceptance_latest.json": 168.0,  # 7 天：长跑，给足窗口
    }
    stale, missing = [], []
    for rel, limit_h in limits.items():
        p = ROOT / rel
        if not p.is_file():
            missing.append(rel.split("/")[-1])
            continue
        age_h = (_t.time() - p.stat().st_mtime) / 3600.0
        if age_h > limit_h:
            stale.append("%s(%.0fh>%.0fh)" % (rel.split("/")[-1], age_h, limit_h))
    if missing:
        add("证据新鲜度", "WARN", "缺失: " + ", ".join(missing))
    elif stale:
        add("证据新鲜度", "WARN", "陈旧: " + ", ".join(stale)
            + "；README 数字可能已与实测脱节，重跑对应判据刷新")
    else:
        add("证据新鲜度", "PASS", "五项关键证据均在窗口内")


CHECKS = (
    ("App /api/health", check_health),
    ("端口监听", check_ports),
    ("核心进程", check_procs),
    ("计划任务", check_tasks),
    ("登录启动项", check_startup),
    ("磁盘余量", check_disk),
    ("git 状态", check_git),
    ("配置", check_config),
    ("HTTPS 证书", check_tls),
    ("guard 异常", check_guard),
    ("重启频率", check_restarts),
    ("证据新鲜度", check_evidence_freshness),
)

# 深度检查（--deep）：慢但更彻底，适合每周/发布前。
DEEP_CHECKS = (
    ("密钥扫描", check_secrets),
    ("git 完整性", check_git_fsck),
    ("运行时数据完整性", check_data_integrity),
)


def _latest():
    """同名检查只保留最后一次结果（重试后覆盖）。"""
    seen, order = {}, []
    for r in rows:
        if r["name"] not in seen:
            order.append(r["name"])
        seen[r["name"]] = r
    return [seen[n] for n in order]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--deep", action="store_true",
                    help="附加深度检查：密钥扫描 / git 完整性 / 运行时数据完整性（约 1-2 分钟）")
    ap.add_argument("--retries", type=int, default=1,
                    help="FAIL 项在 3s 后重测的次数（默认 1，避开重启/换版的瞬时态）")
    a = ap.parse_args()
    t0 = time.time()
    checks = list(CHECKS) + (list(DEEP_CHECKS) if a.deep else [])
    for _, fn in checks:
        fn()
    final = _latest()
    retried = 0
    # ★ 释出流程频繁重启 App：单次探测可能正好撞上 5s 重启窗口。FAIL 项隔 3s 重测一次，
    #   避免把「换版瞬时」报成故障；重测后仍 FAIL 才真判红。
    while a.retries > 0 and any(r["status"] == "FAIL" for r in final) and retried < a.retries:
        retried += 1
        time.sleep(3)
        bad_names = {r["name"] for r in final if r["status"] == "FAIL"}
        for name, fn in checks:
            if name in bad_names:
                fn()
        final = _latest()
    fails = [r for r in final if r["status"] == "FAIL"]
    warns = [r for r in final if r["status"] == "WARN"]
    if a.json:
        print(json.dumps({"ok": not fails, "ts": time.time(),
                          "elapsed_s": round(time.time() - t0, 1),
                          "retried": retried, "rows": final},
                         ensure_ascii=False, indent=1))
    else:
        for r in final:
            print("%-4s %-16s %s" % (r["status"], r["name"], r["detail"]))
        print("\n%d 项：PASS=%d WARN=%d FAIL=%d（%.1fs%s）" % (
            len(final), len(final) - len(warns) - len(fails), len(warns),
            len(fails), time.time() - t0,
            ("，重测 %d 次" % retried) if retried else ""))
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
