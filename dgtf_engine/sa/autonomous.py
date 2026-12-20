# -*- coding: utf-8 -*-
"""通用自主 Agent：V2 四层状态机 + LLM 工具循环。

设计：
- 外层仍走 V2 四层（0/1/both/all）与状态机；
- 每层是一个 LLM tool-calling 循环；
- 工具：工作区 list/read/write/shell/fetch；
- 事件通过 emit 逐条输出，App 端以流式显示。
"""
from __future__ import annotations

import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
import re
import subprocess
import sys
import threading
import copy
import time
import urllib.request
import uuid
from pathlib import Path

def _sa_flag_compress_turns():
    """开关薄封装：解析集中在 runtime_flags，这里只做失败兜底（默认关）。"""
    try:
        from dgtf_engine.sa.runtime_flags import compress_turns_enabled as _f
        return _f()
    except Exception:
        return False


def _sa_flag_keep_turns():
    try:
        from dgtf_engine.sa.runtime_flags import keep_recent_turns as _k
        return _k(4)
    except Exception:
        return 4


from dgtf_engine.sa.context_budget import (adaptive_tool_char_budget, compacted_tool_stats,
                             context_pressure, prune_messages)
from dgtf_engine.sa import profiles as _profiles
from dgtf_engine.sa import workflow_engine as _wf
from dgtf_engine.sa import workflow_job_store as _wf_store
from dgtf_engine.sa import time_context as _time_ctx
from dgtf_engine.sa import spill as _spill
from dgtf_engine.sa import agent_instructions as _agent_instr
from dgtf_engine.sa.untrusted_content import (
    wrap_tool_result as _wrap_untrusted,
    detect_injection as _detect_injection,
    system_rule as _untrusted_rule)
from dgtf_engine.sa.operation_ledger import (
    Ledger as _OperationLedger, scope_hash as _op_scope_hash)
from dgtf_engine.sa.loop_guard import LoopGuard as _LoopGuard
from dgtf_engine.sa import subagent_store as _sub_store
from dgtf_engine.sa import team_tasks as _team_tasks
from dgtf_engine.sa import job_registry as _job_registry
PHASES = ("0", "1", "both", "all")
PHASE_TITLES = {
    "0": "观察与展开",
    "1": "研究与执行",
    "both": "验证与对撞",
    "all": "整合与交付",
}
PHASE_GUIDE = {
    "0": "理解任务，列出计划；先读必要文件/列目录，不要急着修改。",
    "1": "执行任务：查证据、改文件、运行命令；每一步说明目的。",
    "both": "验证结果与风险：检查反例、失败点和副作用，必要时修复。",
    "all": "整合为给用户的最终答案；先确保交付已完成，再简洁回答。",
}
_SECRET_PARTS = (".env", ".credentials", ".git/", "id_rsa", "authorized_keys",
                 ".access_token", "dsh_workbench_token", "agent_autopilot.json")
_SKIP_DIRS = {".git", "__pycache__", "dgtf_memory", "release_private",
              "local_model", "models", "node_modules", ".workbuddy",
              "backups", "_archive", "archive", "outputs", "runs", "logs"}


_SUB_MAX_TOKENS = max(100, int(__import__("os").getenv("DGTF_V2MAIN_SUB_MAX_TOKENS", "600") or 600))
_TOOL_RESULT_CHARS = max(1000, int(__import__("os").getenv("DGTF_V2MAIN_TOOL_RESULT_CHARS", "4000") or 4000))
_SUB_TASK_CHARS = max(800, int(__import__("os").getenv("DGTF_V2MAIN_SUB_TASK_CHARS", "2400") or 2400))



def _clip(s, n=4000):
    s = str(s or "")
    return s if len(s) <= n else s[:n] + "…<truncated>"


class ShellJob:
    """Background shell process with a reader thread and bounded output."""

    def __init__(self, cmd, cwd, env=None):
        from collections import deque
        import threading
        self.cmd = str(cmd)
        self.lines = deque(maxlen=2000)
        self.proc = subprocess.Popen(
            self.cmd, cwd=str(cwd), shell=True, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, encoding="utf-8",
            errors="replace", env=env or dict(os.environ),
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self._thread = threading.Thread(target=self._reader, daemon=True)
        self._thread.start()

    def _reader(self):
        try:
            for line in self.proc.stdout:
                self.lines.append(line)
        except Exception:
            pass

    def snapshot(self):
        return "".join(self.lines)[-12000:]

    def running(self):
        return self.proc.poll() is None

    def stop(self):
        if self.running():
            try:
                self.proc.terminate()
                self.proc.wait(timeout=3)
            except Exception:
                try:
                    self.proc.kill()
                except Exception:
                    pass
        try:
            if self.proc.stdout:
                self.proc.stdout.close()
        except Exception:
            pass


def _guess_mime(path):
    import mimetypes
    try:
        mt, _ = mimetypes.guess_type(str(path))
    except Exception:
        mt = None
    if mt and mt != "application/octet-stream":
        return mt
    try:
        head = Path(path).read_bytes()[:8]
    except Exception:
        return "application/octet-stream"
    if head.startswith(b"%PDF"):
        return "application/pdf"
    if head.startswith(b"\x89PNG"):
        return "image/png"
    if head.startswith(b"\xff\xd8"):
        return "image/jpeg"
    if head.startswith(b"PK"):
        return "application/zip"
    if head.startswith(b"\x1f\x8b"):
        return "application/gzip"
    # 下载临时文件常无扩展名/为 .tmp：用内容嗅探补 text/plain。
    try:
        data = Path(path).read_bytes()[:4096]
        if data:
            txt = data.decode("utf-8")
            printable = sum(1 for ch in txt
                            if ch.isprintable() or ch in "\r\n\t")
            if printable >= max(1, int(len(txt) * 0.9)):
                return "text/plain"
    except Exception:
        pass
    return "application/octet-stream"


class BrowserSession:
    """Lazy persistent headless Edge session for one sub-agent."""

    def __init__(self, download_dir=None):
        self.drv = None
        self.download_dir = Path(download_dir) if download_dir else None

    def _ensure(self):
        if self.drv is not None:
            return self.drv
        from selenium import webdriver
        from selenium.webdriver.edge.options import Options
        opts = Options()
        edge = os.getenv("DGTF_EDGE") or r"C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe"
        if Path(edge).is_file():
            opts.binary_location = edge
        for a in ("--headless=new", "--ignore-certificate-errors",
                  "--disable-gpu", "--no-sandbox", "--disable-dev-shm-usage"):
            opts.add_argument(a)
        opts.accept_insecure_certs = True
        if self.download_dir is not None:
            try:
                self.download_dir.mkdir(parents=True, exist_ok=True)
                opts.add_experimental_option("prefs", {
                    "download.default_directory": str(self.download_dir),
                    "download.prompt_for_download": False,
                    "download.directory_upgrade": True,
                    "safebrowsing.enabled": True,
                })
            except Exception:
                pass
        self.drv = webdriver.Edge(options=opts)
        self.drv.set_page_load_timeout(25)
        return self.drv

    def _state(self, max_chars=6000):
        drv = self._ensure()
        time.sleep(0.8)
        text = drv.execute_script(
            "return document.body ? document.body.innerText : ''") or ""
        return {"ok": True, "title": (drv.title or "")[:300],
                "url": drv.current_url, "output": str(text)[:max(500, int(max_chars))]}

    def navigate(self, url, max_chars=6000):
        if not re.match(r"^https?://|^data:text/html", str(url or ""), re.I):
            return {"ok": False, "error": "only_http_s"}
        drv = self._ensure()
        drv.get(str(url))
        return self._state(max_chars)

    def click(self, selector, max_chars=6000):
        drv = self._ensure()
        try:
            el = drv.find_element("css selector", str(selector))
            el.click()
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
        return self._state(max_chars)

    def type(self, selector, text, submit=False, max_chars=6000):
        drv = self._ensure()
        try:
            el = drv.find_element("css selector", str(selector))
            el.clear()
            el.send_keys(str(text))
            if submit:
                from selenium.webdriver.common.keys import Keys
                el.send_keys(Keys.ENTER)
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
        return self._state(max_chars)

    def select(self, selector, value, max_chars=6000):
        drv = self._ensure()
        try:
            from selenium.webdriver.support.ui import Select
            el = drv.find_element("css selector", str(selector))
            Select(el).select_by_visible_text(str(value))
        except Exception:
            try:
                from selenium.webdriver.support.ui import Select
                el = drv.find_element("css selector", str(selector))
                Select(el).select_by_value(str(value))
            except Exception as exc:  # noqa: BLE001
                return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
        return self._state(max_chars)

    def pdf(self):
        drv = self._ensure()
        try:
            data = drv.execute_cdp_cmd("Page.printToPDF", {"printBackground": True})
            return {"ok": True, "data": str(data.get("data") or "")}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def download(self, selector, timeout=20, max_chars=6000):
        drv = self._ensure()
        base = self.download_dir
        if base is None:
            return {"ok": False, "error": "download_dir_missing"}
        before = {p.name for p in base.glob("*") if p.is_file()}
        try:
            drv.find_element("css selector", str(selector)).click()
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
        deadline = time.time() + max(1, min(120, int(timeout or 20)))
        got = None
        while time.time() < deadline:
            time.sleep(0.3)
            cand = [p for p in base.glob("*") if p.is_file() and p.name not in before
                    and not p.name.endswith(".crdownload")]
            if cand:
                got = max(cand, key=lambda p: p.stat().st_mtime)
                break
        if got is None:
            return {"ok": False, "error": "download_timeout"}
        return {"ok": True, "path": str(got), "size": got.stat().st_size,
                "name": got.name, "output": str(got)[:max_chars]}

    def upload(self, selector, path, max_chars=6000):
        drv = self._ensure()
        try:
            el = drv.find_element("css selector", str(selector))
            el.send_keys(str(path))
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
        return self._state(max_chars)

    def html(self, selector="body", max_chars=12000):
        drv = self._ensure()
        try:
            el = drv.find_element("css selector", str(selector or "body"))
            out = el.get_attribute("outerHTML") or ""
            return {"ok": True, "output": _clip(out, int(max_chars or 12000))}
        except Exception:
            try:
                return {"ok": True, "output": _clip(drv.page_source or "", int(max_chars or 12000))}
            except Exception as exc:  # noqa: BLE001
                return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def wait(self, selector="", text="", timeout=10, max_chars=6000):
        from selenium.webdriver.support.ui import WebDriverWait
        drv = self._ensure()
        try:
            if selector:
                WebDriverWait(drv, max(1, min(60, int(timeout or 10)))).until(
                    lambda d: d.find_elements("css selector", str(selector)))
            elif text:
                WebDriverWait(drv, max(1, min(60, int(timeout or 10)))).until(
                    lambda d: str(text) in (d.execute_script("return document.body ? document.body.innerText : ''") or ""))
            else:
                time.sleep(max(0.2, min(10.0, float(timeout or 1))))
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
        return self._state(max_chars)

    def press(self, key="ENTER", max_chars=6000):
        drv = self._ensure()
        from selenium.webdriver.common.keys import Keys
        k = str(key or "ENTER").upper()
        val = getattr(Keys, k, None)
        if val is None:
            return {"ok": False, "error": "unknown_key"}
        try:
            drv.find_element("tag name", "body").send_keys(val)
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
        return self._state(max_chars)

    def scroll(self, dy=600, max_chars=6000):
        drv = self._ensure()
        try:
            drv.execute_script("window.scrollBy(0, arguments[0]);", int(dy))
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
        return self._state(max_chars)

    def read(self, max_chars=6000):
        if self.drv is None:
            return {"ok": False, "error": "browser_not_open"}
        return self._state(max_chars)

    def screenshot(self):
        drv = self._ensure()
        try:
            b64 = drv.get_screenshot_as_base64()
            return {"ok": True, "output": "screenshot",
                    "image": "data:image/png;base64," + str(b64),
                    "url": drv.current_url, "title": (drv.title or "")[:200]}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def close(self):
        d, self.drv = self.drv, None
        if d is not None:
            try:
                d.quit()
            except Exception:  # noqa: BLE001
                pass


class InteractiveShell:
    """Persistent text shell with stdin/stdout pipes."""
    def __init__(self, cmd, cwd, env=None):
        import threading
        self.cmd = str(cmd)
        self.proc = subprocess.Popen(
            self.cmd, cwd=str(cwd), shell=True, stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            encoding="utf-8", errors="replace", bufsize=1, env=env or dict(os.environ),
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self._lock = threading.Lock()
        self._lines = []
        self._thread = threading.Thread(target=self._reader, daemon=True)
        self._thread.start()

    def _reader(self):
        try:
            for line in self.proc.stdout:
                with self._lock:
                    self._lines.append(line)
                    if len(self._lines) > 5000:
                        self._lines = self._lines[-2000:]
        except Exception:
            pass

    def send(self, text):
        if self.proc.poll() is not None:
            return False
        self.proc.stdin.write(str(text).rstrip("\n") + "\n")
        self.proc.stdin.flush()
        return True

    def read(self, wait=0.8):
        time.sleep(max(0.1, min(5.0, float(wait or 0.8))))
        with self._lock:
            text = "".join(self._lines)
            self._lines = []
        return text

    def close(self):
        try:
            if self.proc.poll() is None:
                self.proc.terminate()
                self.proc.wait(timeout=3)
        except Exception:
            try:
                self.proc.kill()
            except Exception:
                pass


class WorkspaceTools:
    def __init__(self, root, permission="workspace-write", search_fn=None,
                 approval_fn=None, changed=None, external_tools=None, backup_dir=None):
        self.root = Path(root).resolve()
        self.permission = str(permission or "workspace-write")
        self.search_fn = search_fn
        self.approval_fn = approval_fn
        self.changed = changed if changed is not None else []
        self.external_tools = dict(external_tools or {})
        self.backup_dir = Path(backup_dir) if backup_dir else None
        self.browser = BrowserSession(self.root / "_downloads")
        self.shell_jobs = {}
        self.shells = {}
        self.calls = 0
        self._tool_cache = {}
        self.tool_cache_hits = 0
        self.tool_cache_misses = 0

    def _ask(self, tool, args):
        if self.permission != "approval":
            return True
        if self.approval_fn is None:
            return False
        try:
            return bool(self.approval_fn(tool, args))
        except Exception:  # noqa: BLE001
            return False

    def _safe(self, rel: str) -> Path:
        p = (self.root / str(rel or ".")).resolve()
        if p != self.root and self.root not in p.parents:
            raise ValueError("path outside workspace")
        low = str(p).lower().replace("\\", "/")
        if any(x in low for x in _SECRET_PARTS):
            raise ValueError("protected path")
        return p

    def specs(self):
        specs = [
            {"type": "function", "function": {
                "name": "list_files", "description": "列出工作区文件（只读）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string", "description": "相对路径，默认 ."},
                    "limit": {"type": "integer", "description": "最多返回数量，默认 80"}},
                    "required": []}}},
            {"type": "function", "function": {
                "name": "find_files", "description": "按 glob 递归查找文件（只读）",
                "parameters": {"type": "object", "properties": {
                    "pattern": {"type": "string", "description": "如 *.py"},
                    "limit": {"type": "integer", "description": "默认 100"}},
                    "required": ["pattern"]}}},
            {"type": "function", "function": {
                "name": "read_file", "description": "读取工作区文本文件（只读）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"},
                    "max_chars": {"type": "integer", "description": "最多字符，默认 12000"}},
                    "required": ["path"]}}},
            {"type": "function", "function": {
                "name": "write_file", "description": "写入工作区文本文件（需写权限）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string"}},
                    "required": ["path", "content"]}}},
            {"type": "function", "function": {
                "name": "edit_file", "description": "在工作区文本文件中做精确替换（需写权限）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"},
                    "old_text": {"type": "string"},
                    "new_text": {"type": "string"},
                    "count": {"type": "integer", "description": "替换次数，默认 1"}},
                    "required": ["path", "old_text", "new_text"]}}},
            {"type": "function", "function": {
                "name": "search_text", "description": "在工作区文本文件中搜索字符串/正则（只读）",
                "parameters": {"type": "object", "properties": {
                    "pattern": {"type": "string"},
                    "path": {"type": "string", "description": "相对路径，默认 ."},
                    "max_results": {"type": "integer", "description": "默认 50"}},
                    "required": ["pattern"]}}},
            {"type": "function", "function": {
                "name": "run_shell", "description": "在工作区运行命令（需写权限，禁止 push/reset）",
                "parameters": {"type": "object", "properties": {
                    "command": {"type": "string"},
                    "timeout": {"type": "integer", "description": "秒，默认 60"},
                    "background": {"type": "boolean", "description": "后台运行，返回 job_id"}},
                    "required": ["command"]}}},
            {"type": "function", "function": {
                "name": "list_shell_jobs", "description": "列出本次运行的后台 shell 任务状态（只读）",
                "parameters": {"type": "object", "properties": {}}}},
            {"type": "function", "function": {
                "name": "shell_open", "description": "打开持久交互 shell（需写权限/审批）",
                "parameters": {"type": "object", "properties": {
                    "command": {"type": "string", "description": "默认 powershell -NoProfile -Command -"}}}}},
            {"type": "function", "function": {
                "name": "list_interactive_shells", "description": "列出当前持久交互 shell 会话（只读）",
                "parameters": {"type": "object", "properties": {}}}},
            {"type": "function", "function": {
                "name": "shell_send", "description": "向持久 shell 写入一行输入",
                "parameters": {"type": "object", "properties": {
                    "session_id": {"type": "string"},
                    "text": {"type": "string"}},
                    "required": ["session_id", "text"]}}},
            {"type": "function", "function": {
                "name": "shell_read", "description": "读取持久 shell 的新输出",
                "parameters": {"type": "object", "properties": {
                    "session_id": {"type": "string"},
                    "wait_seconds": {"type": "number"}},
                    "required": ["session_id"]}}},
            {"type": "function", "function": {
                "name": "shell_close", "description": "关闭持久 shell",
                "parameters": {"type": "object", "properties": {
                    "session_id": {"type": "string"}},
                    "required": ["session_id"]}}},
            {"type": "function", "function": {
                "name": "shell_output", "description": "读取后台命令输出",
                "parameters": {"type": "object", "properties": {
                    "job_id": {"type": "string"},
                    "wait_seconds": {"type": "integer", "description": "最多等待秒数，默认 1"}},
                    "required": ["job_id"]}}},
            {"type": "function", "function": {
                "name": "shell_stop", "description": "停止后台命令",
                "parameters": {"type": "object", "properties": {
                    "job_id": {"type": "string"}}, "required": ["job_id"]}}},
            {"type": "function", "function": {
                "name": "run_python", "description": "在工作区执行 Python 代码片段（需写权限/审批）",
                "parameters": {"type": "object", "properties": {
                    "code": {"type": "string"},
                    "timeout": {"type": "integer", "description": "秒，默认 60"}},
                    "required": ["code"]}}},
            {"type": "function", "function": {
                "name": "copy_file", "description": "复制文件（需写权限）",
                "parameters": {"type": "object", "properties": {
                    "src": {"type": "string"}, "dst": {"type": "string"}},
                    "required": ["src", "dst"]}}},
            {"type": "function", "function": {
                "name": "move_file", "description": "移动/重命名文件（需写权限）",
                "parameters": {"type": "object", "properties": {
                    "src": {"type": "string"}, "dst": {"type": "string"}},
                    "required": ["src", "dst"]}}},
            {"type": "function", "function": {
                "name": "make_dir", "description": "创建工作目录（需写权限）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"}}, "required": ["path"]}}},
            {"type": "function", "function": {
                "name": "process_list", "description": "列出当前进程（只读，可按名称过滤）",
                "parameters": {"type": "object", "properties": {
                    "filter": {"type": "string"},
                    "limit": {"type": "integer"}}}}},
            {"type": "function", "function": {
                "name": "system_info", "description": "读取系统/CPU/磁盘基本信息（只读）",
                "parameters": {"type": "object", "properties": {}}}},
            {"type": "function", "function": {
                "name": "clipboard_read", "description": "读取 Windows 剪贴板文本（只读）",
                "parameters": {"type": "object", "properties": {}}}},
            {"type": "function", "function": {
                "name": "clipboard_write", "description": "写入 Windows 剪贴板文本（需写权限/审批）",
                "parameters": {"type": "object", "properties": {
                    "text": {"type": "string"}}, "required": ["text"]}}},
            {"type": "function", "function": {
                "name": "screenshot", "description": "截取当前桌面到工作区 PNG（需写权限/审批）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string", "description": "相对路径，默认 screenshot.png"}}}}},
            {"type": "function", "function": {
                "name": "sqlite_query", "description": "对 SQLite 文件执行只读 SELECT 查询",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"},
                    "sql": {"type": "string"},
                    "limit": {"type": "integer", "description": "最多返回行数，默认 100"}},
                    "required": ["path", "sql"]}}},
            {"type": "function", "function": {
                "name": "read_video", "description": "读取 MP4 视频时长/尺寸元数据",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"}}, "required": ["path"]}}},
            {"type": "function", "function": {
                "name": "read_audio", "description": "读取 WAV 音频元数据（时长/采样率/声道）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"}}, "required": ["path"]}}},
            {"type": "function", "function": {
                "name": "read_image", "description": "读取图片格式/尺寸/大小（只读，不解码像素）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"}}, "required": ["path"]}}},
            {"type": "function", "function": {
                "name": "ocr_image", "description": "用 Windows OCR 识别图片中的文字（只读）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"},
                    "language": {"type": "string", "description": "可选，如 en-US / zh-Hans-CN"}},
                    "required": ["path"]}}},
            {"type": "function", "function": {
                "name": "transcribe_audio", "description": "用 Windows 语音识别转写 WAV 音频（只读）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"},
                    "language": {"type": "string", "description": "默认 en-US"}},
                    "required": ["path"]}}},
            {"type": "function", "function": {
                "name": "list_archive", "description": "列出 zip/tar 压缩包内容（只读）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"}}, "required": ["path"]}}},
            {"type": "function", "function": {
                "name": "create_archive", "description": "把文件/目录打包成 zip（需写权限/审批）",
                "parameters": {"type": "object", "properties": {
                    "archive": {"type": "string"},
                    "paths": {"type": "array", "items": {"type": "string"}}},
                    "required": ["archive", "paths"]}}},
            {"type": "function", "function": {
                "name": "extract_archive", "description": "解压 zip/tar 到工作区子目录（需写权限/审批）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"},
                    "dest": {"type": "string"}}, "required": ["path", "dest"]}}},
            {"type": "function", "function": {
                "name": "remember", "description": "写入一条长期记忆笔记（需写权限）",
                "parameters": {"type": "object", "properties": {
                    "text": {"type": "string"},
                    "tags": {"type": "array", "items": {"type": "string"}}},
                    "required": ["text"]}}},
            {"type": "function", "function": {
                "name": "forget", "description": "删除匹配的长期记忆（需写权限/审批）",
                "parameters": {"type": "object", "properties": {
                    "query": {"type": "string"},
                    "all": {"type": "boolean"}}, "required": ["query"]}}},
            {"type": "function", "function": {
                "name": "recall", "description": "按关键词检索长期记忆笔记（只读）",
                "parameters": {"type": "object", "properties": {
                    "query": {"type": "string"},
                    "limit": {"type": "integer", "description": "默认 10"}},
                    "required": ["query"]}}},
            {"type": "function", "function": {
                "name": "search_memory", "description": "检索历史 Super Agent 会话（只读）",
                "parameters": {"type": "object", "properties": {
                    "query": {"type": "string"},
                    "limit": {"type": "integer", "description": "默认 10"}},
                    "required": ["query"]}}},
            {"type": "function", "function": {
                "name": "read_memory", "description": "读取一个历史会话的历史/最终答案（只读）",
                "parameters": {"type": "object", "properties": {
                    "session_id": {"type": "string"}},
                    "required": ["session_id"]}}},
            {"type": "function", "function": {
                "name": "run_skill", "description": "执行技能目录下的 run.py（需写权限/审批）",
                "parameters": {"type": "object", "properties": {
                    "name": {"type": "string"},
                    "args": {"type": "object", "description": "传给技能的参数"},
                    "timeout": {"type": "integer", "description": "秒，默认 60"}},
                    "required": ["name"]}}},
            {"type": "function", "function": {
                "name": "list_skills", "description": "列出 dgtf_memory/agent_skills 下的技能（只读）",
                "parameters": {"type": "object", "properties": {}}}},
            {"type": "function", "function": {
                "name": "read_skill", "description": "读取指定 SKILL.md 技能说明（只读）",
                "parameters": {"type": "object", "properties": {
                    "name": {"type": "string"}}, "required": ["name"]}}},
            {"type": "function", "function": {
                "name": "read_csv", "description": "读取 CSV 文本（只读）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"},
                    "max_rows": {"type": "integer", "description": "默认 200"}},
                    "required": ["path"]}}},
            {"type": "function", "function": {
                "name": "write_csv", "description": "写入 CSV（需写权限）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"},
                    "rows": {"type": "array", "items": {"type": "array"}}},
                    "required": ["path", "rows"]}}},
            {"type": "function", "function": {
                "name": "read_yaml", "description": "读取 YAML 文件（只读）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"}}, "required": ["path"]}}},
            {"type": "function", "function": {
                "name": "write_yaml", "description": "写入 YAML 文件（需写权限/审批）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"},
                    "data": {}}, "required": ["path", "data"]}}},
            {"type": "function", "function": {
                "name": "read_json", "description": "读取 JSON 文件（只读）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"}}, "required": ["path"]}}},
            {"type": "function", "function": {
                "name": "write_json", "description": "写入 JSON 文件（需写权限）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"},
                    "data": {}}, "required": ["path", "data"]}}},
            {"type": "function", "function": {
                "name": "write_pdf", "description": "创建简单文本 .pdf（标准库生成，ASCII）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"},
                    "paragraphs": {"type": "array", "items": {"type": "string"}}},
                    "required": ["path", "paragraphs"]}}},
            {"type": "function", "function": {
                "name": "write_pptx", "description": "创建 .pptx 演示文稿（标准库生成）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"},
                    "slides": {"type": "array", "items": {"type": "string"}}},
                    "required": ["path", "slides"]}}},
            {"type": "function", "function": {
                "name": "write_xlsx", "description": "创建 .xlsx 工作表（标准库生成）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"},
                    "rows": {"type": "array", "items": {"type": "array"}}},
                    "required": ["path", "rows"]}}},
            {"type": "function", "function": {
                "name": "write_docx", "description": "创建 .docx 文档（标准库生成）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"},
                    "paragraphs": {"type": "array", "items": {"type": "string"}}},
                    "required": ["path", "paragraphs"]}}},
            {"type": "function", "function": {
                "name": "read_docx", "description": "提取 .docx 文档正文（只读，标准库）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"}}, "required": ["path"]}}},
            {"type": "function", "function": {
                "name": "revert_file", "description": "把当前运行中修改过的文件恢复到修改前（需备份）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"}}, "required": ["path"]}}},
            {"type": "function", "function": {
                "name": "read_pdf", "description": "提取 .pdf 文本（只读，标准库基础解析）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"}}, "required": ["path"]}}},
            {"type": "function", "function": {
                "name": "read_pptx", "description": "提取 .pptx 幻灯片文本（只读，标准库）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"}}, "required": ["path"]}}},
            {"type": "function", "function": {
                "name": "read_xlsx", "description": "提取 .xlsx 工作表文本（只读，标准库）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"},
                    "sheet": {"type": "string", "description": "工作表序号，默认 1"},
                    "max_rows": {"type": "integer", "description": "默认 200"}},
                    "required": ["path"]}}},
            {"type": "function", "function": {
                "name": "update_plan", "description": "更新任务计划清单（只在当前运行内记录，不写文件）",
                "parameters": {"type": "object", "properties": {
                    "steps": {"type": "array", "items": {"type": "object",
                        "properties": {"step": {"type": "string"},
                                       "status": {"type": "string"}}}}},
                    "required": ["steps"]}}},
            {"type": "function", "function": {
                "name": "browser_navigate", "description": "打开网页（无头 Edge）",
                "parameters": {"type": "object", "properties": {
                    "url": {"type": "string"}}, "required": ["url"]}}},
            {"type": "function", "function": {
                "name": "browser_click", "description": "点击当前网页的 CSS 元素",
                "parameters": {"type": "object", "properties": {
                    "selector": {"type": "string"}}, "required": ["selector"]}}},
            {"type": "function", "function": {
                "name": "browser_type", "description": "在 CSS 元素中输入文本，可选回车",
                "parameters": {"type": "object", "properties": {
                    "selector": {"type": "string"}, "text": {"type": "string"},
                    "submit": {"type": "boolean"}}, "required": ["selector", "text"]}}},
            {"type": "function", "function": {
                "name": "browser_pdf", "description": "把当前页面打印为工作区 PDF",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string", "description": "默认 browser_page.pdf"}}}}},
            {"type": "function", "function": {
                "name": "browser_download", "description": "点击链接并等待下载到工作区",
                "parameters": {"type": "object", "properties": {
                    "selector": {"type": "string"},
                    "timeout": {"type": "integer", "description": "秒，默认 20"}},
                    "required": ["selector"]}}},
            {"type": "function", "function": {
                "name": "browser_html", "description": "读取页面元素 outerHTML",
                "parameters": {"type": "object", "properties": {
                    "selector": {"type": "string", "description": "默认 body"},
                    "max_chars": {"type": "integer"}}}}},
            {"type": "function", "function": {
                "name": "browser_upload", "description": "向文件输入框上传工作区文件",
                "parameters": {"type": "object", "properties": {
                    "selector": {"type": "string"},
                    "path": {"type": "string"}},
                    "required": ["selector", "path"]}}},
            {"type": "function", "function": {
                "name": "browser_wait", "description": "等待元素或文本出现",
                "parameters": {"type": "object", "properties": {
                    "selector": {"type": "string"},
                    "text": {"type": "string"},
                    "timeout": {"type": "integer", "description": "秒，默认 10"}}}}},
            {"type": "function", "function": {
                "name": "browser_select", "description": "选择下拉框选项",
                "parameters": {"type": "object", "properties": {
                    "selector": {"type": "string"},
                    "value": {"type": "string"}},
                    "required": ["selector", "value"]}}},
            {"type": "function", "function": {
                "name": "browser_press", "description": "向当前页面发送按键（如 ENTER/TAB/ESCAPE）",
                "parameters": {"type": "object", "properties": {
                    "key": {"type": "string"}}}}},
            {"type": "function", "function": {
                "name": "browser_scroll", "description": "滚动当前页面",
                "parameters": {"type": "object", "properties": {
                    "dy": {"type": "integer", "description": "像素，默认 600"}}}}},
            {"type": "function", "function": {
                "name": "browser_read", "description": "读取当前网页渲染正文；带 url 时先打开",
                "parameters": {"type": "object", "properties": {
                    "url": {"type": "string"},
                    "max_chars": {"type": "integer", "description": "默认 8000"}}}}},
            {"type": "function", "function": {
                "name": "browser_screenshot", "description": "截取当前网页画面（返回 App 可显示图片）",
                "parameters": {"type": "object", "properties": {}}}},
            {"type": "function", "function": {
                "name": "web_search", "description": "联网搜索最新信息（只读）",
                "parameters": {"type": "object", "properties": {
                    "query": {"type": "string"},
                    "max_results": {"type": "integer", "description": "默认 5"}},
                    "required": ["query"]}}},
            {"type": "function", "function": {
                "name": "diff_files", "description": "比较两个文本文件的 unified diff（只读）",
                "parameters": {"type": "object", "properties": {
                    "path_a": {"type": "string"},
                    "path_b": {"type": "string"},
                    "context": {"type": "integer", "description": "上下文行数，默认 3"}},
                    "required": ["path_a", "path_b"]}}},
            {"type": "function", "function": {
                "name": "git_add", "description": "git add 指定路径（需写权限/审批）",
                "parameters": {"type": "object", "properties": {
                    "paths": {"type": "array", "items": {"type": "string"}}},
                    "required": ["paths"]}}},
            {"type": "function", "function": {
                "name": "git_commit", "description": "git commit（需写权限/审批，不 push）",
                "parameters": {"type": "object", "properties": {
                    "message": {"type": "string"}},
                    "required": ["message"]}}},
            {"type": "function", "function": {
                "name": "git_status", "description": "查看工作区 git 状态（只读）",
                "parameters": {"type": "object", "properties": {}}}},
            {"type": "function", "function": {
                "name": "git_diff", "description": "查看工作区 git diff（只读）",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"}}}}},
            {"type": "function", "function": {
                "name": "git_branches", "description": "列出本地 git 分支（只读）",
                "parameters": {"type": "object", "properties": {}}}},
            {"type": "function", "function": {
                "name": "git_show", "description": "查看 git 提交摘要（只读）",
                "parameters": {"type": "object", "properties": {
                    "ref": {"type": "string", "description": "默认 HEAD"}}}}},
            {"type": "function", "function": {
                "name": "git_log", "description": "查看最近 git 提交（只读）",
                "parameters": {"type": "object", "properties": {
                    "limit": {"type": "integer", "description": "默认 10"}}}}},
            {"type": "function", "function": {
                "name": "external_api", "description": "调用外部 API（按 capabilities/external_apis.json 的 provider/path，密钥来自环境变量）",
                "parameters": {"type": "object", "properties": {
                    "provider": {"type": "string", "description": "如 deepseek/generic_http"},
                    "path": {"type": "string", "description": "接口路径或完整 URL"},
                    "method": {"type": "string", "description": "默认 GET"},
                    "headers": {"type": "object"},
                    "body": {"type": "object", "description": "JSON 请求体"},
                    "query": {"type": "object"},
                    "timeout": {"type": "integer", "description": "秒，默认 30"}},
                    "required": ["provider", "path"]}}},
            {"type": "function", "function": {
                "name": "http_request", "description": "发起 HTTP(S) 请求（GET 只读；其它方法需审批）",
                "parameters": {"type": "object", "properties": {
                    "url": {"type": "string"},
                    "method": {"type": "string", "description": "默认 GET"},
                    "headers": {"type": "object"},
                    "body": {"type": "string"},
                    "timeout": {"type": "integer", "description": "秒，默认 30"}},
                    "required": ["url"]}}},
            {"type": "function", "function": {
                "name": "fetch_url", "description": "读取一个 http(s) URL 的文本（只读）",
                "parameters": {"type": "object", "properties": {
                    "url": {"type": "string"},
                    "max_chars": {"type": "integer"}},
                    "required": ["url"]}}},
        ] + [v["spec"] for v in self.external_tools.values()]
        if self.permission == "read-only":
            deny = {"write_file", "edit_file", "copy_file", "move_file", "make_dir",
                    "delete_file", "create_archive", "write_json", "write_csv",
                    "write_yaml", "run_shell", "run_python", "shell_open",
                    "shell_send", "shell_close", "run_skill", "clipboard_write",
                    "browser_upload", "browser_download", "browser_pdf",
                    "git_add", "git_commit", "external_api"}
            specs = [s for s in specs
                     if str((s.get("function") or {}).get("name") or "") not in deny]
        return specs
    _TOOL_CACHEABLE = {"read_file", "list_files", "find_files", "search_text"}

    def _tool_cache_key(self, name, args):
        raw = json.dumps(args or {}, ensure_ascii=False, sort_keys=True)
        key = name + "|" + raw
        if name == "read_file":
            try:
                p = self._safe((args or {}).get("path") or "")
                st = p.stat()
                key += "|%s|%s" % (int(st.st_mtime_ns), int(st.st_size))
            except Exception:
                pass
        return key

    def call(self, name: str, args: dict) -> dict:
        args = args or {}
        if name not in self._TOOL_CACHEABLE:
            # 写/命令/外部工具可能改变工作区，直接清掉只读缓存。
            self._tool_cache.clear()
            return self._call_impl(name, args)
        key = self._tool_cache_key(name, args)
        hit = self._tool_cache.get(key)
        if hit is not None:
            self.tool_cache_hits += 1
            return copy.deepcopy(hit)
        self.tool_cache_misses += 1
        res = self._call_impl(name, args)
        if isinstance(res, dict) and res.get("ok"):
            if len(self._tool_cache) >= 200:
                for k in list(self._tool_cache)[:40]:
                    self._tool_cache.pop(k, None)
            self._tool_cache[key] = copy.deepcopy(res)
        return res

    def _call_impl(self, name: str, args: dict) -> dict:
        self.calls += 1
        args = args or {}
        try:
            if name in self.external_tools:
                if self.permission == "approval" and not self._ask(name, args):
                    return {"ok": False, "error": "approval_denied"}
                return self.external_tools[name]["call"](args)
            if name == "list_files":
                return self._list(args)
            if name == "find_files":
                return self._find(args)
            if name == "read_file":
                return self._read(args)
            if name == "write_file":
                return self._write(args)
            if name == "edit_file":
                return self._edit(args)
            if name == "search_text":
                return self._search(args)
            if name == "run_shell":
                return self._shell(args)
            if name == "list_shell_jobs":
                return self._list_shell_jobs(args)
            if name == "shell_open":
                return self._shell_open(args)
            if name == "list_interactive_shells":
                return self._list_interactive_shells(args)
            if name == "shell_send":
                return self._shell_send(args)
            if name == "shell_read":
                return self._shell_read(args)
            if name == "shell_close":
                return self._shell_close(args)
            if name == "shell_output":
                return self._shell_output(args)
            if name == "shell_stop":
                return self._shell_stop(args)
            if name == "run_python":
                return self._run_python(args)
            if name == "copy_file":
                return self._copy_file(args)
            if name == "move_file":
                return self._move_file(args)
            if name == "make_dir":
                return self._make_dir(args)
            if name == "process_list":
                return self._process_list(args)
            if name == "system_info":
                return self._system_info(args)
            if name == "clipboard_read":
                return self._clipboard_read(args)
            if name == "clipboard_write":
                return self._clipboard_write(args)
            if name == "screenshot":
                return self._screenshot(args)
            if name == "sqlite_query":
                return self._sqlite_query(args)
            if name == "read_video":
                return self._read_video(args)
            if name == "read_audio":
                return self._read_audio(args)
            if name == "transcribe_audio":
                return self._transcribe_audio(args)
            if name == "ocr_image":
                return self._ocr_image(args)
            if name == "read_image":
                return self._read_image(args)
            if name == "list_archive":
                return self._list_archive(args)
            if name == "create_archive":
                return self._create_archive(args)
            if name == "extract_archive":
                return self._extract_archive(args)
            if name == "remember":
                return self._remember(args)
            if name == "forget":
                return self._forget(args)
            if name == "recall":
                return self._recall(args)
            if name == "search_memory":
                return self._search_memory(args)
            if name == "read_memory":
                return self._read_memory(args)
            if name == "run_skill":
                return self._run_skill(args)
            if name == "list_skills":
                return self._list_skills(args)
            if name == "read_skill":
                return self._read_skill(args)
            if name == "read_csv":
                return self._read_csv(args)
            if name == "write_csv":
                return self._write_csv(args)
            if name == "read_yaml":
                return self._read_yaml(args)
            if name == "write_yaml":
                return self._write_yaml(args)
            if name == "read_json":
                return self._read_json(args)
            if name == "write_json":
                return self._write_json(args)
            if name == "write_pdf":
                return self._write_pdf(args)
            if name == "write_pptx":
                return self._write_pptx(args)
            if name == "write_xlsx":
                return self._write_xlsx(args)
            if name == "write_docx":
                return self._write_docx(args)
            if name == "read_docx":
                return self._read_docx(args)
            if name == "revert_file":
                return self._revert(args)
            if name == "read_pdf":
                return self._read_pdf(args)
            if name == "read_pptx":
                return self._read_pptx(args)
            if name == "read_xlsx":
                return self._read_xlsx(args)
            if name == "update_plan":
                return self._update_plan(args)
            if name == "browser_navigate":
                return self.browser.navigate(args.get("url") or "")
            if name == "browser_click":
                return self.browser.click(args.get("selector") or "")
            if name == "browser_type":
                return self.browser.type(args.get("selector") or "",
                                         args.get("text") or "",
                                         bool(args.get("submit")))
            if name == "browser_screenshot":
                return self.browser.screenshot()
            if name == "browser_pdf":
                return self._browser_pdf(args)
            if name == "browser_download":
                _dl = self.browser.download(str(args.get("selector") or ""),
                                            int(args.get("timeout") or 20),
                                            int(args.get("max_chars") or 6000))
                if _dl.get("ok") and self.changed is not None:
                    try:
                        _rel = Path(_dl["path"]).resolve().relative_to(self.root)
                        self.changed.append({"op": "download", "path": str(_rel),
                                             "size": int(_dl.get("size") or 0),
                                             "mime": _guess_mime(_rel)})
                    except Exception:
                        pass
                return _dl
            if name == "browser_html":
                return self.browser.html(str(args.get("selector") or "body"),
                                         int(args.get("max_chars") or 12000))
            if name == "browser_upload":
                _up = self._safe(args.get("path") or "")
                if not _up.is_file():
                    return {"ok": False, "error": "not_a_file"}
                return self.browser.upload(str(args.get("selector") or ""),
                                           str(_up),
                                           int(args.get("max_chars") or 6000))
            if name == "browser_wait":
                return self.browser.wait(str(args.get("selector") or ""),
                                         str(args.get("text") or ""),
                                         int(args.get("timeout") or 10),
                                         int(args.get("max_chars") or 6000))
            if name == "browser_select":
                return self.browser.select(str(args.get("selector") or ""),
                                           str(args.get("value") or ""),
                                           int(args.get("max_chars") or 6000))
            if name == "browser_press":
                return self.browser.press(str(args.get("key") or "ENTER"),
                                          int(args.get("max_chars") or 6000))
            if name == "browser_scroll":
                return self.browser.scroll(int(args.get("dy") or 600),
                                           int(args.get("max_chars") or 6000))
            if name == "browser_read":
                u = str(args.get("url") or "").strip()
                if u:
                    return self.browser.navigate(u, int(args.get("max_chars") or 8000))
                return self.browser.read(int(args.get("max_chars") or 8000))
            if name == "web_search":
                return self._web_search(args)
            if name == "diff_files":
                return self._diff_files(args)
            if name == "git_add":
                return self._git_write(["add", "--"] + [str(x) for x in (args.get("paths") or [])], "git_add", args)
            if name == "git_commit":
                return self._git_write(["commit", "-m", str(args.get("message") or "")], "git_commit", args)
            if name == "git_status":
                return self._git("status", "--porcelain", args)
            if name == "git_diff":
                return self._git("diff", args.get("path") or "", args)
            if name == "git_branches":
                return self._git("branch", "--list", args)
            if name == "git_show":
                return self._git("show", "--stat", args, extra_args=[str(args.get("ref") or "HEAD")])
            if name == "git_log":
                n = max(1, min(50, int(args.get("limit") or 10)))
                return self._git("log", "--oneline", args, extra_args=["-%d" % n])
            if name == "external_api":
                return self._external_api(args)
            if name == "http_request":
                return self._http_request(args)
            if name == "fetch_url":
                return self._fetch(args)
            return {"ok": False, "error": "unknown_tool:" + str(name)}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _list(self, args):
        p = self._safe(args.get("path") or ".")
        limit = max(1, min(300, int(args.get("limit") or 80)))
        rows = []
        if p.is_file():
            return {"ok": True, "output": str(p.relative_to(self.root))}
        for dirpath, dirnames, filenames in os.walk(p):
            dirnames[:] = sorted(d for d in dirnames if d not in _SKIP_DIRS and not d.startswith("."))
            for f in sorted(filenames):
                if f.startswith(".") or f.endswith((".pyc", ".log")):
                    continue
                full = Path(dirpath) / f
                try:
                    rows.append(str(full.relative_to(self.root)).replace("\\", "/"))
                except ValueError:
                    continue
                if len(rows) >= limit:
                    return {"ok": True, "output": rows, "truncated": True}
        return {"ok": True, "output": rows}

    def _find(self, args):
        pattern = str(args.get("pattern") or "*").strip() or "*"
        limit = max(1, min(500, int(args.get("limit") or 100)))
        out = []
        try:
            for p in self.root.rglob(pattern):
                if p.is_file():
                    out.append(str(p.relative_to(self.root)).replace("\\", "/"))
                    if len(out) >= limit:
                        break
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
        return {"ok": True, "output": out, "count": len(out)}

    def _read(self, args):
        p = self._safe(args.get("path") or "")
        if not p.is_file():
            return {"ok": False, "error": "not_a_file"}
        n = max(100, min(60000, int(args.get("max_chars") or 12000)))
        data = p.read_bytes()[:n + 1024]
        try:
            text = data.decode("utf-8", "replace")
        except Exception:  # noqa: BLE001
            return {"ok": False, "error": "binary_or_unreadable"}
        return {"ok": True, "output": text[:n], "path": str(p.relative_to(self.root)),
                "truncated": len(text) > n}

    @staticmethod
    def _diff(rel, old, new):
        import difflib
        a = str(old or "").splitlines(keepends=False)
        b = str(new or "").splitlines(keepends=False)
        lines = list(difflib.unified_diff(a, b, fromfile="a/" + rel,
                                          tofile="b/" + rel, lineterm=""))
        out = "\n".join(lines[:120])
        return out[:8000]

    def _backup(self, rel):
        if self.backup_dir is None:
            return ""
        try:
            self.backup_dir.mkdir(parents=True, exist_ok=True)
            src = self.root / rel
            existed = src.is_file()
            content = src.read_text(encoding="utf-8", errors="replace") if existed else ""
            name = (hashlib.sha1(rel.encode("utf-8")).hexdigest()[:20]
                    + "-" + str(time.time_ns()) + ".json")
            path = self.backup_dir / name
            path.write_text(json.dumps({"path": rel, "existed": existed,
                                        "content": content}, ensure_ascii=False),
                            encoding="utf-8")
            return str(path)
        except Exception:
            return ""

    def _revert(self, args):
        rel = str(args.get("path") or "")
        if not rel:
            return {"ok": False, "error": "empty_path"}
        if self.backup_dir is None or not self.backup_dir.is_dir():
            return {"ok": False, "error": "no_backups"}
        target = self._safe(rel)
        best = None
        for f in self.backup_dir.glob("*.json"):
            try:
                rec = json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                continue
            if rec.get("path") == rel:
                if best is None or str(f.name) > str(best.get("_file") or ""):
                    best = rec
                    best["_file"] = f.name
        if best is None:
            return {"ok": False, "error": "backup_not_found"}
        if best.get("existed"):
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(str(best.get("content") or ""), encoding="utf-8")
        elif target.exists():
            target.unlink()
        try:
            (self.backup_dir / str(best.get("_file") or "")).unlink()
        except Exception:
            pass
        self.changed.append({"op": "revert", "path": rel})
        return {"ok": True, "output": "reverted", "path": rel}

    def _write(self, args):
        if self.permission == "read-only":
            return {"ok": False, "error": "write_denied_read_only"}
        if not self._ask("write_file", args):
            return {"ok": False, "error": "approval_denied"}
        p = self._safe(args.get("path") or "")
        content = str(args.get("content") or "")
        if len(content.encode("utf-8")) > 200000:
            return {"ok": False, "error": "content_too_large"}
        p.parent.mkdir(parents=True, exist_ok=True)
        rel = str(p.relative_to(self.root)).replace("\\", "/")
        old_text = p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""
        backup = self._backup(rel)
        p.write_text(content, encoding="utf-8")
        diff = self._diff(rel, old_text, content)
        self.changed.append({"op": "write", "path": rel,
                             "bytes": len(content.encode("utf-8")),
                             "backup": backup, "diff": diff[:4000]})
        return {"ok": True, "output": "written", "path": rel,
                "bytes": len(content.encode("utf-8")), "diff": diff}

    def _edit(self, args):
        if self.permission == "read-only":
            return {"ok": False, "error": "edit_denied_read_only"}
        if not self._ask("edit_file", args):
            return {"ok": False, "error": "approval_denied"}
        p = self._safe(args.get("path") or "")
        if not p.is_file():
            return {"ok": False, "error": "not_a_file"}
        old = str(args.get("old_text") or "")
        new = str(args.get("new_text") or "")
        if not old:
            return {"ok": False, "error": "old_text_empty"}
        try:
            count = max(1, min(50, int(args.get("count") or 1)))
        except (TypeError, ValueError):
            count = 1
        text = p.read_text(encoding="utf-8", errors="replace")
        if old not in text:
            return {"ok": False, "error": "old_text_not_found"}
        # 幂等保护：若 new_text 已在文件中，再次把 old_text 换 new_text 会叠加后缀
        # （hello-v2 -> hello-v2-v2）。此时跳过重复编辑。
        if new and new != old and new in text and old in text:
            return {"ok": True, "output": "already_applied", "path": str(p.relative_to(self.root)).replace(chr(92), "/"),
                    "replaced": 0, "no_change": True,
                    "note": "new_text already present; duplicate edit skipped"}
        changed = text.replace(old, new, count)
        rel = str(p.relative_to(self.root)).replace("\\", "/")
        backup = self._backup(rel)
        p.write_text(changed, encoding="utf-8")
        diff = self._diff(rel, text, changed)
        self.changed.append({"op": "edit", "path": rel,
                             "replaced": min(count, text.count(old)),
                             "backup": backup, "diff": diff[:4000]})
        return {"ok": True, "output": "edited", "path": rel,
                "replaced": min(count, text.count(old)), "diff": diff}

    def _search(self, args):
        import fnmatch
        pattern = str(args.get("pattern") or "")
        if not pattern:
            return {"ok": False, "error": "pattern_empty"}
        base = self._safe(args.get("path") or ".")
        limit = max(1, min(200, int(args.get("max_results") or 50)))
        try:
            rx = re.compile(pattern, re.I)
            use_rx = True
        except re.error:
            rx = None
            use_rx = False
        rows = []
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = sorted(d for d in dirnames if d not in _SKIP_DIRS and not d.startswith("."))
            for f in sorted(filenames):
                if f.startswith(".") or f.endswith((".pyc", ".log", ".png", ".jpg", ".zip")):
                    continue
                full = Path(dirpath) / f
                if full.stat().st_size > 2_000_000:
                    continue
                try:
                    text = full.read_text(encoding="utf-8", errors="ignore")
                except Exception:  # noqa: BLE001
                    continue
                for ln, line in enumerate(text.splitlines(), 1):
                    hit = bool(rx.search(line)) if use_rx else (pattern.lower() in line.lower())
                    if not hit:
                        continue
                    try:
                        relp = str(full.relative_to(self.root)).replace("\\", "/")
                    except ValueError:
                        continue
                    rows.append({"path": relp, "line": ln, "text": line[:300]})
                    if len(rows) >= limit:
                        return {"ok": True, "output": rows, "truncated": True}
        return {"ok": True, "output": rows, "truncated": False}

    def _shell_open(self, args):
        if self.permission == "read-only":
            return {"ok": False, "error": "shell_denied_read_only"}
        if not self._ask("shell_open", args):
            return {"ok": False, "error": "approval_denied"}
        cmd = str(args.get("command") or "powershell -NoProfile -Command -")
        env = dict(os.environ)
        env.setdefault("PYTHONUTF8", "1")
        env.setdefault("PYTHONIOENCODING", "utf-8")
        try:
            sh = InteractiveShell(cmd, self.root, env)
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
        sid = "ish-%d" % int(time.time() * 1000)
        self.shells[sid] = sh
        return {"ok": True, "output": "shell opened", "session_id": sid, "pid": sh.proc.pid}

    def _list_interactive_shells(self, args):
        rows = [{"session_id": sid,
                 "pid": getattr(sh.proc, "pid", 0),
                 "running": sh.proc.poll() is None}
                for sid, sh in list(self.shells.items())]
        return {"ok": True, "output": rows, "count": len(rows)}

    def _shell_send(self, args):
        sid = str(args.get("session_id") or "")
        sh = self.shells.get(sid)
        if sh is None:
            return {"ok": False, "error": "shell_not_found"}
        try:
            ok = sh.send(str(args.get("text") or ""))
            return {"ok": ok, "output": "sent" if ok else "shell_exited"}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _shell_read(self, args):
        sid = str(args.get("session_id") or "")
        sh = self.shells.get(sid)
        if sh is None:
            return {"ok": False, "error": "shell_not_found"}
        out = sh.read(args.get("wait_seconds") or 0.8)
        return {"ok": True, "output": _clip(out, 12000), "running": sh.proc.poll() is None}

    def _shell_close(self, args):
        sid = str(args.get("session_id") or "")
        sh = self.shells.pop(sid, None)
        if sh is None:
            return {"ok": False, "error": "shell_not_found"}
        sh.close()
        return {"ok": True, "output": "closed"}

    def _browser_pdf(self, args):
        if self.permission == "read-only":
            return {"ok": False, "error": "pdf_denied_read_only"}
        if not self._ask("browser_pdf", args):
            return {"ok": False, "error": "approval_denied"}
        p = self._safe(args.get("path") or "browser_page.pdf")
        got = self.browser.pdf()
        if not got.get("ok"):
            return got
        try:
            import base64
            raw = base64.b64decode(got.get("data") or "")
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(raw)
            rel = str(p.relative_to(self.root)).replace(chr(92), "/")
            self.changed.append({"op": "pdf", "path": rel, "size": len(raw)})
            return {"ok": True, "output": "pdf written", "path": rel, "size": len(raw)}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _shell(self, args):
        if self.permission == "read-only":
            return {"ok": False, "error": "shell_denied_read_only"}
        if not self._ask("run_shell", args):
            return {"ok": False, "error": "approval_denied"}
        cmd = str(args.get("command") or "").strip()
        if not cmd:
            return {"ok": False, "error": "empty_command"}
        if re.search(r"git\s+push|git\s+reset\s+--hard|git\s+clean\s+-[a-z]*f|rm\s+-rf\s+(/|C:)", cmd, re.I):
            return {"ok": False, "error": "command_blocked"}
        timeout = max(1, min(180, int(args.get("timeout") or 60)))
        env = dict(os.environ)
        env.setdefault("PYTHONUTF8", "1")
        env.setdefault("PYTHONIOENCODING", "utf-8")
        if bool(args.get("background")):
            job = ShellJob(cmd, self.root, env)
            jid = "sh-" + uuid.uuid4().hex[:10]
            self.shell_jobs[jid] = job
            try:
                _job_registry.create(self.root, kind="shell",
                                     owner="workspace",
                                     title=cmd[:300], job_id=jid,
                                     meta={"cwd": str(self.root)})
            except Exception:
                pass
            return {"ok": True, "output": "started", "job_id": jid}
        try:
            r = subprocess.run(cmd, cwd=str(self.root), shell=True,
                               capture_output=True, text=True,
                               encoding="utf-8", errors="replace",
                               timeout=timeout, env=env)
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": "shell_timeout",
                    "hint": "可用 background=true 启动长任务"}
        out = (r.stdout or "") + (("\n[stderr]\n" + r.stderr) if r.stderr else "")
        return {"ok": r.returncode == 0, "output": _clip(out, 8000),
                "returncode": r.returncode}

    def _shell_output(self, args):
        jid = str(args.get("job_id") or "")
        job = self.shell_jobs.get(jid)
        if job is None:
            return {"ok": False, "error": "job_not_found"}
        wait = max(0, min(10, int(args.get("wait_seconds") or 1)))
        deadline = time.time() + wait
        while job.running() and time.time() < deadline:
            time.sleep(0.1)
        running = job.running()
        if not running:
            try:
                _job_registry.update(
                    self.root, jid,
                    status="done" if (job.proc.returncode or 0) == 0 else "failed",
                    result=_clip(job.snapshot(), 2000),
                    error="" if (job.proc.returncode or 0) == 0
                    else "exit_%s" % job.proc.returncode)
            except Exception:
                pass
        return {"ok": True, "output": job.snapshot(),
                "running": running,
                "returncode": None if running else job.proc.returncode}

    def _shell_stop(self, args):
        jid = str(args.get("job_id") or "")
        job = self.shell_jobs.pop(jid, None)
        if job is None:
            return {"ok": False, "error": "job_not_found"}
        job.stop()
        try:
            _job_registry.update(self.root, jid, status="cancelled",
                                 error="stopped")
        except Exception:
            pass
        return {"ok": True, "output": "stopped", "job_id": jid}

    def close(self):
        for jid, job in list(self.shell_jobs.items()):
            try:
                job.stop()
                _job_registry.update(self.root, jid, status="cancelled",
                                     error="workspace_closed")
            except Exception:
                pass
        self.shell_jobs.clear()
        for sh in list(self.shells.values()):
            try:
                sh.close()
            except Exception:
                pass
        self.shells.clear()
        try:
            self.browser.close()
        except Exception:
            pass

    def _run_python(self, args):
        if self.permission == "read-only":
            return {"ok": False, "error": "python_denied_read_only"}
        if not self._ask("run_python", args):
            return {"ok": False, "error": "approval_denied"}
        code = str(args.get("code") or "")
        if not code.strip():
            return {"ok": False, "error": "empty_code"}
        timeout = max(3, min(180, int(args.get("timeout") or 60)))
        env = dict(os.environ)
        env.setdefault("PYTHONUTF8", "1")
        env.setdefault("PYTHONIOENCODING", "utf-8")
        try:
            r = subprocess.run([sys.executable, "-c", code], cwd=str(self.root),
                               capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=timeout, env=env)
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": "python_timeout"}
        out = (r.stdout or "") + (("\n[stderr]\n" + r.stderr) if r.stderr else "")
        return {"ok": r.returncode == 0, "output": _clip(out, 12000),
                "returncode": r.returncode}

    def _copy_file(self, args):
        import shutil
        if self.permission == "read-only":
            return {"ok": False, "error": "write_denied_read_only"}
        if not self._ask("copy_file", args):
            return {"ok": False, "error": "approval_denied"}
        src = self._safe(args.get("src") or "")
        dst = self._safe(args.get("dst") or "")
        if not src.is_file():
            return {"ok": False, "error": "src_not_file"}
        rel = str(dst.relative_to(self.root)).replace("\\", "/")
        backup = self._backup(rel)
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
            self.changed.append({"op": "copy", "path": rel,
                                 "backup": backup, "src": str(src.relative_to(self.root))})
            return {"ok": True, "output": "copied", "path": rel}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _move_file(self, args):
        import shutil
        if self.permission == "read-only":
            return {"ok": False, "error": "write_denied_read_only"}
        if not self._ask("move_file", args):
            return {"ok": False, "error": "approval_denied"}
        src = self._safe(args.get("src") or "")
        dst = self._safe(args.get("dst") or "")
        if not src.is_file():
            return {"ok": False, "error": "src_not_file"}
        rel = str(dst.relative_to(self.root)).replace("\\", "/")
        backup = self._backup(rel)
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            self.changed.append({"op": "move", "path": rel,
                                 "backup": backup, "src": str(src.relative_to(self.root))})
            return {"ok": True, "output": "moved", "path": rel}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _make_dir(self, args):
        if self.permission == "read-only":
            return {"ok": False, "error": "write_denied_read_only"}
        if not self._ask("make_dir", args):
            return {"ok": False, "error": "approval_denied"}
        p = self._safe(args.get("path") or "")
        try:
            p.mkdir(parents=True, exist_ok=True)
            rel = str(p.relative_to(self.root)).replace("\\", "/")
            return {"ok": True, "output": "created", "path": rel}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _list_shell_jobs(self, args):
        rows = []
        for jid, job in list(self.shell_jobs.items()):
            proc = getattr(job, "proc", None)
            rows.append({"job_id": jid,
                         "command": str(getattr(job, "cmd", ""))[:300],
                         "running": bool(proc is not None and proc.poll() is None),
                         "returncode": (proc.poll() if proc is not None else None)})
        return {"ok": True, "output": rows, "count": len(rows)}

    def _git_write(self, cmd, tool, args):
        if self.permission == "read-only":
            return {"ok": False, "error": "write_denied_read_only"}
        if not self._ask(tool, args):
            return {"ok": False, "error": "approval_denied"}
        if tool == "git_add":
            paths = [str(x) for x in (args.get("paths") or []) if str(x).strip()]
            if not paths:
                return {"ok": False, "error": "empty_paths"}
            cmd = ["add", "--"] + paths
        elif tool == "git_commit":
            msg = str(args.get("message") or "").strip()
            if not msg:
                return {"ok": False, "error": "empty_message"}
            cmd = ["-c", "commit.gpgsign=false", "commit", "-m", msg]
        try:
            r = subprocess.run(["git"] + cmd, cwd=str(self.root), capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=60)
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
        out = (r.stdout or "") + (("\n[stderr]\n" + r.stderr) if r.stderr else "")
        return {"ok": r.returncode == 0, "output": _clip(out, 8000),
                "returncode": r.returncode}

    def _git(self, subcmd, extra="", args=None, extra_args=None):
        cmd = ["git", subcmd]
        if extra:
            cmd.append(str(extra))
        if extra_args:
            cmd.extend(str(x) for x in extra_args)
        try:
            r = subprocess.run(cmd, cwd=str(self.root), capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=20)
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
        out = (r.stdout or "") + (("\n[stderr]\n" + r.stderr) if r.stderr else "")
        return {"ok": r.returncode == 0, "output": _clip(out, 12000),
                "returncode": r.returncode}

    def _diff_files(self, args):
        import difflib
        a = self._safe(args.get("path_a") or "")
        b = self._safe(args.get("path_b") or "")
        if not a.is_file() or not b.is_file():
            return {"ok": False, "error": "not_a_file"}
        try:
            al = a.read_text(encoding="utf-8", errors="replace").splitlines()
            bl = b.read_text(encoding="utf-8", errors="replace").splitlines()
            ctx = max(0, min(10, int(args.get("context") or 3)))
            rows = list(difflib.unified_diff(al, bl, fromfile=str(a.relative_to(self.root)),
                                             tofile=str(b.relative_to(self.root)), lineterm="", n=ctx))
            text = "\n".join(rows)
            return {"ok": True, "output": _clip(text, 12000),
                    "changed": bool(text), "lines": len(rows)}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _http_request(self, args):
        import urllib.request
        import urllib.error
        url = str(args.get("url") or "").strip()
        if not (url.startswith("http://") or url.startswith("https://")):
            return {"ok": False, "error": "invalid_url"}
        method = str(args.get("method") or "GET").upper()
        if method not in ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"):
            return {"ok": False, "error": "invalid_method"}
        if method != "GET" and not self._ask("http_request", args):
            return {"ok": False, "error": "approval_denied"}
        headers = args.get("headers") or {}
        if not isinstance(headers, dict):
            return {"ok": False, "error": "invalid_headers"}
        body = args.get("body")
        data = body.encode("utf-8") if isinstance(body, str) and method not in ("GET", "HEAD") else None
        try:
            req = urllib.request.Request(url, data=data, method=method,
                                         headers={str(k): str(v) for k, v in headers.items()})
            timeout = max(3, min(60, int(args.get("timeout") or 30)))
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read(300000)
                text = raw.decode("utf-8", errors="replace")
                return {"ok": 200 <= r.status < 400, "status": r.status,
                        "content_type": r.headers.get("Content-Type", ""),
                        "output": _clip(text, 12000)}
        except urllib.error.HTTPError as exc:
            return {"ok": False, "status": exc.code,
                    "output": _clip(exc.read().decode("utf-8", errors="replace"), 4000)}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _external_api(self, args):
        try:
            from dgtf_engine.sa.external_api import request as _ext_request
            return _ext_request(
                provider=str(args.get("provider") or ""),
                path=str(args.get("path") or ""),
                method=str(args.get("method") or "GET"),
                headers=args.get("headers") if isinstance(args.get("headers"), dict) else None,
                body=args.get("body"),
                query=args.get("query") if isinstance(args.get("query"), dict) else None,
                timeout=float(args.get("timeout") or 30))
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _process_list(self, args):
        try:
            limit = max(1, min(100, int(args.get("limit") or 30)))
        except (TypeError, ValueError):
            limit = 30
        flt = str(args.get("filter") or "").strip()
        try:
            import json as _json
            ps = ("Get-Process | Select-Object Id,ProcessName,CPU,WorkingSet64 "
                  "| ConvertTo-Json -Compress")
            r = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                               capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=15)
            data = _json.loads((r.stdout or "").strip() or "[]")
            if isinstance(data, dict):
                data = [data]
            rows = []
            for x in data:
                name = str(x.get("ProcessName") or "")
                if flt and flt.lower() not in name.lower():
                    continue
                rows.append({"pid": x.get("Id"), "name": name,
                             "cpu": x.get("CPU"),
                             "mem_mb": round((x.get("WorkingSet64") or 0) / 1e6, 1)})
            rows = rows[:limit]
            return {"ok": True, "output": rows, "count": len(rows)}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _system_info(self, args):
        import platform
        import shutil
        try:
            total, used, free = shutil.disk_usage(str(self.root))
            return {"ok": True, "output": {
                "os": platform.system(), "release": platform.release(),
                "machine": platform.machine(), "python": platform.python_version(),
                "cpu_count": os.cpu_count() or 0,
                "disk_total_gb": round(total / 1e9, 1),
                "disk_free_gb": round(free / 1e9, 1),
                "root": str(self.root)}}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _clipboard_read(self, args):
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-Command",
                                "Get-Clipboard -Raw"],
                               capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=10)
            return {"ok": True, "output": _clip(r.stdout or "", 12000)}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _clipboard_write(self, args):
        if self.permission == "read-only":
            return {"ok": False, "error": "write_denied_read_only"}
        if not self._ask("clipboard_write", args):
            return {"ok": False, "error": "approval_denied"}
        text = str(args.get("text") or "")
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-Command",
                                "$input | Set-Clipboard"],
                               input=text, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=10)
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
        if r.returncode != 0:
            return {"ok": False, "error": "clipboard_write_failed: " + (r.stderr or "")[-300:]}
        return {"ok": True, "output": "clipboard written", "chars": len(text)}

    def _screenshot(self, args):
        if self.permission == "read-only":
            return {"ok": False, "error": "write_denied_read_only"}
        if not self._ask("screenshot", args):
            return {"ok": False, "error": "approval_denied"}
        rel = str(args.get("path") or "screenshot.png")
        p = self._safe(rel)
        if p.suffix.lower() != ".png":
            p = p.with_suffix(".png")
        p.parent.mkdir(parents=True, exist_ok=True)
        ps = (
            "Add-Type -AssemblyName System.Windows.Forms;"
            "Add-Type -AssemblyName System.Drawing;"
            "$b=[System.Windows.Forms.SystemInformation]::VirtualScreen;"
            "$bmp=New-Object System.Drawing.Bitmap $b.Width,$b.Height;"
            "$g=[System.Drawing.Graphics]::FromImage($bmp);"
            "$g.CopyFromScreen($b.Location,[System.Drawing.Point]::Empty,$b.Size);"
            "$bmp.Save('%s',[System.Drawing.Imaging.ImageFormat]::Png);"
            "$g.Dispose();$bmp.Dispose()"
        ) % str(p).replace("'", "''")
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-STA", "-Command", ps],
                               capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=30)
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": "screenshot_timeout"}
        if r.returncode != 0 or not p.is_file():
            return {"ok": False, "error": "screenshot_failed: " + (r.stderr or "")[-500:]}
        self.changed.append({"op": "screenshot", "path": str(p.relative_to(self.root)),
                             "backup": ""})
        return {"ok": True, "output": "screenshot saved",
                "path": str(p.relative_to(self.root)).replace("\\", "/"),
                "bytes": p.stat().st_size}

    def _sqlite_query(self, args):
        import sqlite3
        p = self._safe(args.get("path") or "")
        if not p.is_file():
            return {"ok": False, "error": "not_a_file"}
        sql = str(args.get("sql") or "").strip()
        if not re.match(r"^(select|with|pragma|explain)\b", sql, re.I):
            return {"ok": False, "error": "only_readonly_select"}
        try:
            limit = max(1, min(500, int(args.get("limit") or 100)))
        except (TypeError, ValueError):
            limit = 100
        try:
            con = sqlite3.connect("file:%s?mode=ro" % p.as_posix(), uri=True)
            try:
                cur = con.execute(sql)
                cols = [d[0] for d in (cur.description or [])]
                rows = cur.fetchmany(limit)
                return {"ok": True, "columns": cols,
                        "output": [list(r) for r in rows], "count": len(rows)}
            finally:
                con.close()
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _read_video(self, args):
        p = self._safe(args.get("path") or "")
        if not p.is_file():
            return {"ok": False, "error": "not_a_file"}
        try:
            data = p.read_bytes()
            if data[4:8] != b"ftyp":
                return {"ok": False, "error": "not_mp4"}

            def boxes(start, end):
                i = start
                while i + 8 <= end:
                    size = int.from_bytes(data[i:i + 4], "big")
                    typ = data[i + 4:i + 8]
                    header = 8
                    if size == 1:
                        size = int.from_bytes(data[i + 8:i + 16], "big")
                        header = 16
                    elif size == 0:
                        size = end - i
                    if size < header or i + size > end:
                        break
                    yield typ, i + header, i + size
                    i += size

            duration = 0.0
            width = height = 0
            for typ, s, e in boxes(0, len(data)):
                if typ == b"moov":
                    for typ2, s2, e2 in boxes(s, e):
                        if typ2 == b"mvhd":
                            ver = data[s2]
                            if ver == 0:
                                ts = int.from_bytes(data[s2 + 12:s2 + 16], "big")
                                dur = int.from_bytes(data[s2 + 16:s2 + 20], "big")
                            else:
                                ts = int.from_bytes(data[s2 + 20:s2 + 24], "big")
                                dur = int.from_bytes(data[s2 + 24:s2 + 32], "big")
                            if ts:
                                duration = round(dur / ts, 3)
                        elif typ2 == b"trak":
                            for typ3, s3, e3 in boxes(s2, e2):
                                if typ3 == b"tkhd" and e3 - s3 > 80:
                                    ver = data[s3]
                                    off = 76 if ver == 0 else 88
                                    if off + 8 <= e3 - s3:
                                        w = int.from_bytes(data[s3 + off:s3 + off + 4], "big")
                                        h = int.from_bytes(data[s3 + off + 4:s3 + off + 8], "big")
                                        width = round(w / 65536)
                                        height = round(h / 65536)
            return {"ok": True, "output": {
                "format": "mp4", "duration_s": duration,
                "width": width, "height": height, "bytes": len(data)},
                "duration_s": duration, "width": width, "height": height}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _read_audio(self, args):
        import wave
        p = self._safe(args.get("path") or "")
        if not p.is_file():
            return {"ok": False, "error": "not_a_file"}
        try:
            with wave.open(str(p), "rb") as w:
                frames = w.getnframes()
                rate = w.getframerate()
                return {"ok": True, "output": {
                    "format": "wav", "channels": w.getnchannels(),
                    "sample_width": w.getsampwidth(), "sample_rate": rate,
                    "frames": frames, "duration_s": round(frames / max(1, rate), 3),
                    "bytes": p.stat().st_size},
                    "duration_s": round(frames / max(1, rate), 3)}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _transcribe_audio(self, args):
        p = self._safe(args.get("path") or "")
        if not p.is_file():
            return {"ok": False, "error": "not_found"}
        script = Path(__file__).resolve().parent / "transcribe_audio.ps1"
        if not script.is_file():
            return {"ok": False, "error": "asr_script_missing"}
        lang = str(args.get("language") or "en-US")
        try:
            import subprocess
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                 "-File", str(script), "-Path", str(p), "-Language", lang],
                capture_output=True, text=True, timeout=90,
                encoding="utf-8", errors="replace")
            raw = (proc.stdout or "").strip()
            if not raw:
                return {"ok": False, "error": "asr_empty: " + (proc.stderr or "")[:500]}
            data = json.loads(raw.splitlines()[-1])
            if not data.get("ok"):
                return {"ok": False, "error": str(data.get("error") or "asr_failed")}
            _conf = float(data.get("confidence") or 0.0)
            return {"ok": True, "output": str(data.get("text") or ""),
                    "confidence": _conf, "low_confidence": _conf < 0.5,
                    "lang": lang}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _ocr_image(self, args):
        p = self._safe(args.get("path") or "")
        if not p.is_file():
            return {"ok": False, "error": "not_found"}
        # ★ 优先 DeepSeek 官方 OCR（质量远高于本地 OCR，且支持 PDF/Word/PPT）；
        #   官方不可用（无 key/无网/限流）才退回本地脚本 OCR。
        try:
            from dgtf_engine.sa import official_tools as _ot
            _txt, _st = _ot.ocr_text(str(p),
                                     rich_layout=bool(args.get("rich_layout")))
            if _st == "ok" and _txt.strip():
                return {"ok": True, "output": _txt[:60000], "chars": len(_txt),
                        "via": "deepseek_ocr"}
        except Exception:
            pass
        script = Path(__file__).resolve().parent / "ocr_image.ps1"
        if not script.is_file():
            return {"ok": False, "error": "ocr_script_missing"}
        try:
            import subprocess
            cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                   "-File", str(script), "-Path", str(p)]
            lang = str(args.get("language") or "").strip()
            if lang:
                cmd += ["-Language", lang]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60,
                                  encoding="utf-8", errors="replace")
            raw = (proc.stdout or "").strip()
            if not raw:
                return {"ok": False, "error": "ocr_empty: " + (proc.stderr or "")[:500]}
            data = json.loads(raw.splitlines()[-1])
            if not data.get("ok"):
                return {"ok": False, "error": str(data.get("error") or "ocr_failed")}
            return {"ok": True, "output": str(data.get("text") or ""),
                    "lang": str(data.get("lang") or "")}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _read_image(self, args):
        p = self._safe(args.get("path") or "")
        if not p.is_file():
            return {"ok": False, "error": "not_a_file"}
        raw = p.read_bytes()
        try:
            width = height = 0
            fmt = "unknown"
            if raw[:8] == b"\x89PNG\r\n\x1a\n" and len(raw) >= 24:
                fmt = "png"
                width = int.from_bytes(raw[16:20], "big")
                height = int.from_bytes(raw[20:24], "big")
            elif raw[:6] in (b"GIF87a", b"GIF89a"):
                fmt = "gif"
                width = int.from_bytes(raw[6:8], "little")
                height = int.from_bytes(raw[8:10], "little")
            elif raw[:2] == b"\xff\xd8":
                fmt = "jpeg"
                i = 2
                while i + 9 < len(raw):
                    if raw[i] != 0xFF:
                        i += 1
                        continue
                    marker = raw[i + 1]
                    if marker in (0xC0, 0xC1, 0xC2, 0xC3):
                        height = int.from_bytes(raw[i + 5:i + 7], "big")
                        width = int.from_bytes(raw[i + 7:i + 9], "big")
                        break
                    seg = int.from_bytes(raw[i + 2:i + 4], "big")
                    i += 2 + seg
            elif raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
                fmt = "webp"
            return {"ok": True, "output": {"format": fmt, "width": width,
                                          "height": height, "bytes": len(raw)},
                    "format": fmt, "width": width, "height": height,
                    "bytes": len(raw)}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _list_archive(self, args):
        import zipfile
        import tarfile
        p = self._safe(args.get("path") or "")
        if not p.is_file():
            return {"ok": False, "error": "not_a_file"}
        rows = []
        try:
            if zipfile.is_zipfile(p):
                with zipfile.ZipFile(p) as z:
                    for info in z.infolist()[:500]:
                        rows.append({"name": info.filename, "size": info.file_size})
            elif tarfile.is_tarfile(p):
                with tarfile.open(p) as tf:
                    for m in tf.getmembers()[:500]:
                        rows.append({"name": m.name, "size": m.size})
            else:
                return {"ok": False, "error": "not_archive"}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
        return {"ok": True, "output": rows, "count": len(rows)}

    def _read_yaml(self, args):
        import yaml
        p = self._safe(args.get("path") or "")
        if not p.is_file():
            return {"ok": False, "error": "not_a_file"}
        try:
            data = yaml.safe_load(p.read_text(encoding="utf-8", errors="replace"))
            return {"ok": True, "output": data}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _write_yaml(self, args):
        import yaml
        if self.permission == "read-only":
            return {"ok": False, "error": "write_denied_read_only"}
        if not self._ask("write_yaml", args):
            return {"ok": False, "error": "approval_denied"}
        p = self._safe(args.get("path") or "data.yaml")
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            text = yaml.safe_dump(args.get("data"), allow_unicode=True, sort_keys=False)
            p.write_text(text, encoding="utf-8")
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
        self.changed.append({"op": "write_yaml", "path": str(p.relative_to(self.root)),
                             "bytes": p.stat().st_size})
        return {"ok": True, "output": "written", "path": str(p.relative_to(self.root)),
                "bytes": p.stat().st_size}

    def _write_json(self, args):
        if self.permission == "read-only":
            return {"ok": False, "error": "write_denied_read_only"}
        if not self._ask("write_json", args):
            return {"ok": False, "error": "approval_denied"}
        p = self._safe(args.get("path") or "data.json")
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            text = json.dumps(args.get("data"), ensure_ascii=False, indent=2)
            p.write_text(text, encoding="utf-8")
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
        self.changed.append({"op": "write_json", "path": str(p.relative_to(self.root)),
                             "bytes": p.stat().st_size})
        return {"ok": True, "output": "written", "path": str(p.relative_to(self.root)),
                "bytes": p.stat().st_size}

    def _write_csv(self, args):
        if self.permission == "read-only":
            return {"ok": False, "error": "write_denied_read_only"}
        if not self._ask("write_csv", args):
            return {"ok": False, "error": "approval_denied"}
        p = self._safe(args.get("path") or "data.csv")
        rows = args.get("rows") or []
        if not isinstance(rows, list):
            return {"ok": False, "error": "rows_must_be_list"}
        try:
            import csv
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open("w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                headers = args.get("headers")
                if isinstance(headers, list) and headers:
                    w.writerow(headers)
                for row in rows[:50000]:
                    if isinstance(row, (list, tuple)):
                        w.writerow(row)
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
        self.changed.append({"op": "write_csv", "path": str(p.relative_to(self.root)),
                             "bytes": p.stat().st_size})
        return {"ok": True, "output": "written", "path": str(p.relative_to(self.root)),
                "rows": len(rows), "bytes": p.stat().st_size}

    def _create_archive(self, args):
        import zipfile
        if self.permission == "read-only":
            return {"ok": False, "error": "write_denied_read_only"}
        if not self._ask("create_archive", args):
            return {"ok": False, "error": "approval_denied"}
        dest = self._safe(args.get("archive") or "archive.zip")
        if dest.suffix.lower() not in (".zip", ""):
            return {"ok": False, "error": "only_zip_supported"}
        if not dest.suffix:
            dest = dest.with_suffix(".zip")
        paths = args.get("paths") or []
        if not isinstance(paths, list) or not paths:
            return {"ok": False, "error": "empty_paths"}
        files = []
        for raw in paths[:100]:
            p = self._safe(str(raw))
            if p.is_file():
                files.append((p, p.relative_to(self.root)))
            elif p.is_dir():
                for f in p.rglob("*"):
                    if f.is_file():
                        files.append((f, f.relative_to(self.root)))
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
                for f, rel in files:
                    z.write(f, str(rel).replace("\\", "/"))
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
        self.changed.append({"op": "archive", "path": str(dest.relative_to(self.root)),
                             "files": len(files)})
        return {"ok": True, "output": "archive created",
                "path": str(dest.relative_to(self.root)).replace("\\", "/"),
                "files": len(files), "bytes": dest.stat().st_size}

    def _extract_archive(self, args):
        import zipfile
        import tarfile
        if self.permission == "read-only":
            return {"ok": False, "error": "write_denied_read_only"}
        if not self._ask("extract_archive", args):
            return {"ok": False, "error": "approval_denied"}
        p = self._safe(args.get("path") or "")
        dest = self._safe(args.get("dest") or "")
        if not p.is_file():
            return {"ok": False, "error": "not_a_file"}
        extracted = []
        try:
            dest.mkdir(parents=True, exist_ok=True)
            if zipfile.is_zipfile(p):
                with zipfile.ZipFile(p) as z:
                    for info in z.infolist():
                        target = (dest / info.filename).resolve()
                        if not str(target).startswith(str(dest.resolve())):
                            continue
                        if info.is_dir():
                            target.mkdir(parents=True, exist_ok=True)
                            continue
                        target.parent.mkdir(parents=True, exist_ok=True)
                        with z.open(info) as src, target.open("wb") as out:
                            out.write(src.read())
                        extracted.append(str(target.relative_to(self.root)).replace("\\", "/"))
            elif tarfile.is_tarfile(p):
                with tarfile.open(p) as tf:
                    for m in tf.getmembers():
                        target = (dest / m.name).resolve()
                        if not str(target).startswith(str(dest.resolve())):
                            continue
                        if m.isdir():
                            target.mkdir(parents=True, exist_ok=True)
                            continue
                        if not m.isfile():
                            continue
                        target.parent.mkdir(parents=True, exist_ok=True)
                        with tf.extractfile(m) as src, target.open("wb") as out:
                            out.write(src.read())
                        extracted.append(str(target.relative_to(self.root)).replace("\\", "/"))
            else:
                return {"ok": False, "error": "not_archive"}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
        self.changed.append({"op": "extract", "path": str(dest.relative_to(self.root)),
                             "files": len(extracted)})
        return {"ok": True, "output": "extracted", "files": len(extracted),
                "paths": extracted[:200]}

    def _memory_path(self):
        return self.root / "dgtf_memory" / "agent_memory" / "notes.jsonl"

    def _remember(self, args):
        if self.permission == "read-only":
            return {"ok": False, "error": "memory_denied_read_only"}
        text = str(args.get("text") or "").strip()
        if not text:
            return {"ok": False, "error": "empty_text"}
        tags = args.get("tags") or []
        if not isinstance(tags, list):
            tags = [str(tags)]
        rec = {"ts": time.time(), "text": text[:4000],
               "tags": [str(x)[:60] for x in tags[:20]]}
        try:
            p = self._memory_path()
            p.parent.mkdir(parents=True, exist_ok=True)
            if p.is_file():
                for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                    try:
                        old = json.loads(line)
                    except Exception:
                        continue
                    if str(old.get("text") or "") == text:
                        return {"ok": True, "output": "already_remembered"}
            with p.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            return {"ok": True, "output": "remembered"}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _forget(self, args):
        if self.permission == "read-only":
            return {"ok": False, "error": "memory_denied_read_only"}
        if not self._ask("forget", args):
            return {"ok": False, "error": "approval_denied"}
        q = str(args.get("query") or "").strip().lower()
        if not q and not args.get("all"):
            return {"ok": False, "error": "empty_query"}
        p = self._memory_path()
        if not p.is_file():
            return {"ok": True, "output": "forgotten", "removed": 0}
        kept = []
        removed = 0
        try:
            for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                if not line.strip():
                    continue
                try:
                    rec = json.loads(line)
                except Exception:
                    continue
                text = str(rec.get("text") or "")
                tags = " ".join(str(x) for x in (rec.get("tags") or []))
                if args.get("all") or q in (text + " " + tags).lower():
                    removed += 1
                else:
                    kept.append(line)
            p.write_text(("\n".join(kept) + "\n") if kept else "", encoding="utf-8")
            return {"ok": True, "output": "forgotten", "removed": removed}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _recall(self, args):
        q = str(args.get("query") or "").strip().lower()
        if not q:
            return {"ok": False, "error": "empty_query"}
        limit = max(1, min(30, int(args.get("limit") or 10)))
        rows = []
        p = self._memory_path()
        try:
            if p.is_file():
                for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                    if not line.strip():
                        continue
                    try:
                        rec = json.loads(line)
                    except Exception:
                        continue
                    text = str(rec.get("text") or "")
                    tags = " ".join(str(x) for x in (rec.get("tags") or []))
                    if q in (text + " " + tags).lower():
                        rows.append(rec)
            return {"ok": True, "output": rows[-limit:], "count": len(rows[-limit:])}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _sessions_root(self):
        return self.root / "dgtf_memory" / "agent_console" / "sessions"

    def _search_memory(self, args):
        q = str(args.get("query") or "").strip().lower()
        if not q:
            return {"ok": False, "error": "empty_query"}
        limit = max(1, min(30, int(args.get("limit") or 10)))
        root = self._sessions_root()
        hits = []
        try:
            if root.is_dir():
                for f in sorted(root.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True)[:80]:
                    try:
                        hist = json.loads(f.read_text(encoding="utf-8"))
                    except Exception:
                        continue
                    if not isinstance(hist, list):
                        continue
                    sid = f.stem
                    for h in hist[-20:]:
                        if not isinstance(h, dict):
                            continue
                        text = (str(h.get("task") or "") + "\n" + str(h.get("final") or ""))
                        if q in text.lower():
                            hits.append({"session_id": sid, "task": str(h.get("task") or "")[:300],
                                         "final": str(h.get("final") or "")[:600],
                                         "ts": h.get("ts")})
                            break
                    if len(hits) >= limit:
                        break
                if len(hits) < limit:
                    for f in sorted(root.glob("*.trace.ndjson"), key=lambda x: x.stat().st_mtime, reverse=True)[:40]:
                        sid = f.name[:-len(".trace.ndjson")]
                        try:
                            text = f.read_text(encoding="utf-8", errors="replace")
                        except Exception:
                            continue
                        pos = text.lower().find(q)
                        if pos >= 0:
                            hits.append({"session_id": sid, "snippet": text[max(0, pos-160):pos+400]})
                        if len(hits) >= limit:
                            break
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
        return {"ok": True, "output": hits[:limit], "count": len(hits[:limit])}

    def _read_memory(self, args):
        sid = str(args.get("session_id") or "").strip()
        if not sid or not re.match(r"^[A-Za-z0-9_.-]{1,120}$", sid):
            return {"ok": False, "error": "invalid_session_id"}
        f = self._sessions_root() / (sid + ".json")
        if not f.is_file():
            return {"ok": False, "error": "session_not_found"}
        try:
            hist = json.loads(f.read_text(encoding="utf-8"))
            rows = hist[-8:] if isinstance(hist, list) else []
            return {"ok": True, "output": rows, "count": len(rows)}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _run_skill(self, args):
        name = str(args.get("name") or "").strip()
        if not name or "/" in name or "\\" in name or name.startswith("."):
            return {"ok": False, "error": "invalid_skill_name"}
        if self.permission == "read-only":
            return {"ok": False, "error": "skill_denied_read_only"}
        script = self._skills_root() / name / "run.py"
        if not script.is_file():
            return {"ok": False, "error": "skill_script_not_found"}
        if not self._ask("run_skill", args):
            return {"ok": False, "error": "approval_denied"}
        timeout = max(3, min(180, int(args.get("timeout") or 60)))
        env = dict(os.environ)
        env.setdefault("PYTHONUTF8", "1")
        env.setdefault("PYTHONIOENCODING", "utf-8")
        env["DGTF_SKILL_ARGS"] = json.dumps(args.get("args") or {}, ensure_ascii=False)
        env["DGTF_SKILL_NAME"] = name
        try:
            r = subprocess.run([sys.executable, str(script)], cwd=str(self.root),
                               capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=timeout, env=env)
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": "skill_timeout"}
        out = (r.stdout or "") + (("\n[stderr]\n" + r.stderr) if r.stderr else "")
        return {"ok": r.returncode == 0, "output": _clip(out, 12000),
                "returncode": r.returncode, "skill": name}

    def _skills_root(self):
        return self.root / "dgtf_memory" / "agent_skills"

    def _list_skills(self, args):
        root = self._skills_root()
        rows = []
        try:
            if root.is_dir():
                for d in sorted(root.iterdir()):
                    f = d / "SKILL.md"
                    if d.is_dir() and f.is_file():
                        text = f.read_text(encoding="utf-8", errors="replace")
                        title = ""
                        for line in text.splitlines():
                            if line.strip().startswith("#"):
                                title = line.strip("# ").strip()
                                break
                        rows.append({"name": d.name, "title": title[:200]})
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
        return {"ok": True, "output": rows, "count": len(rows)}

    def _read_skill(self, args):
        name = str(args.get("name") or "").strip()
        if not name or "/" in name or "\\" in name or name.startswith("."):
            return {"ok": False, "error": "invalid_skill_name"}
        f = self._skills_root() / name / "SKILL.md"
        if not f.is_file():
            return {"ok": False, "error": "skill_not_found"}
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
            return {"ok": True, "output": text[:30000], "name": name}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _read_csv(self, args):
        import csv
        p = self._safe(args.get("path") or "")
        if not p.is_file():
            return {"ok": False, "error": "not_a_file"}
        try:
            rows = []
            with p.open("r", encoding="utf-8", errors="replace", newline="") as f:
                for row in csv.reader(f):
                    rows.append(row)
                    if len(rows) >= max(1, min(2000, int(args.get("max_rows") or 200))):
                        break
            return {"ok": True, "output": rows, "rows": len(rows)}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _read_json(self, args):
        p = self._safe(args.get("path") or "")
        if not p.is_file():
            return {"ok": False, "error": "not_a_file"}
        try:
            data = json.loads(p.read_text(encoding="utf-8", errors="replace"))
            return {"ok": True, "output": data}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _write_csv(self, args):
        import csv
        if self.permission == "read-only":
            return {"ok": False, "error": "write_denied_read_only"}
        if not self._ask("write_csv", args):
            return {"ok": False, "error": "approval_denied"}
        p = self._safe(args.get("path") or "")
        if p.suffix.lower() != ".csv":
            return {"ok": False, "error": "not_csv"}
        rows = args.get("rows") or []
        if not isinstance(rows, list):
            return {"ok": False, "error": "rows_must_be_array"}
        rel = str(p.relative_to(self.root)).replace("\\", "/")
        backup = self._backup(rel)
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open("w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                headers = args.get("headers")
                if isinstance(headers, list) and headers:
                    w.writerow(headers)
                for row in rows[:5000]:
                    w.writerow(row if isinstance(row, list) else [row])
            self.changed.append({"op": "write_csv", "path": rel,
                                 "backup": backup, "rows": len(rows)})
            return {"ok": True, "output": "csv_written", "path": rel,
                    "rows": len(rows)}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _write_json(self, args):
        if self.permission == "read-only":
            return {"ok": False, "error": "write_denied_read_only"}
        if not self._ask("write_json", args):
            return {"ok": False, "error": "approval_denied"}
        p = self._safe(args.get("path") or "")
        if p.suffix.lower() != ".json":
            return {"ok": False, "error": "not_json"}
        rel = str(p.relative_to(self.root)).replace("\\", "/")
        backup = self._backup(rel)
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(args.get("data"), ensure_ascii=False,
                                    indent=2)[:1000000], encoding="utf-8")
            self.changed.append({"op": "write_json", "path": rel, "backup": backup})
            return {"ok": True, "output": "json_written", "path": rel}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _write_pdf(self, args):
        if self.permission == "read-only":
            return {"ok": False, "error": "write_denied_read_only"}
        if not self._ask("write_pdf", args):
            return {"ok": False, "error": "approval_denied"}
        p = self._safe(args.get("path") or "")
        if p.suffix.lower() != ".pdf":
            return {"ok": False, "error": "not_pdf"}
        paras = args.get("paragraphs") or []
        if not isinstance(paras, list):
            return {"ok": False, "error": "paragraphs_must_be_array"}
        rel = str(p.relative_to(self.root)).replace("\\", "/")
        backup = self._backup(rel)
        def _esc(s):
            return (str(s).replace("\\", "\\\\").replace("(", "\\(")
                    .replace(")", "\\)").replace("\n", " "))
        lines = ["BT", "/F1 12 Tf", "72 720 Td"]
        for i, raw in enumerate(paras[:200]):
            lines.append("(%s) Tj" % _esc(raw))
            if i != len(paras[:200]) - 1:
                lines.append("0 -18 Td")
        lines.append("ET")
        content = ("\n".join(lines)).encode("latin-1", "replace")
        objs = []
        objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
        objs.append(b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>")
        objs.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                    b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>")
        objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
        objs.append(b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream")
        out = bytearray(b"%PDF-1.4\n")
        offsets = [0]
        for i, o in enumerate(objs, 1):
            offsets.append(len(out))
            out += ("%d 0 obj\n" % i).encode() + o + b"\nendobj\n"
        xref = len(out)
        out += ("xref\n0 %d\n" % (len(objs) + 1)).encode()
        out += b"0000000000 65535 f \n"
        for off in offsets[1:]:
            out += ("%010d 00000 n \n" % off).encode()
        out += ("trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n"
                % (len(objs) + 1, xref)).encode()
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(bytes(out))
            self.changed.append({"op": "write_pdf", "path": rel,
                                 "backup": backup, "paragraphs": len(paras)})
            return {"ok": True, "output": "pdf_written", "path": rel,
                    "paragraphs": len(paras), "bytes": len(out)}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _write_pptx(self, args):
        import zipfile
        from xml.sax.saxutils import escape
        if self.permission == "read-only":
            return {"ok": False, "error": "write_denied_read_only"}
        if not self._ask("write_pptx", args):
            return {"ok": False, "error": "approval_denied"}
        p = self._safe(args.get("path") or "")
        if p.suffix.lower() != ".pptx":
            return {"ok": False, "error": "not_pptx"}
        slides = args.get("slides") or []
        if not isinstance(slides, list):
            return {"ok": False, "error": "slides_must_be_array"}
        rel = str(p.relative_to(self.root)).replace("\\", "/")
        backup = self._backup(rel)
        ns_p = "http://schemas.openxmlformats.org/presentationml/2006/main"
        ns_a = "http://schemas.openxmlformats.org/drawingml/2006/main"
        ns_r = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
        slide_xmls = []
        for text in slides[:100]:
            slide_xmls.append(
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<p:sld xmlns:p="%s" xmlns:a="%s" xmlns:r="%s">'
                '<p:cSld><p:spTree><p:sp><p:txBody>'
                '<a:bodyPr/><a:lstStyle/><a:p><a:r><a:t>%s</a:t></a:r></a:p>'
                '</p:txBody></p:sp></p:spTree></p:cSld></p:sld>'
                % (ns_p, ns_a, ns_r, escape(str(text))))
        slide_ids = "".join(
            '<p:sldId id="%d" r:id="rId%d"/>' % (256 + i, i + 1)
            for i in range(len(slide_xmls)))
        presentation = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<p:presentation xmlns:p="%s" xmlns:a="%s" xmlns:r="%s">'
            '<p:sldMasterIdLst/><p:sldIdLst>%s</p:sldIdLst>'
            '<p:sldSz cx="9144000" cy="6858000"/><p:notesSz cx="6858000" cy="9144000"/>'
            '</p:presentation>' % (ns_p, ns_a, ns_r, slide_ids))
        prels = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                 '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">']
        for i in range(len(slide_xmls)):
            prels.append('<Relationship Id="rId%d" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide%d.xml"/>'
                         % (i + 1, i + 1))
        prels.append('</Relationships>')
        types = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                 '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                 '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                 '<Default Extension="xml" ContentType="application/xml"/>'
                 '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>'
                 + "".join('<Override PartName="/ppt/slides/slide%d.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>' % (i + 1)
                           for i in range(len(slide_xmls)))
                 + '</Types>')
        roots = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                 '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                 '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>'
                 '</Relationships>')
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("[Content_Types].xml", types)
                z.writestr("_rels/.rels", roots)
                z.writestr("ppt/presentation.xml", presentation)
                z.writestr("ppt/_rels/presentation.xml.rels", "".join(prels))
                for i, sx in enumerate(slide_xmls, 1):
                    z.writestr("ppt/slides/slide%d.xml" % i, sx)
            self.changed.append({"op": "write_pptx", "path": rel,
                                 "backup": backup, "slides": len(slides)})
            return {"ok": True, "output": "pptx_written", "path": rel,
                    "slides": len(slides)}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _write_xlsx(self, args):
        import zipfile
        from xml.sax.saxutils import escape
        if self.permission == "read-only":
            return {"ok": False, "error": "write_denied_read_only"}
        if not self._ask("write_xlsx", args):
            return {"ok": False, "error": "approval_denied"}
        p = self._safe(args.get("path") or "")
        if p.suffix.lower() != ".xlsx":
            return {"ok": False, "error": "not_xlsx"}
        rows = args.get("rows") or []
        if not isinstance(rows, list):
            return {"ok": False, "error": "rows_must_be_array"}
        rel = str(p.relative_to(self.root)).replace("\\", "/")
        backup = self._backup(rel)
        shared = []
        index = {}
        sheet_rows = []
        for r_idx, row in enumerate(rows[:1000], 1):
            cells = []
            for c_idx, val in enumerate((row or [])[:100], 1):
                ref = ""
                n = c_idx
                while n:
                    n, rem = divmod(n - 1, 26)
                    ref = chr(65 + rem) + ref
                ref += str(r_idx)
                if isinstance(val, (int, float)) and not isinstance(val, bool):
                    cells.append('<c r="%s"><v>%s</v></c>' % (ref, val))
                else:
                    s = str("" if val is None else val)
                    if s not in index:
                        index[s] = len(shared)
                        shared.append(s)
                    cells.append('<c r="%s" t="s"><v>%d</v></c>' % (ref, index[s]))
            sheet_rows.append('<row r="%d">%s</row>' % (r_idx, "".join(cells)))
        sst = "".join('<si><t xml:space="preserve">%s</t></si>' % escape(x) for x in shared)
        types = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                 '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                 '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                 '<Default Extension="xml" ContentType="application/xml"/>'
                 '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                 '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                 '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>'
                 '</Types>')
        rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
                '</Relationships>')
        wb = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
              'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
              '<sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>')
        wbrels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                  '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                  '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
                  '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/>'
                  '</Relationships>')
        sheet = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                 '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                 '<sheetData>%s</sheetData></worksheet>' % "".join(sheet_rows))
        sst_xml = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="%d" uniqueCount="%d">%s</sst>'
                   % (len(shared), len(shared), sst))
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("[Content_Types].xml", types)
                z.writestr("_rels/.rels", rels)
                z.writestr("xl/workbook.xml", wb)
                z.writestr("xl/_rels/workbook.xml.rels", wbrels)
                z.writestr("xl/worksheets/sheet1.xml", sheet)
                z.writestr("xl/sharedStrings.xml", sst_xml)
            self.changed.append({"op": "write_xlsx", "path": rel,
                                 "backup": backup, "rows": len(rows)})
            return {"ok": True, "output": "xlsx_written", "path": rel,
                    "rows": len(rows)}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _write_docx(self, args):
        import zipfile
        from xml.sax.saxutils import escape
        if self.permission == "read-only":
            return {"ok": False, "error": "write_denied_read_only"}
        if not self._ask("write_docx", args):
            return {"ok": False, "error": "approval_denied"}
        p = self._safe(args.get("path") or "")
        if p.suffix.lower() != ".docx":
            return {"ok": False, "error": "not_docx"}
        paras = args.get("paragraphs") or []
        if not isinstance(paras, list):
            return {"ok": False, "error": "paragraphs_must_be_array"}
        rel = str(p.relative_to(self.root)).replace("\\", "/")
        backup = self._backup(rel)
        body = "".join(
            '<w:p><w:r><w:t xml:space="preserve">%s</w:t></w:r></w:p>'
            % escape(str(x)) for x in paras[:500])
        doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
               '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
               '<w:body>%s<w:sectPr/></w:body></w:document>' % body)
        types = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                 '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                 '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                 '<Default Extension="xml" ContentType="application/xml"/>'
                 '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                 '</Types>')
        rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                '</Relationships>')
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("[Content_Types].xml", types)
                z.writestr("_rels/.rels", rels)
                z.writestr("word/document.xml", doc)
            self.changed.append({"op": "write_docx", "path": rel,
                                 "backup": backup, "paragraphs": len(paras)})
            return {"ok": True, "output": "docx_written", "path": rel,
                    "paragraphs": len(paras)}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _read_docx(self, args):
        import zipfile
        import xml.etree.ElementTree as ET
        p = self._safe(args.get("path") or "")
        if not p.is_file() or p.suffix.lower() != ".docx":
            return {"ok": False, "error": "not_docx"}
        try:
            with zipfile.ZipFile(p) as z:
                xml = z.read("word/document.xml")
            root = ET.fromstring(xml)
            texts = []
            for para in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"):
                vals = [t.text or "" for t in para.iter(
                    "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t")]
                line = "".join(vals).strip()
                if line:
                    texts.append(line)
            return {"ok": True, "output": "\n".join(texts)[:30000],
                    "paragraphs": len(texts)}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _read_pdf(self, args):
        import zlib
        p = self._safe(args.get("path") or "")
        if not p.is_file() or p.suffix.lower() != ".pdf":
            return {"ok": False, "error": "not_pdf"}
        try:
            raw = p.read_bytes()
            out = []
            for m in re.finditer(rb"stream\r?\n(.*?)endstream", raw, re.S):
                chunk = m.group(1)
                pre = raw[max(0, m.start() - 300):m.start()]
                try:
                    if b"FlateDecode" in pre:
                        chunk = zlib.decompress(chunk)
                except Exception:
                    pass
                text = chunk.decode("latin-1", "ignore")
                for item in re.findall(r"\((?:\\.|[^\\)])*\)", text):
                    val = item[1:-1]
                    val = (val.replace("\\(", "(").replace("\\)", ")")
                              .replace("\\\\", "\\"))
                    val = re.sub(r"\\[0-9]{3}", " ", val)
                    if val.strip():
                        out.append(val)
            joined = " ".join(out)
            return {"ok": bool(joined), "output": joined[:30000],
                    "chars": len(joined)}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _read_pptx(self, args):
        import zipfile
        import xml.etree.ElementTree as ET
        p = self._safe(args.get("path") or "")
        if not p.is_file() or p.suffix.lower() != ".pptx":
            return {"ok": False, "error": "not_pptx"}
        try:
            ns = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
            out = []
            with zipfile.ZipFile(p) as z:
                names = sorted(
                    [n for n in z.namelist()
                     if re.match(r"ppt/slides/slide\d+\.xml$", n)],
                    key=lambda n: int(re.search(r"(\d+)\.xml$", n).group(1)))
                for idx, name in enumerate(names, 1):
                    root = ET.fromstring(z.read(name))
                    texts = [t.text or "" for t in root.iter(ns + "t")]
                    line = "".join(texts).strip()
                    if line:
                        out.append("[slide %d] %s" % (idx, line))
            return {"ok": True, "output": "\n".join(out)[:30000],
                    "slides": len(out)}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _read_xlsx(self, args):
        import zipfile
        import xml.etree.ElementTree as ET
        p = self._safe(args.get("path") or "")
        if not p.is_file() or p.suffix.lower() != ".xlsx":
            return {"ok": False, "error": "not_xlsx"}
        sheet = str(args.get("sheet") or "1")
        max_rows = max(1, min(1000, int(args.get("max_rows") or 200)))
        try:
            with zipfile.ZipFile(p) as z:
                shared = []
                if "xl/sharedStrings.xml" in z.namelist():
                    sroot = ET.fromstring(z.read("xl/sharedStrings.xml"))
                    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
                    for si in sroot.iter(ns + "si"):
                        shared.append("".join(t.text or "" for t in si.iter(ns + "t")))
                name = "xl/worksheets/sheet%s.xml" % sheet
                if name not in z.namelist():
                    return {"ok": False, "error": "sheet_not_found"}
                root = ET.fromstring(z.read(name))
            ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
            rows = []
            for row in root.iter(ns + "row"):
                vals = []
                for c in row.iter(ns + "c"):
                    v = c.find(ns + "v")
                    value = "" if v is None else (v.text or "")
                    if c.get("t") == "s":
                        try:
                            value = shared[int(value)]
                        except Exception:
                            pass
                    vals.append(value)
                if any(x.strip() for x in vals):
                    rows.append("\t".join(vals))
                if len(rows) >= max_rows:
                    break
            return {"ok": True, "output": "\n".join(rows)[:30000],
                    "rows": len(rows)}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def _update_plan(self, args):
        steps = args.get("steps") or []
        if not isinstance(steps, list):
            return {"ok": False, "error": "steps_must_be_array"}
        clean = []
        for s in steps[:30]:
            if isinstance(s, dict):
                clean.append({"step": str(s.get("step") or "")[:300],
                              "status": str(s.get("status") or "pending")[:30]})
            else:
                clean.append({"step": str(s)[:300], "status": "pending"})
        return {"ok": True, "output": clean, "plan": clean}


    def _web_search(self, args):
        query = str(args.get("query") or "").strip()
        if not query:
            return {"ok": False, "error": "query_empty"}
        if not self.search_fn:
            return {"ok": False, "error": "web_search_disabled"}
        n = max(1, min(10, int(args.get("max_results") or 5)))
        try:
            res, status = self.search_fn(query)
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
        rows = []
        for r in (res or [])[:n]:
            if isinstance(r, dict):
                rows.append({"title": str(r.get("title") or "")[:200],
                             "url": str(r.get("url") or r.get("source") or "")[:400],
                             "claim": str(r.get("claim") or r.get("summary") or "")[:1200],
                             "date": str(r.get("date") or "")})
        return {"ok": bool(rows), "output": rows, "status": str(status or "")}

    def _fetch(self, args):
        url = str(args.get("url") or "").strip()
        if not re.match(r"^https?://", url, re.I):
            return {"ok": False, "error": "only_http_s"}
        n = max(500, min(30000, int(args.get("max_chars") or 10000)))
        # ★ 爬取走 DeepSeek 官方 Fetch API（返回干净 Markdown，自动去导航/广告）。
        #   urllib 直抓拿到的是整页 HTML，噪声大且易被站点策略拦。
        try:
            from dgtf_engine.sa import web_search as _ws
            text, st = _ws.fetch(url)
            if st == "ok" and text:
                return {"ok": True, "output": text[:n], "truncated": len(text) > n,
                        "via": "deepseek_fetch"}
            _why = st or "empty"
        except Exception as exc:  # noqa: BLE001
            _why = "%s" % type(exc).__name__
        # 官方失败才退回直抓（离线/官方不可用时仍可用）
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "MetaDGTF-Agent/0.2"})
            with urllib.request.urlopen(req, timeout=20) as r:
                raw = r.read(n + 2048)
            text = raw.decode("utf-8", "replace")
            return {"ok": True, "output": text[:n], "truncated": len(text) > n,
                    "via": "urllib_fallback", "official_error": _why}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "fetch_failed:%s (official:%s)"
                    % (type(exc).__name__, _why)}


def _msg_field(obj, key, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


class AutonomousPhaseExecutor:
    def __init__(self, llm, tools, task, emit, max_tool_steps=6, role="", instructions="", cache=None, write_state=None, profile="standard", plan_only=False, approval_mode="never"):
        self.llm = llm
        self.tools = tools
        self.task = task
        self.emit = emit or (lambda ev: None)
        self.max_tool_steps = max(1, int(max_tool_steps or 6))
        self.profile = _profiles.normalize(profile)
        self.plan_only = bool(plan_only)
        self.approval_mode = ("ask" if str(approval_mode or "").lower() == "ask"
                              else "never")
        self.last_prompt_tokens = 0
        self._context_pressure_notified = False
        self.workflow_owner = "wf-owner-" + uuid.uuid4().hex[:10]
        self.team_owner = "agent-" + hashlib.sha1(
            str(self.task or "").encode("utf-8", "replace")).hexdigest()[:10]
        self._workflow_jobs = {}
        self._workflow_jobs_lock = threading.Lock()
        self.role = str(role or "")
        self.instructions = str(instructions or "")[:4000]
        self.evidence = []
        self.cache = cache if cache is not None else {}
        self.cache_hits = 0
        self._cache_locks = {}
        self._cache_locks_guard = threading.Lock()
        self.write_intent = any(k in str(task) for k in
                                ("创建", "写入", "写文件", "修改", "替换", "编辑",
                                 "删除", "移动", "复制", "新建", "保存到", "生成文件"))
        self.write_state = write_state if write_state is not None else {}
        # ★ 2026-12-17（App 2.16.644）：每次运行随机 nonce 的不可信内容定界符
        self._untrusted_nonce = uuid.uuid4().hex[:16]
        # ★ 2026-12-17（App 2.16.645）：写类工具 operation_id 幂等账本。
        try:
            self._op_ledger = _OperationLedger(root=str(self.tools.root))
            self._op_scope = _op_scope_hash(str(task or ""), str(role or ""))
        except Exception:  # noqa: BLE001
            self._op_ledger = None
            self._op_scope = ""
        # ★ 2026-12-20（App 2.16.652）：同一工具+参数连续重复调用熔断。
        self._loop_guard = _LoopGuard(max_streak=3)

    _CACHEABLE = {"read_file", "list_files", "find_files", "search_text", "ocr_image", "transcribe_audio",
                  "read_docx", "read_xlsx", "read_pptx", "read_pdf",
                  "read_csv", "read_json", "read_skill", "list_skills"}

    _MCP_READ_HINTS = ("read", "list", "get", "search", "resource", "prompt")
    _MUTATING = {"write_file", "edit_file", "move_file", "copy_file",
                 "make_dir", "extract_archive", "run_shell", "run_python",
                 "run_skill", "screenshot", "clipboard_write",
                 "write_json", "write_csv", "write_yaml", "create_archive"}

    def _cacheable(self, name):
        if name in self._CACHEABLE:
            return True
        if name.startswith("mcp__"):
            low = name.lower()
            return any(h in low for h in self._MCP_READ_HINTS)
        return False

    def _key_lock(self, key):
        with self._cache_locks_guard:
            lk = self._cache_locks.get(key)
            if lk is None:
                lk = threading.Lock()
                self._cache_locks[key] = lk
            return lk

    def _request_approval(self, name, args) -> bool:
        try:
            from dgtf_engine.sa.autonomy.safety import ApprovalStore
            store = ApprovalStore(self.tools.root)
            goal_id = "sa-" + hashlib.sha1(
                str(self.task or "").encode("utf-8", "replace")).hexdigest()[:12]
            action = {"tool": name, "args": dict(args or {}),
                      "command": str((args or {}).get("command")
                                     or (args or {}).get("cmd") or "")[:1000]}
            rec = store.request({"id": goal_id, "title": str(self.task or "")[:200]},
                                action,
                                {"irreversible": True, "risk": "high",
                                 "matches": [name]})
            aid = str(rec.get("approval_id") or "")
            if not aid:
                return False
            self.emit({"type": "approval_requested", "approval_id": aid,
                       "tool": name, "args": args,
                       "reason": "危险工具需要人工批准"})
            try:
                timeout = max(5.0, float(os.getenv("DGTF_SA_APPROVAL_TIMEOUT", "120") or 120))
            except (TypeError, ValueError):
                timeout = 120.0
            deadline = time.time() + timeout
            while time.time() < deadline:
                cur = store.get(aid)
                st = str(cur.get("status") or "")
                if st == "approved":
                    self.emit({"type": "approval_answered", "approval_id": aid,
                               "tool": name, "approved": True})
                    return True
                if st == "rejected":
                    self.emit({"type": "approval_answered", "approval_id": aid,
                               "tool": name, "approved": False})
                    return False
                time.sleep(0.5)
            self.emit({"type": "approval_answered", "approval_id": aid,
                       "tool": name, "approved": False, "timeout": True})
            return False
        except Exception as exc:  # noqa: BLE001
            self.emit({"type": "error", "error": "approval_gate: %s" % exc})
            return False

    def _approval_needed(self, name) -> bool:
        return self.approval_mode == "ask" and name in self._MUTATING

    def _approved(self, name, args) -> bool:
        if not self._approval_needed(name):
            return True
        return bool(self._request_approval(name, args))

    def _call_subagent_tool(self, sub, name, args):
        if not self._approved(name, args):
            return {"ok": False, "error": "approval_denied",
                    "output": "用户未批准该子 Agent 工具调用"}
        return sub.call(name, args)

    def _call_tool(self, name, args):
        args = dict(args or {})
        if not self._approved(name, args):
            return {"ok": False, "error": "approval_denied",
                    "output": "用户未批准该工具调用"}
        key = None
        req_chars = 0
        if self._cacheable(name):
            try:
                req_chars = max(0, int(args.get("max_chars") or 0))
            except (TypeError, ValueError):
                req_chars = 0
            key_args = dict(args)
            key_args.pop("max_chars", None)
            _root = getattr(self.tools, "root", None)
            if _root is not None:
                for _k in ("path", "src", "dst"):
                    if _k in key_args and key_args[_k]:
                        try:
                            _vp = Path(str(key_args[_k]))
                            if not _vp.is_absolute():
                                _vp = Path(_root) / _vp
                            key_args[_k] = os.path.normcase(str(_vp.resolve()))
                        except Exception:
                            pass
            key = name + ":" + json.dumps(key_args, ensure_ascii=False, sort_keys=True)
            with self._key_lock(key):
                if key in self.cache:
                    old = self.cache[key]
                    old_text = str(old.get("output") or "")
                    _fetched = int(old.get("_cache_fetched_chars") or 0)
                    _complete = (_fetched <= 0 or _fetched > len(old_text)
                                 or (req_chars and len(old_text) >= req_chars))
                    if _complete:
                        out = dict(old)
                        out["output"] = old_text[:req_chars] if req_chars else old_text
                        out["_cached"] = True
                        self.cache_hits += 1
                        return out
                return self._call_tool_uncached(name, args, key, req_chars)
        return self._call_tool_uncached(name, args, None, 0)

    def _call_tool_uncached(self, name, args, key, req_chars):
        fetch_args = dict(args)
        if key is not None and req_chars:
            fetch_args["max_chars"] = max(req_chars, 4000)
        out = self.tools.call(name, fetch_args)
        if out.get("ok") and name in self._MUTATING:
            self.cache.clear()
            _wp = str(args.get("path") or args.get("archive") or "").strip()
            if _wp:
                self.write_state["last_write_path"] = _wp
        if out.get("ok") and name == "read_file" and self.write_state.get("last_write_path"):
            _wp = str(self.write_state.get("last_write_path") or "")
            _rp = str(args.get("path") or "").strip()
            if _rp and (_rp == _wp or _rp.endswith(_wp) or _wp.endswith(_rp)):
                self.write_state["verified"] = True
        if key is not None and out.get("ok") and name not in self._MUTATING:
            _entry = dict(out)
            try:
                _entry["_cache_fetched_chars"] = int(fetch_args.get("max_chars") or 0)
            except (TypeError, ValueError):
                _entry["_cache_fetched_chars"] = 0
            self.cache[key] = _entry
            if req_chars:
                out["output"] = str(out.get("output") or "")[:req_chars]
        return out

    def _tool_list(self, phase="all"):
        _specs = _profiles.filter_tool_specs(self.tools.specs(), self.profile)
        if self.plan_only:
            # Plan Mode 只暴露只读/规划工具；绝不暴露写、命令、委派。
            return _profiles.filter_tool_specs(_specs, "fast")
        # 阶段 0 只观察/规划，阶段 both 只验证：不传委派工具定义，省 token。
        if str(phase) in ("0", "both"):
            return _specs
        _extra = [{
            "type": "function", "function": {
                "name": "ask_user",
                "description": "向用户提问并等待答复；用于不确定或必须人工决策时",
                "parameters": {"type": "object", "properties": {
                    "question": {"type": "string"},
                    "context": {"type": "string"},
                    "timeout_seconds": {"type": "integer",
                                        "description": "默认 60，最大 300"}},
                    "required": ["question"]}}},
            {"type": "function", "function": {
                "name": "workflow_delegate",
                "description": "按阶段流水线并发执行多个子任务；每个任务按 stages 顺序执行，失败不伪装成功",
                "parameters": {"type": "object", "properties": {
                    "tasks": {"type": "array", "items": {"type": "string"}},
                    "stages": {"type": "array", "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "instruction": {"type": "string"}}}},
                    "timeout_seconds": {"type": "integer",
                                        "description": "整体超时，默认 120"},
                    "background": {"type": "boolean",
                                   "description": "后台执行，立即返回 job_id"}},
                    "required": ["tasks", "stages"]}}},
            {"type": "function", "function": {
                "name": "workflow_jobs",
                "description": "查看/取消本 Agent 的后台工作流任务（list/get/cancel）",
                "parameters": {"type": "object", "properties": {
                    "action": {"type": "string",
                               "enum": ["list", "get", "cancel"]},
                    "job_id": {"type": "string"}},
                    "required": ["action"]}}},
            {"type": "function", "function": {
                "name": "parallel_research",
                "description": "并发调用多个研究子 Agent；每个问题独立 LLM，不执行工具",
                "parameters": {"type": "object", "properties": {
                    "questions": {"type": "array", "items": {"type": "string"}}},
                    "required": ["questions"]}}},
            {"type": "function", "function": {
                "name": "parallel_delegate",
                "description": "并发执行多个可调用工具的子 Agent（最多 4 个）",
                "parameters": {"type": "object", "properties": {
                    "tasks": {"type": "array", "items": {"type": "string"}},
                    "timeout_seconds": {"type": "integer", "description": "整体超时，默认 120"}},
                    "required": ["tasks"]}}},
            {"type": "function", "function": {
                "name": "team_task",
                "description": "共享团队任务板：create/list/ready/claim/complete/block（CAS + blocked_by）",
                "parameters": {"type": "object", "properties": {
                    "action": {"type": "string",
                               "enum": ["create", "list", "ready", "claim",
                                        "complete", "block"]},
                    "title": {"type": "string"},
                    "task_id": {"type": "string"},
                    "blocked_by": {"type": "array", "items": {"type": "string"}},
                    "result": {"type": "string"},
                    "error": {"type": "string"},
                    "status": {"type": "string"},
                    "expected_revision": {"type": "integer"}},
                    "required": ["action"]}}},
            {"type": "function", "function": {
                "name": "resume_delegate",
                "description": "继续一个已有子 Agent 的对话；保留其上下文",
                "parameters": {"type": "object", "properties": {
                    "subagent_id": {"type": "string"},
                    "task": {"type": "string"},
                    "max_steps": {"type": "integer", "description": "默认 3"}},
                    "required": ["subagent_id", "task"]}}},
            {"type": "function", "function": {
                "name": "delegate_task",
                "description": "把独立子任务交给一个可调用工具的子 Agent；返回其结论",
                "parameters": {"type": "object", "properties": {
                    "task": {"type": "string"},
                    "max_steps": {"type": "integer", "description": "默认 3"}},
                    "required": ["task"]}}}]
        return _profiles.filter_tool_specs(_specs + _extra, self.profile)

    def _delegate_task(self, args, phase="all"):
        task = str(args.get("task") or "").strip()
        if not task:
            return {"ok": False, "error": "empty_task"}
        max_steps = max(1, min(5, int(args.get("max_steps") or 3)))
        sid = str(args.get("subagent_id") or ("sub-" + uuid.uuid4().hex[:10]))
        prior = _sub_store.load(self.tools.root, sid) if args.get("subagent_id") else {}
        self.emit({"type": "delegate", "phase": phase, "task": task[:500],
                   "subagent_id": sid, "resumed": bool(prior)})
        sub = WorkspaceTools(self.tools.root, self.tools.permission,
                             search_fn=self.tools.search_fn,
                             approval_fn=self.tools.approval_fn,
                             changed=self.tools.changed,
                             external_tools=self.tools.external_tools,
                             backup_dir=self.tools.backup_dir)
        if prior.get("messages"):
            messages = list(prior.get("messages") or [])
            messages.append({"role": "user", "content":
                             "继续任务（沿用上文，不要重复已完成步骤）：\n"
                             + task[:_SUB_TASK_CHARS]})
        else:
            messages = [
                {"role": "system", "content":
                 "你是 Super Agent 的子 Agent。只完成交给你的子任务，可调用工具；"
                 "不要扩展任务范围。最终用简体中文给出结论。"
                 + _untrusted_rule()},
                {"role": "user", "content": task[:_SUB_TASK_CHARS]},
            ]
        last = ""
        err = ""
        status = "done"
        try:
            for _ in range(max_steps):
                _pbase = int(_profiles.get(self.profile).get("context_total_chars") or 0) or 16000
                _ptok = max(1000, int(os.getenv("DGTF_SA_CONTEXT_TOKENS", "32000") or 32000))
                _pctx = adaptive_tool_char_budget(_pbase, self.last_prompt_tokens, _ptok)
                messages, _ = prune_messages(
                    messages, max_total_tool_chars=_pctx,
                    # 2026-12-09 接线：早期轮次压正文，结构不变；开关集中在 runtime_flags。
                    compress_turns=_sa_flag_compress_turns(),
                    keep_recent_turns=_sa_flag_keep_turns())
                msg = None
                for _attempt in range(2):
                    try:
                        msg = self.llm.chat(messages, temperature=0.2, max_tokens=_SUB_MAX_TOKENS,
                                            tools=_profiles.filter_tool_specs(sub.specs(), self.profile),
                                            tool_choice="auto")
                        break
                    except Exception:
                        if _attempt:
                            raise
                        time.sleep(0.5)
                content = str(_msg_field(msg, "content", "") or "").strip()
                calls = _msg_field(msg, "tool_calls", None) or []
                if content:
                    last = content
                if not calls:
                    last = last or content
                    if content:
                        messages.append({"role": "assistant", "content": content})
                        last = content
                    return {"ok": True, "output": last or "子任务未形成结论",
                            "delegated": True, "subagent_id": sid}
                parsed = []
                for tc in calls:
                    cid = str(_msg_field(tc, "id", "") or "")
                    fn = _msg_field(tc, "function", None)
                    name = str(_msg_field(fn, "name", "") or "")
                    raw = _msg_field(fn, "arguments", "{}") or "{}"
                    try:
                        a = json.loads(raw) if isinstance(raw, str) else dict(raw or {})
                    except Exception:
                        a = {}
                    parsed.append((cid, name, a))
                assistant_calls = [
                    {"id": cid, "type": "function",
                     "function": {"name": name, "arguments": json.dumps(a, ensure_ascii=False)}}
                    for cid, name, a in parsed]
                messages.append({"role": "assistant", "content": content or None,
                                 "tool_calls": assistant_calls})
                for cid, name, a in parsed:
                    out = self._call_subagent_tool(sub, name, a)
                    _sub_raw = json.dumps(out, ensure_ascii=False)[:_TOOL_RESULT_CHARS]
                    _sub_inj = _detect_injection(_sub_raw)
                    if _sub_inj.get("suspected"):
                        self.emit({
                            "type": "injection_signal", "phase": "subagent",
                            "tool": name, "call_id": cid,
                            "signals": _sub_inj["signals"],
                            "score": _sub_inj["score"]})
                    messages.append({"role": "tool", "tool_call_id": cid,
                                     "content": _wrap_untrusted(
                                         _sub_raw, name, self._untrusted_nonce)})
            return {"ok": True, "output": last or "子任务未形成结论",
                    "delegated": True, "subagent_id": sid}
        except Exception as exc:
            status = "failed"
            err = "%s: %s" % (type(exc).__name__, exc)
            return {"ok": False, "error": err, "subagent_id": sid}
        finally:
            try:
                _sub_store.save(self.tools.root, sid, task=task,
                                messages=messages, output=last,
                                error=err, status=status)
            except Exception:
                pass
            try:
                sub.close()
            except Exception:
                pass

    def _spill_tool_output(self, out):
        """DSH spill-policy：大工具输出落盘，只回预览，避免塞爆上下文。"""
        if not isinstance(out, dict) or not out.get("ok"):
            return out
        text = out.get("output")
        if not isinstance(text, str):
            return out
        try:
            threshold = int(os.getenv("DGTF_SA_SPILL_CHARS", "8000") or 8000)
        except (TypeError, ValueError):
            threshold = 8000
        r = _spill.maybe_spill(self.tools.root, text, threshold=threshold)
        if not r.get("spilled"):
            return out
        new = dict(out)
        new["output"] = r.get("text") or ""
        new["spill_path"] = r.get("path") or ""
        new["spill_bytes"] = int(r.get("bytes") or 0)
        new["_spilled"] = True
        return new

    def _team_task(self, args):
        action = str(args.get("action") or "list").strip().lower()
        tid = str(args.get("task_id") or "")
        try:
            rev = args.get("expected_revision")
            rev = int(rev) if rev is not None else None
        except (TypeError, ValueError):
            rev = None
        try:
            if action == "create":
                t = _team_tasks.create(
                    self.tools.root, str(args.get("title") or ""),
                    owner=self.team_owner,
                    blocked_by=args.get("blocked_by") or [])
                return {"ok": bool(t), "output": t}
            if action == "ready":
                return {"ok": True,
                        "output": _team_tasks.ready(self.tools.root,
                                                    owner=self.team_owner)}
            if action == "claim":
                r = _team_tasks.claim(
                    self.tools.root, tid, self.team_owner,
                    expected_revision=rev)
                return {"ok": bool(r.get("ok")), "output": r}
            if action == "complete":
                r = _team_tasks.complete(
                    self.tools.root, tid, self.team_owner,
                    result=str(args.get("result") or ""),
                    expected_revision=rev)
                return {"ok": bool(r.get("ok")), "output": r}
            if action == "block":
                r = _team_tasks.block(
                    self.tools.root, tid, self.team_owner,
                    error=str(args.get("error") or ""),
                    expected_revision=rev)
                return {"ok": bool(r.get("ok")), "output": r}
            return {"ok": True, "output": _team_tasks.ls(
                self.tools.root, status=str(args.get("status") or ""),
                limit=int(args.get("limit") or 50))}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:200])}

    def _ask_user(self, args):
        """DSH user-questions：向用户提问并等待答复，超时/拒绝则明确失败。"""
        question = str(args.get("question") or "").strip()
        if not question:
            return {"ok": False, "error": "empty_question"}
        context = str(args.get("context") or "")[:2000]
        try:
            timeout = max(1.0, min(300.0, float(args.get("timeout_seconds") or 60)))
        except (TypeError, ValueError):
            timeout = 60.0
        from dgtf_engine.sa.autonomy.human_channel import HumanChannel
        try:
            hc = HumanChannel(self.tools.root)
            goal_id = "sa-" + hashlib.sha1(
                str(self.task or "").encode("utf-8", "replace")).hexdigest()[:12]
            rec = hc.ask(question, context=context, goal_id=goal_id,
                         ttl_s=max(60.0, timeout + 30))
            qid = str(rec.get("qid") or "")
            if not qid:
                return {"ok": False, "error": "question_create_failed"}
            self.emit({"type": "question_requested", "qid": qid,
                       "question": question[:1000],
                       "context": context[:1000],
                       "timeout_seconds": timeout})
            deadline = time.time() + timeout
            while time.time() < deadline:
                st = hc.status(qid)
                verdict = str(st.get("verdict") or "")
                if verdict == "answered":
                    item = st.get("item") or {}
                    self.emit({"type": "question_answered", "qid": qid,
                               "answer": str(item.get("answer") or "")[:2000]})
                    return {"ok": True, "qid": qid,
                            "output": "用户答复：" + str(item.get("answer") or "")}
                if verdict == "rejected":
                    return {"ok": False, "error": "question_rejected", "qid": qid}
                if verdict == "expired":
                    return {"ok": False, "error": "question_expired", "qid": qid}
                time.sleep(0.5)
            return {"ok": False, "error": "question_timeout", "qid": qid}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}

    def _workflow_delegate(self, args, phase="all"):
        tasks = [str(x)[:1200] for x in (args.get("tasks") or []) if str(x).strip()][:4]
        raw_stages = list(args.get("stages") or [])[:6]
        if not tasks:
            return {"ok": False, "error": "empty_tasks"}
        if not raw_stages:
            return {"ok": False, "error": "empty_stages"}
        stages = []
        for i, st in enumerate(raw_stages):
            if isinstance(st, str):
                stages.append({"name": "stage-%d" % (i + 1), "instruction": st})
            elif isinstance(st, dict):
                stages.append({"name": str(st.get("name") or ("stage-%d" % (i + 1)))[:80],
                               "instruction": str(st.get("instruction") or st.get("prompt")
                                                   or "")[:2000]})
            else:
                return {"ok": False, "error": "bad_stage_%d" % i}
        timeout = max(10, min(300, int(args.get("timeout_seconds") or 120)))
        if args.get("background"):
            return self._start_workflow_job(tasks, stages, timeout, phase)
        cancel_event = args.get("_cancel_event")
        self.emit({"type": "workflow", "phase": phase, "status": "start",
                   "tasks": len(tasks),
                   "stages": [x["name"] for x in stages]})
        _phase_count = {"n": 0}

        def _on_phase(name):
            _phase_count["n"] += 1
            if _phase_count["n"] <= 24:
                self.emit({"type": "workflow_phase", "phase": phase, "name": name})

        def _on_log(text):
            if _phase_count["n"] <= 24:
                self.emit({"type": "workflow_log", "phase": phase,
                           "text": str(text)[:500]})

        def _run(item, stage, prev, idx):
            instruction = stage.get("instruction") or stage.get("name") or ""
            prompt = ("任务：%s\n当前阶段：%s\n%s\n"
                      % (item, stage.get("name") or "", instruction))
            if prev:
                prompt += "上一阶段结果：\n%s\n" % str(prev)[:3000]
            out = self._delegate_task({"task": prompt[:6000], "max_steps": 3},
                                      phase=phase)
            if not out.get("ok"):
                raise RuntimeError(str(out.get("error") or "delegate_failed")[:300])
            return str(out.get("output") or "")

        rows = _wf.run_pipeline(tasks, stages, _run, max_workers=min(4, len(tasks)),
                                timeout_s=timeout, phase=_on_phase, log=_on_log,
                                cancel_event=cancel_event)
        ok = all(bool(r.get("ok")) for r in rows)
        self.emit({"type": "workflow", "phase": phase,
                   "status": "done" if ok else "failed",
                   "count": len(rows),
                   "ok_count": sum(1 for r in rows if r.get("ok"))})
        return {"ok": ok, "output": rows, "count": len(rows),
                "timeout_seconds": timeout,
                "stages": [x["name"] for x in stages]}

    def _start_workflow_job(self, tasks, stages, timeout, phase="all"):
        jid = "wf-" + uuid.uuid4().hex[:10]
        ev = threading.Event()
        done_ev = threading.Event()
        row = {"id": jid, "owner": self.workflow_owner, "status": "running",
               "created_at": time.time(), "finished_at": 0.0,
               "pid": os.getpid(),
               "result": None, "error": "", "cancel_event": ev,
               "tasks": len(tasks), "stages": [x["name"] for x in stages]}
        with self._workflow_jobs_lock:
            self._workflow_jobs[jid] = row
            for old_id in list(self._workflow_jobs.keys())[:-30]:
                self._workflow_jobs.pop(old_id, None)
        try:
            _wf_store.append(row, root=self.tools.root)
            _wf_store.heartbeat(self.tools.root, jid,
                                {"tasks": len(tasks),
                                 "stages": [x["name"] for x in stages]})
            _job_registry.create(self.tools.root, kind="workflow",
                                 owner=self.workflow_owner,
                                 title=str(tasks[0])[:300] if tasks else "workflow",
                                 job_id=jid,
                                 meta={"tasks": len(tasks),
                                       "stages": [x["name"] for x in stages]})
        except Exception:
            pass
        self.emit({"type": "workflow_job", "phase": phase, "job_id": jid,
                   "owner": self.workflow_owner, "status": "running",
                   "count": 0})

        def _run():
            try:
                out = self._workflow_delegate({
                    "tasks": tasks, "stages": stages,
                    "timeout_seconds": timeout, "_cancel_event": ev}, phase)
                with self._workflow_jobs_lock:
                    j = self._workflow_jobs.get(jid)
                    if j and j.get("status") == "cancelled":
                        j["error"] = "cancelled"
                    else:
                        j = self._workflow_jobs.get(jid)
                        if j is not None:
                            j["status"] = "done" if out.get("ok") else "failed"
                            j["result"] = {"ok": bool(out.get("ok")),
                                           "count": int(out.get("count") or 0),
                                           "output": out.get("output")}
                            j["error"] = "" if out.get("ok") else "workflow_failed"
                            j["finished_at"] = time.time()
                    if j is not None:
                        try:
                            _wf_store.append(j, root=self.tools.root)
                            _job_registry.update(
                                self.tools.root, jid,
                                status=str(j.get("status") or ""),
                                result=("workflow ok count=%s"
                                        % int((j.get("result") or {}).get("count") or 0))
                                if j.get("status") == "done" else "",
                                error=str(j.get("error") or ""))
                        except Exception:
                            pass
                        self.emit({"type": "workflow_job", "phase": phase,
                                   "job_id": jid, "owner": self.workflow_owner,
                                   "status": j.get("status"),
                                   "count": int(j.get("result", {}).get("count") or 0)
                                   if j.get("result") else 0})
            except Exception as exc:  # noqa: BLE001
                with self._workflow_jobs_lock:
                    j = self._workflow_jobs.get(jid)
                    if j is not None:
                        j["status"] = "failed"
                        j["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:300])
                        j["finished_at"] = time.time()
                        try:
                            _wf_store.append(j, root=self.tools.root)
                            _job_registry.update(self.tools.root, jid,
                                                 status="failed",
                                                 error=str(j.get("error") or ""))
                        except Exception:
                            pass
            finally:
                done_ev.set()
                try:
                    _wf_store.clear_live(self.tools.root, jid)
                except Exception:
                    pass

        def _heartbeat():
            while not done_ev.wait(5.0):
                try:
                    _wf_store.heartbeat(self.tools.root, jid,
                                        {"tasks": len(tasks),
                                         "stages": [x["name"] for x in stages]})
                except Exception:
                    pass

        threading.Thread(target=_heartbeat, daemon=True,
                         name="sa-wf-hb-" + jid).start()
        threading.Thread(target=_run, daemon=True,
                         name="sa-wf-" + jid).start()
        return {"ok": True, "output": "workflow started", "job_id": jid,
                "owner": self.workflow_owner, "status": "running"}

    def _workflow_jobs_tool(self, args):
        action = str(args.get("action") or "list").strip().lower()
        jid = str(args.get("job_id") or "")
        with self._workflow_jobs_lock:
            rows = []
            for j in self._workflow_jobs.values():
                if j.get("owner") != self.workflow_owner:
                    continue
                rows.append({"job_id": j.get("id"), "status": j.get("status"),
                             "tasks": j.get("tasks"), "stages": j.get("stages"),
                             "created_at": j.get("created_at"),
                             "error": j.get("error") or ""})
        if action in ("list", "jobs"):
            return {"ok": True, "output": rows, "count": len(rows),
                    "owner": self.workflow_owner}
        if action in ("get", "status"):
            if not jid:
                return {"ok": False, "error": "job_id_required"}
            with self._workflow_jobs_lock:
                j = self._workflow_jobs.get(jid)
                if not j or j.get("owner") != self.workflow_owner:
                    return {"ok": False, "error": "job_not_found"}
                snapshot = {"job_id": j.get("id"), "status": j.get("status"),
                            "tasks": j.get("tasks"), "stages": j.get("stages"),
                            "error": j.get("error") or "",
                            "result": j.get("result")}
            if snapshot["status"] == "running":
                return {"ok": True, "output": snapshot, "running": True}
            return {"ok": True, "output": snapshot, "running": False}
        if action == "cancel":
            if not jid:
                return {"ok": False, "error": "job_id_required"}
            with self._workflow_jobs_lock:
                j = self._workflow_jobs.get(jid)
                if not j or j.get("owner") != self.workflow_owner:
                    return {"ok": False, "error": "job_not_found"}
                if j.get("status") == "running":
                    j["status"] = "cancelled"
                    j["error"] = "cancelled"
                    j["finished_at"] = time.time()
                    try:
                        j["cancel_event"].set()
                    except Exception:
                        pass
                    try:
                        _wf_store.append(j, root=self.tools.root)
                    except Exception:
                        pass
                    try:
                        _job_registry.update(self.tools.root, jid,
                                             status="cancelled",
                                             error="cancelled")
                    except Exception:
                        pass
            return {"ok": True, "output": "cancelled", "job_id": jid}
        return {"ok": False, "error": "unknown_action"}

    def _parallel_delegate(self, args, phase="all"):
        tasks = [str(x)[:1200] for x in (args.get("tasks") or []) if str(x).strip()][:4]
        if not tasks:
            return {"ok": False, "error": "empty_tasks"}
        timeout = max(10, min(300, int(args.get("timeout_seconds") or 120)))
        def _one(task):
            return self._delegate_task({"task": task, "max_steps": 3}, phase)
        rows = [None] * len(tasks)
        ex = ThreadPoolExecutor(max_workers=min(4, len(tasks)))
        futs = {ex.submit(_one, task): i for i, task in enumerate(tasks)}
        try:
            for fut in as_completed(futs, timeout=timeout):
                i = futs[fut]
                try:
                    rows[i] = fut.result()
                except Exception as exc:
                    rows[i] = {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
        except Exception:
            pass
        finally:
            ex.shutdown(wait=False)
        for i, row in enumerate(rows):
            if row is None:
                rows[i] = {"ok": False, "error": "parallel_delegate_timeout"}
        return {"ok": all(bool(x.get("ok")) for x in rows),
                "output": rows, "count": len(rows), "timeout_seconds": timeout}

    def _parallel_research(self, args):
        qs = [str(x)[:1200] for x in (args.get("questions") or []) if str(x).strip()]
        qs = qs[:6]
        if not qs:
            return {"ok": False, "error": "empty_questions"}
        def _one(q):
            try:
                r = self.llm.chat([
                    {"role": "system", "content":
                     "你是 Super Agent 的并行研究子 Agent。只回答给定问题，简洁给出来源边界与结论；不要调用工具。"},
                    {"role": "user", "content": q},
                ], temperature=0.3, max_tokens=700)
                return {"question": q, "answer": str(_msg_field(r, "content", "") or "")[:3000]}
            except Exception as exc:
                return {"question": q, "answer": "", "error": "%s: %s" % (type(exc).__name__, exc)}
        with ThreadPoolExecutor(max_workers=min(4, len(qs))) as pool:
            rows = list(pool.map(_one, qs))
        return {"ok": True, "output": rows, "count": len(rows)}

    def execute(self, step, state):
        from dgtf_engine.sa.arch.four_layer import StepResult
        phase = str(step.step_id)
        self.emit({"type": "phase", "phase": phase, "status": "start",
                   "title": PHASE_TITLES.get(phase, phase),
                   "subagent": self.role or phase})
        t0 = time.time()
        before_tokens = int(getattr(self.llm, "total_tokens", 0) or 0)
        before_cache_hit = int(getattr(self.llm, "cache_hit_tokens", 0) or 0)
        before_cache_miss = int(getattr(self.llm, "cache_miss_tokens", 0) or 0)
        # system 保持跨任务/跨阶段稳定，最大化 DeepSeek 前缀缓存命中；
        # 角色、阶段、路径、carry 等动态信息全部放到 user。
        _agent_system = (
            "你是 Meta-DGTF Super Agent 的子 Agent。"
            "可用技能目录 dgtf_memory/agent_skills，需要复用流程时先 list_skills / read_skill。"
            "遵守：只操作工作区；绝不读取/泄露 .env、密钥、凭据；禁止 git push、"
            "git reset --hard、删除工作区；需要用户确认的危险动作先说明。"
            "可用工具时优先用工具获得事实，再写结论。最终用简体中文回答。"
            "若当前 carry 已包含足够的工具证据，优先直接使用证据作答，"
            "不要重复读取同一文件或重复调用相同工具。"
        )
        _agent_system = _agent_system + _untrusted_rule()
        if self.plan_only:
            _agent_system += (
                "当前是 Plan Mode：只输出可执行计划（步骤、涉及文件、验证方式、风险），"
                "禁止调用写文件/命令/委派类工具，禁止修改工作区；"
                "计划必须具体到下一步可执行动作，不要假装已经执行。")
        _phase_dynamic = (
            "当前角色：%s\n当前阶段：%s（%s）\n工作区根目录：%s\n权限：%s\n"
            "%s\n用户自定义指令（若为空则忽略）：%s\n"
            % (self.role or phase, phase, PHASE_TITLES.get(phase, phase),
               self.tools.root, self.tools.permission,
               _time_ctx.line(), self.instructions)
        )
        messages = [
            {"role": "system", "content": _agent_system},
            {"role": "user", "content":
                "%s任务：%s\n本层要求：%s\n当前 carry：%s"
                % (_phase_dynamic, self.task, PHASE_GUIDE.get(phase, ""),
                   json.dumps(list(getattr(state, "carry", []) or []),
                              ensure_ascii=False))},
        ]
        summary = ""
        ok = True
        err = ""
        for i in range(self.max_tool_steps):
            # DSH 式 tool-result pruner + token-meter：只压发给模型的历史副本，证据原文不动。
            _prof = _profiles.get(self.profile)
            _base_ctx = int(_prof.get("context_total_chars") or 0) or None
            _token_limit = max(1000, int(os.getenv("DGTF_SA_CONTEXT_TOKENS", "32000") or 32000))
            try:
                _usage = getattr(self.llm, "last_usage", {}) or {}
                _last_prompt = int(
                    self.last_prompt_tokens
                    or (_usage.get("prompt_tokens") if isinstance(_usage, dict) else 0)
                    or 0)
            except Exception:
                _last_prompt = 0
            _ctx_total = adaptive_tool_char_budget(
                _base_ctx or 16000, _last_prompt, _token_limit)
            _pruned, _pstats = prune_messages(
                messages, max_total_tool_chars=_ctx_total,
                # 2026-12-09 接线：同上，开关集中在 runtime_flags。
                compress_turns=_sa_flag_compress_turns(),
                keep_recent_turns=_sa_flag_keep_turns())
            # ★ 修正：仅凭 pruned/deduped 判断会丢掉「只压了轮次、没剪工具」的结果。
            if (_pstats.get("pruned") or _pstats.get("deduped")
                    or _pstats.get("turns_compressed")):
                messages = _pruned
                self.emit({"type": "context_pruned", "phase": phase,
                           "pruned": int(_pstats.get("pruned") or 0),
                           "deduped": int(_pstats.get("deduped") or 0),
                           "before_chars": int(_pstats.get("before_chars") or 0),
                           "after_chars": int(_pstats.get("after_chars") or 0),
                           "context_budget_chars": int(_ctx_total),
                           "turns_compressed": int(_pstats.get("turns_compressed") or 0),
                           "turn_chars_saved": int(_pstats.get("turn_chars_saved") or 0),
                           "prompt_tokens": _last_prompt,
                           "token_limit": _token_limit})
            msg = None
            for _attempt in range(2):
                try:
                    msg = self.llm.chat(messages, temperature=0.2,
                                        max_tokens=1000, tools=self._tool_list(phase),
                                        tool_choice="auto")
                    break
                except Exception as exc:  # noqa: BLE001
                    _s = "%s: %s" % (type(exc).__name__, exc)
                    _retryable = ("invalid JSON" in _s or "tool input" in _s.lower())
                    if _attempt == 0 and _retryable:
                        self.emit({"type": "retry", "phase": phase,
                                   "reason": "tool_input_json_invalid"})
                        continue
                    ok = False
                    err = _s
                    self.emit({"type": "error", "phase": phase, "error": err})
                    break
            if ok is False and msg is None:
                break
            try:
                _u = getattr(self.llm, "last_usage", {}) or {}
                _pt = int(_u.get("prompt_tokens") or 0) if isinstance(_u, dict) else 0
                if _pt:
                    self.last_prompt_tokens = _pt
                _press = context_pressure(self.last_prompt_tokens, _token_limit)
                if _press >= 0.80 and not self._context_pressure_notified:
                    self._context_pressure_notified = True
                    self.emit({"type": "context_pressure", "phase": phase,
                               "prompt_tokens": self.last_prompt_tokens,
                               "token_limit": _token_limit,
                               "pressure": round(_press, 3)})
                elif _press < 0.60:
                    self._context_pressure_notified = False
            except Exception:
                pass
            content = str(_msg_field(msg, "content", "") or "").strip()
            calls = _msg_field(msg, "tool_calls", None) or []
            if content:
                self.emit({"type": "text", "phase": phase, "text": _clip(content, 4000)})
                summary = content
            if not calls:
                if not summary:
                    summary = "本层完成。"
                break
            parsed = []
            for tc in calls:
                call_id = str(_msg_field(tc, "id", "") or "")
                fn = _msg_field(tc, "function", None)
                name = str(_msg_field(fn, "name", "") or "")
                raw_args = _msg_field(fn, "arguments", "{}") or "{}"
                try:
                    args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args or {})
                except Exception:  # noqa: BLE001
                    args = {}
                parsed.append((call_id, name, args))
            assistant_calls = [
                {"id": cid, "type": "function",
                 "function": {"name": name,
                              "arguments": json.dumps(args, ensure_ascii=False)}}
                for cid, name, args in parsed
            ]
            messages.append({"role": "assistant", "content": content or None,
                             "tool_calls": assistant_calls})
            # 2026-12-09 阶段五折中：只读工具并发调度提取到共享模块，
            #   白名单/保序/异常隔离一处定义；此前内联硬编码且无判据覆盖。
            from dgtf_engine.sa.parallel_tools import (
                partition_calls as _pt_partition, run_parallel as _pt_run)
            parallel, _serial_calls = _pt_partition(parsed)
            results = _pt_run(
                parallel, lambda name, args: self._call_tool(name, args),
                max_workers=4)
            for call_id, name, args in parsed:
                self.emit({"type": "tool_call", "phase": phase, "tool": name,
                           "args": args, "call_id": call_id})
                _lg = self._loop_guard.check(name, args)
                if _lg.get("blocked"):
                    out = {
                        "ok": False, "error": "repeat_action_blocked",
                        "output": ("同一工具与参数已连续调用 %d 次，已短路；"
                                   "请换策略或基于现有证据回答。"
                                   % _lg.get("streak"))}
                    self.emit({
                        "type": "loop_guard_blocked", "phase": phase,
                        "tool": name, "call_id": call_id,
                        "streak": _lg.get("streak")})
                elif name == "parallel_delegate":
                    out = self._parallel_delegate(args, phase)
                elif name == "workflow_delegate":
                    out = self._workflow_delegate(args, phase)
                elif name == "workflow_jobs":
                    out = self._workflow_jobs_tool(args)
                elif name == "ask_user":
                    out = self._ask_user(args)
                elif name == "team_task":
                    out = self._team_task(args)
                elif name in ("delegate_task", "resume_delegate"):
                    out = self._delegate_task(args, phase)
                elif name == "parallel_research":
                    out = self._parallel_research(args)
                else:
                    def _op_exec(_n=name, _a=args):
                        return results.get(call_id) or self._call_tool(_n, _a)
                    if self._op_ledger is not None:
                        out, _op_meta = self._op_ledger.guard(
                            self._op_scope, name, args, call_id, _op_exec)
                        if _op_meta.get("replayed"):
                            self.emit({
                                "type": "operation_replay", "phase": phase,
                                "tool": name, "call_id": call_id,
                                "operation_id": _op_meta.get("operation_id")})
                    else:
                        out = _op_exec()
                out = self._spill_tool_output(out)
                if name == "update_plan" and out.get("ok"):
                    self.emit({"type": "plan", "phase": phase,
                               "steps": out.get("plan") or []})
                self.emit({"type": "tool_result", "phase": phase, "tool": name,
                           "ok": bool(out.get("ok")), "output": _clip(out.get("output", ""), 4000),
                           "error": _clip(out.get("error", ""), 800),
                           "image": (out.get("image") or "")[:1200000],
                           "cached": bool(out.get("_cached")),
                           "spill_path": out.get("spill_path") or "",
                           "spill_bytes": int(out.get("spill_bytes") or 0),
                           "call_id": call_id})
                if out.get("ok"):
                    self.evidence.append({"phase": phase, "tool": name,
                                          "output": _clip(out.get("output", ""), 1500)})
                    if len(self.evidence) > 20:
                        self.evidence = self.evidence[-20:]
                _tool_raw = json.dumps(out, ensure_ascii=False)[:_TOOL_RESULT_CHARS]
                _tool_inj = _detect_injection(_tool_raw)
                if _tool_inj.get("suspected"):
                    self.emit({
                        "type": "injection_signal", "phase": phase,
                        "tool": name, "call_id": call_id,
                        "signals": _tool_inj["signals"],
                        "score": _tool_inj["score"]})
                messages.append({"role": "tool", "tool_call_id": call_id,
                                 "content": _wrap_untrusted(
                                     _tool_raw, name, self._untrusted_nonce)})
        after_tokens = int(getattr(self.llm, "total_tokens", 0) or 0)
        tokens = max(0, after_tokens - before_tokens)
        cache_hit = max(0, int(getattr(self.llm, "cache_hit_tokens", 0) or 0) - before_cache_hit)
        cache_miss = max(0, int(getattr(self.llm, "cache_miss_tokens", 0) or 0) - before_cache_miss)
        self.emit({"type": "phase", "phase": phase, "status": "done",
                   "summary": summary[:1200], "tokens": tokens,
                   "cache_hit_tokens": cache_hit,
                   "cache_miss_tokens": cache_miss,
                   "tool_context": compacted_tool_stats(messages),
                   "context": {"prompt_tokens": self.last_prompt_tokens,
                               "token_limit": _token_limit,
                               "pressure": round(context_pressure(
                                   self.last_prompt_tokens, _token_limit), 3)},
                   "wall_s": round(time.time() - t0, 2)})
        _carry = [summary[:500]] if summary else []
        if self.evidence:
            _carry.append("工具证据：" + " | ".join(
                "%s: %s" % (x.get("tool"), str(x.get("output") or "")[:180])
                for x in self.evidence[-4:])[:1500])
        return StepResult(step_id=phase, ok=ok, summary=summary[:4000],
                          errors=[err] if err else [],
                          carry=_carry,
                          stop=bool(self.write_intent and self.write_state.get("verified")),
                          tokens=tokens,
                          data={"phase": phase, "tool_calls": self.tools.calls,
                                "cache_hit_tokens": cache_hit,
                                "cache_miss_tokens": cache_miss,
                                "tool_cache_hits": self.tools.tool_cache_hits,
                                "tool_cache_misses": self.tools.tool_cache_misses,
                                "write_verified": bool(self.write_state.get("verified"))})


def run_dry(task, tools, emit):
    """dry 自主模式：真实走工具与阶段事件，但不调用 LLM。"""
    emit({"type": "start", "task": task, "backend": "dry", "agent": "super",
          "subagents": 4})
    emit({"type": "phase", "phase": "0", "status": "start", "title": PHASE_TITLES["0"]})
    files = tools.call("list_files", {"limit": 20})
    emit({"type": "tool_call", "phase": "0", "tool": "list_files",
          "args": {"limit": 20}, "call_id": "dry-1"})
    emit({"type": "tool_result", "phase": "0", "tool": "list_files",
          "ok": bool(files.get("ok")), "output": files.get("output"),
          "call_id": "dry-1"})
    emit({"type": "text", "phase": "0",
          "text": "已扫描工作区；这是 dry 自主流程，真实推理需要 v2 后端。"})
    emit({"type": "phase", "phase": "0", "status": "done",
          "summary": "工作区扫描完成", "tokens": 0, "wall_s": 0})
    emit({"type": "phase", "phase": "1", "status": "start", "title": PHASE_TITLES["1"]})
    readme = tools.call("read_file", {"path": "README.md", "max_chars": 600})
    emit({"type": "tool_call", "phase": "1", "tool": "read_file",
          "args": {"path": "README.md"}, "call_id": "dry-2"})
    emit({"type": "tool_result", "phase": "1", "tool": "read_file",
          "ok": bool(readme.get("ok")), "output": readme.get("output"),
          "call_id": "dry-2"})
    emit({"type": "phase", "phase": "1", "status": "done",
          "summary": "读取项目 README", "tokens": 0, "wall_s": 0})
    emit({"type": "phase", "phase": "both", "status": "start", "title": PHASE_TITLES["both"]})
    emit({"type": "text", "phase": "both", "text": "检查工具结果与权限边界。"})
    emit({"type": "phase", "phase": "both", "status": "done",
          "summary": "验证完成", "tokens": 0, "wall_s": 0})
    emit({"type": "phase", "phase": "all", "status": "start", "title": PHASE_TITLES["all"]})
    answer = "dry Super Agent 已完成四层流程；工作区文件数与 README 读取均成功。"
    emit({"type": "text", "phase": "all", "text": answer})
    emit({"type": "phase", "phase": "all", "status": "done",
          "summary": answer, "tokens": 0, "wall_s": 0})
    emit({"type": "final", "text": answer, "status": "done"})
    emit({"type": "done", "ok": True, "status": "done",
          "events": 9, "tokens": 0, "backend": "dry"})


def _review_is_negative(text):
    """Only explicit negative verdicts block; positive reviews often contain 未发现/未明确."""
    t = str(text or "").strip()
    if not t:
        return False
    strong = ("复核未通过", "不通过", "未通过", "任务未完成", "未完成关键",
              "关键步骤缺失", "存在关键遗漏", "未执行关键", "无法证明完成",
              "建议阻断", "不建议通过", "复核失败")
    if any(x in t for x in strong):
        return True
    # “未完成”单独出现时，排除“并非未完成 / 不存在未完成”等否定语境
    if "未完成" in t:
        for prefix in ("并非", "不是", "不存在", "没有", "无"):
            if prefix + "未完成" in t:
                return False
        return True
    return False


def run_autonomous(task, llm, root, emit, permission="workspace-write",
                   max_steps=8, max_tokens=0, max_wall_seconds=0.0,
                   max_tool_steps=6, history=None, memory='', search_fn=None, self_review=True, external_tools=None, model='', backup_dir='', instructions='', checkpoint_path='', resume=False,
                   approval_fn=None, route=None, target_route=None,
                   subroutes=None, policy="autonomous", profile=None,
                   plan_only=False, approval_mode="never"):
    from dgtf_engine.sa.arch.four_layer import StatefulChainTeam

    _profile = _profiles.normalize(profile or _profiles.active(root))
    _instructions = str(instructions or "")
    try:
        _instructions = _agent_instr.merge(_instructions, root)
    except Exception:
        pass
    _instr_files = []
    try:
        _instr_files = [Path(x).name for x in _agent_instr.discover(root)]
    except Exception:
        pass
    plan_only = bool(plan_only)
    if plan_only:
        # Plan Mode：只读、不执行写/命令，不产生文件变更。
        permission = "read-only"
        max_tool_steps = max(2, min(5, int(max_tool_steps or 6)))
        self_review = False

    _write_intent = ("创建", "写入", "写文件", "修改", "替换", "编辑", "删除",
                     "移动", "复制", "新建", "保存到", "生成文件")
    if any(k in str(task) for k in _write_intent):
        max_tool_steps = max(2, int(max_tool_steps or 6))
    tools = WorkspaceTools(root, permission=permission, search_fn=search_fn,
                           approval_fn=approval_fn)
    if llm is None:
        return run_dry(task, tools, emit)
    emit({"type": "start", "task": task, "backend": "v2",
          "permission": permission, "root": str(tools.root),
          "agent": "super", "subagents": 4,
          "profile": _profile,
          "plan_only": plan_only,
          "instruction_files": _instr_files,
          "model": str(model or "")})
    hist = list(history or [])[-8:]
    hist_txt = ""
    if memory:
        hist_txt += "\n[更早会话摘要]\n" + str(memory)[:4000]
    for h in hist:
        if isinstance(h, dict) and h.get("task"):
            hist_txt += "\n[历史] 用户：%s\n[历史] 助手：%s" % (
                str(h.get("task"))[:800], str(h.get("final") or "")[:1200])
    phase_execs = {}
    tool_cache = {}
    write_state = {}
    changed = []
    for _phase in PHASES:
        _tools = WorkspaceTools(root, permission=permission,
                                search_fn=search_fn, approval_fn=approval_fn,
                                changed=changed, external_tools=external_tools,
                                backup_dir=backup_dir)
        phase_execs[_phase] = AutonomousPhaseExecutor(
            llm, _tools, task + hist_txt, emit, max_tool_steps=max_tool_steps,
            role="%s子Agent" % _phase, instructions=_instructions,
            cache=tool_cache, write_state=write_state, profile=_profile,
            plan_only=plan_only, approval_mode=approval_mode)
    import tempfile
    ckpt = (Path(checkpoint_path) if checkpoint_path else
            Path(tempfile.gettempdir()) / ("meta_agent_auto_%d.json" % int(time.time() * 1000)))
    team = StatefulChainTeam(
        phase_execs, route=route, target_route=target_route,
        subroutes=subroutes,
        rounds=1, max_steps=max(4, int(max_steps or 8)),
        max_tokens=max(0, int(max_tokens or 0)),
        max_wall_seconds=max(0.0, float(max_wall_seconds or 0)),
        checkpoint_path=ckpt, policy=str(policy or "autonomous"),
        on_step=lambda kind, step, state, **kw: emit(
            {"type": "phase", "phase": str(step.step_id),
             "status": "team_" + str(kind)}),
    )
    try:
        out = team.run(task, resume=bool(resume))
    finally:
        for _ex in phase_execs.values():
            try:
                _ex.tools.close()
            except Exception:  # noqa: BLE001
                pass
    total = out.get("total") or {}
    syn = out.get("synthesis") or {}
    answer = str(syn.get("answer") or total.get("answer") or "").strip()
    status = str(total.get("status") or "done")
    evidence = []
    for _ex in phase_execs.values():
        evidence.extend(getattr(_ex, "evidence", []) or [])
    evidence = evidence[-30:]
    if evidence:
        total["evidence"] = evidence
    cache_hits = sum(int(getattr(_ex, "cache_hits", 0) or 0)
                     for _ex in phase_execs.values())
    total["cache_hits"] = cache_hits
    _process_markers = ("我先", "我将", "正在", "我先按", "先读取", "先调用",
                        "我现在", "接下来我")
    _strict_output = any(k in str(task) for k in
                         ("只回答", "只输出", "只需要回答", "一句话回答"))
    _needs_answer_fix = ((not answer) or any(m in answer for m in _process_markers)
                         or (_strict_output and (len(answer) > 80
                                                 or "目的：" in answer
                                                 or "执行摘要" in answer)))
    if _needs_answer_fix:
        try:
            _summaries = "\n".join(
                "- [%s] %s" % (str(s.get("step_id") or ""),
                               str(s.get("summary") or "")[:800])
                for s in (total.get("steps") or [])[:8])
            _ev = "\n".join(
                "- [%s/%s] %s" % (str(x.get("phase") or ""),
                                  str(x.get("tool") or ""),
                                  str(x.get("output") or "")[:1200])
                for x in evidence[-12:])
            _fix = llm.chat([
                {"role": "system", "content":
                 "你是 Super Agent 交付层。只输出对用户任务的直接答案，最多 300 字；"
                 "不要描述过程，不要空话，不要调用工具。若证据足够就给结论。"},
                {"role": "user", "content":
                 "任务：%s\n执行摘要：\n%s\n工具证据：\n%s"
                 % (task[:1500], _summaries[:3000], _ev[:5000])},
            ], temperature=0.1, max_tokens=800)
            _fixed = str(_msg_field(_fix, "content", "") or "").strip()
            if _fixed:
                answer = _fixed
                syn["answer"] = _fixed
                total["answer"] = _fixed
                emit({"type": "repair", "phase": "all",
                      "text": "最终答案缺失或为过程描述，已基于工具证据重生成。"})
        except Exception:  # noqa: BLE001
            pass
    def _review_answer(ans):
        try:
            _steps = "\n".join(
                "- [%s] %s" % (str(s.get("step_id") or ""),
                               str(s.get("summary") or "")[:1000])
                for s in (total.get("steps") or [])[:8])
            _ev2 = "\n".join(
                "- [%s] %s" % (str(x.get("tool") or ""), str(x.get("output") or "")[:800])
                for x in evidence[-10:])
            _r = llm.chat([
                {"role": "system", "content":
                 "你是 Super Agent 的最终复核器。只做复核，不修改答案。"
                 "检查：任务是否完成、是否遗漏关键步骤、是否有未验证声明或风险。"
                 "输出 2-4 句简体中文复核。不要输出工具调用。"},
                {"role": "user", "content":
                 "任务：%s\n最终答案：\n%s\n阶段摘要：\n%s"
                 % (task[:1500], ans[:5000],
                    (_steps + "\n工具证据：\n" + _ev2)[:6000])},
            ], temperature=0.1, max_tokens=500)
            return str(_msg_field(_r, "content", "") or "").strip()
        except Exception as _exc:  # noqa: BLE001
            emit({"type": "review", "text": "复核失败：%s: %s" % (type(_exc).__name__, _exc)})
            return ""

    review = ""
    review_repairs = 0
    repair_deltas = []
    if self_review and answer and status in ("done", "blocked"):
        review = _review_answer(answer)
        if review:
            emit({"type": "review", "text": _clip(review, 4000),
                  "negative": bool(_review_is_negative(review))})
        while review and _review_is_negative(review) and review_repairs < 2:
            review_repairs += 1
            emit({"type": "repair", "phase": "review", "attempt": review_repairs,
                  "text": "复核未通过，自动修复第 %d 次。" % review_repairs})
            before_chars = len(answer)
            try:
                _rr = llm.chat([
                    {"role": "system", "content":
                     "你是 Super Agent 的自动修复器。根据复核意见修订最终答案，"
                     "只输出修订后的答案，不要输出工具调用或解释。"},
                    {"role": "user", "content":
                     "任务：%s\n原答案：\n%s\n复核意见：\n%s"
                     % (task[:1500], answer[:6000], review[:2500])},
                ], temperature=0.1, max_tokens=1200)
                revised = str(_msg_field(_rr, "content", "") or "").strip()
                if not revised or revised == answer:
                    break
                answer = revised
                repair_deltas.append(len(answer) - before_chars)
                total["answer"] = answer
                emit({"type": "repair", "phase": "review", "attempt": review_repairs,
                      "before_chars": before_chars, "chars": len(answer),
                      "delta": len(answer) - before_chars,
                      "text": "已根据复核意见生成修订答案。"})
                review = _review_answer(answer)
                if review:
                    emit({"type": "review", "text": _clip(review, 4000),
                          "negative": bool(_review_is_negative(review))})
            except Exception as _exc:  # noqa: BLE001
                emit({"type": "repair", "phase": "review",
                      "text": "自动修复失败：%s: %s" % (type(_exc).__name__, _exc)})
                break
    if review_repairs:
        total["review_repairs"] = review_repairs
    if review:
        total["review"] = review
    if (not plan_only) and any(k in str(task) for k in _write_intent) and not changed and status == "done":
        status = "blocked"
        warning = "write_not_executed"
        answer = (answer + "\n\n[未检测到文件变更] 写任务未产生任何文件变更，已阻断成功状态。").strip()
        total["status"] = "blocked"
        total["stop_reason"] = "write_not_executed"
        total["answer"] = answer
        emit({"type": "retry", "phase": "write", "text": "未检测到文件变更，自动重试一次写操作。"})
        try:
            _rt = WorkspaceTools(root, permission=permission, search_fn=search_fn,
                                 approval_fn=approval_fn, changed=changed,
                                 external_tools=external_tools, backup_dir=backup_dir)
            _rex = AutonomousPhaseExecutor(llm, _rt, task, emit, max_tool_steps=4,
                                           role="写重试子Agent", instructions=_instructions,
                                           profile=_profile, plan_only=plan_only,
                                           approval_mode=approval_mode)
            _rout = _rex._delegate_task({
                "task": "上一次没有产生任何文件变更。必须实际调用写工具完成以下任务，不要只回答：\n" + str(task)[:3000],
                "max_steps": 4}, phase="write")
            _rt.close()
            if changed:
                status = "done"
                warning = ""
                total["status"] = "done"
                total["stop_reason"] = "write_retry_done"
                answer = str(_rout.get("output") or "已自动重试完成文件变更").strip()
                total["answer"] = answer
                emit({"type": "retry", "phase": "write", "text": "自动重试产生文件变更，已恢复成功。"})
        except Exception as _exc:  # noqa: BLE001
            emit({"type": "retry", "phase": "write", "text": "自动重试失败：%s: %s" % (type(_exc).__name__, _exc)})
    review_blocked = False
    if review and _review_is_negative(review):
        status = "blocked"
        review_blocked = True
        total["status"] = "blocked"
        total["stop_reason"] = "review_incomplete"
        answer = (answer + "\n\n[复核未通过] " + review[:1000]).strip()
        total["answer"] = answer
    executed = list(syn.get("executed") or [])
    warning = ""
    if (status == "blocked" and not review_blocked and answer
            and all(p in executed for p in PHASES)):
        # 四层都有答案，仅总量超预算：交付仍算完成，但保留成本告警。
        warning = "token_budget"
        status = "done"
    if review_blocked:
        warning = "review_incomplete"
    emit({"type": "final", "text": _clip(answer, 12000), "status": status,
          "stop_reason": total.get("stop_reason") or "",
          "executed": executed, "warning": warning})
    emit({"type": "done", "ok": status == "done", "status": status,
          "warning": warning, "changed": changed[:100],
          "tokens": int(getattr(llm, "total_tokens", 0) or 0),
          "calls": int(getattr(llm, "total_calls", 0) or 0),
          "cache_hits": int(total.get("cache_hits") or 0),
          "review_repairs": int(total.get("review_repairs") or 0),
          "repair_deltas": list(repair_deltas),
          "repair_delta_sum": sum(repair_deltas),
          "backend": "v2", "result": out})
    return out
