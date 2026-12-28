# -*- coding: utf-8 -*-
"""SA 动作治理层：任意动作提议 → 策略 → 确认 → 执行 → 审计。

设计要点（参考 OpenAI Agents guardrails/approvals、Claude Code permission hooks、
GitHub least-privilege + HITL 审计实践）：
- LLM 只输出严格 JSON 动作提议，工具/参数经 allowlist + schema 校验；
- 只提供已注册工具，模型无法“选到”未注册工具（防工具选错/越权）；
- 权限不足默认拒绝；绝对强制只绕过权限/工具黑名单，不绕过破坏性确认；
- 破坏性动作一律生成一次性确认 token，回复「批准 <id>」后执行；
- 每次提议/决策/批准/执行/结果都写哈希链审计，不可静默。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
AUDIT_DIR = ROOT / "dgtf_memory" / "action_audit"
AUDIT_FILE = AUDIT_DIR / "audit.jsonl"
PENDING_DIR = AUDIT_DIR / "pending"
APPROVAL_TTL = 900.0

TOOLS = {
    "shell": {"args": {"command": "str", "timeout": "int", "cwd": "str"}},
    "file_read": {"args": {"path": "str", "max_chars": "int"}},
    "file_write": {"args": {"path": "str", "content": "str", "append": "bool"}},
    "write_run": {"args": {"path": "str", "content": "str", "test": "str",
                          "timeout": "int"}},
    "file_patch": {"args": {"path": "str", "old": "str", "new": "str"}},
    "file_delete": {"args": {"path": "str", "recursive": "bool"}},
    "http": {"args": {"url": "str", "method": "str", "headers": "dict",
                      "body": "str", "timeout": "int"}},
    "search": {"args": {"query": "str", "max_results": "int"}},
    "browser": {"args": {"url": "str"}},
    "screen_capture": {"args": {"path": "str"}},
    "screen_ocr": {"args": {"path": "str", "max_chars": "int"}},
    "window_list": {"args": {"limit": "int"}},
    "window_focus": {"args": {"title": "str"}},
    "window_close": {"args": {"title": "str"}},
    "mouse_click": {"args": {"x": "int", "y": "int", "button": "str",
                             "clicks": "int"}},
    "mouse_move": {"args": {"x": "int", "y": "int"}},
    "keyboard_type": {"args": {"text": "str", "interval": "float"}},
    "keyboard_hotkey": {"args": {"keys": "list"}},
    "app_launch": {"args": {"app": "str"}},
    "ui_tree": {"args": {"window": "str", "depth": "int", "limit": "int"}},
    "ui_click": {"args": {"window": "str", "name": "str",
                          "control_type": "str", "index": "int"}},
    "ui_type": {"args": {"window": "str", "name": "str",
                         "text": "str", "control_type": "str"}},
    "vision_locate": {"args": {"target": "str", "path": "str"}},
    "vision_click": {"args": {"target": "str", "path": "str"}},
    "browser_open": {"args": {"url": "str", "headless": "bool"}},
    "browser_goto": {"args": {"url": "str"}},
    "browser_snapshot": {"args": {"max_chars": "int"}},
    "browser_click": {"args": {"selector": "str", "text": "str"}},
    "browser_fill": {"args": {"selector": "str", "text": "str"}},
    "browser_press": {"args": {"key": "str"}},
    "browser_screenshot": {"args": {"path": "str"}},
    "mcp_call": {"args": {"server": "str", "tool": "str",
                            "arguments": "dict", "config": "str"}},
    "browser_flow": {"args": {"url": "str", "fill_selector": "str",
                                  "fill_text": "str", "click_selector": "str",
                                  "snapshot": "bool"}},
    "browser_eval": {"args": {"js": "str"}},
    "browser_close": {"args": {}},
    "click_target": {"args": {"window": "str", "target": "str",
                              "control_type": "str"}},
    "record_start": {"args": {"name": "str"}},
    "record_stop": {"args": {"name": "str"}},
    "record_replay": {"args": {"name": "str", "path": "str",
                               "speed": "float"}},
    "record_list": {"args": {}},
}
_DESTRUCTIVE = re.compile(
    r"(rm\s+-[a-z]*r|rmdir\s+/s|del\s+/[a-z]*[fqs]|format\s+[a-z]:|"
    r"mkfs|diskpart|shutdown|reboot|reg\s+delete|git\s+push|"
    r"git\s+reset\s+--hard|git\s+clean\s+-[a-z]*f|drop\s+table|"
    r"remove-item.*-recurse|rd\s+/s|taskkill\s+/f)", re.I)


def _audit_lock_path() -> Path:
    return AUDIT_FILE.with_suffix(".lock")


class _AuditLock:
    """审计链跨进程互斥：读 prev 与追加必须在同一锁内。"""

    def __enter__(self):
        _audit_lock_path().parent.mkdir(parents=True, exist_ok=True)
        self._f = _audit_lock_path().open("a+b")
        try:
            import msvcrt
            self._f.seek(0)
            msvcrt.locking(self._f.fileno(), msvcrt.LK_LOCK, 1)
        except Exception:  # noqa: BLE001
            pass
        return self

    def __exit__(self, *exc):
        try:
            import msvcrt
            self._f.seek(0)
            msvcrt.locking(self._f.fileno(), msvcrt.LK_UNLCK, 1)
        except Exception:  # noqa: BLE001
            pass
        try:
            self._f.close()
        except Exception:  # noqa: BLE001
            pass
        return False


def _audit(row: dict) -> str:
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)
    with _AuditLock():
        prev = ""
        try:
            if AUDIT_FILE.is_file():
                with AUDIT_FILE.open("rb") as f:
                    f.seek(0, 2)
                    size = f.tell()
                    f.seek(max(0, size - 8192))
                    for line in f.read().decode("utf-8", "replace").splitlines()[::-1]:
                        try:
                            prev = str(json.loads(line).get("hash") or "")
                            break
                        except Exception:
                            continue
        except Exception:
            prev = ""
        base = {k: v for k, v in row.items() if k != "hash"}
        base["prev_hash"] = prev
        base["ts"] = float(base.get("ts") or time.time())
        raw = json.dumps(base, ensure_ascii=False, sort_keys=True)
        base["hash"] = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        try:
            with AUDIT_FILE.open("a", encoding="utf-8") as f:
                f.write(json.dumps(base, ensure_ascii=False) + chr(10))
        except Exception:
            pass
        return base["hash"]


def repair_audit() -> dict:
    """在锁内重算审计哈希链，保留全部行；先备份。"""
    with _AuditLock():
        if not AUDIT_FILE.is_file():
            return {"ok": True, "rows": 0, "repaired": 0}
        import shutil
        bak = AUDIT_FILE.with_name(AUDIT_FILE.name + ".bak_" +
                                   time.strftime("%Y%m%d_%H%M%S"))
        shutil.copy2(AUDIT_FILE, bak)
        rows = []
        for line in AUDIT_FILE.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except Exception:  # noqa: BLE001
                continue
        prev = ""
        fixed = 0
        out = []
        for row in rows:
            base = {k: v for k, v in row.items() if k != "hash"}
            base["prev_hash"] = prev
            raw = json.dumps(base, ensure_ascii=False, sort_keys=True)
            new_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()
            if str(row.get("hash")) != new_hash:
                fixed += 1
            base["hash"] = new_hash
            out.append(json.dumps(base, ensure_ascii=False))
            prev = new_hash
        tmp = AUDIT_FILE.with_suffix(".repair.tmp")
        tmp.write_text(chr(10).join(out) + chr(10), encoding="utf-8")
        tmp.replace(AUDIT_FILE)
        return {"ok": True, "rows": len(out), "repaired": fixed,
                "backup": str(bak)}


def _res(ok, answer, evidence=None, stop="ok", changed=None, meta=None):
    ev = list(evidence or [])
    return {
        "schema": "dgtf.engine.result.v1", "name": "sa_core", "ok": bool(ok),
        "answer": str(answer or ""), "backend": "sa_core",
        "stop_reason": stop,
        "lanes": {"1": {"lane": "1", "title": "动作治理",
                        "status": "done" if ok else "error",
                        "output": str(answer or "")[:1200],
                        "tool_events": len(ev), "summary": ""}},
        "attempts": [{"backend": "sa_core", "ok": bool(ok),
                      "note": "action_governor", "ms": 0}],
        "evidence": ev, "tools": max(1, len(ev)),
        "changed": list(changed or []), "tokens": 0, "plan": {},
        "meta": {"engine": "sa_core", "native_control": "action_governor",
                 **(meta or {})},
        "output": str(answer or ""), "events": [], "fallback_from": "", "ms": 0,
    }


def _safe_args(tool: str, args: dict):
    spec = TOOLS[tool]["args"]
    out = {}
    errs = []
    for k, typ in spec.items():
        v = (args or {}).get(k)
        if v is None:
            continue
        if typ == "str" and not isinstance(v, str):
            errs.append(k + " 必须是字符串")
        elif typ == "int" and not isinstance(v, int):
            errs.append(k + " 必须是整数")
        elif typ == "bool" and not isinstance(v, bool):
            errs.append(k + " 必须是布尔")
        elif typ == "dict" and not isinstance(v, dict):
            errs.append(k + " 必须是对象")
        elif typ == "float" and not isinstance(v, (int, float)):
            errs.append(k + " 必须是数字")
        elif typ == "list" and not isinstance(v, list):
            errs.append(k + " 必须是数组")
        else:
            out[k] = v
    return out, errs


def classify(tool: str, args: dict, task: str) -> str:
    if tool in ("file_read", "search"):
        return "read"
    if tool in ("screen_capture", "screen_ocr", "window_list", "ui_tree",
                "vision_locate", "browser_snapshot", "browser_status",
                "browser_screenshot", "browser_open", "browser_goto"):
        return "read"
    if tool == "browser_flow":
        return "interactive"
    if tool in ("browser_click", "browser_fill", "browser_press"):
        _txt = str(args.get("text") or args.get("key") or "") + str(
            args.get("selector") or "")
        if any(k in _txt for k in ("删除", "购买", "支付", "发送", "提交",
                                   "确认", "注销", "解绑")):
            return "destructive"
        return "interactive"
    if tool == "browser_eval":
        return "execute"
    if tool == "record_list":
        return "read"
    if tool in ("record_start", "record_stop", "record_replay"):
        return "interactive"
    if tool == "click_target":
        _t = str(args.get("target") or "")
        if any(k in _t for k in ("删除", "关闭", "卸载", "格式化", "关机",
                                 "重启", "退出", "清空", "注销", "支付",
                                 "购买")):
            return "destructive"
        return "interactive"
    if tool == "vision_click":
        _t = str(args.get("target") or "")
        if any(k in _t for k in ("删除", "关闭", "卸载", "格式化", "关机",
                                 "重启", "退出", "清空", "注销")):
            return "destructive"
        return "interactive"
    if tool == "window_close":
        return "destructive"
    if tool == "ui_click":
        _n = str(args.get("name") or "")
        if any(k in _n for k in ("删除", "关闭", "卸载", "格式化", "关机",
                                 "重启", "退出", "清空", "注销")):
            return "destructive"
        return "interactive"
    if tool == "ui_type":
        return "interactive"
    if tool in ("window_focus", "mouse_click", "mouse_move",
                "keyboard_type", "keyboard_hotkey"):
        if tool == "keyboard_hotkey":
            keys = [str(k).lower() for k in (args.get("keys") or [])]
            if "alt" in keys and "f4" in keys:
                return "destructive"
        return "interactive"
    if tool == "app_launch":
        return "execute"
    if tool == "shell":
        return "destructive" if _DESTRUCTIVE.search(str(args.get("command") or "")) else "execute"
    if tool == "file_delete":
        return "destructive"
    if tool == "file_write":
        p = Path(str(args.get("path") or "")).expanduser()
        if p.exists() and not args.get("append"):
            return "destructive"
        return "write"
    if tool in ("http", "browser"):
        return "network"
    if tool == "mcp_call":
        _tn = str(args.get("tool") or "")
        _inner = dict(args.get("arguments") or {})
        _read_tools = {
            "desktop_windows", "desktop_capture", "desktop_ocr",
            "desktop_focus", "desktop_ui_tree", "desktop_ui_get_text",
            "sa_browser_page", "sa_browser_url",
            "sa_browser_tabs", "sa_browser_screenshot", "sa_file_read",
            "sa_status", "sa_facts", "sa_memory_search",
            "sa_memory_health", "sa_daily_brief"}
        if _tn == "desktop_process":
            _act = str(_inner.get("action") or "list").lower()
            return "read" if _act == "list" else "execute"
        if _tn in _read_tools:
            return "read"
        if _tn in ("desktop_shell", "desktop_cmd", "desktop_pwsh",
                   "desktop_run"):
            _cmd = str(_inner.get("command") or "")
            return ("destructive" if _DESTRUCTIVE.search(_cmd) else "execute")
        if _tn in ("desktop_click", "desktop_type", "desktop_hotkey",
                   "desktop_ui_set_text", "desktop_ui_click",
                   "sa_browser_page_click", "sa_browser_page_type",
                   "sa_browser_new_tab", "sa_browser_close_tab"):
            return "interactive"
        if _tn in ("sa_file_write", "sa_file_append"):
            return "write"
        return "write"
    return "write"


def split_task_steps(text: str):
    """把显式“然后/接着/随后”复合任务拆成 2–4 步；否则返回空。"""
    t = str(text or "")
    if not any(k in t for k in ("然后", "接着", "随后")):
        return []
    parts = re.split(r"[，,。;；]?\s*(?:然后|接着|随后)\s*[，,]?", t)
    steps = [x.strip() for x in parts if len(x.strip()) >= 3]
    if 2 <= len(steps) <= 4:
        return steps
    return []


def is_air_spin_text(text: str) -> bool:
    """重试提示类空转：没有任何可执行动作词。"""
    t = str(text or "")
    if not any(k in t for k in ("证据先行重试", "补证提示", "重试提示",
                                "重试策略")):
        return False
    _action = ("运行", "执行", "读取", "写入", "修改", "创建", "删除",
               "打开", "调用", "搜索", "查一下", "安装", "下载", "上传",
               "启动", "关闭", "点击", "输入", "按键", "截屏", "截图")
    return not any(k in t for k in _action)


def fast_plan(task: str):
    """确定性快路径：常见自然语言直接映射工具，避免 LLM 误选 + 降低延迟。"""
    t = str(task or "").strip()
    if not t or len(t) > 4000:
        # 自主循环会把环境异常/历史经验拼进任务，800 字上限会让快计划失效。
        return None
    # 操作录制/回放
    if re.search(r"(停止录制|结束录制|停止录像)", t):
        return {"tool": "record_stop", "args": {}, "reason": "fast:record_stop"}
    m = re.search(r"(?:开始录制|开始录像|录制操作)\s*[：:]?\s*(.*)$", t)
    if m:
        return {"tool": "record_start", "args": {"name": m.group(1).strip()[:60]},
                "reason": "fast:record_start"}
    m = re.search(r"(?:回放录制|回放操作|回放录像)\s*[：:]?\s*(.*)$", t)
    if m:
        return {"tool": "record_replay", "args": {"name": m.group(1).strip()[:80]},
                "reason": "fast:record_replay"}
    if re.search(r"(列出录制|录制列表|有哪些录制)", t):
        return {"tool": "record_list", "args": {}, "reason": "fast:record_list"}
    # 多策略点击：UIA → 视觉
    m = re.search(r"在\s*([^，,。]+?)\s*智能点击\s*([^，,。]+?)\s*$", t)
    if m:
        return {"tool": "click_target",
                "args": {"window": m.group(1).strip(),
                         "target": m.group(2).strip()},
                "reason": "fast:click_target"}
    m = re.search(r"智能点击\s*([^，,。]+?)\s*$", t)
    if m:
        return {"tool": "click_target",
                "args": {"window": "", "target": m.group(1).strip()},
                "reason": "fast:click_target"}
    # 视觉定位/视觉点击必须先于通用「点击」匹配
    m = re.search(r"(?:视觉点击|找到并点击|看屏幕点击)\s*[：:]?\s*(.+)$", t)
    if m:
        return {"tool": "vision_click", "args": {"target": m.group(1).strip()},
                "reason": "fast:vision_click"}
    m = re.search(r"(?:视觉定位|找到屏幕上的|定位屏幕上的)\s*[：:]?\s*(.+)$", t)
    if m:
        return {"tool": "vision_locate", "args": {"target": m.group(1).strip()},
                "reason": "fast:vision_locate"}
    # 浏览器自动化
    # 历史语义：显式“用浏览器打开/浏览器访问”仍走 browser_open。
    _m_open = re.search(
        r"(?:用浏览器打开|浏览器打开|浏览器访问|打开浏览器访问)\s*[：:]?\s*"
        r"(https?://[^\s，,。；;]+)", t)
    if _m_open:
        return {"tool": "browser_open",
                "args": {"url": _m_open.group(1).strip()},
                "reason": "fast:browser_open"}
    m = re.search(r"(?:用浏览器打开|浏览器打开|浏览器访问|打开)\s*[：:]?\s*"
                  r"((?:file|https?)://[^\s，,。；;]+)", t)
    if m:
        _url = m.group(1).strip().rstrip("，,。；;")
        _mf = re.search(r"(?:填写|输入)\s*([#.][A-Za-z0-9_-]+)\s*"
                        r"(?:为|：|:)\s*([^，,。；;\s]+)", t)
        _mc = re.search(r"(?:点击|单击)\s*([#.][A-Za-z0-9_-]+)", t)
        if _mf and _mc:
            return {"tool": "browser_flow",
                    "args": {"url": _url,
                             "fill_selector": _mf.group(1),
                             "fill_text": _mf.group(2),
                             "click_selector": _mc.group(1),
                             "snapshot": True},
                    "reason": "fast:browser_flow"}
        return {"tool": "browser_goto",
                "args": {"url": _url},
                "reason": "fast:browser_goto"}
    m = re.search(r"(?:填写|输入)\s*([#.][A-Za-z0-9_-]+)\s*"
                  r"(?:为|：|:)\s*([^，,。；;\s]+)", t)
    if m:
        return {"tool": "browser_fill",
                "args": {"selector": m.group(1), "text": m.group(2)},
                "reason": "fast:browser_fill"}
    m = re.search(r"(?:点击|单击)\s*([#.][A-Za-z0-9_-]+)", t)
    if m:
        return {"tool": "browser_click", "args": {"selector": m.group(1)},
                "reason": "fast:browser_click"}
    if re.search(r"(返回结果|读取结果|读取网页|网页内容|网页标题)", t):
        return {"tool": "browser_snapshot", "args": {"max_chars": 8000},
                "reason": "fast:browser_snapshot"}
    if re.search(r"(关闭浏览器|关掉浏览器)", t):
        return {"tool": "browser_close", "args": {}, "reason": "fast:browser_close"}
    if re.search(r"(浏览器截图|网页截图)", t):
        return {"tool": "browser_screenshot", "args": {}, "reason": "fast:browser_screenshot"}
    m = re.search(r"(?:用浏览器打开|浏览器访问|浏览器打开|打开浏览器访问)\s*[：:]?\s*(https?://\S+)", t)
    if m:
        return {"tool": "browser_open", "args": {"url": m.group(1).strip()},
                "reason": "fast:browser_open"}
    if re.search(r"(?:打开浏览器)$", t.strip()):
        return {"tool": "browser_open", "args": {}, "reason": "fast:browser_open"}
    m = re.search(r"(?:网页点击|点击网页上的|浏览器点击)\s*[：:]?\s*(.+)$", t)
    if m:
        return {"tool": "browser_click", "args": {"text": m.group(1).strip()},
                "reason": "fast:browser_click"}
    m = re.search(r"(?:网页输入|浏览器输入)\s*([^\s，,。]+)\s*[：:]\s*(.+)$", t)
    if m:
        return {"tool": "browser_fill",
                "args": {"selector": m.group(1).strip(), "text": m.group(2).strip()},
                "reason": "fast:browser_fill"}
    if re.search(r"(读取网页|网页内容|网页标题|当前网页)", t):
        return {"tool": "browser_snapshot", "args": {"max_chars": 8000},
                "reason": "fast:browser_snapshot"}
    # UI Automation：读取控件 / 按控件名点击 / 写入输入框
    if re.search(r"(列出|读取|查看).*(控件|界面|按钮)", t):
        m = re.search(r"(?:列出|读取|查看)\s*(.+?)\s*(?:的)?(?:控件|界面|按钮)", t)
        _w = m.group(1).strip() if m else ""
        _w = _w.replace("窗口", "").strip().rstrip("的").strip()
        return {"tool": "ui_tree",
                "args": {"window": _w, "depth": 5, "limit": 300},
                "reason": "fast:ui_tree"}
    m = re.search(r"在\s*([^，,。]+?)\s*(?:窗口)?(?:中|里)?\s*点击\s*([^，,。]+?)\s*$", t)
    if m:
        return {"tool": "ui_click",
                "args": {"window": m.group(1).strip(),
                         "name": m.group(2).strip(),
                         "control_type": "Button"},
                "reason": "fast:ui_click"}
    m = re.search(r"点击(?:按钮)?\s*([^，,。]+?)\s*(?:按钮)?\s*$", t)
    if m:
        return {"tool": "ui_click",
                "args": {"window": "", "name": m.group(1).strip(),
                         "control_type": "Button"},
                "reason": "fast:ui_click"}
    m = re.search(r"在\s*([^，,。]+?)\s*(?:窗口)?(?:中|里)?\s*输入\s*[：:]?\s*(.+)$", t)
    if m:
        return {"tool": "ui_type",
                "args": {"window": m.group(1).strip(), "name": "",
                         "control_type": "Edit", "text": m.group(2).strip()},
                "reason": "fast:ui_type"}
    # 视觉定位/视觉点击（无 UIA 兜底）
    m = re.search(r"(?:视觉点击|找到并点击|看屏幕点击)\s*[：:]?\s*(.+)$", t)
    if m:
        return {"tool": "vision_click", "args": {"target": m.group(1).strip()},
                "reason": "fast:vision_click"}
    m = re.search(r"(?:视觉定位|找到屏幕上的|定位屏幕上的)\s*[：:]?\s*(.+)$", t)
    if m:
        return {"tool": "vision_locate", "args": {"target": m.group(1).strip()},
                "reason": "fast:vision_locate"}
    # 桌面截屏/OCR
    if re.search(r"(识别屏幕|屏幕文字|OCR|读取屏幕)", t, re.I):
        return {"tool": "screen_ocr", "args": {}, "reason": "fast:screen_ocr"}
    # 并行只读快路径：同时查看上下文/窗口/进程
    if re.search(r"(同时|并行).{0,12}(上下文|窗口|进程)", t):
        _tasks = [{"tool": "desktop_context", "args": {}},
                  {"tool": "desktop_windows", "args": {}}]
        if "进程" in t:
            _tasks.append({"tool": "desktop_process",
                           "args": {"action": "list"}})
        return {"tool": "mcp_call",
                "args": {"server": "sa-desktop",
                         "tool": "desktop_parallel",
                         "arguments": {"tasks": _tasks}},
                "reason": "fast:desktop_parallel"}
    # 情境感知快路径：现在在做什么 / 当前窗口 / 环境上下文
    if re.search(r"(现在在做什么|当前窗口是什么|看看我在做什么|环境上下文|当前上下文)", t):
        return {"tool": "mcp_call",
                "args": {"server": "sa-desktop", "tool": "desktop_context",
                         "arguments": {}},
                "reason": "fast:desktop_context"}
    # 录屏快路径：录屏 N 秒 / 开始录屏 / 停止录屏
    m = re.search(r"录屏\s*(\d+)\s*秒", t)
    if m:
        return {"tool": "mcp_call",
                "args": {"server": "sa-desktop", "tool": "desktop_record",
                         "arguments": {"action": "clip",
                                       "seconds": int(m.group(1))}},
                "reason": "fast:record_clip"}
    if re.search(r"开始录屏", t):
        return {"tool": "mcp_call",
                "args": {"server": "sa-desktop", "tool": "desktop_record",
                         "arguments": {"action": "start"}},
                "reason": "fast:record_start"}
    if re.search(r"停止录屏", t):
        return {"tool": "mcp_call",
                "args": {"server": "sa-desktop", "tool": "desktop_record",
                         "arguments": {"action": "stop"}},
                "reason": "fast:record_stop"}
    # 统一终端快路径：用终端/命令行 运行 ...
    m = re.search(r"用\s*(?:终端|命令行)\s*(?:运行|执行)\s*[：:]?[ \t]*([^\r\n]+)", t)
    if m:
        return {"tool": "mcp_call",
                "args": {"server": "sa-desktop", "tool": "desktop_run",
                         "arguments": {"shell": "auto",
                                       "command": m.group(1).strip()}},
                "reason": "fast:desktop_run"}
    # 显式 shell 快路径：用 PowerShell/cmd 运行/执行 ...
    m = re.search(r"用\s*(?:PowerShell|powershell|pwsh|pws)\s*(?:运行|执行)\s*[：:]?[ \t]*([^\r\n]+)", t)
    if m:
        return {"tool": "mcp_call",
                "args": {"server": "sa-desktop", "tool": "desktop_pwsh",
                         "arguments": {"command": m.group(1).strip()}},
                "reason": "fast:uia_pwsh"}
    m = re.search(r"用\s*(?:cmd|CMD|命令提示符)\s*(?:运行|执行)\s*[：:]?[ \t]*([^\r\n]+)", t)
    if m:
        return {"tool": "mcp_call",
                "args": {"server": "sa-desktop", "tool": "desktop_cmd",
                         "arguments": {"command": m.group(1).strip()}},
                "reason": "fast:uia_cmd"}
    # 原生 UIA 直控快路径：读控件树 / 读文本 / 设文本 / 点控件
    m = re.search(r"(?:读取|列出|查看)\s*窗口\s*([^\s，,。]+)\s*(?:的)?\s*控件", t)
    if m:
        return {"tool": "mcp_call",
                "args": {"server": "sa-desktop", "tool": "desktop_ui_tree",
                         "arguments": {"title": m.group(1).strip()}},
                "reason": "fast:uia_tree"}
    m = re.search(r"(?:读取|获取|查看)\s*窗口\s*([^\s，,。]+)\s*(?:的)?\s*(?:文本|内容)", t)
    if m:
        return {"tool": "mcp_call",
                "args": {"server": "sa-desktop", "tool": "desktop_ui_get_text",
                         "arguments": {"title": m.group(1).strip()}},
                "reason": "fast:uia_get_text"}
    m = re.search(r"(?:设置|写入|输入)\s*窗口\s*([^\s，,。]+)\s*(?:的)?\s*(?:文本|内容)\s*(?:为|：|:)[ \t]*([^\r\n]+)", t)
    if m:
        return {"tool": "mcp_call",
                "args": {"server": "sa-desktop", "tool": "desktop_ui_set_text",
                         "arguments": {"title": m.group(1).strip(),
                                       "text": m.group(2).strip()}},
                "reason": "fast:uia_set_text"}
    m = re.search(r"点击\s*窗口\s*([^\s，,。]+)\s*(?:的)?\s*(.+)$", t, re.S)
    if m:
        return {"tool": "mcp_call",
                "args": {"server": "sa-desktop", "tool": "desktop_ui_click",
                         "arguments": {"title": m.group(1).strip(),
                                       "name": m.group(2).strip()}},
                "reason": "fast:uia_click"}
    # MCP 工具直调：调用 MCP 工具 sa-desktop.desktop_windows [参数 {...}]
    m = re.search(
        r"(?:调用|使用|走)\s*MCP\s*工具\s*[：:]?\s*([A-Za-z0-9_.-]+?)"
        r"\s*[./]\s*([A-Za-z0-9_-]+)\s*(?:参数\s*[：:]?\s*(\{.*?\}))?",
        t, re.S | re.I)
    if m:
        _args = {}
        try:
            if m.group(3):
                _args = json.loads(m.group(3))
            elif m.group(3) is not None:
                raise ValueError("mcp_args_empty")
        except Exception:
            return None
        return {"tool": "mcp_call",
                "args": {"server": m.group(1), "tool": m.group(2),
                         "arguments": _args},
                "reason": "fast:mcp_call"}
    # 联网检索：搜索/查一下 <query>
    m = re.search(r"(?:搜索|搜一下|查一下|上网查|检索)\s*[：:]?\s*(.+)$", t)
    if m and len(m.group(1).strip()) >= 2:
        return {"tool": "search",
                "args": {"query": m.group(1).strip()[:200], "max_results": 5},
                "reason": "fast:search"}
    if re.search(r"(截屏|截图|看一下屏幕|屏幕截图|看看屏幕)", t):
        return {"tool": "screen_capture", "args": {}, "reason": "fast:screen_capture"}
    if re.search(r"(列出窗口|窗口列表|有哪些窗口)", t):
        return {"tool": "window_list", "args": {}, "reason": "fast:window_list"}
    m = re.search(r"(?:切换到|切到|激活|聚焦)\s*窗口\s*[：:]?\s*(.+)$", t)
    if m:
        return {"tool": "window_focus", "args": {"title": m.group(1).strip()},
                "reason": "fast:window_focus"}
    m = re.search(r"(?:关闭|关掉)窗口\s*[：:]?\s*(.+)$", t)
    if m:
        return {"tool": "window_close", "args": {"title": m.group(1).strip()},
                "reason": "fast:window_close"}
    m = re.search(r"(?:双击|右键|点击|单击|click)\s*[（(]?\s*(\d+)\s*[,， ]\s*(\d+)\s*[）)]?", t, re.I)
    if m:
        return {"tool": "mouse_click",
                "args": {"x": int(m.group(1)), "y": int(m.group(2)),
                         "button": "right" if "右键" in t else "left",
                         "clicks": 2 if "双击" in t else 1},
                "reason": "fast:mouse_click"}
    m = re.search(r"(?:输入文字|键入|打字)\s*[：:]?\s*(.+)$", t, re.S)
    if m:
        return {"tool": "keyboard_type",
                "args": {"text": m.group(1).strip()[:2000]},
                "reason": "fast:keyboard_type"}
    m = re.search(r"(?:按下|按键|快捷键)\s*[：:]?\s*([A-Za-z0-9+＋ ]+)$", t)
    if m:
        keys = [x.strip().lower().replace("＋", "+") for x in
                re.split(r"[+＋]", m.group(1)) if x.strip()]
        if keys:
            return {"tool": "keyboard_hotkey", "args": {"keys": keys},
                    "reason": "fast:keyboard_hotkey"}
    m = re.search(r"(?:启动应用|打开应用)\s*[：:]?\s*(.+)$", t, re.S)
    if m:
        return {"tool": "app_launch", "args": {"app": m.group(1).strip()[:500]},
                "reason": "fast:app_launch"}
    m = re.search(r"(?:打开|启动|运行)\s*(记事本|计算器|画图|资源管理器|cmd|powershell|浏览器|任务管理器)", t, re.I)
    if m:
        app = {"记事本": "notepad", "计算器": "calc", "画图": "mspaint",
               "资源管理器": "explorer", "cmd": "cmd",
               "powershell": "powershell", "浏览器": "msedge",
               "任务管理器": "taskmgr"}.get(m.group(1).lower(), m.group(1))
        return {"tool": "app_launch", "args": {"app": app},
                "reason": "fast:app_launch"}
    # 精确小补丁：修复 <path>：把「old」替换为「new」
    m = re.search(
        r"(?:修复|修改)\s*([^\s，,。；;]+)\s*(?:的)?(?:内容)?\s*[：:]\s*"
        r"(?:把|将)\s*「(.+?)」\s*(?:替换为|改为)\s*「(.+?)」", t, re.S)
    if m:
        return {"tool": "file_patch",
                "args": {"path": m.group(1).strip(),
                         "old": m.group(2), "new": m.group(3)},
                "reason": "fast:file_patch"}
    # 无引号补丁：修改 <path> 的内容：把 A 改成 B
    m = re.search(
        r"(?:修复|修改|更新)\s*([^\s，,。；;：:]+)[^\n：:]{0,24}[：:]"
        r".*?(?:把|将)\s*[「\"']?([^\s，,。；;「」\"']+)[」\"']?\s*"
        r"(?:改成|改为|替换为)\s*[「\"']?([^\s，,。；;「」\"']+)",
        t, re.S)
    if m:
        return {"tool": "file_patch",
                "args": {"path": m.group(1).strip(),
                         "old": m.group(2), "new": m.group(3)},
                "reason": "fast:file_patch_unquoted"}
    # 单步多动作：写文件 + 运行测试（一个目标内完成代码闭环）
    m = re.search(
        r"(?:创建|新建|写入)(?:一个|个)?(?:文件|文本)?\s*[：:]?\s*"
        r"([^\s，,。；;]+)\s*[，,]?\s*(?:内容(?:是|写|为|：|:)?\s*)"
        r"(.+?)\s*(?:并|然后|最后)\s*(?:运行|执行)(?:命令)?\s*[：:]\s*(.+)$",
        t, re.S)
    if m:
        _path = m.group(1).strip().strip('"')
        _content = re.split(r"\n\s*(?:成功标准|环境异常|历史经验|要求)\s*[：:]",
                            m.group(2).strip(), maxsplit=1)[0].strip()
        _test = m.group(3).strip().splitlines()[0].strip()
        _test = re.sub(r"^(?:并|然后|最后)\s*", "", _test)
        if _path and _content and _test:
            return {"tool": "write_run",
                    "args": {"path": _path, "content": _content,
                             "test": _test, "timeout": 120},
                    "reason": "fast:write_run"}
    # 文件写入：创建/新建/写入/写 一个文件 <path>，内容 <text>
    m = re.search(
        r"(?:创建|新建|写入|写)(?:一个|个)?(?:文件|文本)?\s*[：:]?\s*"
        r"([^\s，,。；;]+)\s*[，,]?\s*(?:内容(?:是|写|为|：|:)?\s*)(.+)",
        t, re.S)
    if m:
        path = m.group(1).strip().strip('"')
        content = m.group(2).strip()
        # 自主任务尾部会拼成功标准/环境异常/历史经验；文件内容必须截断。
        content = re.split(r"\n\s*(?:成功标准|环境异常|历史经验|要求)\s*[：:]",
                           content, maxsplit=1)[0].strip()
        content = re.sub(r"[。；;]\s*(?:确认执行|确认交付)?\s*$", "", content).strip()
        if path and content:
            return {"tool": "file_write",
                    "args": {"path": path, "content": content},
                    "reason": "fast:file_write"}
    _goal_part = re.split(r"环境异常|历史经验|成功标准", t)[0]
    # DSH 巡检：只查宿主进程 + 端口，命令永远 exit 0，避免“进程名不存在”误判失败。
    if re.search(r"DSH", _goal_part, re.I) and re.search(
            r"(巡检|检查|状态|执行端|守护|恢复)", _goal_part):
        _ps = ("Get-Process -Name 'DeepSeek Harness' -ErrorAction SilentlyContinue "
               "| Select-Object Name,Id,StartTime; "
               "Get-NetTCPConnection -LocalPort 63262 -ErrorAction SilentlyContinue "
               "| Select-Object State,OwningProcess; exit 0")
        return {"tool": "shell",
                "args": {"command": _ps, "timeout": 30},
                "reason": "fast:dsh_inspect"}
    # TODO/FIXME 扫描（只认目标段；自主任务尾部会拼历史经验，不能交叉污染）
    if re.search(r"TODO|FIXME", _goal_part, re.I) and re.search(
            r"(扫描|查找|盘点|统计|分类|清理|待修复|清单|审查|收敛)", _goal_part):
        _ps = ("Get-ChildItem -Path .\\dgtf_app,.\\dgtf_super_agent,\\.\\scripts,"
               ".\\dgtf_engine -Recurse -File -Include *.py,*.js,*.ts,*.md "
               "-ErrorAction SilentlyContinue | Select-String -Pattern 'TODO|FIXME' "
               "| Select-Object -First 300 | Format-Table -AutoSize; exit 0")
        return {"tool": "shell",
                "args": {"command": _ps, "timeout": 120},
                "reason": "fast:todo_scan_repo"}
    # 文件读取：优先匹配明确的“文件：<path>”，并校验路径形态。
    m = re.search(r"(?:读取|查看|打开)文件\s*[：:]?\s*([^\s，,。；;]+)", t)
    if m:
        _p = m.group(1).strip()
        _p = re.sub(r"^(?:目标说明|要求|成功标准)[：:]\s*", "", _p)
        if re.search(r"[./\\]|\.(?:py|md|json|txt|yaml|yml|log|png)$", _p):
            return {"tool": "file_read", "args": {"path": _p},
                    "reason": "fast:file_read"}
    # 直接带路径的读取：目标说明：读取 docs/xxx.md
    m = re.search(r"(?:读取|查看|打开)\s+([A-Za-z0-9_./\\-]+\.(?:py|md|json|txt|yaml|yml|log|png))", t)
    if m:
        return {"tool": "file_read", "args": {"path": m.group(1).strip()},
                "reason": "fast:file_read_path"}
    # 删除
    m = re.search(r"(?:删除|移除)(?:文件|目录|文件夹)\s*[：:]?\s*([^\s，,。；;]+)", t)
    if m:
        return {"tool": "file_delete",
                "args": {"path": m.group(1).strip(), "recursive": "目录" in t or "文件夹" in t},
                "reason": "fast:file_delete"}
    # 执行/运行命令：先兼容历史行首语法，再支持自主目标段“运行命令：...”
    m = re.search(r"^(?:请|帮我|给我|麻烦)?\s*(?:执行|运行|跑)(?:一下)?\s*"
                  r"(?:命令)?\s*[：:]?\s*(.+)$", t, re.S)
    if not m:
        m = re.search(r"(?:执行|运行|跑)(?:一下)?\s*(?:命令)?\s*[：:]\s*(.+)$",
                      _goal_part, re.S)
    if m:
        raw = m.group(1).strip()
        parts = [x.strip() for x in re.split(r"[；;]", raw) if x.strip()]
        parts = [re.split(r"并把|并返回|然后|，并|\s+并", x)[0].strip()
                 for x in parts]
        parts = [re.sub(r"(?:确认执行|绝对强制|强制执行)+\s*$", "", x).strip()
                 for x in parts]
        parts = [x for x in parts if x]
        if len(parts) > 1:
            try:
                _audit({"event": "multi_command", "steps": len(parts)})
            except Exception:  # noqa: BLE001
                pass
            cmd = "; ".join(parts)
        else:
            cmd = parts[0] if parts else ""
        if cmd:
            return {"tool": "shell", "args": {"command": cmd, "timeout": 60},
                    "reason": "fast:shell"}
    return None


def _retry_hint_lines(task: str) -> list:
    out = []
    for ln in str(task or "").splitlines():
        s = ln.strip()
        if s and ("运行时关键层缺失" in s or "补证据动作" in s
                  or "上轮失败层" in s):
            out.append(s[:500])
    return out[:5]


def _ensure_dotenv_keys() -> None:
    """App 自主线程不一定预先加载 .env；云端回退前兜底注入（不打印值）。"""
    import os as _os
    if (_os.getenv("DEEPSEEK_API_KEY") or _os.getenv("DGTF_API_KEY")
            or _os.getenv("OPENAI_API_KEY")):
        return
    _bases = [Path.cwd(), Path(__file__).resolve().parents[3]]
    for _b in _bases:
        _p = Path(_b) / ".env"
        if not _p.is_file():
            continue
        try:
            for _ln in _p.read_text(encoding="utf-8", errors="replace").splitlines():
                _s = _ln.strip()
                if not _s or _s.startswith("#") or "=" not in _s:
                    continue
                _k, _v = _s.split("=", 1)
                _k = _k.strip()
                _v = _v.strip().strip('"').strip("'")
                if _k and _v and _k not in _os.environ:
                    _os.environ[_k] = _v
        except Exception:  # noqa: BLE001
            pass
        return


def _is_transient_cloud_error(exc) -> bool:
    s = str(exc or "")
    # ★ 2026-12-21：402 / Payment Required 是**永久**错误（余额不足），重试
    #   3 次 × 30s 也不会成功，只会把 HTTP handler 卡住几分钟并让客户端
    #   RemoteDisconnected。只有限流/临时故障才退避重试。
    return any(k in s for k in ("429", "Too Many Requests", "rate limit",
                                "temporarily unavailable"))


def _cloud_complete_retry(cc, system: str, user: str):
    """云端 429/限流/临时故障退避重试；402 余额不足等永久错误立即抛出。"""
    import time as _t
    _last = None
    for _i in range(3):
        try:
            return cc.complete(system, user, json_mode=True)
        except Exception as exc:  # noqa: BLE001
            _last = exc
            if _i < 2 and _is_transient_cloud_error(exc):
                _t.sleep(1.5 * (_i + 1))
                continue
            raise
    raise _last or RuntimeError("cloud_retry_empty")


def _tool_playbook_hint(max_tools: int = 30) -> str:
    """把本机工具/命令手册注入规划上下文，让操作可复用、不靠临时猜。"""
    import json as _json
    from pathlib import Path as _P
    _cands = [_P.cwd() / "dgtf_memory" / "tool_playbook.json",
              _P(__file__).resolve().parents[3]
              / "dgtf_memory" / "tool_playbook.json"]
    for _p in _cands:
        try:
            if not _p.is_file():
                continue
            _d = _json.loads(_p.read_text(encoding="utf-8"))
            _rows = list(_d.get("tools") or [])
            if not _rows:
                return ""
            _lines = ["本机操作手册（熟记并按需选择）："]
            try:
                _g = _json.loads((_P.cwd() / "dgtf_memory" / "evolution" /
                                  "generation.json").read_text(
                                      encoding="utf-8"))
                _lines.insert(0, "SA 工程代际：第 %s 代（能力清单见 generation.json）"
                              % _g.get("generation"))
            except Exception:  # noqa: BLE001
                pass
            for _pr in list(_d.get("principles") or [])[:5]:
                _lines.append("原则：" + str(_pr))
            _lines.append("工具：")
            for _t in _rows[:max_tools]:
                _ex = ""
                try:
                    _ex = str((_t.get("examples") or [""])[0])
                except Exception:  # noqa: BLE001
                    _ex = ""
                _lines.append("- %s：%s；例：%s" % (
                    _t.get("name"), _t.get("purpose"), _ex))
            return chr(10).join(_lines)
        except Exception:  # noqa: BLE001
            continue
    return ""


_PB_CACHE = {"mtime": 0.0, "tools": {}, "rows": []}


def _playbook_data() -> dict:
    import json as _json
    from pathlib import Path as _P
    _cands = [_P.cwd() / "dgtf_memory" / "tool_playbook.json",
              _P(__file__).resolve().parents[3]
              / "dgtf_memory" / "tool_playbook.json"]
    for _p in _cands:
        try:
            if not _p.is_file():
                continue
            _mt = _p.stat().st_mtime
            if _PB_CACHE["tools"] and _PB_CACHE["mtime"] == _mt:
                return _PB_CACHE
            _d = _json.loads(_p.read_text(encoding="utf-8"))
            _rows = list(_d.get("tools") or [])
            _map = {str(x.get("name") or ""): x for x in _rows}
            _PB_CACHE.update({"mtime": _mt, "tools": _map, "rows": _rows})
            return _PB_CACHE
        except Exception:  # noqa: BLE001
            continue
    return _PB_CACHE


_PB_STATS = {"mtime": 0.0, "val": {}}


def playbook_stats() -> dict:
    """统计 playbook_preflight：总数/通过/拒绝/拒绝率/常见规则与错误。"""
    try:
        _mt = AUDIT_FILE.stat().st_mtime if AUDIT_FILE.is_file() else 0.0
        if _PB_STATS.get("val") and _PB_STATS.get("mtime") == _mt:
            return dict(_PB_STATS["val"])
        total = ok = rejected = 0
        _bg = _fg = 0
        rules, errors = {}, {}
        if AUDIT_FILE.is_file():
            for _ln in AUDIT_FILE.read_text(encoding="utf-8",
                                           errors="replace").splitlines():
                try:
                    _r = json.loads(_ln)
                except Exception:  # noqa: BLE001
                    continue
                if _r.get("event") != "playbook_preflight":
                    continue
                total += 1
                if _r.get("ok"):
                    ok += 1
                else:
                    rejected += 1
                if str(_r.get("path") or "") == "foreground":
                    _fg += 1
                elif str(_r.get("path") or "") == "background":
                    _bg += 1
                _rule = str(_r.get("rule") or "?")
                rules[_rule] = int(rules.get(_rule) or 0) + 1
                for _e in _r.get("errors") or []:
                    _k = str(_e)[:120]
                    errors[_k] = int(errors.get(_k) or 0) + 1
        _val = {"preflight_total": total, "ok": ok, "rejected": rejected,
                "background": _bg, "foreground": _fg,
                "path_classified": _bg + _fg,
                "background_rate": (round(_bg / (_bg + _fg), 4)
                                    if (_bg + _fg) else 0.0),
                "foreground_rate": (round(_fg / (_bg + _fg), 4)
                                    if (_bg + _fg) else 0.0),
                "reject_rate": (round(rejected / total, 4) if total else 0.0),
                "top_rules": sorted(rules.items(), key=lambda x: -x[1])[:10],
                "top_errors": sorted(errors.items(), key=lambda x: -x[1])[:10]}
        _PB_STATS.update({"mtime": _mt, "val": _val})
        return dict(_val)
    except Exception:  # noqa: BLE001
        return {"preflight_total": 0, "ok": 0, "rejected": 0,
                "reject_rate": 0.0, "top_rules": [], "top_errors": []}


def _execution_path(proposal: dict) -> str:
    """判断本次执行是后台原生路径还是前台截图/坐标路径。"""
    _t = str((proposal or {}).get("tool") or "")
    _a = ((proposal or {}).get("args") or {})
    _fg_mcp = {"desktop_capture", "desktop_ocr", "desktop_click",
               "desktop_type", "desktop_hotkey", "sa_browser_screenshot"}
    if _t == "mcp_call":
        return "foreground" if str(_a.get("tool") or "") in _fg_mcp \
            else "background"
    if _t in ("screen_capture", "screen_ocr", "mouse_click",
              "keyboard_hotkey", "keyboard_type", "vision_click"):
        return "foreground"
    return "background"


def _foreground_title() -> str:
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        hwnd = int(u.GetForegroundWindow())
        n = u.GetWindowTextLengthW(hwnd)
        if n <= 0:
            return ""
        b = ctypes.create_unicode_buffer(n + 1)
        u.GetWindowTextW(hwnd, b, n + 1)
        return str(b.value or "")
    except Exception:  # noqa: BLE001
        return ""


def _extract_window_title(text: str) -> str:
    import re as _re
    t = str(text or "")
    for pat in (r"窗口\s*[：:]?\s*[\"“]?([^\s，,。；;\"”]+)",
                r"[\"“]([^\"”]{2,80})[\"”]\s*窗口"):
        m = _re.search(pat, t)
        if m:
            return m.group(1).strip()
    return ""


def _repair_proposal(proposal: dict, task: str):
    """执行前确定性修复常见缺口；返回 (新提案, 修复说明)。"""
    _p = dict(proposal or {})
    if str(_p.get("tool") or "") != "mcp_call":
        return _p, ""
    _a = dict(_p.get("args") or {})
    _tn = str(_a.get("tool") or "")
    if _tn not in ("desktop_ui_tree", "desktop_ui_get_text",
                   "desktop_ui_set_text", "desktop_ui_click"):
        return _p, ""
    _inner = dict(_a.get("arguments") or {})
    if not str(_inner.get("title") or "").strip():
        _t = _extract_window_title(task)
        _src = "task"
        if not _t:
            _t = _foreground_title()
            _src = "foreground"
        if _t:
            _inner["title"] = _t
            _a["arguments"] = _inner
            _p["args"] = _a
            return _p, "filled_title_from_%s" % _src
    return _p, ""


def _playbook_validate(proposal: dict):
    """执行前强制按命令手册校验工具/参数；返回 (ok, errors, rule)。"""
    _p = proposal if isinstance(proposal, dict) else {}
    _tool = str(_p.get("tool") or "")
    _args = _p.get("args") if isinstance(_p.get("args"), dict) else {}
    _pb = _playbook_data()
    _tools = _pb.get("tools") or {}
    if _tool == "mcp_call":
        _srv = str(_args.get("server") or "")
        _tn = str(_args.get("tool") or "")
        _inner = _args.get("arguments") if isinstance(
            _args.get("arguments"), dict) else {}
        _rule = _tools.get(_tn) or _tools.get("mcp_call")
        _spec = "/".join(x for x in (_srv, _tn) if x)
        if _srv in ("sa-desktop", "sa-desktop-mcp") and _rule is None:
            return False, ["未知桌面 MCP 工具：%s" % _tn], _spec
        if _tn == "desktop_ui_tree" and not str(_inner.get("title") or "").strip():
            return False, ["desktop_ui_tree 缺少 title"], _spec
        if _tn == "desktop_ui_get_text":
            if not str(_inner.get("title") or "").strip():
                return False, ["desktop_ui_get_text 缺少 title"], _spec
        if _tn == "desktop_ui_set_text":
            if not str(_inner.get("title") or "").strip():
                return False, ["desktop_ui_set_text 缺少 title"], _spec
            if _inner.get("text") is None:
                return False, ["desktop_ui_set_text 缺少 text"], _spec
        if _tn == "desktop_ui_click":
            if not (str(_inner.get("name") or "").strip()
                    or str(_inner.get("automation_id") or "").strip()):
                return False, ["desktop_ui_click 缺少 name/automation_id"], _spec
        if _tn in ("desktop_run", "desktop_pwsh", "desktop_cmd"):
            if not str(_inner.get("command") or "").strip():
                return False, ["%s 缺少 command" % _tn], _spec
        if _tn == "desktop_office":
            _app = str(_inner.get("app") or "").lower()
            _act = str(_inner.get("action") or "status").lower()
            if _app not in ("excel", "word", "powerpoint", "xlsx", "xls",
                            "docx", "doc", "pptx"):
                return False, ["desktop_office app 不支持：%s" % _app], _spec
            if _act not in ("write", "read", "write_read", "status"):
                return False, ["desktop_office action 不支持：%s" % _act], _spec
            if _act in ("write", "read", "write_read") \
                    and not str(_inner.get("path") or "").strip():
                return False, ["desktop_office 缺少 path"], _spec
        return True, [], (_rule or {}).get("name") if _rule else _spec or "mcp_call"
    # 核心工具映射到手册中的等价命令
    _alias = {"shell": "desktop_run", "file_read": "sa_file_read",
              "file_write": "sa_file_write", "screen_capture": "desktop_capture",
              "screen_ocr": "desktop_ocr"}
    _rule_name = _alias.get(_tool)
    if _rule_name and _rule_name in _tools:
        if _tool == "shell" and not str(_args.get("command") or "").strip():
            return False, ["shell 缺少 command"], _rule_name
        if _tool in ("file_read", "file_write") \
                and not str(_args.get("path") or "").strip():
            return False, ["%s 缺少 path" % _tool], _rule_name
        return True, [], _rule_name
    return True, [], "core:%s" % _tool


def plan_action(task: str, ctx: dict):
    """LLM 只输出严格 JSON 提议；失败返回 (None, error)。"""
    _ensure_dotenv_keys()
    from dgtf_engine.sa.llm import OpenAICompatibleClient
    # ★ DNT L2：把三态证据读数前置到规划器上下文。
    #   undecided ⇒ 先只读取证，禁止猜写/删参数；commit ⇒ 可执行。
    _dnt_line = ""
    _dnt_trace = {}
    try:
        from dgtf_engine.sa.arch import dnt_phase as _dntp
        _dnt_ev = list((ctx or {}).get("evidence") or [])
        _dnt_plan = _dntp.plan(str(task), _dnt_ev)
        _dnt_trace = _dntp.trace(_dnt_plan)
        _dnt_state = str(_dnt_plan.get("state") or "undecided")
        if not _dnt_ev:
            # 无证据时不额外约束 planner（历史实测会返回空 tool）；trace 保留。
            _dnt_line = ""
        elif _dnt_state == "undecided":
            _dnt_line = ("DNT=undecided（support=%.2f）：当前无机器证据。"
                         "优先选择只读检查/取证工具；禁止猜测写、删、发布类参数。"
                         % float(_dnt_plan.get("support") or 0))
        elif _dnt_state == "pending":
            _dnt_line = ("DNT=pending（support=%.2f）：证据弱，"
                         "动作应补齐证据或做只读验证。"
                         % float(_dnt_plan.get("support") or 0))
        else:
            _dnt_line = ("DNT=commit（support=%.2f）：证据充分，可执行具体动作。"
                         % float(_dnt_plan.get("support") or 0))
    except Exception:  # noqa: BLE001
        _dnt_line = ""
    _mem_line = ""
    try:
        _mem_hits = list((ctx or {}).get("memory_hits") or [])
        if _mem_hits:
            _mem_line = "历史记忆（可复用）：" + "；".join(
                str(x)[:180] for x in _mem_hits[:3])
    except Exception:  # noqa: BLE001
        _mem_line = ""
    _hint_line = ""
    try:
        _hints = _retry_hint_lines(task)
        if _hints:
            _hint_line = ("上轮补证要求：" + "；".join(_hints[:4])
                          + "。必须实际执行任务要求的写/改/运行动作并留下机器证据，"
                            "不能只读取或只解释。")
    except Exception:  # noqa: BLE001
        _hint_line = ""
    system = (
        ((_dnt_line + chr(10)) if _dnt_line else "") +
        ((_mem_line + chr(10)) if _mem_line else "") +
        ((_hint_line + chr(10)) if _hint_line else "") +
        ((_tool_playbook_hint() + chr(10)) if _tool_playbook_hint() else "") +
        "你是动作规划器。只输出 JSON：{\"tool\":\"...\",\"args\":{...},"
        "\"reason\":\"...\"}。可用工具：shell{command,timeout,cwd}、"
        "file_read{path}、file_write{path,content,append}、"
        "file_delete{path,recursive}、http{url,method,headers,body,timeout}、"
        "search{query,max_results}、browser{url}、"
        "browser_open{url,headless}、browser_goto{url}、browser_snapshot{max_chars}、"
        "browser_fill{selector,text}、browser_click{selector,text}、browser_press{key}、"
        "browser_screenshot{path}、browser_close{}。"
        "没有可执行动作时输出 {\"tool\":\"\",\"args\":{}}。"
        "禁止编造参数；路径/命令必须具体。"
        "当前系统是 Windows 11，shell 默认 PowerShell/cmd；"
        "不要用 which/apt/brew/ls/cat/rm/chmod 等 POSIX 命令。"
        "操作 Windows 桌面控件时，优先用 mcp_call："
        "server=sa-desktop，tool=desktop_ui_tree/desktop_ui_get_text/"
        "desktop_ui_set_text/desktop_ui_click/desktop_process/"
        "desktop_cmd/desktop_pwsh/desktop_run/desktop_office/desktop_context；"
        "默认后台优先：能 UIA/进程/文件/COM/shell/HTTP 完成就不要前台截图或坐标点击；"
        "截图/录屏只作为证据或后台确实做不到时的回退，不要一上来就截屏。"
        "拿不准正确动作时 tool 输出空字符串，不要猜。")
    try:
        import os as _os
        _pt = float(_os.getenv("DGTF_PLANNER_TIMEOUT", "120") or 120)
        _pt = max(10.0, min(300.0, _pt))
        # 默认本地 planner 端点不可达时，不要把 tick 卡在 2×120s；
        # 本地只给一次较短机会，随后直接走云端回退。
        _local_default = not str(
            _os.getenv("DGTF_PLANNER_BASE_URL", "") or "").strip()
        if _local_default:
            _pt = min(_pt, 30.0)
        # ★ 规划器优先走 hybrid 本地车道，避免云端 402 / 余额依赖。
        _pbase = _os.getenv("DGTF_PLANNER_BASE_URL", "").strip()
        _pmodel = _os.getenv("DGTF_PLANNER_MODEL", "").strip()
        if not _pbase:
            # 纯本地默认：不 import App，保持 SA 内核与 App 解耦。
            _pbase = "http://127.0.0.1:8080/v1"
        if not _pmodel:
            _pmodel = "qwen3.6-35b-a3b"
        if _pbase:
            _os.environ.setdefault("DGTF_PLANNER_KEY", "local")
            c = OpenAICompatibleClient(base_url=_pbase, model=_pmodel,
                                       api_key_env="DGTF_PLANNER_KEY",
                                       timeout=_pt)
        else:
            c = OpenAICompatibleClient(timeout=_pt)
        raw = None
        _last = None
        _usage = {}
        _usage_model = ""
        _prefer_cloud = str(_os.getenv("DGTF_PLANNER_PREFER_CLOUD", ""))
        _prefer_cloud = (_prefer_cloud.strip().lower() in ("1", "true", "yes")
                         or bool((ctx or {}).get("prefer_cloud"))
                         or str(_os.getenv("DGTF_HYBRID_COST_POLICY", "")
                                ).strip().lower() == "speed")
        _cloud_used = False
        if not _prefer_cloud:
            _local_tries = 1 if _local_default else 2
            for _attempt in range(_local_tries):
                try:
                    raw = c.complete(system, "用户请求：\n" + str(task)[:4000],
                                     json_mode=True)
                    _usage = dict(getattr(c, "last_usage", {}) or {})
                    _usage_model = str(getattr(c, "model", "") or "")
                    break
                except Exception as exc:  # noqa: BLE001
                    _last = exc
                    if _attempt == 0:
                        import time as _t
                        _t.sleep(0.6)
        if raw is None:
            try:
                _cb = _os.getenv("DGTF_CLOUD_BASE_URL", "").strip() \
                    or "https://api.deepseek.com/v1"
                _cm = _os.getenv("DGTF_CLOUD_MODEL", "deepseek-chat").strip() \
                    or "deepseek-chat"
                _ck = _os.getenv("DGTF_CLOUD_KEY_ENV", "DEEPSEEK_API_KEY").strip() \
                    or "DEEPSEEK_API_KEY"
                cc = OpenAICompatibleClient(base_url=_cb, model=_cm,
                                           api_key_env=_ck, timeout=_pt)
                raw = _cloud_complete_retry(
                    cc, system, "用户请求：\n" + str(task)[:4000])
                _usage = dict(getattr(cc, "last_usage", {}) or {})
                _usage_model = str(getattr(cc, "model", "") or "")
                _cloud_used = True
            except Exception as exc:  # noqa: BLE001
                _last = exc
        if raw is None:
            raise _last or RuntimeError("planner_empty")
        try:
            i = str(raw).find("{")
            if i < 0:
                raise ValueError("planner_no_json")
            obj, _ = json.JSONDecoder().raw_decode(str(raw)[i:])
        except Exception:
            # 本地/云端返回被截断或非 JSON 时，用云端再补一次。
            if _cloud_used:
                raise
            _cb = _os.getenv("DGTF_CLOUD_BASE_URL", "").strip() \
                or "https://api.deepseek.com/v1"
            _cm = _os.getenv("DGTF_CLOUD_MODEL", "deepseek-chat").strip() \
                or "deepseek-chat"
            _ck = _os.getenv("DGTF_CLOUD_KEY_ENV", "DEEPSEEK_API_KEY").strip() \
                or "DEEPSEEK_API_KEY"
            cc = OpenAICompatibleClient(base_url=_cb, model=_cm,
                                       api_key_env=_ck, timeout=_pt)
            raw = _cloud_complete_retry(
                cc, system, "用户请求：\n" + str(task)[:4000])
            _usage = dict(getattr(cc, "last_usage", {}) or {})
            _usage_model = str(getattr(cc, "model", "") or "")
            _cloud_used = True
            i = str(raw).find("{")
            if i < 0:
                raise ValueError("planner_no_json")
            obj, _ = json.JSONDecoder().raw_decode(str(raw)[i:])
    except Exception as exc:  # noqa: BLE001
        return None, "%s: %s" % (type(exc).__name__, str(exc)[:200])
    if not isinstance(obj, dict):
        return None, "planner_not_object"
    tool = str(obj.get("tool") or "").strip()
    args = obj.get("args") if isinstance(obj.get("args"), dict) else {}
    reason = str(obj.get("reason") or "")[:500]
    if not tool:
        return {"tool": "", "args": {}, "reason": reason,
                "dnt": _dnt_trace}, ""
    if tool not in TOOLS:
        return None, "tool_not_allowed: " + tool[:60]
    args, errs = _safe_args(tool, args)
    if errs:
        return None, "bad_args: " + "; ".join(errs[:4])
    return {"tool": tool, "args": args, "reason": reason,
            "dnt": _dnt_trace,
            "arm": "cloud" if _cloud_used else "local",
            "usage": _usage, "planner_model": _usage_model}, ""


def _refresh_env_path() -> None:
    """Windows 安装器更新的是注册表 PATH；当前进程需刷新才能按名字找到新工具。"""
    if os.name != "nt":
        return
    try:
        import winreg
        vals = []
        for hive, key in (
                (winreg.HKEY_CURRENT_USER, "Environment"),
                (winreg.HKEY_LOCAL_MACHINE,
                 r"SYSTEM\\CurrentControlSet\\Control\\Session Manager\\Environment")):
            try:
                with winreg.OpenKey(hive, key) as k:
                    raw, _ = winreg.QueryValueEx(k, "Path")
                vals.append(os.path.expandvars(str(raw or "")))
            except Exception:  # noqa: BLE001
                pass
        cur = os.environ.get("PATH", "")
        parts = [x for x in cur.split(os.pathsep) if x]
        seen = {x.lower() for x in parts}
        for blob in vals:
            for x in blob.split(os.pathsep):
                x = x.strip()
                if x and x.lower() not in seen:
                    parts.append(x)
                    seen.add(x.lower())
        if parts:
            os.environ["PATH"] = os.pathsep.join(parts)
    except Exception:  # noqa: BLE001
        pass


def _exec(tool: str, args: dict, ctx: dict, approved: bool = False):
    root = Path(str(ctx.get("root") or ".")).resolve()
    risk = classify(tool, args, "")
    evidence = []
    changed = []
    if tool == "shell":
        _refresh_env_path()
        cmd = str(args.get("command") or "").strip()
        if not cmd:
            return False, "空命令", [], [], risk
        timeout = max(1, min(300, int(args.get("timeout") or 60)))
        cwd = str(args.get("cwd") or root)
        # ★ Windows 默认 shell 是 cmd.exe，但规划器产出的多为 PowerShell 命令
        #   （Get-ChildItem/Select-Object）。shell=True 会 30 条 exec_failed。
        if os.name == "nt":
            r = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd],
                cwd=cwd, capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=timeout)
        else:
            r = subprocess.run(cmd, cwd=cwd, shell=True, capture_output=True,
                               text=True, encoding="utf-8", errors="replace",
                               timeout=timeout)
        out = (r.stdout or "") + (("\n[stderr]\n" + r.stderr) if r.stderr else "")
        evidence.append({"type": "shell", "tool": "shell", "command": cmd,
                         "returncode": r.returncode, "output_head": out[:1200]})
        return r.returncode == 0, out, evidence, [], risk
    if tool == "file_read":
        p = Path(str(args.get("path") or "")).expanduser()
        if not p.is_absolute():
            p = root / p
        try:
            txt = p.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:  # noqa: BLE001
            return False, "读取失败：%s" % exc, [], [], risk
        return True, txt[:int(args.get("max_chars") or 12000)], [
            {"type": "file_read", "path": str(p), "chars": len(txt)}], [], risk
    if tool == "file_patch":
        p = Path(str(args.get("path") or "")).expanduser()
        if not p.is_absolute():
            p = root / p
        old = str(args.get("old") or "")
        new = str(args.get("new") or "")
        if not old:
            return False, "file_patch 缺少 old", [], [], risk
        try:
            with p.open("r", encoding="utf-8", errors="replace", newline="") as fh:
                txt = fh.read()
        except Exception as exc:  # noqa: BLE001
            return False, "补丁读取失败：%s" % exc, [], [], risk
        cnt = txt.count(old)
        if cnt != 1:
            return False, "file_patch old 匹配数=%d（必须=1）" % cnt, [], [], risk
        with p.open("w", encoding="utf-8", newline="") as fh:
            fh.write(txt.replace(old, new, 1))
        ev = [{"type": "file_patch", "path": str(p),
               "old": old[:300], "new": new[:300]}]
        return True, "已修复 %s（替换 1 处）" % p, ev, [str(p)], risk
    if tool == "write_run":
        _refresh_env_path()
        p = Path(str(args.get("path") or "")).expanduser()
        if not p.is_absolute():
            p = root / p
        content = str(args.get("content") or "")
        test = str(args.get("test") or "").strip()
        if not test:
            return False, "write_run 缺少 test 命令", [], [], risk
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")
            timeout = max(1, min(300, int(args.get("timeout") or 120)))
            if os.name == "nt":
                r = subprocess.run(
                    ["powershell", "-NoProfile", "-NonInteractive", "-Command", test],
                    cwd=str(root), capture_output=True, text=True,
                    encoding="utf-8", errors="replace", timeout=timeout)
            else:
                r = subprocess.run(test, cwd=str(root), shell=True,
                                   capture_output=True, text=True,
                                   encoding="utf-8", errors="replace",
                                   timeout=timeout)
        except Exception as exc:  # noqa: BLE001
            return False, "write_run 异常：%s: %s" % (
                type(exc).__name__, str(exc)[:300]), [], [], risk
        out = (r.stdout or "") + (("\n[stderr]\n" + r.stderr) if r.stderr else "")
        ev = [{"type": "shell", "tool": "write_run", "command": test,
               "returncode": r.returncode, "output_head": out[:1200]},
              {"type": "file_write", "path": str(p), "chars": len(content)}]
        changed = [str(p)]
        ok = r.returncode == 0 and p.is_file()
        return ok, ("已写入 %s（%d 字）\n" % (p, len(content)) + out), ev, changed, risk
    if tool == "file_write":
        p = Path(str(args.get("path") or "")).expanduser()
        if not p.is_absolute():
            p = root / p
        content = str(args.get("content") or "")
        p.parent.mkdir(parents=True, exist_ok=True)
        if args.get("append"):
            with p.open("a", encoding="utf-8") as f:
                f.write(content)
        else:
            p.write_text(content, encoding="utf-8")
        changed.append(str(p))
        try:
            got = p.read_text(encoding="utf-8", errors="replace")
            verified = (got.endswith(content) if args.get("append")
                        else got == content)
        except Exception:  # noqa: BLE001
            got, verified = "", False
        try:
            _audit({"event": "closed_loop", "tool": "file_write",
                    "path": str(p), "ok": True, "verified": bool(verified),
                    "chars": len(got),
                    "session": str((ctx or {}).get("session_id") or "")})
        except Exception:  # noqa: BLE001
            pass
        if not verified:
            return False, "文件写入后回读校验失败：%s" % p, [
                {"type": "file_write", "path": str(p), "verified": False}], \
                changed, risk
        return True, "已写入并回读验证 %s（%d 字）" % (
            p, len(content)), [
            {"type": "file_write", "path": str(p), "chars": len(content),
             "verified": True}], changed, risk
    if tool == "file_delete":
        p = Path(str(args.get("path") or "")).expanduser()
        if not p.is_absolute():
            p = root / p
        if not p.exists():
            return False, "路径不存在：%s" % p, [], [], risk
        if p.is_dir():
            if not args.get("recursive"):
                return False, "目录删除需要 recursive=true", [], [], risk
            import shutil
            shutil.rmtree(p)
        else:
            p.unlink()
        changed.append(str(p))
        return True, "已删除 %s" % p, [{"type": "file_delete", "path": str(p)}], changed, risk
    if tool in ("http", "browser"):
        import urllib.request
        import ssl
        url = str(args.get("url") or "")
        if tool == "browser":
            method, body, headers = "GET", None, {}
        else:
            method = str(args.get("method") or "GET").upper()
            body = args.get("body")
            headers = dict(args.get("headers") or {})
        if not url.startswith(("http://", "https://")):
            return False, "URL 非法", [], [], risk
        if isinstance(body, dict):
            body = json.dumps(body, ensure_ascii=False)
        data = body.encode("utf-8") if isinstance(body, str) else None
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=min(60, int(args.get("timeout") or 20)),
                                    context=ssl._create_unverified_context()) as resp:
            status = int(getattr(resp, "status", 0) or 0)
            raw = resp.read(300_000)
        txt = raw.decode("utf-8", "replace")
        ok = 200 <= status < 400
        return ok, "HTTP %d\n%s" % (status, txt[:5000]), [
            {"type": "http", "url": url, "method": method, "status": status}], [], risk
    if tool == "browser_flow":
        from dgtf_engine.sa import browser_auto as _ba
        ev = []
        try:
            if str(os.getenv("DGTF_BROWSER_SUBPROCESS", "")).strip() == "1":
                raise RuntimeError("forced_subprocess")
            g = _ba.goto(str(args.get("url") or ""))
            ev.append({"type": "browser_goto", "url": str(args.get("url") or ""),
                       "ok": bool(g.get("ok")), "title": g.get("title")})
            if not g.get("ok"):
                return False, "browser_goto 失败：" + str(g.get("error") or "")[:200], ev, [], risk
            fs = str(args.get("fill_selector") or "")
            if fs:
                f = _ba.fill(fs, str(args.get("fill_text") or ""))
                ev.append({"type": "browser_fill", "selector": fs,
                           "ok": bool(f.get("ok"))})
                if not f.get("ok"):
                    return False, "browser_fill 失败：" + str(f.get("error") or "")[:200], ev, [], risk
            cs = str(args.get("click_selector") or "")
            if cs:
                c = _ba.click(cs)
                ev.append({"type": "browser_click", "selector": cs,
                           "ok": bool(c.get("ok"))})
                if not c.get("ok"):
                    return False, "browser_click 失败：" + str(c.get("error") or "")[:200], ev, [], risk
            snap = _ba.snapshot(8000)
            body = ("%s\n%s" % (snap.get("title") or "",
                                  str(snap.get("text") or "")[:4000]))
            ev.append({"type": "browser_snapshot", "ok": bool(snap.get("ok")),
                       "title": snap.get("title")})
            return bool(snap.get("ok")), "浏览器流程完成：\n" + body, ev, [], risk
        except Exception as exc:  # noqa: BLE001
            # App 进程内 Selenium 偶发 Edge 启动失败；干净子进程兜底。
            try:
                import subprocess as _sp
                import sys as _sys
                _py = _sys.executable
                _exe = Path(_py).with_name("python.exe")
                if _exe.is_file():
                    _py = str(_exe)
                _worker = Path(__file__).resolve().parents[3] / "scripts" / "browser_flow_worker.py"
                _cp = _sp.run([_py, str(_worker), json.dumps(args, ensure_ascii=False)],
                              capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=90)
                _data = json.loads((_cp.stdout or "{}").strip().splitlines()[-1])
                _ev = list(_data.get("evidence") or [])
                _body = (str(_data.get("title") or "") + "\n"
                         + str(_data.get("text") or "")[:4000])
                _ok = bool(_data.get("ok"))
                return _ok, ("浏览器流程完成：\n" + _body if _ok else
                             "browser_flow 子进程失败：" + str(_data.get("error") or "")[:300]), _ev, [], risk
            except Exception as exc2:  # noqa: BLE001
                return False, "browser_flow 异常：%s: %s" % (
                    type(exc).__name__, str(exc)[:200] + "; fallback=" + str(exc2)[:200]), ev, [], risk
    if tool.startswith("screen_") or tool.startswith("window_") or tool.startswith("mouse_") or tool.startswith("keyboard_") or tool == "click_target" or tool.startswith("record_") or tool.startswith("ui_") or tool.startswith("vision_") or tool.startswith("browser_") or tool == "app_launch":
        from dgtf_engine.sa import desktop as _desk
        if tool == "screen_capture":
            r = _desk.capture(str(args.get("path") or ""))
            if not r.get("ok"):
                return False, str(r.get("error") or "capture_failed"), [], [], risk
            return True, ("截屏已保存：%s（%dx%d, %d bytes）" % (
                r["path"], r["width"], r["height"], r["bytes"])), [{
                "type": "screenshot", "path": r["path"],
                "width": r["width"], "height": r["height"]}], [], risk
        if tool == "screen_ocr":
            _path = str(args.get("path") or "")
            if not _path:
                _c = _desk.capture("")
                if not _c.get("ok"):
                    return False, str(_c.get("error") or "capture_failed"), [], [], risk
                _path = str(_c["path"])
            _r = _desk.ocr(_path, int(args.get("max_chars") or 12000))
            if not _r.get("ok"):
                return False, str(_r.get("error") or "ocr_failed"), [], [], risk
            return True, str(_r.get("text") or ""), [{
                "type": "screenshot_ocr", "path": _path,
                "chars": len(str(_r.get("text") or ""))}], [], risk
        if tool == "window_list":
            r = _desk.list_windows(int(args.get("limit") or 30))
            if not r.get("ok"):
                return False, str(r.get("error") or "window_list_failed"), [], [], risk
            txt = chr(10).join("- %s [%d,%d,%d,%d]%s" % (
                w["title"], w["left"], w["top"], w["width"], w["height"],
                "（当前）" if w.get("active") else "") for w in r["windows"]) or "（无可见窗口）"
            return True, txt, [{"type": "window_list", "n": r.get("n")}], [], risk
        if tool == "window_focus":
            r = _desk.focus_window(str(args.get("title") or ""))
            msg = (("已切换到窗口：%s" % r.get("title")) if r.get("ok")
                   else str(r.get("error") or "focus_failed"))
            return bool(r.get("ok")), msg, [{
                "type": "window_focus", "title": str(r.get("title") or "")}], [], risk
        if tool == "window_close":
            r = _desk.close_window(str(args.get("title") or ""))
            msg = (("已关闭窗口：%s" % r.get("title")) if r.get("ok")
                   else str(r.get("error") or "close_failed"))
            return bool(r.get("ok")), msg, [{
                "type": "window_close", "title": str(r.get("title") or "")}], [], risk
        if tool == "mouse_move":
            r = _desk.move(int(args.get("x") or 0), int(args.get("y") or 0))
            return True, "鼠标移动到 (%s,%s)" % (r["x"], r["y"]), [
                {"type": "mouse_move", "x": r["x"], "y": r["y"]}], [], risk
        if tool == "mouse_click":
            r = _desk.click(int(args.get("x") or 0), int(args.get("y") or 0),
                            str(args.get("button") or "left"),
                            int(args.get("clicks") or 1))
            return True, "已点击 (%s,%s) %s×%s" % (
                r["x"], r["y"], r["button"], r["clicks"]), [{
                "type": "mouse_click", "x": r["x"], "y": r["y"],
                "button": r["button"], "clicks": r["clicks"]}], [], risk
        if tool == "keyboard_type":
            r = _desk.type_text(str(args.get("text") or ""),
                                float(args.get("interval") or 0.02))
            return True, "已输入 %d 字：%s" % (r["chars"], r["head"]), [{
                "type": "keyboard_type", "chars": r["chars"]}], [], risk
        if tool == "keyboard_hotkey":
            r = _desk.hotkey(args.get("keys") or [])
            msg = (("已按键：" + "+".join(r.get("keys") or [])) if r.get("ok")
                   else str(r.get("error") or "hotkey_failed"))
            return bool(r.get("ok")), msg, [{
                "type": "keyboard_hotkey", "keys": args.get("keys") or []}], [], risk
        if tool == "app_launch":
            r = _desk.launch(str(args.get("app") or ""))
            msg = (("已启动：" + str(r.get("launched"))) if r.get("ok")
                   else str(r.get("error") or "launch_failed"))
            return bool(r.get("ok")), msg, [{
                "type": "app_launch", "app": str(args.get("app") or "")}], [], risk
        if tool == "ui_tree":
            r = _desk.ui_tree(str(args.get("window") or ""),
                              int(args.get("depth") or 4),
                              int(args.get("limit") or 300))
            if not r.get("ok"):
                return False, str(r.get("error") or "ui_tree_failed"), [], [], risk
            txt = chr(10).join("- %s%s [%d,%d,%d,%d] id=%s" % (
                ("  " * int(c.get("depth") or 0)), c.get("name") or c.get("type"),
                c["box"][0], c["box"][1], c["box"][2], c["box"][3],
                c.get("automation_id") or "") for c in r.get("controls") or [])
            return True, (("窗口：%s" + chr(10) + "%s") % (r.get("title"), txt or "（无控件）")), [{
                "type": "ui_tree", "window": r.get("title"),
                "n": r.get("n")}], [], risk
        if tool == "ui_click":
            r = _desk.ui_click(str(args.get("window") or ""),
                               str(args.get("name") or ""),
                               str(args.get("control_type") or ""),
                               int(args.get("index") or 0))
            msg = (("已点击控件：%s" % r.get("clicked")) if r.get("ok")
                   else str(r.get("error") or "ui_click_failed"))
            return bool(r.get("ok")), msg, [{
                "type": "ui_click", "window": args.get("window"),
                "name": args.get("name"), "ok": bool(r.get("ok"))}], [], risk
        if tool == "ui_type":
            r = _desk.ui_type(str(args.get("window") or ""),
                              str(args.get("name") or ""),
                              str(args.get("text") or ""),
                              str(args.get("control_type") or ""))
            msg = (("已写入控件：%s（%d 字）" % (r.get("typed"), r.get("chars")))
                   if r.get("ok") else str(r.get("error") or "ui_type_failed"))
            return bool(r.get("ok")), msg, [{
                "type": "ui_type", "window": args.get("window"),
                "name": args.get("name"), "ok": bool(r.get("ok"))}], [], risk
        if tool == "click_target":
            r = _desk.click_target(str(args.get("window") or ""),
                                   str(args.get("target") or ""),
                                   str(args.get("control_type") or ""))
            if not r.get("ok"):
                return False, str(r.get("error") or "click_target_failed"), [], [], risk
            return True, ("多策略点击成功：%s（方式 %s）" % (
                args.get("target"), r.get("method"))), [{
                "type": "click_target", "method": r.get("method"),
                "target": args.get("target")}], [], risk
        if tool == "record_start":
            from dgtf_engine.sa import recorder as _rec
            r = _rec.start(str(args.get("name") or ""))
            return bool(r.get("ok")), ("开始录制" if r.get("ok")
                    else str(r.get("error") or "record_failed")), [{
                    "type": "record_start"}], [], risk
        if tool == "record_stop":
            from dgtf_engine.sa import recorder as _rec
            r = _rec.stop(str(args.get("name") or ""))
            if not r.get("ok"):
                return False, str(r.get("error") or "record_stop_failed"), [], [], risk
            return True, (("录制已保存：%s" + chr(10) + "事件 %s 个，时长 %ss") % (
                r.get("path"), r.get("events"), r.get("duration_s"))), [{
                "type": "record_stop", "path": r.get("path"),
                "events": r.get("events")}], [], risk
        if tool == "record_replay":
            from dgtf_engine.sa import recorder as _rec
            _name = str(args.get("path") or args.get("name") or "")
            r = _rec.replay(_name, float(args.get("speed") or 1.0))
            if not r.get("ok"):
                return False, str(r.get("error") or "replay_failed"), [], [], risk
            return True, (("已回放：%s" + chr(10) + "事件 %s 个，耗时 %ss") % (
                r.get("path"), r.get("events"), r.get("duration_s"))), [{
                "type": "record_replay", "path": r.get("path"),
                "events": r.get("events")}], [], risk
        if tool == "record_list":
            from dgtf_engine.sa import recorder as _rec
            r = _rec.list_recordings()
            txt = chr(10).join("- %s（%s 事件, %ss）" % (
                x.get("name"), x.get("events"), x.get("duration_s"))
                for x in (r.get("recordings") or [])) or "（暂无录制）"
            return True, txt, [{"type": "record_list", "n": r.get("n")}], [], risk
        if tool == "vision_locate":
            r = _desk.vision_locate(str(args.get("target") or ""),
                                    str(args.get("path") or ""))
            if not r.get("ok"):
                return False, str(r.get("error") or "vision_failed"), [], [], risk
            if not r.get("found"):
                return False, "屏幕上没找到目标", [{
                    "type": "vision_locate", "found": False}], [], risk
            return True, (("已找到：%s" + chr(10) + "坐标 (%d,%d) 尺寸 %dx%d") % (
                r.get("label"), r["x"], r["y"], r["width"], r["height"])), [{
                "type": "vision_locate", "found": True, "x": r["x"],
                "y": r["y"], "path": r.get("path")}], [], risk
        if tool == "vision_click":
            r = _desk.vision_click(str(args.get("target") or ""),
                                   str(args.get("path") or ""))
            if not r.get("ok"):
                return False, str(r.get("error") or "vision_click_failed"), [], [], risk
            return True, ("视觉点击：%s (%d,%d)" % (
                r.get("clicked"), r["x"], r["y"])), [{
                "type": "vision_click", "x": r["x"], "y": r["y"],
                "target": args.get("target")}], [], risk
        if tool.startswith("browser_"):
            from dgtf_engine.sa import browser_auto as _ba
            if tool == "browser_open":
                r = _ba.open_browser(str(args.get("url") or ""),
                                     bool(args.get("headless")))
            elif tool == "browser_goto":
                r = _ba.goto(str(args.get("url") or ""))
            elif tool == "browser_snapshot":
                r = _ba.snapshot(int(args.get("max_chars") or 8000))
            elif tool == "browser_click":
                r = _ba.click(str(args.get("selector") or ""),
                              str(args.get("text") or ""))
            elif tool == "browser_fill":
                r = _ba.fill(str(args.get("selector") or ""),
                             str(args.get("text") or ""))
            elif tool == "browser_press":
                r = _ba.press(str(args.get("key") or ""))
            elif tool == "browser_screenshot":
                r = _ba.screenshot(str(args.get("path") or ""))
            elif tool == "browser_eval":
                r = _ba.eval_js(str(args.get("js") or ""))
            elif tool == "browser_close":
                r = _ba.close()
            else:
                r = {"ok": False, "error": "unknown_browser_tool"}
            if tool == "browser_snapshot" and r.get("ok"):
                _txt = (("标题：%s" + chr(10) + "URL：%s" + chr(10) + chr(10) + "%s") % (
                    r.get("title"), r.get("url"), r.get("text") or ""))
                return True, _txt, [{"type": "browser_snapshot",
                                     "url": r.get("url"),
                                     "links": len(r.get("links") or [])}], [], risk
            if not r.get("ok"):
                return False, str(r.get("error") or "browser_failed"), [], [], risk
            if tool == "browser_close":
                return True, "浏览器已关闭", [{"type": "browser_close",
                                               "ok": True}], [], risk
            return True, (("浏览器：%s" + chr(10) + "URL：%s") % (
                r.get("title"), r.get("url"))), [{
                "type": tool, "url": r.get("url"), "ok": True}], [], risk
    if tool == "mcp_call":
        from dgtf_engine.sa.mcp_client import build_external_tools, load_mcp_servers, _safe
        _cfgs = []
        if args.get("config"):
            _cfgs.append(str(args.get("config")))
        # 始终补齐桌面 MCP 与 SA 自身 MCP，
        # 让自主循环可以调用 mcp__sa-meta-dgtf__sa_* 工具。
        for _def in ("configs/mcp_desktop.json", "configs/mcp_sa.json"):
            if _def not in _cfgs:
                _cfgs.append(_def)
        _ext, _clients = {}, []
        for _cfg in _cfgs:
            try:
                if not Path(_cfg).is_file():
                    continue
                _ext2, _clients2 = build_external_tools(
                    load_mcp_servers(Path(_cfg)), timeout=60)
                _ext.update(_ext2)
                _clients.extend(_clients2)
            except Exception:  # noqa: BLE001
                continue
        try:
            _srv = str(args.get("server") or "")
            _tn = str(args.get("tool") or "")
            _full = "mcp__%s__%s" % (_safe(_srv), _safe(_tn))
            if _full not in _ext:
                # ★ [SA V0.15.3] 工具不存在/服务起不来也要落 mcp 失败证据，
                #   否则 evidence 为空，调用方与自反馈看不到失败类型。
                _ev_missing = {"type": "mcp", "server": _srv, "tool": _tn,
                               "ok": False, "verified": None,
                               "error": "tool_not_found",
                               "summary": "MCP 工具不存在：%s" % _full}
                return (False, "MCP 工具不存在：%s" % _full,
                        [_ev_missing], [], risk)
            _r = _ext[_full]["call"](args.get("arguments") or {})
            _ok = bool(_r.get("ok"))
            _inner = {}
            try:
                _inner = json.loads(str(_r.get("output") or ""))
            except Exception:  # noqa: BLE001
                _inner = {}
            if not isinstance(_inner, dict):
                _inner = {}
            # MCP 协议 ok 只代表调用送达；工具内部 ok=false 也算失败。
            if "ok" in _inner:
                _ok = _ok and bool(_inner.get("ok"))
            _verified = _inner.get("verified")
            if _verified is False:
                _ok = False
            _summary = ""
            try:
                if _tn == "desktop_ui_tree":
                    _summary = "窗口 %s：控件 %s 个" % (
                        _inner.get("window") or "", _inner.get("count"))
                elif _tn == "desktop_ui_get_text":
                    _summary = "读取文本：%s" % str(
                        _inner.get("text") or "")[:1200]
                elif _tn == "desktop_ui_set_text":
                    _summary = "已设置文本（%s）" % str(
                        _inner.get("method") or "ValuePattern")
                elif _tn in ("desktop_cmd", "desktop_pwsh", "desktop_run"):
                    _summary = "returncode=%s；stdout=%s" % (
                        _inner.get("returncode"),
                        str(_inner.get("stdout") or "").strip()[:800])
                elif _tn == "desktop_office":
                    _summary = ("%s %s：%s" % (
                        _inner.get("app"), _inner.get("action"),
                        _inner.get("read_back") or _inner.get("value")
                        or _inner.get("name") or ""))[:1000]
                elif _tn == "desktop_parallel":
                    _tools = [str(x.get("tool") or "") for x in
                              (_inner.get("results") or [])]
                    _cross = _inner.get("cross_check") or {}
                    _summary = "并行 %s 个：%s；前台=%s，窗口=%s，进程=%s" % (
                        _inner.get("count"), "/".join(_tools),
                        _cross.get("foreground_title") or "?",
                        _cross.get("window_count"),
                        _cross.get("process_count"))
                elif _tn == "desktop_context":
                    _fg = _inner.get("foreground") or {}
                    _summary = "前台 %s（%s，pid=%s）；窗口 %s 个" % (
                        _fg.get("title") or "?", _fg.get("process") or "?",
                        _fg.get("pid"), len(_inner.get("windows") or []))
                elif _tn == "desktop_record":
                    _summary = "录屏 %s：%s，%s bytes" % (
                        _inner.get("action"), _inner.get("path"),
                        _inner.get("bytes") or 0)
                elif _tn == "desktop_process":
                    _summary = "进程 %s 个" % _inner.get("count")
                else:
                    _summary = json.dumps(_inner, ensure_ascii=False)[:800]
            except Exception:  # noqa: BLE001
                _summary = json.dumps(_inner, ensure_ascii=False)[:800]
            try:
                _audit({"event": "closed_loop", "server": _srv,
                        "tool": _tn, "ok": _ok,
                        "verified": _verified,
                        "summary": _summary[:500],
                        "session": str((ctx or {}).get("session_id") or "")})
            except Exception:  # noqa: BLE001
                pass
            _ev = {"type": "mcp", "server": _srv, "tool": _tn, "ok": _ok,
                   "verified": _verified,
                   "result_keys": list(_inner)[:8],
                   "summary": _summary[:1200]}
            for _k in ("returncode", "stdout", "stderr", "text", "value",
                       "read_back", "method", "path", "cell", "count",
                       "window"):
                if _inner.get(_k) is not None:
                    _ev[_k] = (str(_inner.get(_k))[:4000]
                               if not isinstance(_inner.get(_k), (int, float))
                               else _inner.get(_k))
            _suffix = ("（闭环已回读验证）" if _verified is True
                       else ("（闭环校验未通过）" if _verified is False
                             else ""))
            return _ok, "已执行 %s.%s：%s%s" % (
                _srv, _tn, _summary, _suffix), [_ev], [], risk
        finally:
            for _c in _clients:
                try:
                    _c.close()
                except Exception:
                    pass
    if tool == "search":
        from dgtf_engine.sa.web_search import search
        rows, status = search(str(args.get("query") or ""),
                              max_results=int(args.get("max_results") or 5))
        rows = list(rows or [])
        if not rows:
            return False, "未找到可用证据，明确说不知道。", [
                {"type": "search", "ok": False}], [], risk
        txt = "\n".join("%d. %s\n   %s\n   %s" % (
            i, str(x.get("title") or "")[:160], str(x.get("url") or "")[:300],
            str(x.get("claim") or "")[:400]) for i, x in enumerate(rows[:5], 1))
        return True, txt, [{"type": "search", "n": len(rows)}], [], risk
    return False, "未实现工具", [], [], risk


def _pending_path(aid: str) -> Path:
    return PENDING_DIR / (re.sub(r"[^A-Za-z0-9_.-]", "_", aid) + ".json")


def verify_audit() -> dict:
    """校验审计哈希链是否完整（任何删改/断链都能发现）。"""
    if not AUDIT_FILE.is_file():
        return {"ok": True, "rows": 0, "broken": []}
    rows = []
    try:
        rows = [json.loads(x) for x in AUDIT_FILE.read_text(
            encoding="utf-8").splitlines() if x.strip()]
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "rows": 0, "error": str(exc)[:200]}
    broken = []
    prev = ""
    for i, row in enumerate(rows):
        h = str(row.get("hash") or "")
        stored_prev = str(row.get("prev_hash") or "")
        base = {k: v for k, v in row.items() if k != "hash"}
        raw = json.dumps(base, ensure_ascii=False, sort_keys=True)
        if hashlib.sha256(raw.encode("utf-8")).hexdigest() != h:
            broken.append({"row": i, "reason": "hash"})
        if stored_prev != prev:
            broken.append({"row": i, "reason": "prev"})
        prev = h
    return {"ok": not broken, "rows": len(rows), "broken": broken[:10]}


def _needs_followup(text: str, tool: str) -> bool:
    """判断首步之后是否还有任务要求的第二步/第三步。"""
    body = str(text or "")
    tool = str(tool)
    if tool in ("file_read", "search", "http"):
        modify = any(k in body for k in (
            "替换为", "改为", "写入", "修改", "创建", "新建", "删除",
            "运行", "安装", "修复", "更新", "改成"))
        follow = any(k in body for k in ("并", "然后", "再", "之后"))
        return bool(modify and follow)
    if tool in ("browser_open", "browser_goto"):
        return any(k in body for k in (
            "填写", "输入", "点击", "提交", "按", "返回", "读取", "截图"))
    if tool == "browser_fill":
        return any(k in body for k in (
            "点击", "提交", "按", "返回", "读取", "截图"))
    if tool == "browser_click":
        return any(k in body for k in ("返回", "读取", "快照", "截图", "结果"))
    return False


def handle(task: str, ctx: dict):
    """返回引擎结果；None = 不接管（交回普通对话）。"""
    _t0 = time.time()
    text = str(task or "").strip()
    m = re.match(r"^(?:批准|同意|approve)\s+([A-Za-z0-9_.-]+)\s*$", text, re.I)
    if m:
        aid = m.group(1)
        p = _pending_path(aid)
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return _res(False, "没有找到待确认动作：%s" % aid, [], "approval_not_found")
        if rec.get("status") != "pending":
            return _res(False, "动作状态不是待确认：%s" % rec.get("status"), [], "approval_state")
        _sess = str(ctx.get("session_id") or "")
        if rec.get("session") and _sess and str(rec.get("session")) != _sess:
            return _res(False, "确认 token 不属于当前会话", [], "approval_session")
        if time.time() - float(rec.get("created") or 0) > APPROVAL_TTL:
            return _res(False, "确认已过期，请重新发起", [], "approval_expired")
        try:
            ok, output, ev, changed, risk = _exec(rec["tool"], rec["args"], ctx, approved=True)
        except Exception as exc:  # noqa: BLE001
            ok, output, ev, changed, risk = False, "%s: %s" % (type(exc).__name__, str(exc)[:300]), [], [], rec.get("risk", "?")
        rec.update({"status": "approved" if ok else "failed", "executed": time.time(),
                    "result_head": str(output)[:500]})
        try:
            p.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception:
            pass
        _audit({"event": "approve_execute", "action_id": aid, "tool": rec["tool"],
                "args": rec["args"], "risk": risk, "ok": ok,
                "output_head": str(output)[:800], "session": str(ctx.get("session_id") or "")})
        return _res(ok, ("已批准并执行：\n" if ok else "已批准但执行失败：\n") + str(output),
                    ev, "ok" if ok else "approved_failed", changed)
    m = re.match(r"^(?:拒绝|reject)\s+([A-Za-z0-9_.-]+)\s*$", text, re.I)
    if m:
        p = _pending_path(m.group(1))
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
            rec["status"] = "rejected"
            p.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception:
            pass
        _audit({"event": "reject", "action_id": m.group(1)})
        return _res(True, "已拒绝该动作。", [], "rejected")

    # 只接管明显的动作请求，普通问答交回模型。
    if not any(k in text for k in (
            "帮我", "给我", "请", "麻烦", "执行", "运行", "创建", "新建",
            "写入", "删除", "修改", "移动", "复制", "下载", "上传", "安装",
            "启动", "停止", "访问", "调用", "抓取", "打开", "搜索", "读取", "查看", "发送",
            "部署", "构建", "编译", "测试", "整理", "清理", "批量", "查一下",
            "截屏", "截图", "屏幕", "窗口", "点击", "单击", "双击",
            "输入文字", "输入", "键入", "打字", "按键", "快捷键", "启动应用", "列出", "控件", "按钮", "界面", "视觉", "找到", "关闭浏览器", "录制", "回放",
            "现在在做什么", "当前窗口", "当前上下文", "环境上下文", "看看我在做什么",
            "打开应用", "桌面",
            "扫描", "盘点", "统计", "分类", "清单", "待修复",
            "恢复", "修复", "收敛", "排查", "巡检", "检查", "守护",
            "替换", "替换为", "改为", "改成")):
        return None
    if any(k in text for k in ("源码交付", "自动项目", "长任务", "智能规划")):
        return None
    # ★ 复合任务：显式“然后/接着/随后”拆成 2–4 步逐步执行。
    if not (ctx or {}).get("_chain_depth"):
        _steps = split_task_steps(text)
        if _steps:
            try:
                _audit({"event": "smart_chain", "steps": len(_steps),
                        "task": text[:500],
                        "session": str((ctx or {}).get("session_id") or "")})
            except Exception:  # noqa: BLE001
                pass
            _ctx2 = dict(ctx or {})
            _ctx2["_chain_depth"] = 1
            _ctx2.pop("memory_hits", None)
            _outs, _evs = [], []
            _all_ok = True
            for _i, _st in enumerate(_steps, 1):
                _r = handle(_st, _ctx2)
                if _r is None:
                    _r = _res(False, "步骤未识别，未执行：" + _st,
                              [], "chain_step_unhandled")
                _all_ok = _all_ok and bool(_r.get("ok"))
                _outs.append("%d. %s" % (
                    _i, str(_r.get("answer") or "").replace(chr(10), " ")[:500]))
                _evs.extend(list(_r.get("evidence") or []))
                if not _r.get("ok"):
                    break
            return _res(_all_ok, ("分步执行：\n" + "\n".join(_outs)),
                        _evs, "ok" if _all_ok else "chain_partial")
    _hybrid = {}
    try:
        from dgtf_engine.sa.arch import hybrid_strategy as _hs
        _hybrid = _hs.plan(text, ctx,
                           {"dnt": dict((ctx or {}).get("dnt_state") or {}),
                            "evidence": list((ctx or {}).get("evidence") or []),
                            "costs": dict((ctx or {}).get("hybrid_costs") or {})})
        _audit({"event": "hybrid_plan", "mode": _hybrid.get("mode"),
                "arms": [x.get("arm") for x in _hybrid.get("arms") or []],
                "first": _hybrid.get("first_arm"),
                "session": str(ctx.get("session_id") or "")})
    except Exception:  # noqa: BLE001
        _hybrid = {}
    if is_air_spin_text(text):
        _audit({"event": "air_spin_rejected", "task": text[:300],
                "session": str(ctx.get("session_id") or "")})
        return _res(False, "该任务是重试提示，没有可执行动作；不空转。",
                    [], "air_spin_rejected")
    proposal = fast_plan(text)
    _planner = "fast" if proposal is not None else "llm"
    _planner_arm = "deterministic" if proposal is not None else "local"
    if proposal is not None and str(proposal.get("tool") or "") == "mcp_call":
        _planner_arm = "mcp"
    _planner_usage = {}
    _planner_model = ""
    if proposal is not None:
        _planner_usage = dict(proposal.get("usage") or {})
        _planner_model = str(proposal.get("planner_model") or "")
    if proposal is None:
        _pctx = dict(ctx or {})
        if str((_hybrid or {}).get("resolved_policy") or "") == "speed":
            _pctx["prefer_cloud"] = True
        proposal, err = plan_action(text, _pctx)
        if proposal is not None:
            err = ""
            _planner_arm = str(proposal.get("arm") or "local")
            if str(proposal.get("tool") or "") == "mcp_call":
                _planner_arm = "mcp"
            _planner_usage = dict(proposal.get("usage") or {})
            _planner_model = str(proposal.get("planner_model") or "")
    else:
        err = ""
    # ★ 规划失败受控修复：仅对可修复的解析/参数错误重试一次。
    if ((proposal is None) or (not proposal.get("tool"))) \
            and not (ctx or {}).get("_planner_retried"):
        _err0 = str(err or ("empty_tool" if proposal is not None else ""))
        _retryable = any(k in _err0 for k in (
            "planner_empty", "planner_no_json", "planner_not_object",
            "bad_args", "tool_not_allowed", "empty_tool", "no_json"))
        if _retryable:
            try:
                _ctx2 = dict(ctx or {})
                _ctx2["_planner_retried"] = True
                _task2 = (text + "\n\n[规划修复要求] 上次规划失败："
                          + _err0[:300]
                          + "。必须严格按命令手册输出合法 JSON，参数完整；"
                            "拿不准时输出 {\"tool\":\"\",\"args\":{}}。")
                _p2, _e2 = plan_action(_task2, _ctx2)
                if _p2 is not None and str(_p2.get("tool") or ""):
                    proposal, err = _p2, ""
                    _planner_arm = str(_p2.get("arm") or "local")
                    if str(_p2.get("tool") or "") == "mcp_call":
                        _planner_arm = "mcp"
                    _planner_usage = dict(_p2.get("usage") or {})
                    _planner_model = str(_p2.get("planner_model") or "")
                    _audit({"event": "planner_repair", "ok": True,
                            "first_error": _err0[:200],
                            "tool": str(_p2.get("tool") or ""),
                            "session": str((ctx or {}).get("session_id") or "")})
                else:
                    _audit({"event": "planner_repair", "ok": False,
                            "first_error": _err0[:200],
                            "second_error": str(_e2 or "")[:200]})
            except Exception:  # noqa: BLE001
                pass
    if proposal is None:
        # 规划失败/非法：不执行任何动作（防工具选错）。
        _audit({"event": "plan_rejected", "task": text[:1000],
                "error": err, "session": str(ctx.get("session_id") or "")})
        return _res(False, "无法安全解析该动作，未执行：" + str(err)[:300], [], "plan_rejected")
    if not proposal.get("tool"):
        return None
    # ★ 每次执行前强制查命令手册并校验，不合格直接拒绝（留审计）。
    _pb_ok, _pb_errs, _pb_rule = _playbook_validate(proposal)
    try:
        _audit({"event": "playbook_preflight",
                "tool": str(proposal.get("tool") or ""),
                "rule": _pb_rule, "ok": _pb_ok,
                "path": _execution_path(proposal),
                "errors": list(_pb_errs)[:4],
                "task": str(text)[:300],
                "session": str((ctx or {}).get("session_id") or "")})
    except Exception:  # noqa: BLE001
        pass
    if not _pb_ok:
        _rp, _why = _repair_proposal(proposal, text)
        if _why:
            _ok2, _err2, _rule2 = _playbook_validate(_rp)
            try:
                _audit({"event": "proposal_repair", "why": _why,
                        "rule": _rule2, "ok": _ok2,
                        "session": str((ctx or {}).get("session_id") or "")})
            except Exception:  # noqa: BLE001
                pass
            if _ok2:
                proposal = _rp
                _pb_ok = True
    if not _pb_ok:
        return _res(False, "命令手册校验未通过，未执行："
                    + "；".join(str(x) for x in _pb_errs[:4]),
                    [], "playbook_rejected")
    tool, args = proposal["tool"], proposal["args"]
    risk = classify(tool, args, text)
    force = "绝对强制" in text
    perm = str(ctx.get("permission") or "")
    # classify 只能用进程 cwd 判断相对路径是否存在；这里按实际 root 重新判定。
    if tool == "file_write" and not args.get("append"):
        try:
            _r0 = Path(str(ctx.get("root") or ".")).resolve()
            _p0 = Path(str(args.get("path") or "")).expanduser()
            if not _p0.is_absolute():
                _p0 = _r0 / _p0
            if _p0.resolve().exists():
                risk = "destructive"
                _audit({"event": "risk_reclass", "tool": tool,
                        "path": str(_p0.resolve()), "risk": risk})
        except Exception:  # noqa: BLE001
            pass
    # 全权限自主模式下，工作区内 file_write 覆盖已有文件属于可回滚写入，
    # 不应无限挂起审批；file_delete/窗口关闭等破坏性动作仍需审批。
    if (tool == "file_write" and risk == "destructive"
            and perm in ("danger-full-access", "full", "unrestricted")):
        try:
            _r = Path(str(ctx.get("root") or ".")).resolve()
            _p = Path(str(args.get("path") or "")).expanduser()
            if not _p.is_absolute():
                _p = _r / _p
            _p = _p.resolve()
            if _r == _p or _r in _p.parents:
                risk = "write"
                _audit({"event": "risk_downgrade", "tool": tool,
                        "path": str(_p), "from": "destructive",
                        "to": "write"})
        except Exception:  # noqa: BLE001
            pass
    _audit({"event": "proposal", "task": text[:1000], "tool": tool,
            "args": args, "risk": risk, "force": force,
            "planner": _planner,
            "session": str(ctx.get("session_id") or "")})
    if tool in ("file_read", "search") or risk == "read":
        pass
    elif (tool in ("file_write", "file_patch")
          and perm in ("workspace-write", "workspace_write", "write")
          and risk == "write"):
        # workspace-write 应当允许工作区内的普通文件写入/补丁。
        pass
    elif risk == "destructive":
        pass  # 破坏性动作无论 force 都需确认
    elif perm not in ("danger-full-access", "full", "unrestricted") and not force:
        _audit({"event": "policy_deny", "tool": tool, "risk": risk,
                "reason": "permission"})
        return _res(False, "权限不足：%s 动作需要全权限；可写「绝对强制」。" % tool,
                    [], "policy_denied")
    if risk == "destructive" or (
            tool == "shell" and _DESTRUCTIVE.search(str(args.get("command") or ""))):
        aid = "act-" + uuid.uuid4().hex[:10]
        PENDING_DIR.mkdir(parents=True, exist_ok=True)
        rec = {"action_id": aid, "tool": tool, "args": args, "risk": "destructive",
               "task": text[:1000], "created": time.time(), "status": "pending",
               "session": str(ctx.get("session_id") or "")}
        _pending_path(aid).write_text(json.dumps(rec, ensure_ascii=False, indent=1),
                                      encoding="utf-8")
        _audit({"event": "approval_required", "action_id": aid, "tool": tool,
                "args": args, "risk": risk})
        return _res(True,
                    "该动作可能有破坏性，已暂停执行。\n"
                    "动作：%s %s\n确认请回复：批准 %s\n拒绝请回复：拒绝 %s"
                    % (tool, json.dumps(args, ensure_ascii=False)[:500], aid, aid),
                    [{"type": "approval", "action_id": aid, "risk": risk}],
                    "approval_required", meta={"action_id": aid})
    if tool == "shell" and os.name == "nt":
        _cmd0 = str(args.get("command") or "")
        if re.search(r"(^|[\s|&;])(which|apt|apt-get|brew|systemctl|chmod|ls|cat|rm|df|ps|grep|sed|awk)(\s|$)", _cmd0):
            _audit({"event": "needs_confirmation", "tool": tool,
                    "reason": "posix_command_on_windows", "command": _cmd0})
            return _res(True,
                        "我拿不准这条 POSIX 命令在 Windows 上的等价写法，未执行。"
                        "请确认要用 PowerShell 怎么做，或直接给我 Windows 命令；"
                        "也可以回复「用 PowerShell 重写」让我尝试。",
                        [{"type": "confirm", "reason": "posix_command_on_windows"}],
                        "needs_confirmation")
    try:
        ok, output, ev, changed, risk = _exec(tool, args, ctx, approved=force)
    except Exception as exc:  # noqa: BLE001
        ok, output, ev, changed, risk = False, "%s: %s" % (type(exc).__name__, str(exc)[:300]), [], [], risk
    _audit({"event": "execute", "tool": tool, "args": args, "risk": risk,
            "ok": ok, "output_head": str(output)[:800],
            "force": force, "session": str(ctx.get("session_id") or "")})
    _elapsed_ms = int((time.time() - _t0) * 1000)
    first = _res(ok, ("已执行 %s：\n" % tool) + str(output), ev,
                 "ok" if ok else "exec_failed", changed,
                 meta={"hybrid": _hybrid,
                       "hybrid_elapsed_ms": _elapsed_ms,
                       "planner_arm": _planner_arm,
                       "planner_model": _planner_model,
                       "planner_usage": _planner_usage} if _hybrid else None)
    # ★ 两步执行：首步只读取证后，继续执行任务要求的写/改/运行。
    try:
        _depth = int((ctx or {}).get("_followup_depth") or 0)
        if (ok and _depth < 4 and _needs_followup(text, tool)):
            c2 = dict(ctx or {})
            c2["_followup_depth"] = _depth + 1
            c2.pop("_followup", None)
            cont = (text + "\n已完成第%d步：%s（输出见上）。请继续执行任务剩余"
                    "写/改/运行/填写/点击/返回步骤，并留下机器证据；"
                    "不要重复已完成步骤，也不要再次只读。"
                    "如果只是替换/修改已有文件文本，优先用 file_patch"
                    "（old/new 精确替换）或 shell，不要用 file_write 整文件覆盖。"
                    % (_depth + 1, tool))
            second = handle(cont, c2)
            if isinstance(second, dict) and second.get("answer"):
                second["answer"] = (str(first.get("answer") or "")
                                    + "\n[继续第二步]\n"
                                    + str(second.get("answer") or ""))[:8000]
                second["evidence"] = (list(first.get("evidence") or [])
                                       + list(second.get("evidence") or []))
                second["followup"] = True
                second["followup_tool"] = tool
                return second
    except Exception:  # noqa: BLE001
        pass
    return first
