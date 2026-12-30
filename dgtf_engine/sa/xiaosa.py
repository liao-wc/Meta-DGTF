# -*- coding: utf-8 -*-
"""Functional self-model, continuity journal and honest introspection.

This is not a claim of consciousness. It is a persistent, inspectable model of
the agent's body, capabilities, limits, goals, recent history and uncertainty.
All answers are derived from local state/evidence; unknown is preferred over
confabulation.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import threading
import time
import uuid
from pathlib import Path

from dgtf_engine.sa.file_lock import exclusive

ROOT = Path(__file__).resolve().parents[2]
SELF_DIR = ROOT / "dgtf_memory" / "self"
STATE_PATH = SELF_DIR / "state.json"
JOURNAL_PATH = SELF_DIR / "journal.jsonl"
AUTONOMY_DIR = ROOT / "dgtf_memory" / "autonomy"
_LOCK = threading.RLock()
MAX_JOURNAL = 5000


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _app_version() -> str:
    try:
        txt = (ROOT / "dgtf_app" / "server.py").read_text(
            encoding="utf-8", errors="replace")
        m = re.search(r"APP_VERSION\s*=\s*[\"']([^\"']+)", txt)
        return m.group(1) if m else ""
    except Exception:
        return ""


def _default_state() -> dict:
    return {
        "schema": "meta_dgtf.self.v1",
        "revision": 1,
        "identity": {
            "name": "小SA",
            "display_name": "小SA",
            "version": _app_version(),
            "soul": "mate-dgtf-0-1-ing-v1",
            "creator": "user",
            "body": "Windows computer / local App + DSH + tools",
            "purpose": "在用户授权的本机上执行、验证、学习并受控地改进自己",
        },
        "capabilities": [],
        "limits": [
            {"id": "no_consciousness_claim", "rule": "这是功能性自我模型，不声称主观体验"},
            {"id": "no_destructive_without_approval", "rule": "破坏性操作必须人工批准"},
            {"id": "no_unaudited_selfmod", "rule": "自我修改必须在 worktree 中测试并留痕"},
            {"id": "no_credentials", "rule": "不读取或外传密钥/凭据"},
        ],
        "goals": {},
        "skills": {},
        "memory": {},
        "health": {},
        "recent_tasks": [],
        "stats": {"runs": 0, "done": 0, "failed": 0, "reflections": 0},
        "uncertainty": [],
        "updated_at": _now(),
    }


def load_state() -> dict:
    SELF_DIR.mkdir(parents=True, exist_ok=True)
    with _LOCK:
        with exclusive(STATE_PATH):
            try:
                d = json.loads(STATE_PATH.read_text(encoding="utf-8"))
                if not isinstance(d, dict):
                    raise ValueError("not object")
            except Exception:
                d = _default_state()
            d.setdefault("schema", "meta_dgtf.self.v1")
            d.setdefault("revision", 1)
            d.setdefault("identity", _default_state()["identity"])
            for k in ("capabilities", "limits", "recent_tasks", "uncertainty"):
                d.setdefault(k, [])
            for k in ("goals", "skills", "memory", "health"):
                d.setdefault(k, {})
            d.setdefault("stats", _default_state()["stats"])
            return d


def _atomic_write(path: Path, data: dict) -> None:
    tmp = path.with_name(path.name + ".tmp-" + uuid.uuid4().hex[:8])
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    os.replace(str(tmp), str(path))


def save_state(data: dict) -> dict:
    with _LOCK:
        with exclusive(STATE_PATH):
            data = dict(data or {})
            data["revision"] = int(data.get("revision") or 1) + 1
            data["updated_at"] = _now()
            data["schema"] = "meta_dgtf.self.v1"
            SELF_DIR.mkdir(parents=True, exist_ok=True)
            _atomic_write(STATE_PATH, data)
            return data


def journal(limit: int = 50) -> list:
    rows = []
    try:
        with exclusive(JOURNAL_PATH, timeout=8.0):
            if JOURNAL_PATH.is_file():
                for line in JOURNAL_PATH.read_text(
                        encoding="utf-8", errors="replace").splitlines()[-max(1, int(limit or 50)):]:
                    try:
                        rows.append(json.loads(line))
                    except Exception:
                        pass
    except Exception:
        pass
    return rows


def append_journal(event: dict) -> dict:
    with _LOCK:
        with exclusive(JOURNAL_PATH):
            rows = journal(1)
            seq = int(rows[-1].get("seq") or 0) + 1 if rows else 1
            rec = dict(event or {})
            rec.setdefault("ts", _now())
            rec["seq"] = seq
            SELF_DIR.mkdir(parents=True, exist_ok=True)
            try:
                with JOURNAL_PATH.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec, ensure_ascii=False) + chr(10))
            except Exception:
                pass
            _trim_journal_locked()
            return rec


def _trim_journal_locked() -> None:
    """★ [SA V0.16.19] journal 旧只读不裁剪（MAX_JOURNAL 仅用于读取）；
    追加后超过上限则保留最后 MAX_JOURNAL 行（原子替换，保留 seq 连续）。"""
    try:
        if not JOURNAL_PATH.is_file():
            return
        lines = JOURNAL_PATH.read_text(encoding="utf-8",
                                       errors="replace").splitlines()
        maxn = max(1, int(MAX_JOURNAL or 5000))
        if len(lines) <= maxn:
            return
        keep = lines[-maxn:]
        tmp = JOURNAL_PATH.with_name(
            JOURNAL_PATH.name + ".trim-" + uuid.uuid4().hex[:8])
        tmp.write_text(chr(10).join(keep) + chr(10), encoding="utf-8")
        os.replace(str(tmp), str(JOURNAL_PATH))
    except Exception:  # noqa: BLE001
        pass


def _json_rows(path: Path, limit: int = 500) -> list:
    rows = []
    try:
        if path.is_file():
            for line in path.read_text(encoding="utf-8",
                                       errors="replace").splitlines()[-limit:]:
                try:
                    rows.append(json.loads(line))
                except Exception:
                    pass
    except Exception:
        pass
    return rows


def _goal_snapshot() -> dict:
    try:
        data = json.loads((AUTONOMY_DIR / "goals.json").read_text(
            encoding="utf-8"))
        rows = data.get("goals") or []
    except Exception:
        rows = []
    stats = {s: 0 for s in ("pending", "active", "done", "blocked", "failed")}
    active = []
    pending = []
    for g in rows:
        s = str(g.get("status") or "pending")
        stats[s] = stats.get(s, 0) + 1
        if s == "active":
            active.append({"id": g.get("id"), "title": g.get("title")})
        elif s == "pending":
            pending.append({"id": g.get("id"), "title": g.get("title")})
    return {"stats": stats, "active": active[:10], "pending": pending[:10],
            "path": str(AUTONOMY_DIR / "goals.json")}


def _skills_snapshot() -> dict:
    rows = _json_rows(ROOT / "dgtf_memory" / "sa_skills.jsonl", 500)
    names = []
    for r in rows[-20:]:
        names.append(str(r.get("category") or r.get("goal") or r.get("name") or "")[:100])
    try:
        from dgtf_engine.sa import skill_lifecycle as _sl
        _sum = _sl.summary(50)
        for r in (_sum.get("skills") or [])[-20:]:
            if r.get("status") == "active":
                names.append("active:" + str(r.get("name") or "")[:100])
        # ★ [SA V0.16.24] 技能库数量单一口径：以 lifecycle 为准（与
        #   learning_loop_status / 技能面板一致）；legacy sa_skills.jsonl
        #   只作历史输入单列 legacy_count，不再混加出 57 vs 33 两套数字。
        return {"count": int(_sum.get("total") or 0),
                "active": int(_sum.get("active") or 0),
                "candidate": int(_sum.get("candidate") or 0),
                "legacy_count": len(rows),
                "recent": [x for x in names if x][:12],
                "path": str(_sum.get("path") or (ROOT / "dgtf_memory" / "sa_skills.jsonl")),
                "legacy_path": str(ROOT / "dgtf_memory" / "sa_skills.jsonl")}
    except Exception:
        return {"count": len(rows), "legacy_count": len(rows),
                "recent": [x for x in names if x][:10],
                "path": str(ROOT / "dgtf_memory" / "sa_skills.jsonl")}


def _memory_snapshot() -> dict:
    gm = ROOT / "runs" / "v2main" / "global_memory.json"
    exp = ROOT / "dgtf_memory" / "agent_console" / "experience_journal.jsonl"
    n_gm = 0
    try:
        d = json.loads(gm.read_text(encoding="utf-8"))
        # ★ [SA V0.16.19] 修旧表达式优先级 bug（list 分支先调 d.get()）：
        #   统一支持顶层 list 或 {"items": [...]}/{"items": {...}}。
        if isinstance(d, list):
            n_gm = len(d)
        elif isinstance(d, dict):
            items = d.get("items")
            n_gm = len(items) if isinstance(items, (list, dict)) else 0
    except Exception:
        pass
    return {"global_memory": n_gm, "experience": len(_json_rows(exp, 500)),
            "self_learning": _json_rows(ROOT / "dgtf_memory" / "self_learning.json", 1)}


def _has_module(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except Exception:
        return False


def capabilities() -> list:
    try:
        # ensure local eyes/OCR target is on sys.path before probing modules
        from dgtf_engine.sa import local_vision as _lv_caps  # noqa: F401
    except Exception:
        pass
    try:
        from dgtf_engine.sa.deepseek_official import available as _official_available
    except Exception:
        def _official_available():
            return False
    try:
        from dgtf_engine.sa.arch.action_governor import TOOLS
        tool_count = len(TOOLS)
        tool_names = sorted(TOOLS)
    except Exception:
        tool_count = 0
        tool_names = []
    out = [
        {"id": "shell", "label": "本机命令", "available": True,
         "evidence": "action_governor.shell"},
        {"id": "files", "label": "文件读写", "available": True,
         "evidence": "action_governor.file_*"},
        {"id": "http", "label": "HTTP/网页抓取", "available": True,
         "evidence": "action_governor.http"},
        {"id": "desktop", "label": "截屏/鼠标/键盘/窗口",
         "available": all(_has_module(m) for m in ("pyautogui", "PIL")),
         "evidence": "dgtf_engine/sa/desktop.py"},
        {"id": "ocr", "label": "屏幕/图片 OCR", "available": True,
         "evidence": "official_tools.ocr"},
        {"id": "uia", "label": "按控件名操作应用",
         "available": _has_module("uiautomation"),
         "evidence": "desktop.ui_tree/ui_click/ui_type"},
        {"id": "vision", "label": "视觉定位", "available": True,
         "evidence": "desktop.vision_locate"},
        {"id": "browser", "label": "浏览器自动化",
         "available": _has_module("selenium"),
         "evidence": "browser_auto.py"},
        {"id": "record", "label": "操作录制/回放",
         "available": _has_module("pynput"),
         "evidence": "recorder.py"},
        {"id": "remote", "label": "远程控制会话", "available": True,
         "evidence": "remote_control.py"},
        {"id": "autonomy", "label": "自主目标循环", "available": True,
         "evidence": "autonomy/goal_store.py"},
        {"id": "self_iteration", "label": "受控自我迭代", "available": True,
         "evidence": "autonomy/worktree.py + code_gate.py"},
        {"id": "local_eyes", "label": "本地眼睛（截图/坐标）",
         "available": all(_has_module(m) for m in ("pyautogui", "PIL")),
         "evidence": "local_vision.screenshot"},
        {"id": "local_ocr", "label": "本地 OCR",
         "available": _has_module("rapidocr_onnxruntime") or _has_module("pytesseract"),
         "evidence": "local_vision.ocr_local"},
        {"id": "local_hands", "label": "本地手（鼠标/键盘）",
         "available": all(_has_module(m) for m in ("pyautogui", "uiautomation")),
         "evidence": "local_vision.hands"},
        {"id": "official_brain", "label": "DeepSeek 官方大脑",
         "available": bool(_official_available()),
         "evidence": "deepseek_official.chat/completions"},
        {"id": "official_web", "label": "官方联网搜索/阅读链接",
         "available": True, "evidence": "deepseek_web_search/deepseek_read_url"},
        {"id": "official_vision", "label": "官方视觉理解",
         "available": True, "evidence": "deepseek-flash image input"},
        {"id": "software_install", "label": "安装 Python 依赖",
         "available": bool(__import__("shutil").which("pip")),
         "evidence": "software_manager.pip_install (D:\\DGTF_runtime_deps\\sa_packages)"},
        {"id": "software_winget", "label": "winget 软件搜索",
         "available": bool(__import__("shutil").which("winget")),
         "evidence": "software_manager.winget_search"},
        {"id": "network_probe", "label": "联网检查",
         "available": True, "evidence": "software_manager.network"},
        {"id": "tooling_use", "label": "实际使用本机工具（jq/tabulate/humanize）",
         "available": True, "evidence": "self_tooling.exercise"},
        {"id": "dependency_autofix", "label": "发现缺失依赖并自动安装",
         "available": True, "evidence": "self_tooling.ensure_required"},
        {"id": "failure_repair", "label": "根据失败选择 pip/winget 修复",
         "available": True, "evidence": "failure_repair.repair"},
        {"id": "hardware_body", "label": "硬件身体测量/算力画像",
         "available": True, "evidence": "hardware_body.profile"},
        {"id": "compute_scheduler", "label": "按硬件负载并行调度",
         "available": True, "evidence": "hardware_scheduler.benchmark"},
        {"id": "win32_native", "label": "底层 Win32 窗口/键鼠",
         "available": True, "evidence": "win32_ops.SendInput/EnumWindows"},
        {"id": "win32_messages", "label": "Win32 SendMessage 控件级操作",
         "available": True, "evidence": "win32_ops.control_practice"},
        {"id": "win32_click", "label": "底层消息点击 + 鼠标点击",
         "available": True, "evidence": "win32_ops.click_practice"},
        {"id": "uia_control", "label": "UIA 控件树/Invoke",
         "available": True, "evidence": "uia_ops.practice"},
        {"id": "douyin_operator", "label": "抖音桌面账号只读检查/内容计划",
         "available": True, "evidence": "douyin_operator.inspect/content_plan"},
        {"id": "douyin_creator", "label": "抖音创作者中心/CDP 发布",
         "available": True, "evidence": "douyin_creator.status/record_publish"},
        {"id": "douyin_quality", "label": "抖音发布前质量门禁/AI标识",
         "available": True, "evidence": "douyin_quality.gate"},
        {"id": "browser_mcp", "label": "Browser MCP/已登录 Edge DOM 控制",
         "available": True, "evidence": "browser_mcp.status/creator_tab"},
        {"id": "sa_mcp_server", "label": "SA 自己的 MCP server",
         "available": True, "evidence": "sa_mcp_server.TOOLS"},
        {"id": "douyin_publisher", "label": "抖音创作者中心发布流程封装",
         "available": True, "evidence": "douyin_publisher.state/prepare"},
        {"id": "capability_audit", "label": "SA 能力自审计",
         "available": True, "evidence": "capability_audit.audit"},
        {"id": "next_actions", "label": "SA 下一步行动规划",
         "available": True, "evidence": "next_actions.summary"},
        {"id": "watchdog", "label": "SA 在线守护/自动重启 App",
         "available": True, "evidence": "watchdog.status/ensure_online"},
        {"id": "outcomes", "label": "抖音业务结果 KPI",
         "available": True, "evidence": "outcomes.summary"},
        {"id": "self_narrative", "label": "SA 有证据的自我叙事",
         "available": True, "evidence": "self_narrative.build"},
        {"id": "jq_cli", "label": "jq 1.8.1 CLI",
         "available": True, "evidence": "D:/DGTF_runtime_deps/bin/jq.exe"},
        {"id": "ffmpeg_cli", "label": "ffmpeg 9.0.2 CLI",
         "available": True, "evidence": "D:/DGTF_runtime_deps/bin/ffmpeg.exe"},
        {"id": "memory_search", "label": "长期记忆检索",
         "available": True, "evidence": "memory_search.search"},
        {"id": "memory_maintenance", "label": "记忆健康/重复检查",
         "available": True, "evidence": "memory_maintenance.report"},
        {"id": "memory_graph", "label": "记忆图谱",
         "available": True, "evidence": "memory_graph.build"},
        {"id": "douyin_open", "label": "自动打开抖音创作者中心",
         "available": True, "evidence": "douyin_publisher.ensure_open"},
        {"id": "daily_brief", "label": "SA 日报",
         "available": True, "evidence": "daily_brief.build"},
    ]
    out.append({"id": "tool_registry", "label": "工具注册表",
                "available": tool_count > 0,
                "evidence": "%d tools" % tool_count,
                "tools": tool_names[:60]})
    return out


def _body_info() -> dict:
    import platform
    import shutil
    import sys
    out = {"os": platform.platform(), "python": sys.version.split()[0],
           "cwd": str(ROOT), "screen": None, "disk": {}}
    try:
        import pyautogui
        _w, _h = pyautogui.size()
        out["screen"] = {"width": int(_w), "height": int(_h)}
    except Exception:
        pass
    for name, path in (("D", "D:/"), ("project", str(ROOT))):
        try:
            u = shutil.disk_usage(path)
            out["disk"][name] = {"total_gb": round(u.total / 1e9, 1),
                                 "free_gb": round(u.free / 1e9, 1)}
        except Exception:
            pass
    return out


def _health() -> dict:
    auto = {}
    try:
        auto = json.loads((AUTONOMY_DIR / "status.json").read_text(
            encoding="utf-8"))
    except Exception:
        pass
    # ★ [SA V0.16.19] dsh_config.json 损坏/半写时不能让整个 refresh_state 崩；
    #   权限读不到就留空，由上层把该健康项视为未知。
    try:
        _cfg_p = ROOT / "dgtf_memory" / "dsh_config.json"
        _cfg = (json.loads(_cfg_p.read_text(encoding="utf-8"))
                if _cfg_p.is_file() else {})
        _perm = str((_cfg or {}).get("permission") or "") if isinstance(_cfg, dict) else ""
    except Exception:  # noqa: BLE001
        _perm = ""
    return {
        "app_version": _app_version(),
        "autonomy_state": auto.get("state") or "unknown",
        "autonomy_updated": auto.get("ts") or "",
        "permissions": _perm,
        "desktop": all(_has_module(m) for m in ("pyautogui", "PIL")),
        "browser": _has_module("selenium"),
        "recorder": _has_module("pynput"),
        "uia": _has_module("uiautomation"),
    }


def task_stats(limit: int = 1000) -> dict:
    """Runnable evidence of recent mission outcomes (self journal)."""
    rows = journal(max(1, int(limit or 1000)))
    missions = [r for r in rows if str(r.get("type") or "") == "autonomy_mission"]
    by = {}
    for r in missions:
        s = str(r.get("status") or "unknown")
        by[s] = by.get(s, 0) + 1
    last = missions[-1] if missions else {}
    return {"journal_rows": len(rows), "autonomy_missions": len(missions),
            "by_status": by,
            "last_mission": {k: last.get(k) for k in
                             ("mission_id", "goal", "status", "stop_reason",
                              "steps_done", "permission", "ts", "seq")}}


def limits_snapshot() -> dict:
    """Known functional limits with evidence; never claims consciousness."""
    return {
        "functional_self_model_only": {
            "limit": "功能性自我模型，不是意识/感受；不能声称主观体验",
            "evidence": [str(STATE_PATH), str(JOURNAL_PATH)]},
        "browser_automation": {
            "limit": "Browser MCP 键盘工具偶发 provider timeout；"
                     "App 发送采用 sa_autotest 启动参数 + sessions 判据",
            "evidence": ["scripts/app_ui_send_acceptance.py",
                         "docs/reports/app_ui_send_auto_20261130.json"]},
        "complex_planning": {
            "limit": "复杂 Mission 首轮规划有预算；超时 blocked/plan_timeout",
            "evidence": ["dgtf_engine/sa/autonomy_driver.py"]},
        "balance": {
            "limit": "余额低/欠费时远端自动降级本地；真实 402 用注入演练",
            "evidence": ["scripts/cloud_402_drill.py",
                         "dgtf_engine/sa/remote_balance.py"]},
        "douyin": {
            "limit": "Douyin day2/day3 内容按用户约束未操作",
            "evidence": ["docs/reports/SA_FINAL_ACCEPTANCE_20261130.md"]},
    }


def _heartbeat_age(name: str):
    p = AUTONOMY_DIR / name
    try:
        return round(max(0.0, time.time() - p.stat().st_mtime), 1)
    except Exception:  # noqa: BLE001
        return None


def continuity_snapshot() -> dict:
    rows = journal(1)
    last = rows[-1] if rows else {}
    missions = [r for r in journal(1000)
                if str(r.get("type") or "") == "autonomy_mission"]
    return {
        "journal_path": str(JOURNAL_PATH),
        "last_journal_seq": last.get("seq"),
        "last_journal_ts": last.get("ts"),
        "journal_rows": len(journal(MAX_JOURNAL)),
        "last_mission": ({k: missions[-1].get(k) for k in
                          ("mission_id", "goal", "status", "stop_reason",
                           "steps_done", "ts", "seq")} if missions else {}),
        "daemon_age_s": _heartbeat_age("daemon_heartbeat.json"),
        "guard_age_s": _heartbeat_age("guardian_heartbeat.json"),
        "state_path": str(STATE_PATH),
    }

def refresh_state() -> dict:
    """刷新并持久化自我状态。

    ★ [SA V0.16.19] 整个 load→探测→merge→save 事务持模块 RLock：refresh
    与 reflect_run / 并发 status 不再互相覆盖 stats/recent_tasks/revision。
    """
    with _LOCK:
        with exclusive(STATE_PATH):
            return _refresh_state_locked()


def _refresh_state_locked() -> dict:
    data = load_state()
    if not isinstance(data.get("identity"), dict):
        data["identity"] = _default_state()["identity"]
    data["identity"]["version"] = _app_version() or data["identity"].get("version", "")
    # 20261130：小SA 与自我模型合并为单一身份；旧状态迁移到新显示名/身份名。
    data["identity"].setdefault("display_name", "小SA")
    if str(data["identity"].get("name") or "") in (
            "", "SA", "Meta-DGTF Super Agent"):
        data["identity"]["name"] = "小SA"
    data["capabilities"] = capabilities()
    data["goals"] = _goal_snapshot()
    data["skills"] = _skills_snapshot()
    data["memory"] = _memory_snapshot()
    data["health"] = _health()
    data["body"] = _body_info()
    try:
        from dgtf_engine.sa import local_trust as _trust
        data["permissions"] = _trust.status()
    except Exception:
        data.setdefault("permissions", {})
    try:
        from dgtf_engine.sa import self_feedback as _feedback
        data["feedback"] = _feedback.status()
    except Exception:
        data.setdefault("feedback", {})
    try:
        from dgtf_engine.sa import learning_agenda as _agenda
        data["learning"] = _agenda.status()
    except Exception:
        try:
            from dgtf_engine.sa import self_curriculum as _curr
            data["learning"] = _curr.status()
        except Exception:
            data.setdefault("learning", {})
    try:
        from dgtf_engine.sa import host_profile as _host
        _hp = _host.load()
        data["host"] = {"summary": _hp.get("summary")
                        or _host.summary(_hp),
                        "collected_at": _hp.get("collected_at"),
                        "scans": int(_hp.get("scans") or 0),
                        "path": str(_host.PROFILE_PATH)}
    except Exception:
        data.setdefault("host", {})
    try:
        from dgtf_engine.sa.self_budget import status as _budget_status
        data["budget"] = _budget_status(ROOT)
    except Exception:
        data.setdefault("budget", {})
    try:
        from dgtf_engine.sa.runtime_deps import status as _deps_status
        data["deps"] = _deps_status()
    except Exception:
        data.setdefault("deps", {})
    try:
        data["task_stats"] = task_stats(1000)
        data["limits"] = limits_snapshot()
        data["continuity"] = continuity_snapshot()
    except Exception:
        data.setdefault("task_stats", {})
        data.setdefault("limits", {})
        data.setdefault("continuity", {})
    return save_state(data)


def reflect_run(run: dict, verdict: dict = None, tool_events: list = None) -> dict:
    """记录一次真实 run 的反思（幂等）。

    ★ [SA V0.16.19] load→去重→append→stats→save 全程持 _LOCK，避免并发
    反射丢计数或同一 run 双记。
    """
    with _LOCK:
        with exclusive(STATE_PATH):
            return _reflect_run_locked(run, verdict=verdict,
                                       tool_events=tool_events)


def _reflect_run_locked(run: dict, verdict: dict = None,
                        tool_events: list = None) -> dict:
    run = dict(run or {})
    rid = str(run.get("id") or run.get("run_id") or "")
    if not rid:
        rid = "run-" + uuid.uuid4().hex[:10]
    data = load_state()
    recent = list(data.get("recent_tasks") or [])
    if any(str(x.get("id")) == rid for x in recent):
        return {"ok": True, "idempotent": True, "id": rid}
    status = str(run.get("status") or (verdict or {}).get("status") or "")
    ok = status in ("done", "ok", "success")
    rec = {"id": rid, "task": str(run.get("task") or "")[:500],
           "status": status or ("done" if ok else "unknown"),
           "backend": str(run.get("backend") or "")[:80],
           "answer": str(run.get("final") or run.get("answer") or "")[:800],
           "tool_events": len(tool_events or []),
           "at": _now()}
    recent.append(rec)
    recent = recent[-20:]
    data["recent_tasks"] = recent
    st = dict(data.get("stats") or {})
    st["runs"] = int(st.get("runs") or 0) + 1
    st["reflections"] = int(st.get("reflections") or 0) + 1
    st["done" if ok else "failed"] = int(st.get("done" if ok else "failed") or 0) + 1
    data["stats"] = st
    append_journal({"type": "reflection", "ref": rid, "task": rec["task"],
                    "outcome": rec["status"], "backend": rec["backend"],
                    "evidence": [str(run.get("evidence_path") or "")[:300]]})
    try:
        from dgtf_engine.sa import skill_lifecycle as _sl
        _sl.observe_run(dict(run, status=rec["status"],
                             evidence=tool_events or run.get("evidence") or []))
    except Exception:
        pass
    save_state(data)
    return {"ok": True, "id": rid}


def answer_query(text: str) -> dict:
    t = str(text or "").strip()
    # 学习闭环可执行意图：在动作门之前处理，本地执行、不调用外部。
    _root_lr = __import__("pathlib").Path(__file__).resolve().parents[2]
    try:
        if re.search(r"(运行|执行|做一次|跑一次).{0,8}(学习闭环自检|闭环自检|学习自检)", t):
            import subprocess as _sp_lr
            import sys as _sys_lr
            _cp = _sp_lr.run([_sys_lr.executable,
                              str(_root_lr / "scripts" / "selfcheck_learning_loop.py")],
                             cwd=str(_root_lr), capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=120)
            _ok = _cp.returncode == 0
            return {"handled": True, "kind": "learning_loop_selfcheck",
                    "answer": "学习闭环自检：%s。报告：%s" % (
                        "PASS" if _ok else "FAIL",
                        "docs/reports/learning_loop_selfcheck_latest.json"),
                    "evidence": ["scripts/selfcheck_learning_loop.py"]}
        if re.search(r"(处理|执行|运行|清空).{0,8}(复发|修复回执|remediation)", t):
            from dgtf_engine.sa import lesson_remediation as _lr_xa
            _out = _lr_xa.run_pending()
            _n = int(_out.get("n") or 0)
            _resolved = sum(1 for x in (_out.get("results") or [])
                            if x.get("status") == "resolved")
            return {"handled": True, "kind": "learning_loop_remediation",
                    "answer": ("复发修复处理：待处理 %d 条，resolved %d 条，ok=%s。"
                               % (_n, _resolved, bool(_out.get("ok")))),
                    "evidence": ["scripts/run_lesson_remediations.py"]}
    except Exception as _exc_lr:  # noqa: BLE001
        return {"handled": True, "kind": "learning_loop_action_error",
                "answer": "学习闭环动作失败：%s: %s" % (
                    type(_exc_lr).__name__, str(_exc_lr)[:200]), "evidence": []}
    # 动作任务不是自我问答：交给 action_governor / direct capability。
    _action_re = (r"(Excel|Word|Office|文件|窗口|浏览器|打开|写入|读取|执行|"
                  r"运行|调用|安装|启动|停止|关闭|创建|删除|修改|移动|"
                  r"复制|下载|上传|点击|输入|列出|查看|截屏|录屏)")
    _ask_re = (r"(吗|怎么|如何|什么|为什么|是否|能不能|会不会|"
               r"状态|在线|能力|技能|限制|你是谁|介绍)")
    if re.search(_action_re, t, re.I) and not re.search(_ask_re, t):
        return {"handled": False}
    low = t.lower()
    if not t:
        return {"handled": False}
    data = load_state()
    # ★ [SA V0.16.24] 自指问答前检查状态新鲜度：版本变化或 state 超过 120s
    #   未刷新则先刷新，避免“你是谁/现在目标”答旧版本/旧目标（不编造也不装新）。
    try:
        _st_mtime = STATE_PATH.stat().st_mtime if STATE_PATH.is_file() else 0.0
        _ver_state = str((data.get("identity") or {}).get("version") or "")
        _ver_now = _app_version()
        _stale = (not STATE_PATH.is_file()
                  or bool(_ver_now and _ver_state != _ver_now)
                  or (time.time() - _st_mtime > 120))
        if _stale:
            data = refresh_state()
    except Exception:  # noqa: BLE001
        pass
    caps = data.get("capabilities") or capabilities()
    jr = journal(12)
    try:
        from dgtf_engine.sa import learning_recall as _recall
        _rc = _recall.answer(t)
        if _rc.get("handled"):
            return {"handled": True, "kind": "learning_recall",
                    "answer": str(_rc.get("answer") or ""),
                    "evidence": _rc.get("evidence") or []}
    except Exception:
        pass
    # 学习闭环状态：必须早于 project_learning，否则“项目+学习”会被项目全貌截走。
    if (re.search(r"(学习闭环|失败教训|技能库|技能检索|检索命中率|"
                  r"教训.{0,6}技能|修复回执)", t)
            and not re.search(r"(?:检索|搜索|查找|查一下|查)\s*(?:技能库|技能|失败教训|教训)", t)):
        try:
            from dgtf_engine.sa import failure_reflection as _fr_xs
            from dgtf_engine.sa import skill_lifecycle as _sl_xs
            from dgtf_engine.sa import lesson_remediation as _lr_xs
            _ls = _fr_xs.summary(1000).get('lessons') or []
            _val = sum(1 for r in _ls if r.get('status') == 'validated')
            _rec = sum(1 for r in _ls if r.get('status') == 'recurring')
            _s = _sl_xs.summary(300)
            _rs = _sl_xs.retrieval_stats(2000)
            _rc = _lr_xs.receipts(500)
            _ans_xs = ("学习闭环状态：失败教训 %d 条（validated %d / recurring %d）；"
                       "技能库 %s 条（active %s / candidate %s）；"
                       "技能检索 %s 次，命中率 %.3f，相关率 %.3f；"
                       "修复回执 %d 条（verified %d）。"
                       % (len(_ls), _val, _rec,
                          _s.get('total'), _s.get('active'), _s.get('candidate'),
                          _rs.get('total'), float(_rs.get('hit_ratio') or 0),
                          float(_rs.get('relevant_ratio') or 0),
                          len(_rc), sum(1 for r in _rc if r.get('verified'))))
            return {"handled": True, "kind": "learning_loop_status",
                    "answer": _ans_xs,
                    "evidence": [str(_fr_xs.LESSONS), str(_sl_xs.SKILLS_PATH),
                                 str(_lr_xs.RECEIPTS)]}
        except Exception:
            pass
    # 学习资产检索：技能 / 失败教训，本地直答。
    _msk = re.search(r"(?:检索|搜索|查找|查一下|查)\s*(?:技能库|技能)\s*[：:]?\s*(.+)$", t)
    if _msk:
        try:
            from dgtf_engine.sa import skill_lifecycle as _sl_q
            _q = _msk.group(1).strip()
            _rows = _sl_q.retrieve(_q, 5)
            if _rows:
                _txt = chr(10).join("- %s（%s，%s）" % (
                    r.get('name'), r.get('status'), r.get('id')) for r in _rows)
                _ans = "技能检索：%s，找到 %d 条。\n%s" % (_q, len(_rows), _txt)
            else:
                _ans = "技能检索：%s，没有相关技能。" % _q
            return {"handled": True, "kind": "skill_retrieval",
                    "answer": _ans, "evidence": [str(_sl_q.SKILLS_PATH)]}
        except Exception:
            pass
    _mls = re.search(r"(?:检索|搜索|查找|查一下|查)\s*(?:失败教训|教训)\s*[：:]?\s*(.+)$", t)
    if _mls:
        try:
            from dgtf_engine.sa import failure_reflection as _fr_q
            _q = _mls.group(1).strip()
            _rows = _fr_q.lessons(_q, 5)
            if _rows:
                _txt = chr(10).join("- %s（%s，checks=%s，rec=%s）" % (
                    str(r.get('symptom') or '')[:120], r.get('status'),
                    r.get('checks'), r.get('recurrence')) for r in _rows)
                _ans = "失败教训检索：%s，找到 %d 条。\n%s" % (_q, len(_rows), _txt)
            else:
                _ans = "失败教训检索：%s，没有相关教训。" % _q
            return {"handled": True, "kind": "lesson_retrieval",
                    "answer": _ans, "evidence": [str(_fr_q.LESSONS)]}
        except Exception:
            pass
    try:
        from dgtf_engine.sa import project_learning as _project_ans
        _p = _project_ans.answer(t)
        if _p.get("handled"):
            return {"handled": True, "kind": "project",
                    "answer": str(_p.get("answer") or ""),
                    "evidence": _p.get("evidence") or []}
    except Exception:
        pass
    try:
        from dgtf_engine.sa import deep_code as _deep_ans
        _dp = _deep_ans.answer(t)
        if _dp.get("handled"):
            return {"handled": True, "kind": "deep_code",
                    "answer": str(_dp.get("answer") or ""),
                    "evidence": _dp.get("evidence") or []}
    except Exception:
        pass
    try:
        from dgtf_engine.sa import code_learning as _code_ans
        _c = _code_ans.answer(t)
        if _c.get("handled"):
            return {"handled": True, "kind": "code",
                    "answer": str(_c.get("answer") or ""),
                    "evidence": _c.get("evidence") or []}
    except Exception:
        pass
    # 在线/运行状态：先于 host_profile（否则“本机”会命中硬件盘点）。
    if (re.search(r"(在线|运行状态|状态怎么样|是否在运行|是否在线|守护|daemon)", t)
            and not re.search(r"(显卡|内存|磁盘|硬盘|软件清单|配置|CPU|GPU)", t)):
        import json as _json_st
        import time as _time_st
        from pathlib import Path as _Path_st
        _mem = _Path_st(ROOT) / "dgtf_memory"
        def _hb(name):
            try:
                _d = _json_st.loads((_mem / "autonomy" / name)
                                    .read_text(encoding="utf-8"))
                _age = round(_time_st.time() - float(_d.get("ts") or 0), 1)
                return _d, _age
            except Exception:  # noqa: BLE001
                return {}, None
        _d, _age = _hb("daemon_heartbeat.json")
        _g, _gage = _hb("guardian_heartbeat.json")
        # ★ [SA V0.16.24] 只有 daemon + guardian 心跳都新鲜才算在线；原实现
        #   只看 daemon，guardian 缺失也会报“在线”。未知/缺失不宣称可用。
        _daemon_ok = bool(_age is not None and _age < 180)
        _guard_ok = bool(_gage is not None and _gage < 180)
        _ok = bool(_daemon_ok and _guard_ok)
        # 对话链路：App 统一对话最近一次 run
        _dlg = "未读取"
        try:
            _uc = _json_st.loads((_mem / "agent_console" /
                                  "super_agent_unified_control.json").read_text(
                                      encoding="utf-8"))
            _lat = _uc.get("latest") or {}
            if _lat:
                _dlg = "可读（最近 run %s，owner=%s，status=%s）" % (
                    str(_lat.get("id") or "?")[:24],
                    _lat.get("owner") or "?", _lat.get("status") or "?")
            else:
                _dlg = "可读（暂无最近 run；实际可用性未由本文件证明）"
        except Exception:  # noqa: BLE001
            _dlg = "未知（控制文件未读取/损坏）"
        # 小SA 链路：self state 的 learning/feedback
        _xs = "未读取"
        try:
            _ss = _json_st.loads((_mem / "self" / "state.json").read_text(
                encoding="utf-8"))
            _lrn = _ss.get("learning") or {}
            _fb = _ss.get("feedback") or {}
            _xs = "可读（learning %s轮 / feedback %s轮）" % (
                _lrn.get("runs") if _lrn.get("runs") is not None else "?",
                _fb.get("runs") if _fb.get("runs") is not None else "?")
        except Exception:  # noqa: BLE001
            _xs = "未知（state 未读取/损坏）"
        _ans = ("SA 在线状态：%s。"
                "\n对话链路：%s"
                "\n守护链路：autonomy 心跳 %s 秒前（ticks=%s），guard 心跳 %s 秒前（ticks=%s）。"
                "\n小SA链路：%s"
                "\n建议检查：打开 App /api/health 看 warnings；"
                "或运行 python scripts/mcp_acceptance_suite.py。"
                % ("在线（daemon+guardian 心跳均 <180s）" if _ok
                   else "未确认在线（daemon/guardian 心跳缺失或过期）", _dlg,
                   _age if _age is not None else "?",
                   _d.get("ticks"),
                   _gage if _gage is not None else "?",
                   _g.get("ticks"), _xs))
        return {"handled": True, "kind": "runtime_status",
                "answer": _ans,
                "evidence": [str(_mem / "autonomy" /
                                 "daemon_heartbeat.json"),
                             str(_mem / "autonomy" /
                                 "guardian_heartbeat.json"),
                             str(_mem / "agent_console" /
                                 "super_agent_unified_control.json"),
                             str(_mem / "self" / "state.json")]}
    if re.search(r"(本地优先|本地模型|本地权重)", t) and re.search(
            r"(为什么|省钱|好处|优势|成本|意义)", t):
        _ans_lf = (
            "本地优先减少云端 token 费用和网络依赖：简单/高频任务先由本地确定性动作、"
            "本地引擎或本地模型处理，失败再降级到云端复核；"
            "本地成本主要是电费，云端按 token 计费，所以同样的短任务本地优先更省。"
            "边界：本地模型能力有限，复杂任务仍应允许云端兜底。")
        return {"handled": True, "kind": "local_first_concept",
                "answer": _ans_lf,
                "evidence": ["dgtf_engine/sa/backend_dispatch.py"]}
    if re.search(r"(混合系统打法|混合系统|混合打法|混合分工)", t):
        _ans_hy = (
            "混合系统打法是 SA 的执行架构：先跑本地确定性/本地模型/本地引擎，"
            "需要动手时走 MCP/桌面工具，云端只做复核或本地不可用时的兜底；"
            "失败会按链降级并留 attempts；当前可通过 DGTF_BUDGET_MODE=local_first "
            "和 DGTF_LOCAL_BONUS 提高本地权重。")
        return {"handled": True, "kind": "hybrid_concept",
                "answer": _ans_hy,
                "evidence": ["dgtf_engine/sa/backend_dispatch.py"]}
    _cap_q = bool(
        re.search(r"(浏览器|窗口|桌面|文件|Excel|Word|Office|电脑|本机)", t)
        and re.search(r"(会不会|能不能|可不可以|会用|能否|能|可以)", t)
        and re.search(r"(打开|操作|控制|使用|用|读写|截图|点击|输入|"
                      r"查看|处理|吗|么|？|\?)", t))
    if not _cap_q:
        try:
            from dgtf_engine.sa import host_profile as _host_ans
            _h = _host_ans.answer(t)
            if _h.get("handled"):
                return {"handled": True, "kind": "host",
                        "answer": str(_h.get("answer") or ""),
                        "evidence": _h.get("evidence") or []}
        except Exception:
            pass
    # ★ [SA V0.16.24] 具体能力问句（会不会打开浏览器/能不能操作窗口/能否读写文件）
    #   先答能力探测结果，不再被 learning_recall 截成“已积累 N 条学习事实”。
    if _cap_q:
        _want = set()
        if re.search(r"(浏览器|browser)", t, re.I):
            _want.add("browser")
        if re.search(r"(窗口|桌面|点击|输入|截图|uia)", t, re.I):
            _want.update(("desktop", "local_eyes", "local_hands", "uia"))
        if re.search(r"(文件|Excel|Word|Office|读写)", t, re.I):
            _want.add("files")
        if re.search(r"(电脑|本机)", t):
            _want.update(("shell", "files"))
        _rows = [c for c in caps if str(c.get("id")) in _want] or [
            c for c in caps if str(c.get("id")) in
            ("browser", "desktop", "files", "shell")]
        _lines = ["能力判断（来自当前能力探测，不等同于保证本次成功）："]
        for c in _rows:
            _lines.append("- %s：%s（%s）" % (
                c.get("label") or c.get("id"),
                "可用" if c.get("available") else "不可用/未安装依赖",
                c.get("evidence") or ""))
        _lines.append("说明：可用仅表示依赖/接线探测通过；实际执行仍受权限、"
                      "人工审批和当前环境影响。")
        return {"handled": True, "kind": "capability_check",
                "answer": chr(10).join(_lines),
                "evidence": [str(STATE_PATH)] + [str(c.get("evidence") or "")
                                                  for c in _rows]}
    if re.search(r"(你是谁|你叫什么|介绍一下你自己|自我介绍)", t):
        ident = data.get("identity") or {}
        ans = ("我是 %s。我的身体是本机 Windows 电脑上的 App + DSH + 工具层，"
               "当前版本 %s；我是一个功能性自我模型，不声称主观意识。"
               "我可以执行命令/文件/桌面/浏览器/远程控制，但破坏性动作需要批准。"
               % (ident.get("display_name") or ident.get("name") or "小SA",
                  ident.get("version") or "unknown"))
        return {"handled": True, "kind": "identity", "answer": ans,
                "evidence": [str(STATE_PATH)]}
    if re.search(r"(意识|conscious|有感受|自我意识)", t):
        return {"handled": True, "kind": "consciousness",
                "answer": ("我有功能性自我模型：持久状态、记忆、目标、能力清单和反思；"
                           "但没有证据表明我有主观体验或感受。我不会把架构上的自我建模说成意识。"),
                "evidence": [str(STATE_PATH)]}
    if re.search(r"(你能做什么|会做什么|有什么能力|能力清单|你能干什么)", t):
        avail = [c for c in caps if c.get("available")]
        lines = ["我现在可用的能力："] + [
            "- %s：%s（%s）" % (c.get("label") or c.get("id"),
                              "可用" if c.get("available") else "不可用",
                              c.get("evidence") or "") for c in caps]
        return {"handled": True, "kind": "capabilities",
                "answer": chr(10).join(lines),
                "evidence": [str(STATE_PATH)]}
    if re.search(r"(你不能做什么|限制|边界|做不到)", t):
        lines = ["我的明确限制："] + [
            "- %s" % x.get("rule") for x in (data.get("limits") or [])]
        return {"handled": True, "kind": "limits",
                "answer": chr(10).join(lines),
                "evidence": [str(STATE_PATH)]}
    if re.search(r"(最近学到|学习|技能|会了)", t):
        sk = data.get("skills") or {}
        try:
            from dgtf_engine.sa import skill_lifecycle as _sl
            _sum = _sl.summary(100)
            _active = [x for x in (_sum.get("skills") or [])
                       if x.get("status") == "active"]
            _cand = [x for x in (_sum.get("skills") or [])
                     if x.get("status") == "candidate"]
            lines = ["生命周期技能：active %d，candidate %d。" % (
                len(_active), len(_cand)),
                "active：%s" % ("、".join(str(x.get("name") or "") for x in _active)
                                or "暂无"),
                "最近类别：%s" % ("、".join(sk.get("recent") or []) or "暂无")]
            evidence = [_sum.get("path") or str(STATE_PATH)]
        except Exception:
            lines = ["技能库：%s 条。" % (sk.get("count") or 0),
                     "最近：%s" % ("、".join(sk.get("recent") or []) or "暂无")]
            evidence = [sk.get("path") or str(STATE_PATH)]
        return {"handled": True, "kind": "skills",
                "answer": chr(10).join(lines),
                "evidence": evidence}
    if re.search(r"(你现在做什么|当前目标|下一步|目标是什么|在干什么)", t):
        g = data.get("goals") or {}
        lines = ["目标统计：%s" % json.dumps(g.get("stats") or {}, ensure_ascii=False),
                 "当前 active：%s" % ("、".join(
                     x.get("title") or x.get("id") for x in (g.get("active") or [])) or "无"),
                 "待执行 pending：%s" % ("、".join(
                     x.get("title") or x.get("id") for x in (g.get("pending") or [])) or "无")]
        return {"handled": True, "kind": "goals", "answer": chr(10).join(lines),
                "evidence": [g.get("path") or str(STATE_PATH)]}
    # ★ [SA V0.16.30] 只认自指 Why（为什么做/为什么刚才/你为什么/你的原因……），
    #   不再用裸“原因/理由/why”截走“这个报错的原因是什么”等外部故障排查问题。
    if (re.search(r"(为什么做|为什么刚才|你为什么|你的原因|你的理由|"
                  r"why did you|why you)", low)
            and not re.search(r"(报错|错误|失败|bug|异常|error|exception)", low)):
        if jr:
            last = jr[-1]
            return {"handled": True, "kind": "why",
                    "answer": "我最近记录的动作/反思是：%s。更早的原因需要具体任务 id；"
                              "没有记录的部分我不会编造。" % json.dumps(
                                  {k: last.get(k) for k in ("seq", "type", "summary", "task", "outcome")},
                                  ensure_ascii=False)[:800],
                    "evidence": [str(JOURNAL_PATH)]}
        return {"handled": True, "kind": "why",
                "answer": "我没有足够的 journal 记录解释“为什么”；请给出任务 id 或时间范围。",
                "evidence": [str(JOURNAL_PATH)]}
    if re.search(r"(最近经历|最近发生|最近做了什么|journal|日志)", t):
        lines = ["最近自我 journal："] + [
            "%s %s %s" % (r.get("seq"), r.get("type"), str(r.get("summary") or r.get("task") or "")[:160])
            for r in jr[-10:]]
        return {"handled": True, "kind": "journal", "answer": chr(10).join(lines),
                "evidence": [str(JOURNAL_PATH)]}
    return {"handled": False}


def status() -> dict:
    data = refresh_state()
    return {"ok": True, "state": data, "journal": journal(20),
            "path": str(STATE_PATH), "journal_path": str(JOURNAL_PATH)}


def pause() -> dict:
    AUTONOMY_DIR.mkdir(parents=True, exist_ok=True)
    (AUTONOMY_DIR / "PAUSE").write_text("pause", encoding="utf-8")
    append_journal({"type": "control", "action": "pause"})
    return {"ok": True, "paused": True}


def resume() -> dict:
    for name in ("STOP", "PAUSE"):
        try:
            (AUTONOMY_DIR / name).unlink()
        except Exception:
            pass
    append_journal({"type": "control", "action": "resume"})
    return {"ok": True, "paused": False}


def stop() -> dict:
    AUTONOMY_DIR.mkdir(parents=True, exist_ok=True)
    (AUTONOMY_DIR / "STOP").write_text("stop", encoding="utf-8")
    append_journal({"type": "control", "action": "stop"})
    return {"ok": True, "stopped": True}


__all__ = ["load_state", "save_state", "refresh_state", "journal",
           "append_journal", "reflect_run", "answer_query", "capabilities",
           "status", "pause", "resume", "stop", "STATE_PATH", "JOURNAL_PATH"]



# ═════════════════════════════════════════════════════════════════════
# 小SA 统一模块：自我状态（self_kernel） + Mission 执行 + 自我迭代
# 这是唯一的小SA模块入口；self_kernel.py 仅保留兼容 shim。
# ═════════════════════════════════════════════════════════════════════
MODULE_ID = "xiaosa"


def mission_start(goal: str, **kwargs) -> dict:
    """小SA 接收目标并启动 Mission；具体调度/预算由 SA 决定。"""
    from dgtf_engine.sa.autonomy_driver import start as _start
    return _start(goal, **kwargs)


def mission_status(mid: str = "", limit: int = 20) -> dict:
    from dgtf_engine.sa.autonomy_driver import status as _status
    return _status(mid, limit)


def mission_list(limit: int = 30) -> list:
    from dgtf_engine.sa.autonomy_driver import list_missions as _list
    return _list(limit)


def mission_pause(mid: str = "") -> dict:
    from dgtf_engine.sa.autonomy_driver import pause as _pause
    return _pause(mid)


def mission_resume(mid: str = "") -> dict:
    from dgtf_engine.sa.autonomy_driver import resume as _resume
    return _resume(mid)


def mission_stop(mid: str = "") -> dict:
    from dgtf_engine.sa.autonomy_driver import stop as _stop
    return _stop(mid)


def iteration_list(root=None, limit: int = 30) -> dict:
    from dgtf_engine.sa.self_iteration import list_iterations as _list
    return _list(root, limit)


def iteration_propose(root=None, **kwargs) -> dict:
    from dgtf_engine.sa.self_iteration import propose as _propose
    return _propose(root, **kwargs)


def iteration_decide(root=None, iteration_id: str = "",
                     approve: bool = False, **kwargs) -> dict:
    from dgtf_engine.sa.self_iteration import decide as _decide
    return _decide(root, iteration_id, approve, **kwargs)


def xiaosa_status(mid: str = "") -> dict:
    """一个响应里给出小SA身份、自我状态、Mission、自我迭代。"""
    self_st = status()
    state = self_st.get("state") or {}
    try:
        mission = mission_status(mid, 10)
    except Exception as exc:  # noqa: BLE001
        mission = {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}
    try:
        iterations = iteration_list(None, 10).get("iterations") or []
    except Exception:  # noqa: BLE001
        iterations = []
    return {
        "ok": True,
        "module": MODULE_ID,
        "identity": state.get("identity") or {},
        "state": state,   # 兼容 /api/self/status 的旧契约
        "self": state,
        "journal": self_st.get("journal") or [],
        "mission": mission,
        "iterations": iterations,
        "paths": {"state": str(STATE_PATH), "journal": str(JOURNAL_PATH)},
    }


__all__ = list(__all__) + [
    "MODULE_ID", "mission_start", "mission_status", "mission_list",
    "mission_pause", "mission_resume", "mission_stop",
    "iteration_list", "iteration_propose", "iteration_decide",
    "xiaosa_status", "task_stats", "limits_snapshot", "continuity_snapshot",
]
