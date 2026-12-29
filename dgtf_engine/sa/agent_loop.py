# -*- coding: utf-8 -*-
"""General tool-loop agent for App dialogue (safe tools only)."""
from __future__ import annotations
import json
import re
import ssl
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENV = ROOT / ".env"


def _key():
    try:
        for ln in ENV.read_text(encoding="utf-8", errors="replace").splitlines():
            if ln.startswith("DGTF_API_KEY="):
                return ln.split("=", 1)[1].strip().strip('"').strip("'")
    except Exception:
        pass
    import os
    return os.environ.get("DGTF_API_KEY", "")


def _op():
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))




SESSION_DIR = ROOT / "dgtf_memory" / "agent_loop_sessions"


def _hist_path(sid):
    safe = "".join(c for c in str(sid or "") if c.isalnum() or c in "-_")[:80]
    return SESSION_DIR / (safe + ".json") if safe else None


def _hist_load(sid):
    p = _hist_path(sid)
    if p is None:
        return []
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return list(d.get("turns") or [])[-8:]
    except Exception:
        return []


def _hist_save(sid, question, answer, tools):
    p = _hist_path(sid)
    if p is None:
        return
    try:
        turns = _hist_load(sid)
        turns.append({"q": str(question)[:800], "a": str(answer)[:2000],
                      "tools": tools[-8:],
                      "at": __import__("time").strftime("%Y-%m-%dT%H:%M:%S")})
        SESSION_DIR.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"session": str(sid), "turns": turns[-30:]},
                                ensure_ascii=False, indent=1) + "\n",
                     encoding="utf-8")
    except Exception:
        pass






AUDIT_DIR = ROOT / "dgtf_memory" / "agent_loop"
AUDIT = AUDIT_DIR / "audit.jsonl"


def _safe_args(args):
    out = {}
    for k, v in (args or {}).items():
        ks = str(k).lower()
        if any(x in ks for x in ("key", "token", "password", "secret")):
            out[k] = "***"
        else:
            out[k] = str(v)[:300]
    return out


def _audit(event, run_id, question, tool="", args=None, result=None,
           step=0, elapsed_ms=0):
    try:
        AUDIT_DIR.mkdir(parents=True, exist_ok=True)
        row = {"ts": __import__("time").strftime("%Y-%m-%dT%H:%M:%S"),
               "event": event, "run_id": run_id,
               "question": str(question)[:500], "tool": tool,
               "args": _safe_args(args), "step": int(step),
               "ok": (result or {}).get("ok") if isinstance(result, dict) else None,
               "error": str((result or {}).get("error") or "")[:200]
               if isinstance(result, dict) else "",
               "elapsed_ms": int(elapsed_ms or 0)}
        with AUDIT.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception:
        pass


def list_audit(limit=50):
    rows = []
    try:
        for ln in AUDIT.read_text(encoding="utf-8").splitlines()[-limit:]:
            try:
                rows.append(json.loads(ln))
            except Exception:
                pass
    except Exception:
        pass
    return rows[-limit:]


TASK_DIR = ROOT / "dgtf_memory" / "agent_tasks"


def _task_path(task_id):
    safe = "".join(c for c in str(task_id or "") if c.isalnum() or c in "-_")[:80]
    return TASK_DIR / (safe + ".json") if safe else None


def _task_load(task_id):
    p = _task_path(task_id)
    if p is None:
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _task_save(task_id, question, messages, obs, step, status,
               session_id="", answer=""):
    p = _task_path(task_id)
    if p is None:
        return
    try:
        TASK_DIR.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({
            "task_id": str(task_id), "question": question,
            "messages": messages[-40:], "obs": obs[-12:],
            "step": int(step), "status": status,
            "session_id": session_id, "answer": str(answer)[:4000],
            "updated": __import__("time").strftime("%Y-%m-%dT%H:%M:%S")},
            ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    except Exception:
        pass


def task_status(task_id):
    d = _task_load(task_id)
    if not d:
        return {"ok": False, "error": "task_not_found"}
    return {"ok": True, "task": d}


def resume_task(task_id, max_steps=6):
    d = _task_load(task_id)
    if not d or d.get("status") != "running":
        return {"ok": False, "adapter": "tool_loop",
                "error": "task_not_resumable",
                "status": d.get("status") if d else "missing"}
    return run(str(d.get("question") or ""), max_steps=max_steps,
               session_id=str(d.get("session_id") or ""),
               task_id=str(task_id))


TOOLS = {
    "web_search": "搜索全网，参数 {query}",
    "web_fetch": "抓取网页正文，参数 {url}",
    "project_memory": "检索跨项目记忆，参数 {query}",
    "proactive_scan": "主动巡检当前项目/发布/生态，参数 {}",
    "portfolio": "项目组合健康分，参数 {}",
    "release_status": "自发布状态，参数 {}",
    "self_release_history": "发布历史，参数 {}",
    "daily_brief": "生成/读取 SA 日报，参数 {}",
    "template_index": "模板复用索引，参数 {}",
    "release_policy_history": "自发布策略审计历史，参数 {}",
    "release_snapshots": "发布快照列表，参数 {}",
    "cooling_finalize": "冷静期固化（仅到期/合法门），参数 {gate}",
    "local_safe_task": "执行 Meta-DGTF 安全本地任务，参数 {command}（项目记忆/巡检/日报/发布历史/快照/模板/项目体检等）",
    "system_status": "App 健康/版本/余额/pending，参数 {}",
    "eval_status": "最近一次 agent 评测分数，参数 {}",
    "agent_sessions": "最近 Agent 会话记忆，参数 {}",
    "recall_episodes": "召回过往 agent 轨迹记忆，参数 {query,limit}",
    "goal_create": "创建长期目标，参数 {title,steps}",
    "goal_list": "列出目标，参数 {status}",
    "goal_update": "更新目标状态/步骤，参数 {id,status,step,note}",
    "goal_next": "取下一个 active 目标，参数 {}",
    "desktop_ocr": "截取活动窗口并 OCR（桌面视觉），参数 {}",
    "vision_describe": "图像理解/OCR 兜底，参数 {path,prompt}",
    "vision_ground": "图像文字 grounding 返回 bbox，参数 {path,text}",
    "vision_verify_bbox": "裁剪 bbox 区域并本地 VLM 验证目标，参数 {path,bbox,target}",
    "desktop_uia_read": "读取窗口 UIA 文本，参数 {window}",
    "desktop_uia_type": "向窗口发送键盘输入，参数 {text,window,dry_run}",
    "desktop_uia_click": "按控件名点击窗口按钮，参数 {name,window,dry_run}",
    "desktop_uia_close": "关闭自己打开的窗口，参数 {window,dry_run}",
    "desktop_uia_open": "打开应用并记录窗口所有权，参数 {command,window_hint}",
    "read_file": "读取仓库内文本文件，参数 {path,offset,max_lines}",
    "search_code": "搜索仓库代码，参数 {pattern,path,include,max}",
    "list_files": "列出仓库目录，参数 {path,max}",
    "repo_status": "仓库分支/最后提交，参数 {}",
    "browser_fetch": "浏览器渲染抓取页面，参数 {url,scroll}",
    "browser_click": "浏览器打开页面并点击文本，参数 {url,text}",
    "browser_type": "浏览器表单输入，参数 {url,selector,text}",
    "browser_sequence": "浏览器多步操作（type/click/wait/scroll/press/probe/back/forward/refresh/switch_tab；可选 profile_dir），参数 {url,steps,profile_dir}",
    "browser_probe": "点击前探测元素元数据，参数 {url,selector}",
    "browser_visual_gate": "视觉门控点击：截图+VLM验证通过才点击，参数 {url,selector,expectation}",
    "screenshot_ocr": "浏览器截图并 OCR（视觉→文字），参数 {url}",
    "browser_ocr_click": "截图 OCR 找文字并坐标点击，参数 {url,text}",
    "write_file": "沙箱写文件（仅 dgtf_memory/evals/work），参数 {path,content}",
    "append_file": "沙箱追加内容（仅 work），参数 {path,content}",
    "replace_in_file": "沙箱精确替换，参数 {path,old,new,count}",
    "replace_in_files": "跨多文件原子替换，参数 {paths,old,new}",
    "lock_status": "查看写锁状态，参数 {path}",
    "clean_lock": "清理写锁（force 可清活锁），参数 {path,force}",
    "read_function": "读取沙箱内函数源码，参数 {path,name}",
    "move_function": "把函数从 src 移到 dst 并 re-export，参数 {src,dst,name}",
    "run_tests": "在沙箱目录运行 pytest，参数 {path}",
}




def _safe_repo_path(path):
    try:
        p = (ROOT / str(path or "")).resolve()
        r = ROOT.resolve()
        if not str(p).startswith(str(r) + "\\") and p != r:
            return None
        low = str(p).lower()
        if any(x in low for x in (".env", ".access_token", "credentials",
                                  "id_rsa", "private_key", ".git")):
            return None
        return p
    except Exception:
        return None




def _resolve_repo_path(path):
    p = _safe_repo_path(path)
    if p and p.is_file():
        return p
    sp = str(path or "")
    if "/" not in sp and "\\\\" not in sp:
        for base in (ROOT / "dgtf_engine" / "sa",
                     ROOT / "dgtf_super_agent" / "src", ROOT / "dgtf_app",
                     ROOT / "scripts", ROOT / "dgtf_super_agent" / "tests"):
            c = base / sp
            if c.is_file() and _safe_repo_path(str(c.relative_to(ROOT))):
                return c
    return p




EPISODE_DIR = ROOT / "dgtf_memory" / "agent_episodes"


def _episode_save(question, obs, answer, session_id="", run_id=""):
    try:
        EPISODE_DIR.mkdir(parents=True, exist_ok=True)
        steps = []
        for x in (obs or [])[:20]:
            r = x.get("result") or {}
            steps.append({"tool": x.get("tool"),
                          "args": _safe_args(x.get("args")),
                          "ok": r.get("ok") if isinstance(r, dict) else None,
                          "error": str((r or {}).get("error") or "")[:120]
                          if isinstance(r, dict) else ""})
        row = {"ts": __import__("time").strftime("%Y-%m-%dT%H:%M:%S"),
               "run_id": run_id, "session_id": session_id,
               "question": str(question)[:600],
               "steps": steps,
               "answer": str(answer or "")[:2000]}
        fp = EPISODE_DIR / (__import__("time").strftime("%Y%m%d_%H%M%S_") +
                            str(abs(hash(str(question))) % 100000) + ".json")
        fp.write_text(json.dumps(row, ensure_ascii=False) + "\n",
                      encoding="utf-8")
        try:
            files = sorted(EPISODE_DIR.glob("*.json"))
            for old in files[:-300]:
                old.unlink(missing_ok=True)
        except Exception:
            pass
        return str(fp)
    except Exception:
        return ""


def recall_episodes(query, limit=3):
    q = str(query or "").lower()
    if not q:
        return []
    scored = []
    try:
        for fp in EPISODE_DIR.glob("*.json"):
            try:
                d = json.loads(fp.read_text(encoding="utf-8"))
            except Exception:
                continue
            hay = (str(d.get("question") or "") + " " +
                   str(d.get("answer") or "") + " " +
                   " ".join(str(x.get("tool") or "")
                            for x in (d.get("steps") or []))).lower()
            score = 0
            for tok in set(q.split()):
                if len(tok) >= 2 and tok in hay:
                    score += 1
            score += sum(1 for ch in set(q) if "\u4e00" <= ch <= "\u9fff"
                         and ch in hay) * 0.02
            if score > 0:
                scored.append((score, d))
    except Exception:
        pass
    scored.sort(key=lambda x: (-x[0], x[1].get("ts") or ""))
    return [{"score": round(s, 2), "question": d.get("question"),
             "steps": d.get("steps"), "answer": str(d.get("answer"))[:500],
             "ts": d.get("ts")} for s, d in scored[:limit]]


def _exec_recall_episodes(args):
    return {"ok": True,
            "episodes": recall_episodes(args.get("query") or "",
                                         int(args.get("limit") or 3))}


def _exec_read_file(args):
    p = _resolve_repo_path(args.get("path"))
    if p is None or not p.is_file():
        return {"ok": False, "error": "file_not_found_or_denied"}
    try:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        try:
            if p.is_file() and not _ledger_get(p):
                _ledger_set(p)
        except Exception:
            pass
        n = max(1, min(int(args.get("max_lines") or 200), 2500))
        off = max(0, int(args.get("offset") or 0))
        return {"ok": True, "path": str(p.relative_to(ROOT)),
                "offset": off, "lines": lines[off:off + n],
                "total_lines": len(lines)}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:200]}


def _exec_search_code(args):
    import fnmatch
    import os as _os
    import time as _t
    pat = str(args.get("pattern") or "")
    inc = str(args.get("include") or "*.py")
    if not pat:
        return {"ok": False, "error": "pattern_required"}
    _PRUNE = {".git", "cache", "node_modules", "__pycache__", ".venv",
              "venv", "dist", "build", ".idea", ".mypy_cache",
              ".pytest_cache", ".dsh", "archive", "artifacts",
              "dgtf_memory", "projects", "tmp", "work_backup"}
    _MAX_FILES = int(args.get("max_files") or 3000)
    _deadline = _t.time() + float(args.get("scan_timeout") or 8.0)
    out = []
    target = str(args.get("path") or "").strip()
    bases = []
    try:
        _tgt = target.replace("\\", "/").strip()
        if _tgt in ("", ".", "./", "*", "项目", "仓库"):
            p0 = None
        else:
            p0 = _safe_repo_path(target)
            if p0 is None or not p0.exists():
                return {"ok": False, "error": "path_denied_or_missing"}
        if p0 is not None:
            bases = [p0]
        else:
            bases = [ROOT / "dgtf_engine" / "sa",
                     ROOT / "dgtf_super_agent" / "src", ROOT / "dgtf_app",
                     ROOT / "scripts", ROOT / "dgtf_super_agent" / "tests"]
        seen = 0
        truncated = False
        for base in bases:
            if not base.is_dir():
                if base.is_file():
                    files = [base]
                else:
                    continue
            else:
                files = None
            if files is None:
                for dirpath, dirnames, filenames in _os.walk(str(base)):
                    dirnames[:] = [d for d in dirnames
                                   if d not in _PRUNE and not d.startswith(".")]
                    for fn in filenames:
                        if not fnmatch.fnmatch(fn, inc):
                            continue
                        fp = Path(dirpath) / fn
                        # 文件名直接命中：不用读内容，快且准。
                        if pat.lower() in fn.lower():
                            try:
                                out.append({"path": str(fp.relative_to(ROOT)),
                                            "line": 0,
                                            "text": "文件名匹配"})
                            except Exception:
                                pass
                            if len(out) >= int(args.get("max") or 30):
                                break
                            continue
                        try:
                            if fp.stat().st_size > 512 * 1024:
                                continue
                        except Exception:
                            continue
                        seen += 1
                        if seen > _MAX_FILES or _t.time() > _deadline:
                            truncated = True
                            break
                        try:
                            for i, ln in enumerate(
                                    fp.read_text(encoding="utf-8",
                                                 errors="replace").splitlines(), 1):
                                if pat.lower() in ln.lower():
                                    out.append({"path": str(fp.relative_to(ROOT)),
                                                "line": i,
                                                "text": ln.strip()[:300]})
                                    if len(out) >= int(args.get("max") or 30):
                                        break
                        except Exception:
                            pass
                        if len(out) >= int(args.get("max") or 30):
                            break
                    if truncated or len(out) >= int(args.get("max") or 30):
                        break
            else:
                for fp in files:
                    if not fnmatch.fnmatch(fp.name, inc):
                        continue
                    try:
                        for i, ln in enumerate(
                                fp.read_text(encoding="utf-8",
                                             errors="replace").splitlines(), 1):
                            if pat.lower() in ln.lower():
                                out.append({"path": str(fp.relative_to(ROOT)),
                                            "line": i,
                                            "text": ln.strip()[:300]})
                                if len(out) >= int(args.get("max") or 30):
                                    break
                    except Exception:
                        pass
            if truncated or len(out) >= int(args.get("max") or 30):
                break
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:200]}
    return {"ok": True, "matches": out, "count": len(out),
            "scanned": seen, "truncated": truncated}


def _exec_list_files(args):
    p = _safe_repo_path(args.get("path") or ".")
    if p is None or not p.is_dir():
        return {"ok": False, "error": "dir_not_found_or_denied"}
    out = []
    try:
        for x in sorted(p.iterdir())[:int(args.get("max") or 100)]:
            out.append({"name": x.name, "dir": x.is_dir()})
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:200]}
    return {"ok": True, "entries": out, "path": str(p.relative_to(ROOT))}


def _exec_repo_status(args):
    import subprocess
    try:
        b = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"],
                           cwd=str(ROOT), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=10)
        c = subprocess.run(["git", "log", "-1", "--oneline"], cwd=str(ROOT),
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=10)
        d = subprocess.run(["git", "status", "--porcelain"],
                           cwd=str(ROOT), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=15)
        _lines = [x for x in (d.stdout or "").splitlines() if x.strip()]
        return {"ok": True, "branch": (b.stdout or "").strip(),
                "last_commit": (c.stdout or "").strip(),
                "dirty_files": len(_lines),
                "dirty_sample": [x[:80] for x in _lines[:5]]}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:200]}


_TOOL_TIMEOUTS = {
    "search_code": 12, "list_files": 8, "read_file": 5, "write_file": 5,
    "append_file": 5, "read_function": 5, "move_function": 8,
    "replace_in_file": 8, "replace_in_files": 10, "repo_status": 15,
    "run_tests": 120, "web_search": 45, "browser_fetch": 60,
    "browser_sequence": 120, "browser_probe": 60, "vision_ground": 60,
    "vision_verify_bbox": 60, "vision_describe": 90,
    "desktop_ocr": 90, "system_status": 20,
}


def _exec_tool_timed(name, args):
    """工具级超时：任何工具卡住都返回 tool_timeout，不拖死整条链路。"""
    import threading as _th
    try:
        _to = float(_TOOL_TIMEOUTS.get(str(name), 30))
    except Exception:
        _to = 30.0
    box = {}
    def _run_tool():
        try:
            box["r"] = _exec_tool(name, args)
        except Exception as exc:  # noqa: BLE001
            box["r"] = {"ok": False,
                        "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
    th = _th.Thread(target=_run_tool, daemon=True)
    th.start()
    th.join(_to)
    if th.is_alive():
        return {"ok": False, "error": "tool_timeout", "tool": str(name),
                "timeout_s": _to}
    return box.get("r") or {"ok": False, "error": "tool_no_result"}


def _exec_tool(name, args):
    args = args or {}
    try:
        if name == "web_search":
            from dgtf_engine.sa import web_research as wr
            return wr.web_search(str(args.get("query") or ""), limit=4)
        if name == "web_fetch":
            from dgtf_engine.sa import web_research as wr
            return wr.fetch_page(str(args.get("url") or ""), max_chars=4000)
        if name == "project_memory":
            from dgtf_engine.sa import project_memory as pm
            return pm.query_projects(ROOT, str(args.get("query") or ""))
        if name == "proactive_scan":
            from dgtf_engine.sa import project_memory as pm
            return pm.proactive_scan(ROOT)
        if name == "portfolio":
            from dgtf_engine.sa import project_memory as pm
            return pm.portfolio(ROOT)
        if name == "release_status":
            d = ROOT / "dgtf_memory" / "autonomy"
            return {"state": json.loads((d / "self_release_state.json").read_text(
                encoding="utf-8")), "request": (
                    json.loads((d / "self_release_request.json").read_text(
                        encoding="utf-8"))
                    if (d / "self_release_request.json").is_file() else None)}
        if name == "self_release_history":
            from dgtf_engine.sa import chat_orchestrator as co
            return co._self_release_history_task("发布历史")
        if name == "daily_brief":
            from dgtf_engine.sa import chat_orchestrator as co
            return co._sa_daily_brief_task("SA 日报")
        if name == "template_index":
            from dgtf_engine.sa import project_memory as pm
            return pm.template_index(ROOT)
        if name == "release_policy_history":
            from dgtf_engine.sa import chat_orchestrator as co
            return co._self_release_policy_history_task("发布策略历史")
        if name == "release_snapshots":
            from dgtf_engine.sa import chat_orchestrator as co
            return co._self_release_snapshots_task("发布快照")
        if name == "cooling_finalize":
            from dgtf_engine.sa import chat_orchestrator as co
            return co._autonomy_finalize_cooling_task(
                "冷静期固化 " + str(args.get("gate") or ""))
        if name == "system_status":
            import urllib.request as _ur, ssl as _ssl
            t = ""
            try:
                t = (ROOT / "dgtf_memory" / ".access_token").read_text(
                    encoding="utf-8").strip()
            except Exception:
                pass
            ctx = _ssl._create_unverified_context()
            h = json.loads(_ur.urlopen(
                "https://127.0.0.1:8765/api/health?full=1&t=" + t,
                context=ctx, timeout=15).read())
            a = json.loads(_ur.urlopen(
                "https://127.0.0.1:8765/api/sa/autonomy/status?t=" + t,
                context=ctx, timeout=20).read())
            return {"ok": True, "app": h.get("app"),
                    "warnings": h.get("warnings"),
                    "balance": h.get("balance_guard"),
                    "pending": a.get("pending_proposals")}
        if name == "eval_status":
            fs = sorted((ROOT / "docs" / "reports").glob(
                "agent_eval_loop_*.json"))
            if not fs:
                return {"ok": False, "error": "no_eval"}
            d = json.loads(fs[-1].read_text(encoding="utf-8"))
            return {"ok": True, "file": fs[-1].name,
                    "score": d.get("score"), "pass": d.get("pass"),
                    "total": d.get("total"), "categories": d.get("categories")}
        if name == "agent_sessions":
            rows = []
            for f in sorted(SESSION_DIR.glob("*.json"), reverse=True)[:10] if SESSION_DIR.is_dir() else []:
                try:
                    d = json.loads(f.read_text(encoding="utf-8"))
                    rows.append({"session": d.get("session"),
                                 "turns": len(d.get("turns") or []),
                                 "last": (d.get("turns") or [{}])[-1].get("q")})
                except Exception:
                    pass
            return {"ok": True, "sessions": rows}
        if name == "browser_ocr_click":
            from dgtf_engine.sa import web_research as _wr
            return _wr.browser_ocr_click(str(args.get("url") or ""),
                                         str(args.get("text") or ""))
        if name == "screenshot_ocr":
            from dgtf_engine.sa import web_research as _wr
            return _wr.browser_screenshot_ocr(str(args.get("url") or ""))
        if name == "browser_sequence":
            from dgtf_engine.sa import web_research as _wr
            return _wr.browser_sequence(str(args.get("url") or ""),
                                        args.get("steps") or [],
                                        profile_dir=str(args.get("profile_dir") or ""))
        if name == "browser_visual_gate":
            from dgtf_engine.sa import web_research as _wr
            return _wr.browser_visual_gate(
                str(args.get("url") or ""), str(args.get("selector") or ""),
                str(args.get("expectation") or ""))
        if name == "browser_probe":
            from dgtf_engine.sa import web_research as _wr
            return _wr.browser_probe(str(args.get("url") or ""),
                                     str(args.get("selector") or ""),
                                     screenshot=bool(args.get("screenshot")))
        if name == "browser_type":
            from dgtf_engine.sa import web_research as _wr
            return _wr.browser_type(str(args.get("url") or ""),
                                    str(args.get("selector") or ""),
                                    str(args.get("text") or ""))
        if name == "browser_click":
            from dgtf_engine.sa import web_research as _wr
            return _wr.browser_click(str(args.get("url") or ""),
                                     str(args.get("text") or ""),
                                     max_chars=6000)
        if name == "desktop_uia_read":
            from dgtf_engine.sa import desktop_uia as _du
            return _du.uia_read(str(args.get("window") or ""))
        if name == "desktop_uia_type":
            from dgtf_engine.sa import desktop_uia as _du
            return _du.uia_type(str(args.get("text") or ""),
                                str(args.get("window") or ""),
                                bool(args.get("dry_run", True)))
        if name == "desktop_uia_click":
            from dgtf_engine.sa import desktop_uia as _du
            return _du.uia_click(str(args.get("name") or ""),
                                 str(args.get("window") or ""),
                                 bool(args.get("dry_run", True)))
        if name == "desktop_uia_open":
            from dgtf_engine.sa import desktop_uia as _du
            return _du.uia_open_app(str(args.get("command") or ""),
                                    str(args.get("window_hint") or ""))
        if name == "desktop_uia_close":
            from dgtf_engine.sa import desktop_uia as _du
            return _du.uia_close(str(args.get("window") or ""),
                                 bool(args.get("dry_run", True)))
        if name == "vision_describe":
            from dgtf_engine.sa import vision as _vi
            return _vi.describe_image(str(args.get("path") or ""),
                                      str(args.get("prompt") or "描述图片"))
        if name == "vision_verify_bbox":
            from dgtf_engine.sa import vision as _vision
            return _vision.verify_bbox(str(args.get("path") or ""),
                                       args.get("bbox"),
                                       str(args.get("target") or ""))
        if name == "vision_ground":
            from dgtf_engine.sa import vision as _vi
            return _vi.ground_image(str(args.get("path") or ""),
                                    str(args.get("text") or ""))
        if name == "desktop_ocr":
            from dgtf_engine.sa import computer_use as _cu
            return _cu.desktop_ocr()
        if name == "goal_create":
            from dgtf_engine.sa import agent_goals as _ag
            return _ag.create_goal(args.get("title") or "",
                                   args.get("steps") or [])
        if name == "goal_list":
            from dgtf_engine.sa import agent_goals as _ag
            return _ag.list_goals(str(args.get("status") or ""))
        if name == "goal_update":
            from dgtf_engine.sa import agent_goals as _ag
            return _ag.update_goal(args.get("id") or "",
                                   str(args.get("status") or ""),
                                   args.get("step"), str(args.get("note") or ""))
        if name == "goal_next":
            from dgtf_engine.sa import agent_goals as _ag
            return _ag.next_goal()
        if name == "recall_episodes":
            return _exec_recall_episodes(args)
        if name == "read_function":
            return _exec_read_function(args)
        if name == "move_function":
            return _exec_move_function(args)
        if name == "replace_in_file":
            return _exec_replace_in_file(args)
        if name == "replace_in_files":
            return _exec_replace_in_files(args)
        if name == "append_file":
            return _exec_append_file(args)
        if name == "write_file":
            return _exec_write_file(args)
        if name == "lock_status":
            return _exec_lock_status(args)
        if name == "clean_lock":
            return _exec_lock_clean(args)
        if name == "run_tests":
            return _exec_run_tests(args)
        if name == "browser_fetch":
            from dgtf_engine.sa import web_research as _wr
            return _wr.browser_deep_fetch(str(args.get("url") or ""),
                                          scroll_steps=int(args.get("scroll") or 2),
                                          max_chars=6000)
        if name == "read_file":
            return _exec_read_file(args)
        if name == "search_code":
            return _exec_search_code(args)
        if name == "list_files":
            return _exec_list_files(args)
        if name == "repo_status":
            return _exec_repo_status(args)
        if name == "local_safe_task":
            import re as _re
            from dgtf_engine.sa import chat_orchestrator as co
            cmd = str(args.get("command") or "")
            allow = ("项目记忆", "主动巡检", "组合健康", "组合趋势",
                     "SA 日报", "发布历史", "发布快照", "快照差异",
                     "回滚演练", "自发布状态", "发布策略", "发布策略历史",
                     "模板复用", "项目体检", "一键三件事", "日报推送",
                     "趋势修复", "高风险沙箱", "高风险复核", "冷静期扫描",
                     "冷静期固化")
            if not any(cmd.startswith(x) for x in allow):
                return {"ok": False, "error": "unsafe_local_task_denied"}
            return co.try_local_task(cmd)
        return {"ok": False, "error": "unknown_tool"}
    except Exception as exc:
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__,
                                                  str(exc)[:200])}


def _llm(messages):
    key = _key()
    if not key:
        return None
    body = json.dumps({"model": _engine_model(), "messages": messages,
                       "temperature": 0.2,
                       "response_format": {"type": "json_object"},
                       "max_tokens": 1200}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions", data=body,
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + key,
                 "User-Agent": "dgtf-agent-loop"})
    ctx = ssl._create_unverified_context()
    last = None
    for _attempt in range(2):
        try:
            with _op().open(req, timeout=25) as r:
                d = json.loads(r.read().decode("utf-8", "replace"))
            return str(((d.get("choices") or [{}])[0].get("message") or {})
                       .get("content") or "")
        except Exception as exc:
            last = exc
            if _attempt == 0:
                __import__("time").sleep(1.0)
    return {"_error": "%s: %s" % (type(last).__name__, str(last)[:200])}






def _engine_model() -> str:
    """模型名沿用 Meta-DGTF 引擎参数（api.default_model）。"""
    try:
        from dgtf_engine.sa.params import llm_model
        return llm_model()
    except Exception:
        return "deepseek-flash"


def _extract_short_llm(question, answer):
    key = _key()
    if not key:
        return ""
    prompt = ("Extract only the shortest factual answer (person/date/number/place) "
              "from the answer. Output only the answer, no explanation.\n"
              "Question: " + str(question)[:300] + "\nAnswer: " + str(answer)[:1000])
    body = json.dumps({"model": _engine_model(),
                       "messages": [{"role": "user", "content": prompt}],
                       "temperature": 0, "max_tokens": 40}).encode()
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions", data=body,
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + key,
                 "User-Agent": "dgtf-short-extract"})
    try:
        with _op().open(req, timeout=30) as r:
            d = json.loads(r.read().decode("utf-8", "replace"))
        return str(((d.get("choices") or [{}])[0].get("message") or {})
                   .get("content") or "").strip().strip('"')[:200]
    except Exception:
        return ""






READ_ONLY_TOOLS = {
    "web_search", "web_fetch", "browser_fetch", "project_memory",
    "proactive_scan", "portfolio", "release_status", "self_release_history",
    "daily_brief", "template_index", "release_policy_history",
    "release_snapshots", "system_status", "eval_status", "agent_sessions",
    "read_file", "search_code", "list_files", "repo_status",
    "recall_episodes", "goal_list", "goal_next", "desktop_ocr",
    "vision_describe", "vision_ground", "vision_verify_bbox", "desktop_uia_read",
    "browser_click", "browser_type", "browser_sequence", "browser_probe", "screenshot_ocr",
    "browser_ocr_click",
}
PRIVILEGED_TOOLS = {
    "self_release_request", "self_release_execute", "self_release_rollback",
    "cooling_finalize", "local_safe_task",
}
WRITE_TOOLS = {"write_file", "append_file", "replace_in_file",
               "replace_in_files", "clean_lock",
               "move_function", "run_tests", "goal_create", "goal_update",
               "desktop_uia_type", "desktop_uia_click", "desktop_uia_close",
               "desktop_uia_open"}


def tool_catalog():
    out = []
    for name, desc in TOOLS.items():
        if name in PRIVILEGED_TOOLS:
            safety = "privileged"
        elif name in READ_ONLY_TOOLS:
            safety = "read_only"
        elif name in WRITE_TOOLS:
            safety = "write_sandboxed"
        else:
            safety = "write_limited"
        out.append({"name": name, "description": desc, "safety": safety})
    return out




WORK_ROOT = ROOT / "dgtf_memory" / "evals" / "work"


def _safe_work_path(path, must_exist=False):
    try:
        WORK_ROOT.mkdir(parents=True, exist_ok=True)
        sp = str(path or "").replace("\\", "/")
        prefix = "dgtf_memory/evals/work/"
        if sp.startswith(prefix):
            sp = sp[len(prefix):]
        p = (WORK_ROOT / sp).resolve()
        root = WORK_ROOT.resolve()
        if not str(p).startswith(str(root) + "\\") and p != root:
            return None
        _name = p.name.lower()
        if (_name.startswith(".env") or "secret" in _name or
                _name.endswith((".key", ".pem", ".pfx")) or
                _name in (".access_token", "token", "credentials")):
            return None
        if must_exist and not p.exists():
            return None
        return p
    except Exception:
        return None








def _func_span(path, name):
    import ast
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    tree = ast.parse(text)
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and \
                node.name == name:
            return lines, node.lineno - 1, node.end_lineno, text
    return None


def _exec_read_function(args):
    p = _safe_work_path(args.get("path"))
    name = str(args.get("name") or "").strip()
    if p is None or not p.is_file() or not name:
        return {"ok": False, "error": "file_or_name_invalid"}
    try:
        got = _func_span(p, name)
        if not got:
            return {"ok": False, "error": "function_not_found"}
        lines, st, en, _ = got
        return {"ok": True, "name": name, "start_line": st + 1,
                "end_line": en, "source": "\n".join(lines[st:en])}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:200]}


def _exec_move_function(args):
    src = _safe_work_path(args.get("src"))
    dst = _safe_work_path(args.get("dst"))
    name = str(args.get("name") or "").strip()
    if src is None or dst is None or not src.is_file() or \
            not dst.is_file() or not name:
        return {"ok": False, "error": "src_dst_name_invalid"}
    try:
        got = _func_span(src, name)
        if not got:
            return {"ok": False, "error": "function_not_found"}
        lines, st, en, _ = got
        block = "\n".join(lines[st:en]).rstrip() + "\n"
        new_src = lines[:st] + lines[en:]
        dst_text = dst.read_text(encoding="utf-8", errors="replace")
        if ("def %s(" % name) in dst_text:
            return {"ok": False, "error": "already_in_dst"}
        dst.write_text(dst_text.rstrip() + "\n\n\n" + block,
                       encoding="utf-8")
        if src.parent == dst.parent:
            imp = "\nfrom .%s import %s\n" % (dst.stem, name)
        else:
            imp = "\nfrom %s import %s\n" % (dst.stem, name)
        if ("from .%s import %s" % (dst.stem, name)) not in "\n".join(new_src):
            new_src.append(imp)
        src.write_text("\n".join(new_src), encoding="utf-8")
        return {"ok": True, "name": name, "src": str(src.relative_to(WORK_ROOT)),
                "dst": str(dst.relative_to(WORK_ROOT)),
                "start_line": st + 1, "end_line": en}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:200]}




def _exec_replace_in_files(args):
    raw = args.get("paths")
    if isinstance(raw, str):
        raw = [x.strip() for x in raw.replace("\n", ",").split(",")]
    if not isinstance(raw, list) or not raw:
        return {"ok": False, "error": "paths_required"}
    old = str(args.get("old") or "")
    new = str(args.get("new") or "")
    if not old or len(old) > 20000 or len(new) > 20000:
        return {"ok": False, "error": "old_new_invalid"}
    files = []
    for item in raw[:100]:
        p = _safe_work_path(item)
        if p is None:
            return {"ok": False, "error": "path_denied",
                    "path": str(item)[:200]}
        if p.is_file():
            files.append(p)
        elif p.is_dir():
            files.extend(sorted(p.rglob("*.py"))[:200])
        else:
            return {"ok": False, "error": "path_missing",
                    "path": str(item)[:200]}
    files = sorted(set(files))
    if not files:
        return {"ok": False, "error": "no_files"}
    # validate all before touching anything
    plans = []
    for p in files:
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:160]), "path": str(p)}
        plans.append((p, text.count(old)))
    total = sum(c for _, c in plans)
    if total <= 0:
        return {"ok": False, "error": "old_not_found"}
    changed = []
    for p, cnt in plans:
        if cnt:
            text = p.read_text(encoding="utf-8", errors="replace")
            p.write_text(text.replace(old, new), encoding="utf-8")
            changed.append({"path": str(p.relative_to(WORK_ROOT)),
                            "replaced": cnt})
    return {"ok": True, "files": len(changed), "replaced": total,
            "details": changed[:100]}


def _exec_replace_in_file(args):
    p = _safe_work_path(args.get("path"))
    if p is None or not p.is_file():
        return {"ok": False, "error": "path_denied"}
    old = str(args.get("old") or "")
    new = str(args.get("new") or "")
    if not old or len(old) > 20000 or len(new) > 20000:
        return {"ok": False, "error": "old_new_invalid"}
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
        occ = text.count(old)
        if occ <= 0:
            return {"ok": False, "error": "old_not_found"}
        cnt = int(args.get("count") or 1)
        if cnt <= 0 or cnt > occ:
            cnt = occ
        p.write_text(text.replace(old, new, cnt), encoding="utf-8")
        return {"ok": True, "occurrences": occ, "replaced": cnt,
                "path": str(p.relative_to(WORK_ROOT))}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:200]}


def _exec_append_file(args):
    p = _safe_work_path(args.get("path"))
    # ★ 2026-12-03：模型常把工作区文件猜成 work/xxx；找不到时回退同名文件，
    #   避免“文件明明在、却被路径拒绝”的假失败。
    if p is None or not p.is_file():
        _raw = str(args.get("path") or "").replace("\\", "/").strip()
        _base = _raw.rsplit("/", 1)[-1]
        if _base:
            _alt = _safe_work_path(_base)
            if _alt is not None and _alt.is_file():
                p = _alt
    if p is None or not p.is_file():
        return {"ok": False, "error": "path_denied"}
    content = str(args.get("content") or "")
    if not content or len(content) > 50000:
        return {"ok": False, "error": "content_invalid"}
    try:
        with p.open("a", encoding="utf-8") as f:
            f.write(content)
        _ledger_set(p)
        return {"ok": True, "path": str(p.relative_to(WORK_ROOT)),
                "bytes": len(content.encode("utf-8"))}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:200]}


WRITE_LEDGER = ROOT / "dgtf_memory" / "agent_write_ledger.json"


def _file_sha256(p):
    import hashlib
    try:
        return hashlib.sha256(Path(p).read_bytes()).hexdigest()
    except Exception:
        return ""


def _ledger_get(p):
    import json as _json
    try:
        d = _json.loads(WRITE_LEDGER.read_text(encoding="utf-8"))
    except Exception:
        d = {}
    try:
        rel = str(Path(p).resolve().relative_to(ROOT.resolve()))
    except Exception:
        rel = str(Path(p).resolve())
    return str((d or {}).get(rel) or "")


def _ledger_set(p):
    import json as _json
    try:
        WRITE_LEDGER.parent.mkdir(parents=True, exist_ok=True)
        try:
            d = _json.loads(WRITE_LEDGER.read_text(encoding="utf-8"))
        except Exception:
            d = {}
        try:
            rel = str(Path(p).resolve().relative_to(ROOT.resolve()))
        except Exception:
            rel = str(Path(p).resolve())
        d[rel] = _file_sha256(p)
        WRITE_LEDGER.write_text(_json.dumps(d, ensure_ascii=False, indent=1),
                                encoding="utf-8")
    except Exception:
        pass


def _proc_create_time(pid):
    try:
        import psutil
        return float(psutil.Process(int(pid)).create_time())
    except Exception:
        return None


def _pid_alive(pid):
    try:
        pid = int(pid)
    except Exception:
        return None
    if pid <= 0:
        return None
    try:
        import psutil
        return bool(psutil.pid_exists(pid))
    except Exception:
        pass
    try:
        import os as _os
        if _os.name == "nt":
            import ctypes
            h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
            if not h:
                return False
            code = ctypes.c_ulong()
            ctypes.windll.kernel32.GetExitCodeProcess(
                h, ctypes.byref(code))
            ctypes.windll.kernel32.CloseHandle(h)
            return code.value == 259
        _os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False
    except Exception:
        return None


def _exec_write_file(args):
    import time as _t
    try:
        retries = int(args.get("lock_retry") or 0)
    except Exception:
        retries = 0
    retries = max(0, min(retries, 50))
    try:
        base_wait = float(args.get("lock_retry_wait_s") or 0.05)
    except Exception:
        base_wait = 0.05
    attempt = 0
    while True:
        r = _exec_write_file_once(args)
        if (r or {}).get("error") != "write_locked" or attempt >= retries:
            return r
        attempt += 1
        wait = min(2.0, base_wait * (2 ** min(attempt - 1, 6)))
        try:
            import random as _rnd
            wait = wait * (0.5 + _rnd.random())
        except Exception:
            pass
        try:
            _t.sleep(wait)
        except Exception:
            pass


def _exec_lock_status(args):
    p = _safe_work_path(args.get("path"))
    if p is None:
        return {"ok": False, "error": "path_denied"}
    lock = p.with_name(p.name + ".agent.lock")
    if not lock.is_file():
        return {"ok": True, "exists": False, "lock": str(lock)}
    import time as _t
    try:
        age = _t.time() - lock.stat().st_mtime
    except Exception:
        age = 0
    pid = 0
    ctime = None
    try:
        parts = lock.read_text(encoding="utf-8", errors="ignore").split()
        pid = int(parts[0]) if parts else 0
        if len(parts) > 1 and parts[1]:
            ctime = float(parts[1])
    except Exception:
        pass
    alive = _pid_alive(pid) if pid else None
    return {"ok": True, "exists": True, "lock": str(lock),
            "age_s": round(age, 1), "owner_pid": pid,
            "owner_create_time": ctime, "owner_alive": alive}


def _exec_lock_clean(args):
    p = _safe_work_path(args.get("path"))
    if p is None:
        return {"ok": False, "error": "path_denied"}
    lock = p.with_name(p.name + ".agent.lock")
    if not lock.is_file():
        return {"ok": True, "exists": False, "cleaned": False}
    info = _exec_lock_status({"path": args.get("path")})
    if (not bool(args.get("force")) and
            info.get("owner_alive") is True):
        return {"ok": False, "error": "owner_alive",
                "owner_pid": info.get("owner_pid")}
    try:
        lock.unlink()
        return {"ok": True, "exists": True, "cleaned": True,
                "owner_pid": info.get("owner_pid")}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:200]}


LOCK_AUDIT_FILE = ROOT / "dgtf_memory" / "autonomy" / "lock_api_audit.jsonl"
LOCK_AUDIT_CP = ROOT / "dgtf_memory" / "autonomy" / "lock_api_audit_checkpoint.json"


def _lock_audit_paths(path=None, cp_path=None):
    p = Path(path) if path else LOCK_AUDIT_FILE
    c = Path(cp_path) if cp_path else p.with_name(p.name + ".checkpoint.json")
    return p, c


def lock_audit_append(rec, path=None, cp_path=None):
    import hashlib as _hl
    import json as _json
    p, c = _lock_audit_paths(path, cp_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    prev = ""
    try:
        lines = p.read_text(encoding="utf-8").splitlines()
        if lines:
            prev = str((_json.loads(lines[-1]) or {}).get("hash") or "")
    except Exception:
        prev = ""
    row = dict(rec or {})
    row["prev"] = prev
    canon = _json.dumps(row, ensure_ascii=False, sort_keys=True,
                        separators=(",", ":"))
    row["hash"] = _hl.sha256(canon.encode("utf-8")).hexdigest()
    with p.open("a", encoding="utf-8") as f:
        f.write(_json.dumps(row, ensure_ascii=False) + "\n")
    try:
        _count = 0
        for _ln in p.read_text(encoding="utf-8").splitlines():
            try:
                if (_json.loads(_ln) or {}).get("hash"):
                    _count += 1
            except Exception:
                pass
        c.write_text(_json.dumps({"count": _count,
                                  "last_hash": row["hash"]},
                                 ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass
    return row


def lock_audit_verify(path=None, cp_path=None):
    import hashlib as _hl
    import json as _json
    p, c = _lock_audit_paths(path, cp_path)
    broken = []
    prev = ""
    checked = 0
    legacy = 0
    try:
        lines = p.read_text(encoding="utf-8").splitlines()
    except Exception:
        lines = []
    for i, line in enumerate(lines, 1):
        try:
            row = _json.loads(line)
        except Exception:
            broken.append({"line": i, "error": "json"})
            continue
        h = str(row.pop("hash", "") or "")
        pr = str(row.get("prev", "") or "")
        if not h and not pr:
            legacy += 1
            continue
        canon = _json.dumps(row, ensure_ascii=False, sort_keys=True,
                            separators=(",", ":"))
        row.pop("prev", None)
        calc = _hl.sha256(canon.encode("utf-8")).hexdigest()
        if pr != prev:
            broken.append({"line": i, "error": "prev_mismatch"})
        elif h != calc:
            broken.append({"line": i, "error": "hash_mismatch"})
        prev = h
        checked += 1
    try:
        cp = _json.loads(c.read_text(encoding="utf-8"))
    except Exception:
        cp = None
    if cp:
        try:
            cp_count = int(cp.get("count") or 0)
        except Exception:
            cp_count = 0
        if checked < cp_count:
            broken.append({"error": "truncated", "expected": cp_count,
                           "actual": checked})
        elif checked == cp_count and prev != str(cp.get("last_hash") or ""):
            broken.append({"error": "last_hash_mismatch"})
    return {"ok": not broken, "checked": checked, "legacy": legacy,
            "broken": broken}


def _exec_write_file_once(args):
    p = _safe_work_path(args.get("path"))
    if p is None:
        return {"ok": False, "error": "path_denied"}
    content = str(args.get("content") or "")
    if len(content) > 50000:
        return {"ok": False, "error": "content_too_large"}
    force = bool(args.get("force"))
    import os as _os
    import time as _time
    try:
        lock_timeout_s = float(args.get("lock_timeout_s") or 600)
    except Exception:
        lock_timeout_s = 600.0
    lock = p.with_name(p.name + ".agent.lock")
    created = False
    recovered = False
    owner_dead = False

    def _take_lock():
        _fd = _os.open(str(lock), _os.O_CREAT | _os.O_EXCL | _os.O_WRONLY)
        _os.write(_fd, ("%d %s %.3f" % (_os.getpid(),
                                           str(_proc_create_time(_os.getpid()) or ""),
                                           _time.time())).encode())
        _os.close(_fd)

    try:
        _take_lock()
        created = True
    except FileExistsError:
        try:
            _age = _time.time() - lock.stat().st_mtime
        except Exception:
            _age = 0
        _opid = 0
        _octime = None
        try:
            _parts = lock.read_text(encoding="utf-8",
                                    errors="ignore").split()
            _opid = int(_parts[0]) if _parts else 0
            if len(_parts) > 1 and _parts[1]:
                _octime = float(_parts[1])
        except Exception:
            _opid = 0
        if _opid and _opid == _os.getpid():
            return {"ok": False, "error": "write_locked",
                    "lock": str(lock), "age_s": round(_age, 1),
                    "timeout_s": lock_timeout_s, "owner_pid": _opid,
                    "owner_alive": True, "same_process": True}
        _alive = None
        if _opid:
            _alive = _pid_alive(_opid)
        _reclaim = False
        _reused = False
        if _opid and _alive is False:
            _reclaim = True
            owner_dead = True
        elif _opid and _alive is True and _octime:
            _actual = _proc_create_time(_opid)
            if _actual is not None and abs(_actual - _octime) > 1.0:
                _reclaim = True
                _reused = True
        elif _age > lock_timeout_s and _alive is not True:
            _reclaim = True
        if _reclaim:
            try:
                lock.unlink()
            except Exception:
                pass
            try:
                _take_lock()
                created = True
                recovered = True
            except Exception:
                return {"ok": False, "error": "write_locked",
                        "lock": str(lock)}
        else:
            return {"ok": False, "error": "write_locked",
                    "lock": str(lock), "age_s": round(_age, 1),
                    "timeout_s": lock_timeout_s, "owner_pid": _opid,
                    "owner_alive": _alive, "owner_reused": _reused}
    except Exception:
        pass
    try:
        if p.is_file() and not force:
            _prev = _ledger_get(p)
            if _prev and _prev != _file_sha256(p):
                return {"ok": False, "error": "external_change_detected",
                        "hint": "file changed outside the agent; "
                                "pass force=true to overwrite"}
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        _ledger_set(p)
        try:
            rel = str(p.relative_to(ROOT))
        except Exception:
            rel = str(p)
        return {"ok": True, "path": rel,
                "bytes": len(content.encode("utf-8")),
                "stale_lock_recovered": recovered,
                "owner_dead_recovered": owner_dead}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:200]}
    finally:
        if created:
            try:
                lock.unlink()
            except Exception:
                pass


def _exec_run_tests(args):
    import subprocess
    import sys
    p = _safe_work_path(args.get("path"), must_exist=True)
    if p is None:
        return {"ok": False, "error": "path_denied"}
    try:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q",
                            str(p)], cwd=str(ROOT), capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           timeout=90)
        return {"ok": r.returncode == 0, "returncode": r.returncode,
                "stdout": (r.stdout or "")[-3000:],
                "stderr": (r.stderr or "")[-1000:]}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:200]}


def _code_fastpath(question):
    q = str(question or "").strip()
    try:
        m = re.match(r"(?:OCR点击|ocr\s*click)\s+(https?://\S+)\s+(.+)$", q, re.I)
        if m:
            from dgtf_engine.sa import web_research as _wr
            r = _wr.browser_ocr_click(m.group(1), m.group(2).strip())
            return {"ok": bool(r.get("ok")), "adapter": "tool_loop_fastpath",
                    "answer": ("OCR点击：" + m.group(1) + "\n点击：" +
                               str(r.get("clicked")) + "\n标题：" +
                               str(r.get("title")) + "\n" +
                               str(r.get("text") or r.get("error") or "")[:2500]),
                    "steps": [{"tool": "browser_ocr_click",
                               "args": {"url": m.group(1),
                                        "text": m.group(2).strip()},
                               "result": r}],
                    "step_count": 1}
        m = re.match(r"(?:浏览器截图OCR|screenshot\s*ocr)\s+(https?://\S+)$", q, re.I)
        if m:
            from dgtf_engine.sa import web_research as _wr
            r = _wr.browser_screenshot_ocr(m.group(1))
            return {"ok": bool(r.get("ok")), "adapter": "tool_loop_fastpath",
                    "answer": ("截图OCR：" + m.group(1) + "\n标题：" +
                               str(r.get("title") or "") + "\n" +
                               str(r.get("text") or r.get("error") or "")[:3000]),
                    "steps": [{"tool": "screenshot_ocr",
                               "args": {"url": m.group(1)}, "result": r}],
                    "step_count": 1}
        m = re.match(r"浏览器多步\s+(https?://\S+)\s+(\[.*\])$", q, re.S)
        if m:
            import json as _json_seq
            try:
                _steps = _json_seq.loads(m.group(2))
            except Exception:
                return None
            from dgtf_engine.sa import web_research as _wr
            r = _wr.browser_sequence(m.group(1), _steps)
            return {"ok": bool(r.get("ok")), "adapter": "tool_loop_fastpath",
                    "answer": ("浏览器多步：" + m.group(1) + "\n"
                               "done：" + str(r.get("done")) + "\n"
                               "title：" + str(r.get("title")) + "\n" +
                               str(r.get("text") or r.get("error") or "")[:3000]),
                    "steps": [{"tool": "browser_sequence",
                               "args": {"url": m.group(1), "steps": _steps},
                               "result": r}],
                    "step_count": 1}
        m = re.match(r"浏览器填写\s+(https?://\S+)\s+(\S+)\s+内容[:：]\s*(.+)$", q)
        if m:
            from dgtf_engine.sa import web_research as _wr
            r = _wr.browser_type(m.group(1), m.group(2), m.group(3))
            return {"ok": bool(r.get("ok")), "adapter": "tool_loop_fastpath",
                    "answer": ("浏览器填写：" + m.group(1) + "\n"
                               "selector：" + m.group(2) + "\n"
                               "value：" + str(r.get("value") or "") + "\n"
                               + str(r.get("error") or "")),
                    "steps": [{"tool": "browser_type",
                               "args": {"url": m.group(1),
                                        "selector": m.group(2),
                                        "text": m.group(3)},
                               "result": r}],
                    "step_count": 1}
        m = re.match(r"浏览器点击\s+(https?://\S+)\s+中的\s+(.+)$", q)
        if m:
            from dgtf_engine.sa import web_research as _wr
            r = _wr.browser_click(m.group(1), m.group(2).strip(),
                                  max_chars=6000)
            return {"ok": bool(r.get("ok")), "adapter": "tool_loop_fastpath",
                    "answer": ("浏览器点击：" + m.group(1) + "\n标题：" +
                               str(r.get("title") or "") + "\nURL：" +
                               str(r.get("url") or "") + "\n" +
                               str(r.get("text") or r.get("error") or "")[:3000]),
                    "steps": [{"tool": "browser_click",
                               "args": {"url": m.group(1),
                                        "text": m.group(2).strip()},
                               "result": r}],
                    "step_count": 1}
        m = re.match(r"(?:浏览器抓取|browser\s*fetch)[：:\s]+(https?://\S+)", q, re.I)
        if m:
            from dgtf_engine.sa import web_research as _wr
            r = _wr.browser_deep_fetch(m.group(1), scroll_steps=2,
                                       max_chars=6000)
            return {"ok": bool(r.get("ok")), "adapter": "tool_loop_fastpath",
                    "answer": ("浏览器抓取：" + m.group(1) + "\n" +
                               str(r.get("text") or r.get("error") or "")[:3000]),
                    "steps": [{"tool": "browser_fetch",
                               "args": {"url": m.group(1)}, "result": r}],
                    "step_count": 1}
        m = re.match(r"读取\s+(\S+?)\s+中的\s+(.+)$", q)
        if m:
            path, token = m.group(1), m.group(2).strip()
            r = _exec_read_file({"path": path, "max_lines": 800})
            if not r.get("ok"):
                return None
            words = [w for w in re.split(r"\s+", token) if w]
            lines = r.get("lines") or []
            if "TOOLS" in token:
                hit = [i for i, ln in enumerate(lines)
                       if ln.strip().startswith("TOOLS")]
                if hit:
                    body = "\n".join(lines[hit[0]:hit[0] + 45])
                else:
                    body = "\n".join(lines[:30])
            else:
                exact = [ln for ln in lines if token.lower() in ln.lower()]
                hits = [ln for ln in lines if any(w.lower() in ln.lower()
                                                  for w in words)]
                body = "\n".join(exact[:20] or hits[:20] or lines[:30])
            return {"ok": True, "adapter": "tool_loop_fastpath",
                    "answer": "文件 " + path + "：\n" + body[:2500],
                    "steps": [{"tool": "read_file",
                               "args": {"path": path}, "result": r}],
                    "step_count": 1}
        m = re.match(r"搜索\s+(\S+?)\s+中\s+(.+)$", q)
        if m:
            fname, pat = m.group(1), m.group(2).strip()
            r = _exec_search_code({"pattern": pat, "include": fname,
                                   "max": 20})
            hits = r.get("matches") or []
            body = "\n".join("%s:%s %s" % (x["path"], x["line"], x["text"])
                              for x in hits[:20])
            return {"ok": True, "adapter": "tool_loop_fastpath",
                    "answer": "搜索 " + fname + " 中 " + pat + "：\n" +
                              (body or "未找到"),
                    "steps": [{"tool": "search_code",
                               "args": {"pattern": pat}, "result": r}],
                    "step_count": 1}
        m = re.match(r"列出\s+(\S+)", q)
        if m:
            d = m.group(1).rstrip("下的文件").rstrip("/")
            r = _exec_list_files({"path": d, "max": 100})
            names = [x["name"] for x in (r.get("entries") or [])]
            return {"ok": True, "adapter": "tool_loop_fastpath",
                    "answer": "目录 " + d + "：\n" + "\n".join(names[:60]),
                    "steps": [{"tool": "list_files",
                               "args": {"path": d}, "result": r}],
                    "step_count": 1}
        if re.search(r"最后一条\s*commit|仓库状态|repo\s*status", q, re.I):
            r = _exec_repo_status({})
            return {"ok": True, "adapter": "tool_loop_fastpath",
                    "answer": "分支：" + str(r.get("branch")) +
                              "\n最后提交：" + str(r.get("last_commit")),
                    "steps": [{"tool": "repo_status", "args": {}, "result": r}],
                    "step_count": 1}
    except Exception:
        pass
    return None


def _short_answer(question, answer):
    text = str(answer or "").strip()
    if not text:
        return ""
    factual = bool(re.search(
        r"(?i)(who|when|what|which|where|how many|how much|capital|born|died|"
        r"date|year|name|谁|哪|何时|多少|几|什么|哪里|何时|哪年|哪国)", question))
    if not factual:
        return ""
    first = text.splitlines()[0].strip()
    first = re.sub(r"(?i)^(the answer is|answer[:：]|答案是)[:：\s]*", "", first)
    if len(first) > 80:
        _llm_short = _extract_short_llm(question, text)
        if _llm_short:
            return _llm_short
    if len(first) > 180:
        parts = re.split(r"(?<=[.!?。])\s+", text)
        first = (parts[0] if parts else text[:180]).strip()
    return first[:240]




def _verify_answer(question, answer, obs):
    prompt = ("Check whether the candidate answer is fully supported by the "
              "observations and answers the question. If wrong, correct it. "
              "Output only JSON: {\"ok\": true} or "
              "{\"ok\": false, \"answer\": \"corrected answer\"}.\n"
              "Question: " + str(question)[:500] + "\nCandidate: " +
              str(answer)[:1500] + "\nObservations: " +
              json.dumps(obs, ensure_ascii=False)[:3000])
    content = _llm([{"role": "user", "content": prompt}])
    if not isinstance(content, str):
        return None
    try:
        return json.loads(content)
    except Exception:
        return None




def _grounding_verified_ok(steps):
    """Reject evidence produced by failed grounding verification."""
    for s in (steps or []):
        tool = str((s or {}).get("tool") or "")
        res = (s or {}).get("result") or {}
        if not isinstance(res, dict):
            continue
        if tool == "vision_ground" and res.get("verified") is False:
            return False
        if tool == "vision_verify_bbox" and res.get("match") is False:
            return False
    return True


def _evidence_bind(task, answer, check_targets=True):
    """Bind claimed evidence to required file(s), quoted target(s) and units."""
    import re as _re
    task = str(task or "")
    answer = str(answer or "")
    low = answer.lower()
    errors = []
    files = _re.findall(
        r"[A-Za-z0-9_./\\-]+\.(?:png|jpg|jpeg|gif|webp)", task)
    for f in files:
        if f.lower() not in low:
            errors.append("missing_file:" + f)
    if check_targets:
        targets = _re.findall(r"[“\"「']([^”\"」']{1,30})[”\"」']", task)
        for t in targets:
            t = t.strip()
            if t and t.lower() not in low:
                errors.append("missing_target:" + t)
    if _re.search(r"(像素|px|pixel)", task, _re.I) and not _re.search(
            r"(像素|px|pixel)", answer, _re.I):
        errors.append("missing_unit")
    return {"ok": not errors, "errors": errors}


def _numeric_evidence(answer, subtasks):
    """Coordinate pairs in the final answer must appear in subtask evidence."""
    import re as _re
    ans = str(answer or "")
    src = "\n".join(str((x or {}).get("answer") or "")
                    for x in (subtasks or []))
    src_norm = src.replace(" ", "").replace("，", ",")
    pairs = _re.findall(
        r"(-?\d+(?:\.\d+)?)\s*[,，]\s*(-?\d+(?:\.\d+)?)", ans)
    missing = []
    for a, b in pairs:
        norm = a + "," + b
        if norm not in src_norm:
            missing.append([a, b])
    return {"ok": not missing, "count": len(pairs),
            "missing": missing[:20]}


def _bbox_map(text):
    import re as _re
    out = set()
    pats = [
        r"bbox\s*[:：]?\s*\(\s*([-0-9.]+)\s*[,，]\s*([-0-9.]+)\s*[,，]"
        r"\s*([-0-9.]+)\s*[,，]\s*([-0-9.]+)\s*\)",
        r"x\s*=\s*([-0-9.]+)[^\n]*?y\s*=\s*([-0-9.]+)[^\n]*?"
        r"(?:w|width)\s*=\s*([-0-9.]+)[^\n]*?(?:h|height)\s*=\s*([-0-9.]+)",
    ]
    for pat in pats:
        for m in _re.findall(pat, str(text or ""), _re.I):
            try:
                out.add(tuple(round(float(v), 3) for v in m))
            except Exception:
                pass
    return out


def _bbox_evidence(answer, subtasks):
    src = set()
    for s in (subtasks or []):
        src |= _bbox_map((s or {}).get("answer") or "")
    fin = _bbox_map(answer)
    missing = sorted(list(fin - src))
    return {"ok": not missing, "count": len(fin),
            "missing": [list(x) for x in missing[:20]],
            "evidence": [list(x) for x in sorted(src)[:20]]}


def _norm_label(label):
    import re as _re
    key = str(label or "").strip().lower()
    for _w in ("的中心", "的坐标", "中心", "坐标", "位置", "bbox"):
        key = key.replace(_w, " ")
    key = key.replace("_", " ").replace("-", " ")
    key = _re.sub(r"[^a-z0-9\u4e00-\u9fa5 ]", " ", key)
    _parts = key.split()
    while _parts and _parts[-1] in ("center", "centre", "position",
                                    "is", "at", "=", "为", "是", "bbox"):
        _parts = _parts[:-1]
    while _parts and _parts[0] in ("png", "jpg", "jpeg", "gif", "webp",
                                    "image", "buttons", "button",
                                    "图片", "截图"):
        _parts = _parts[1:]
    return " ".join(_parts)


def _bbox_target_map(text):
    import re as _re
    out = {}
    pat = (r"([A-Za-z][A-Za-z0-9 _\-!]{0,60}|[\u4e00-\u9fa5]{2,30})"
           r"\s*[:：]?\s*bbox\s*[:：]?\s*"
           r"(?:x\s*=\s*([-0-9.]+)[^\n]*?y\s*=\s*([-0-9.]+)[^\n]*?"
           r"(?:w|width)\s*=\s*([-0-9.]+)[^\n]*?"
           r"(?:h|height)\s*=\s*([-0-9.]+)"
           r"|\(\s*([-0-9.]+)\s*[,，]\s*([-0-9.]+)\s*[,，]"
           r"\s*([-0-9.]+)\s*[,，]\s*([-0-9.]+)\s*\))")
    for m in _re.findall(pat, str(text or ""), _re.I):
        label = _norm_label(m[0])
        if m[4]:
            nums = m[1:5]
        else:
            nums = m[5:9]
        try:
            out[label] = tuple(round(float(v), 3) for v in nums)
        except Exception:
            pass
    return out


def _bbox_target_bind(answer, subtasks):
    src = {}
    for s in (subtasks or []):
        for k, v in _bbox_target_map((s or {}).get("answer") or "").items():
            src.setdefault(k, v)
    fin = _bbox_target_map(answer)
    errors = []
    for k, v in fin.items():
        if k not in src:
            errors.append("unknown_label:" + k)
        elif tuple(v) != tuple(src[k]):
            errors.append("bbox_mismatch:" + k)
    return {"ok": not errors, "final_map": fin,
            "evidence_map": src, "errors": errors}


def _far_bbox_map(text):
    """Associate a bbox to the nearest preceding quoted target in text."""
    import re as _re
    t = str(text or "")
    out = {}
    pats = [
        r"bbox\s*[:：]?\s*x\s*=\s*([-0-9.]+)[^\n]*?y\s*=\s*([-0-9.]+)"
        r"[^\n]*?(?:w|width)\s*=\s*([-0-9.]+)[^\n]*?"
        r"(?:h|height)\s*=\s*([-0-9.]+)",
        r"bbox\s*[:：]?\s*\(\s*([-0-9.]+)\s*[,，]\s*([-0-9.]+)"
        r"\s*[,，]\s*([-0-9.]+)\s*[,，]\s*([-0-9.]+)\s*\)",
    ]
    for pat in pats:
        for m in _re.finditer(pat, t, _re.I):
            pre = t[:m.start()]
            targets = _re.findall(
                r"[“\"「']([^”\"」']{1,40})[”\"」']", pre)
            if not targets:
                continue
            label = _norm_label(targets[-1])
            if not label:
                continue
            try:
                out.setdefault(label, tuple(
                    round(float(v), 3) for v in m.groups()[:4]))
            except Exception:
                pass
    return out


def _far_bbox_target_bind(answer, subtasks):
    src = {}
    for s in (subtasks or []):
        for k, v in _far_bbox_map((s or {}).get("answer") or "").items():
            src.setdefault(k, v)
    fin = _far_bbox_map(answer)
    errors = []
    for k, v in fin.items():
        if k not in src:
            errors.append("unknown_label:" + k)
        elif tuple(v) != tuple(src[k]):
            errors.append("bbox_mismatch:" + k)
    return {"ok": not errors, "final_map": fin,
            "evidence_map": src, "errors": errors}


def _far_bbox_multi_map(text):
    import re as _re
    t = str(text or "")
    out = {}
    pats = [
        r"bbox\s*[:：]?\s*x\s*=\s*([-0-9.]+)[^\n]*?y\s*=\s*([-0-9.]+)"
        r"[^\n]*?(?:w|width)\s*=\s*([-0-9.]+)[^\n]*?"
        r"(?:h|height)\s*=\s*([-0-9.]+)",
        r"bbox\s*[:：]?\s*\(\s*([-0-9.]+)\s*[,，]\s*([-0-9.]+)"
        r"\s*[,，]\s*([-0-9.]+)\s*[,，]\s*([-0-9.]+)\s*\)",
    ]
    for pat in pats:
        for m in _re.finditer(pat, t, _re.I):
            pre = t[:m.start()]
            targets = _re.findall(
                r"[“\"「']([^”\"」']{1,40})[”\"」']", pre)
            if not targets:
                continue
            label = _norm_label(targets[-1])
            if not label:
                continue
            bb = tuple(round(float(v), 3) for v in m.groups()[:4])
            out.setdefault(label, [])
            if bb not in out[label]:
                out[label].append(bb)
    return out


def _far_bbox_multi_bind(answer, subtasks):
    src = {}
    for s in (subtasks or []):
        for k, v in _far_bbox_multi_map((s or {}).get("answer") or "").items():
            src.setdefault(k, [])
            for bb in v:
                if bb not in src[k]:
                    src[k].append(bb)
    fin = _far_bbox_multi_map(answer)
    errors = []
    for k, v in fin.items():
        if k not in src:
            errors.append("unknown_label:" + k)
        elif set(v) != set(src[k]):
            errors.append("bbox_set_mismatch:" + k)
    return {"ok": not errors, "final_map": fin,
            "evidence_map": src, "errors": errors}


def _coord_map(text):
    import re as _re
    out = {}
    pat = (r"([A-Za-z][A-Za-z0-9 _\-!]{0,60}|[\u4e00-\u9fa5]{2,30})"
           r"\s*(?:的)?\s*(?:中心|坐标|位置)?\s*"
           r"(?:是|为|:|：|is|at|=)?\s*"
           r"\(([-0-9.]+)\s*[,，]\s*([-0-9.]+)\)")
    for label, x, y in _re.findall(pat, str(text or "")):
        key = label.strip().lower()
        for _w in ("的中心", "的坐标", "中心", "坐标", "位置"):
            key = key.replace(_w, " ")
        _parts = key.split()
        while _parts and _parts[-1] in ("center", "centre", "position",
                                        "is", "at", "=", "为", "是"):
            _parts = _parts[:-1]
        while _parts and _parts[0] in ("png", "jpg", "jpeg", "gif", "webp",
                                        "image", "buttons", "button",
                                        "图片", "截图"):
            _parts = _parts[1:]
        key = " ".join(_parts) if _parts else key
        key = key.replace("_", " ").replace("-", " ")
        key = _re.sub(r"[^a-z0-9\u4e00-\u9fa5 ]", " ", key)
        key = " ".join(key.split())
        if key:
            out[key] = (x, y)
    return out


def _numeric_target_bind(answer, subtasks):
    """Final coordinate claims must bind to the same target as evidence."""
    src = {}
    for s in (subtasks or []):
        for k, v in _coord_map((s or {}).get("answer") or "").items():
            src.setdefault(k, v)
    fin = _coord_map(answer)
    errors = []
    for k, v in fin.items():
        if k not in src:
            errors.append("unknown_label:" + k)
            continue
        try:
            if (abs(float(v[0]) - float(src[k][0])) > 1e-6 or
                    abs(float(v[1]) - float(src[k][1])) > 1e-6):
                errors.append("coord_mismatch:" + k)
        except Exception:
            errors.append("coord_unparsed:" + k)
    return {"ok": not errors, "final_map": fin,
            "evidence_map": src, "errors": errors}


def multi_agent_run(question, max_subtasks=3):
    q = str(question or "").strip()
    if not q:
        return {"ok": False, "adapter": "multi_agent", "error": "empty"}
    _rid = __import__("time").strftime("%Y%m%d_%H%M%S_ma")
    _audit("multi_start", _rid, q)
    plan_prompt = (
        "你是规划 agent。把问题拆成 1-3 个可独立执行的子任务，"
        "每个子任务必须能用工具单独完成。只输出 JSON："
        "{\"subtasks\":[\"子任务1\",\"子任务2\"]}。\n问题：" + q)
    subtasks = [q]
    try:
        content = _llm([{"role": "user", "content": plan_prompt}])
        plan = json.loads(content)
        if isinstance(plan.get("subtasks"), list) and plan["subtasks"]:
            subtasks = [str(x)[:400] for x in plan["subtasks"][:max_subtasks]]
    except Exception:
        pass
    results = []
    total_steps = 0
    for st in subtasks:
        r = run(st, max_steps=4, deadline_s=120)
        total_steps += len(r.get("steps") or [])
        item = {"task": st, "ok": bool(r.get("ok")),
                "answer": str(r.get("answer") or r.get("error") or "")[:2000],
                "steps": [{"tool": x.get("tool"),
                           "result": x.get("result")}
                          for x in (r.get("steps") or [])][:20],
                "critic_ok": None, "retried": False}
        # critic agent: deterministic evidence precheck + LLM review
        _pre_ok = True
        _pre_why = ""
        try:
            import re as _re
            _req_files = _re.findall(
                r"[A-Za-z0-9_./\\-]+\.(?:png|jpg|jpeg|gif|webp)",
                st)
            _ans_low = item["answer"].lower()
            _miss = [f for f in _req_files if f.lower() not in _ans_low]
            if _miss:
                _pre_ok = False
                _pre_why = ("answer missing required file(s): "
                            + ", ".join(_miss[:3]))
        except Exception:
            pass
        try:
            if not _pre_ok:
                item["critic_ok"] = False
                _critique = _pre_why
                _audit("multi_critic_precheck", _rid, q,
                       tool="critic", step=len(results) + 1,
                       result={"ok": False, "why": _pre_why[:200]})
            else:
                crit_prompt = (
                    "你是审查 agent。判断下面的子任务结果是否真正回答了子任务，"
                    "不要看答案长度，只看证据/结论。必须核对结果是否使用了子任务"
                    "指定的文件、对象与目标；若结果替换成其它文件/对象、或编造坐标/数据，"
                    "一律判 ok=false。只输出 JSON："
                    "{\"ok\":true|false,\"critique\":\"一句话\"}。\n"
                    "子任务：" + st + "\n结果：" + item["answer"][:1500])
                cv = json.loads(_llm([{"role": "user", "content": crit_prompt}]))
                item["critic_ok"] = bool(cv.get("ok"))
                _critique = str(cv.get("critique") or "")
            if not item["critic_ok"]:
                r2 = run(st + "\n审查意见：" + _critique[:300],
                         max_steps=4, deadline_s=120)
                total_steps += len(r2.get("steps") or [])
                item["answer"] = str(r2.get("answer") or
                                     item["answer"])[:2000]
                item["ok"] = bool(r2.get("ok"))
                item["retried"] = True
                _audit("multi_retry", _rid, q, tool="executor",
                       step=len(results) + 1,
                       result={"ok": bool(r2.get("ok"))})
        except Exception:
            pass
        # post-retry evidence recheck: never let substituted evidence pass silently
        try:
            import re as _re2
            _req2 = _re2.findall(
                r"[A-Za-z0-9_./\\-]+\.(?:png|jpg|jpeg|gif|webp)",
                st)
            _miss2 = [f for f in _req2
                      if f.lower() not in item["answer"].lower()]
            _global_req = _re2.findall(
                r"[A-Za-z0-9_./\\-]+\.(?:png|jpg|jpeg|gif|webp)", q)
            _ans2 = str(item["answer"]).lower()
            _uses_bbox = "bbox:" in _ans2 or "bbox：" in _ans2
            if (_global_req and _uses_bbox and
                    not any(f.lower() in _ans2 for f in _global_req)):
                _miss2 = ["global:" + _global_req[0]]
            _bind = _evidence_bind(st, item["answer"],
                                   check_targets=False)
            if not _bind.get("ok"):
                _miss2 = list(_miss2) + ["bind:" + e for e in
                                         (_bind.get("errors") or [])]
            if not _grounding_verified_ok(item.get("steps")):
                _miss2 = list(_miss2) + ["grounding_unverified"]
            item["evidence_ok"] = not _miss2
            if _miss2:
                item["evidence_error"] = ("missing required evidence after "
                                          "retry: " + ", ".join(_miss2[:4]))
                _audit("multi_postcheck", _rid, q, tool="critic",
                       step=len(results) + 1,
                       result={"ok": False,
                               "why": item["evidence_error"][:200]})
        except Exception:
            pass
        results.append(item)
        _audit("multi_subtask", _rid, q, tool="executor", step=len(results),
               result={"ok": bool(r.get("ok"))})
    verify_prompt = (
        "你是独立验证 agent。根据子任务结果回答问题；"
        "如果证据不足就说明。若某个子任务 evidence_ok 为 false，"
        "禁止为它编造结论或坐标，只能明确说明其证据不足。只输出 JSON："
        "{\"ok\":true,\"answer\":\"最终答案\"}。\n问题：" + q +
        "\n子任务结果：" + json.dumps(results, ensure_ascii=False)[:4000])
    answer = "\n".join("- " + x["answer"] for x in results)
    try:
        content = _llm([{"role": "user", "content": verify_prompt}])
        v = json.loads(content)
        if v.get("answer"):
            answer = str(v["answer"])[:8000]
            _audit("multi_verified", _rid, q)
    except Exception:
        pass
    _num = _numeric_evidence(answer, results)
    _ntb = _numeric_target_bind(answer, results)
    _bxe = _bbox_evidence(answer, results)
    _bxt = _bbox_target_bind(answer, results)
    _fbx = _far_bbox_target_bind(answer, results)
    _fbm = _far_bbox_multi_bind(answer, results)
    if not _num.get("ok"):
        _audit("multi_numeric_warn", _rid, q, tool="verifier",
               result={"ok": False,
                       "missing": json.dumps(_num.get("missing"),
                                             ensure_ascii=False)[:300]})
    return {"ok": True, "adapter": "multi_agent",
            "answer": answer, "subtasks": results,
            "subtask_count": len(results), "step_count": total_steps,
            "numeric_ok": _num.get("ok"),
            "numeric_missing": _num.get("missing"),
            "numeric_target_ok": _ntb.get("ok"),
            "numeric_target_errors": _ntb.get("errors"),
            "bbox_ok": _bxe.get("ok"),
            "bbox_missing": _bxe.get("missing"),
            "bbox_target_ok": _bxt.get("ok"),
            "bbox_target_errors": _bxt.get("errors"),
            "far_bbox_target_ok": _fbx.get("ok"),
            "far_bbox_target_errors": _fbx.get("errors"),
            "far_bbox_multi_ok": _fbm.get("ok"),
            "far_bbox_multi_errors": _fbm.get("errors"),
            "run_id": _rid}


def list_sessions(limit=10):
    rows = []
    try:
        files = sorted(SESSION_DIR.glob("*.json"), reverse=True)[:limit] if SESSION_DIR.is_dir() else []
    except Exception:
        files = []
    for f in files:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            turns = d.get("turns") or []
            rows.append({"session": d.get("session"),
                         "turns": len(turns),
                         "last_q": (turns[-1] or {}).get("q") if turns else "",
                         "last_a": (turns[-1] or {}).get("a") if turns else ""})
        except Exception:
            pass
    return rows


def run(question, max_steps=5, session_id="", task_id="",
        deadline_s=150, verify=False):
    question = str(question or "").strip()
    if not question:
        return {"ok": False, "adapter": "tool_loop", "error": "empty_question"}
    _cf = _code_fastpath(question)
    if _cf:
        return _cf
    _t_start = __import__("time").time()
    _rid = __import__("time").strftime("%Y%m%d_%H%M%S_") + str(
        abs(hash(question)) % 100000)
    _audit("start", _rid, question, step=0)
    # ★ 2026-12-03：简单文件写/读直接执行（不依赖会卡住的 LLM 工具循环）。
    try:
        from dgtf_engine.sa.chat_actions import (
            simple_task_action as _sfa)
        _fa = _sfa(question)
        if _fa:
            _ans_fa = str(_fa.get("answer") or "")
            _hist_save(session_id, question, _ans_fa, [_fa.get("tool")])
            _audit("file_action", _rid, question, _fa.get("tool"),
                   result={"ok": bool(_fa.get("ok"))}, step=1)
            return {"ok": bool(_fa.get("ok")),
                    "adapter": "chat_file_action", "answer": _ans_fa,
                    "steps": [{"tool": _fa.get("tool"), "args": {},
                               "result": _fa}],
                    "step_count": 1, "path": _fa.get("path")}
    except Exception:
        pass
    _hist = _hist_load(session_id)
    _fp = ("项目记忆", "主动巡检", "组合健康", "组合趋势", "SA 日报",
           "发布历史", "发布快照", "快照差异", "回滚演练", "自发布状态",
           "发布策略", "发布策略历史", "模板复用", "项目体检", "一键三件事",
           "日报推送", "趋势修复", "高风险沙箱", "高风险复核", "冷静期扫描",
           "冷静期固化")
    if question.startswith(_fp):
        try:
            from dgtf_engine.sa import chat_orchestrator as co
            r = co.try_local_task(question)
            if r is not None:
                _ans = str(r.get("answer") or "")
                _hist_save(session_id, question, _ans,
                           ["local_safe_task"])
                return {"ok": bool(r.get("ok")), "adapter": "tool_loop_fastpath",
                        "answer": str(r.get("answer") or ""),
                        "router_detail": r.get("detail"),
                        "steps": [{"tool": "local_safe_task",
                                   "args": {"command": question},
                                   "result": r}],
                        "step_count": 1}
        except Exception:
            pass
    system = (
        "你是 Meta-DGTF 的通用工具代理。一次只选一个工具，先观察再决定。"
        "只能输出 JSON：\n"
        '{"action":"tool","tool":"名称","args":{},"thought":"..."}\n'
        "或\n"
        '{"action":"final","answer":"最终回答","thought":"..."}\n'
        "可用工具：\n" + json.dumps(TOOLS, ensure_ascii=False) +
        "\n禁止编造观察结果；工具失败就如实说明。")
    try:
        _eps = recall_episodes(question, 2)
        if _eps:
            system += ("\n相关过往轨迹记忆：\n" +
                       json.dumps(_eps, ensure_ascii=False)[:2500])
    except Exception:
        pass
    messages = [{"role": "system", "content": system}]
    for _t in _hist:
        messages.append({"role": "user", "content": str(_t.get("q") or "")})
        messages.append({"role": "assistant",
                         "content": str(_t.get("a") or "")})
    messages.append({"role": "user", "content": question})
    obs = []
    _start_step = 0
    if task_id:
        _tst = _task_load(task_id)
        if _tst.get("status") == "running" and _tst.get("messages"):
            messages = _tst["messages"]
            obs = _tst.get("obs") or []
            _start_step = int(_tst.get("step") or 0)
    if task_id:
        _task_save(task_id, question, messages, obs, _start_step,
                   "running", session_id)
    for step in range(_start_step, max(1, int(max_steps))):
        if deadline_s and (__import__("time").time() - _t_start) > deadline_s:
            _audit("deadline", _rid, question, step=step,
                   result={"ok": False, "error": "deadline_exceeded"},
                   elapsed_ms=(__import__("time").time() - _t_start) * 1000)
            return {"ok": False, "adapter": "tool_loop",
                    "error": "deadline_exceeded", "steps": obs}
        content = _llm(messages)
        if isinstance(content, dict) and content.get("_error"):
            return _fallback_timed(question, content["_error"], obs)
        if not content:
            return _fallback_timed(question, "llm_unavailable", obs)
        try:
            action = json.loads(content)
        except Exception:
            m = re.search(r"\{.*\}", content, re.S)
            try:
                action = json.loads(m.group(0)) if m else {}
            except Exception:
                action = {}
        if action.get("action") == "final":
            _ans = str(action.get("answer") or "")
            try:
                from dgtf_engine.sa.chat_context import (
                    finalize_answer as _finalize)
                _ans = _finalize(question, _ans, obs)
            except Exception:
                pass
            if verify:
                _vr = _verify_answer(question, _ans, obs)
                if _vr and _vr.get("ok") is False and _vr.get("answer"):
                    _audit("verify_corrected", _rid, question, step=step + 1,
                           result={"ok": True})
                    _ans = str(_vr.get("answer"))[:4000]
            _hist_save(session_id, question, _ans,
                       [x.get("tool") for x in obs])
            _audit("final", _rid, question, step=step + 1,
                   result={"ok": True},
                   elapsed_ms=(__import__("time").time() - _t_start) * 1000)
            _episode_save(question, obs, _ans, session_id, _rid)
            if task_id:
                _task_save(task_id, question, messages, obs, step + 1,
                           "done", session_id, _ans)
            return {"ok": True, "adapter": "tool_loop",
                    "answer": _ans,
                    "answer_short": _short_answer(question, _ans),
                    "steps": obs, "step_count": step + 1}
        name = str(action.get("tool") or "")
        args = action.get("args") or {}
        if name not in TOOLS:
            messages.append({"role": "assistant", "content": content})
            messages.append({"role": "user",
                             "content": "工具不存在，必须从列表选择或 final。"})
            continue
        _t_tool = __import__("time").time()
        result = _exec_tool_timed(name, args)
        _audit("tool", _rid, question, name, args, result, step + 1,
               elapsed_ms=(__import__("time").time() - _t_tool) * 1000)
        obs.append({"tool": name, "args": args, "result": result})
        messages.append({"role": "assistant", "content": content})
        messages.append({"role": "user", "content":
                         "观察结果（截断）：" +
                         json.dumps(result, ensure_ascii=False)[:2500] +
                         "\n继续：需要更多信息就调用一个工具，否则 final。"})
        if task_id:
            _task_save(task_id, question, messages, obs, step + 1,
                       "running", session_id)
    _audit("max_steps", _rid, question, step=max_steps,
           result={"ok": False, "error": "max_steps"})
    if task_id:
        _task_save(task_id, question, messages, obs, max_steps,
                   "failed", session_id)
    _fin = _finalize_answer(question, obs)
    _hist_save(session_id, question, _fin or "max_steps", [])
    if task_id:
        _task_save(task_id, question, messages, obs, max_steps,
                   "done" if _fin else "failed", session_id, _fin)
    return {"ok": bool(_fin), "adapter": "tool_loop_finalized",
            "answer": _fin, "error": "" if _fin else "max_steps",
            "steps": obs, "step_count": max_steps}


def _fallback_timed(question, why, obs, timeout=8.0):
    import threading as _thr
    box = {}
    def _run():
        try:
            box["r"] = _fallback(question, why, obs)
        except Exception:
            pass
    t = _thr.Thread(target=_run, daemon=True)
    t.start()
    t.join(float(timeout))
    if not t.is_alive() and box.get("r"):
        return box["r"]
    return {"ok": False, "adapter": "tool_loop", "error": why, "steps": obs}


def _llm_text(messages, max_tokens=800):
    """普通文本补全（不要求 JSON），用于把工具观察收敛成最终答复。"""
    key = _key()
    if not key:
        return ""
    body = json.dumps({"model": _engine_model(), "messages": messages,
                       "temperature": 0.4,
                       "max_tokens": int(max_tokens)}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions", data=body,
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + key,
                 "User-Agent": "dgtf-agent-loop-final"})
    try:
        with _op().open(req, timeout=20) as r:
            d = json.loads(r.read().decode("utf-8", "replace"))
        return str(((d.get("choices") or [{}])[0].get("message") or {})
                   .get("content") or "").strip()
    except Exception:
        return ""


def _finalize_answer(question, obs):
    """工具跑完但模型没给 final 时，用观察结果收敛出人话答复。"""
    try:
        brief = json.dumps(obs[-6:], ensure_ascii=False)[:6000]
        ans = _llm_text([
            {"role": "system", "content":
             "你是 SA。根据工具观察直接回答用户，只输出自然语言，"
             "不要 JSON、不要复述工具名；如果没查到就如实说。"},
            {"role": "user", "content":
             "用户问题：\n" + str(question)[:1500] +
             "\n\n工具观察：\n" + brief}])
        if ans:
            return ans
    except Exception:
        pass
    # 先尝试把关键工具证据确定性写进答复，避免模型忽略 observation。
    _ev_lines = []
    for o in (obs or []):
        if not isinstance(o, dict):
            continue
        tool = str(o.get("tool") or "")
        r = o.get("result") if isinstance(o.get("result"), dict) else {}
        if tool == "search_code" and r.get("matches"):
            for m in (r.get("matches") or [])[:6]:
                _ev_lines.append("- %s:%s  %s" % (
                    m.get("path"), m.get("line"), str(m.get("text"))[:120]))
        elif tool in ("write_file", "append_file") and r.get("ok"):
            _ev_lines.append("- 已写入：%s" % str(r.get("path") or ""))
    if _ev_lines:
        _head = "我查到了这些关键结果：\n" + "\n".join(_ev_lines)
        try:
            _brief_ans = _llm_text([
                {"role": "system", "content":
                 "根据工具证据用自然中文回答用户；必须提到证据里的路径/结果；"
                 "只输出自然语言。"},
                {"role": "user", "content":
                 "用户问题：\n" + str(question)[:1000] +
                 "\n\n工具证据：\n" + _head}])
        except Exception:
            _brief_ans = ""
        if _brief_ans and not any(k in _brief_ans for k in
                                  ("未找到", "没有找到", "无法找到")):
            return _brief_ans
        return _head
    # 模型也不可用时，至少给可读的工具摘要，避免空答复。
    lines = []
    for o in (obs or [])[-4:]:
        if not isinstance(o, dict):
            continue
        tool = str(o.get("tool") or "")
        r = o.get("result") if isinstance(o.get("result"), dict) else {}
        if r.get("ok"):
            _m = r.get("matches") or r.get("entries") or r.get("path")
            lines.append("- %s：%s" % (tool, str(_m)[:200]))
        else:
            lines.append("- %s 失败：%s" % (tool, str(r.get("error") or "")[:120]))
    return ("我执行了这些步骤：\n" + "\n".join(lines)) if lines else ""


def _fallback(question, why, obs):
    try:
        from dgtf_engine.sa import chat_orchestrator as co
        r = co.try_local_task(question)
        if r is not None:
            return {"ok": bool(r.get("ok")), "adapter": "tool_loop_fallback",
                    "fallback": "router", "router": r,
                    "answer": str(r.get("answer") or ""),
                    "steps": obs, "error": why}
    except Exception:
        pass
    return {"ok": False, "adapter": "tool_loop",
            "error": why, "steps": obs}
