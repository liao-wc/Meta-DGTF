# -*- coding: utf-8 -*-
"""SA guardian bridge for GitHub Desktop.

Reliable Git operations + best-effort window focus/screenshot. The guardian
never force-commits generated junk: it unstages everything, stages only tracked
source/docs paths from an allowlist, runs the project's release/version gate, and
commits without pushing unless the caller explicitly asks.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE_PATH = ROOT / "dgtf_memory" / "self" / "github_desktop_guard.json"
SHOT_PATH = ROOT / "dgtf_memory" / "self" / "github_desktop.png"
ALLOW_PREFIXES = (
    "dgtf_super_agent/src/", "dgtf_app/", "dgtf_engine/dgtf_v2/",
    "scripts/", "docs/releases/", "docs/reports/", "docs/",
    ".gitignore", "README.md", "PROJECT_LAYOUT.md", "CHANGELOG.md",
    "headless_boot.py",
)
DENY_PARTS = (
    "/output/", "/logs/", "/__pycache__/", "/dgtf_memory/", "/artifacts/",
    "/tmp/", "/docs/human_signoff", "dgtf_app/anchors/",
)
NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def _run(cmd, timeout=120, check=False):
    try:
        r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout,
                           creationflags=NO_WINDOW)
        return {"ok": r.returncode == 0, "code": r.returncode,
                "out": (r.stdout or "")[-4000:], "err": (r.stderr or "")[-3000:]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:300])}


def _proc_status():
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command",
                            "Get-Process GitHubDesktop -ErrorAction SilentlyContinue | "
                            "Select-Object Id,MainWindowTitle | ConvertTo-Json -Compress"],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=15, creationflags=NO_WINDOW)
        raw = (r.stdout or "").strip()
        if not raw:
            return {"running": False, "processes": 0, "window": ""}
        obj = json.loads(raw)
        rows = obj if isinstance(obj, list) else [obj]
        titles = [str(x.get("MainWindowTitle") or "") for x in rows
                  if isinstance(x, dict)]
        return {"running": True, "processes": len(rows),
                "window": next((t for t in titles if t), "")}
    except Exception:
        return {"running": False, "processes": 0, "window": ""}


def _porcelain():
    r = _run(["git", "status", "--porcelain=v1"], 60)
    rows = []
    for line in (r.get("out") or "").splitlines():
        if len(line) < 4:
            continue
        st, path = line[:2], line[3:].strip()
        if path.startswith('"') and path.endswith('"'):
            path = path[1:-1]
        rows.append({"status": st, "path": path.replace("\\", "/")})
    return rows


def _safe(path: str) -> bool:
    if not path or Path(path).name.startswith("_"):
        return False
    if any(x in path for x in DENY_PARTS):
        return False
    if "docs/human_signoff" in path:
        return False
    if not any(path == p or path.startswith(p) for p in ALLOW_PREFIXES):
        return False
    if path.endswith((".png", ".jpg", ".ico", ".log")):
        return False
    if path.endswith("_latest.json"):
        return False
    # only tracked modifications/deletions/renames, not untracked junk
    return True


def preview():
    rows = _porcelain()
    safe = [x for x in rows if x["status"] != "??" and _safe(x["path"])]
    junk = [x for x in rows if x not in safe]
    staged = [x for x in rows if x["status"][0] not in (" ", "?")]
    return {"ok": True, "repo": str(ROOT), "branch": (_run(["git", "branch", "--show-current"], 15).get("out") or "").strip(),
            "head": (_run(["git", "rev-parse", "--short", "HEAD"], 15).get("out") or "").strip(),
            "gh": _proc_status(), "total": len(rows), "staged": len(staged),
            "safe": safe, "safe_count": len(safe), "junk_count": len(junk),
            "junk_sample": junk[:20]}


def focus():
    try:
        subprocess.run(["powershell", "-NoProfile", "-Command",
                        "$ws=New-Object -ComObject WScript.Shell; $ws.AppActivate('GitHub Desktop') | Out-Null"],
                       timeout=10, creationflags=NO_WINDOW)
        time.sleep(0.5)
        try:
            import pyautogui
            pyautogui.screenshot(str(SHOT_PATH))
        except Exception:
            pass
        return {"ok": True, "focused": True, "screenshot": str(SHOT_PATH)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def unstage_junk():
    r = _run(["git", "reset"], 60)
    return {"ok": r.get("ok"), "output": (r.get("out") or "") + (r.get("err") or "")}


def takeover(message: str = "", push: bool = False) -> dict:
    p = preview()
    un = unstage_junk()
    safe = [x["path"] for x in p.get("safe") or []]
    if not safe:
        res = {"ok": True, "committed": False, "reason": "no_safe_changes",
               "preview": p, "message": "GitHub Desktop：没有需要接管的源码/文档变更。"}
        _notify(res["message"])
        return res
    add = _run(["git", "add", "--"] + safe, 120)
    if not add.get("ok"):
        msg = "GitHub Desktop 接管失败：git add 失败。"
        _notify(msg)
        return {"ok": False, "committed": False, "error": msg,
                "detail": add, "preview": p}
    ver = _run([os.sys.executable, "scripts/app_version_check.py"], 60)
    if not ver.get("ok"):
        msg = "GitHub Desktop 接管暂停：版本/发布门未通过，未提交。"
        _notify(msg)
        return {"ok": False, "committed": False, "error": msg,
                "detail": ver, "preview": p}
    commit_msg = str(message or "").strip() or (
        "chore(guard): GitHub Desktop takeover (%d safe files)" % len(safe))
    commit = _run(["git", "commit", "-m", commit_msg], 240)
    if not commit.get("ok"):
        msg = "GitHub Desktop 接管失败：提交门禁拦截，未强推。"
        _notify(msg)
        return {"ok": False, "committed": False, "error": msg,
                "detail": commit, "preview": p}
    push_res = None
    if push and _run(["git", "remote", "get-url", "origin"], 15).get("ok"):
        push_res = _run(["git", "push", "origin", "HEAD"], 240)
    focus()
    head = (_run(["git", "rev-parse", "--short", "HEAD"], 15).get("out") or "").strip()
    msg = ("GitHub Desktop 已接管提交：%d 个安全文件已提交，commit %s；"
           "生成物/日志未提交。" % (len(safe), head))
    _notify(msg)
    return {"ok": True, "committed": True, "files": safe, "head": head,
            "message": msg, "push": push_res, "preview": p}


def _notify(text):
    try:
        from dgtf_engine.sa import self_messages, self_voice
        self_messages.push_sa(self_voice.guard_message(str(text)),
                              kind="guard_github")
    except Exception:
        pass


if __name__ == "__main__":
    print(json.dumps(preview(), ensure_ascii=False, indent=1)[:8000])
