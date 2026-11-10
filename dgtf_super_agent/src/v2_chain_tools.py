# -*- coding: utf-8 -*-
"""Workspace-backed executor/review for the standalone Super Agent V2 chain.

Uses only Super Agent tools (no DGTF production engine imports).
"""
import os
import re
from pathlib import Path
from .soul import with_soul


def _task_targets(task):
    task = str(task or "")
    read = ""
    search = ""
    m = re.search(r"(?:读取|查看|打开|读)\s*([^\s，。；]+)", task)
    if m:
        read = m.group(1).strip("'\"")
    m = re.search(r"(?:搜索|查找|检索)\s*([^\s，。；]+)", task)
    if m:
        search = m.group(1).strip("'\"")
    return read, search


def make_workspace_executor(root, permission="read-only"):
    from .autonomous import WorkspaceTools
    tools = WorkspaceTools(Path(root), permission=permission)

    def executor(lane, context):
        task_read, task_search = _task_targets(context.get("task"))
        if lane == "0":
            r = tools.call("list_files", {"limit": 20})
            out = "工作区文件：\n" + "\n".join(
                str(x) for x in (r.get("output") or [])[:20])
            return {"output": out, "status": "done" if r.get("ok") else "error",
                    "closure": {"lane": "0"}, "tool_events": 1,
                    "tools": ["list_files"],
                    "tool_details": [{"tool": "list_files",
                                      "args": {"limit": 20},
                                      "ok": bool(r.get("ok")),
                                      "summary": str(r.get("output"))[:120]}]}
        if lane == "1":
            files = [str(x) for x in (tools.call("list_files", {"limit": 50}).get("output") or [])]
            target = task_read or ("README.md" if "README.md" in files else (files[0] if files else ""))
            if target:
                r = tools.call("read_file", {"path": target, "max_chars": 1200})
                out = "文件 %s 摘录：\n%s" % (target, str(r.get("output") or "")[:1200])
            else:
                out = "工作区没有可读取文件。"
            return {"output": out, "status": "done",
                    "closure": {"lane": "1", "file": target}, "tool_events": 2,
                    "tools": ["list_files", "read_file"],
                    "tool_details": [
                        {"tool": "list_files", "args": {"limit": 50},
                         "ok": True, "summary": str(files)[:120]},
                        {"tool": "read_file",
                         "args": {"path": target, "max_chars": 1200},
                         "ok": True, "summary": str(out)[:120]}]}
        if lane == "both":
            r = tools.call("search_text", {"pattern": task_search or "Super Agent", "limit": 10})
            out = "关键字检索：\n" + "\n".join(
                str(x) for x in (r.get("output") or [])[:10])
            return {"output": out, "status": "done",
                    "closure": {"lane": "both"}, "tool_events": 1,
                    "tools": ["search_text"],
                    "tool_details": [{"tool": "search_text",
                                      "args": {"pattern": task_search or "Super Agent", "limit": 10},
                                      "ok": True, "summary": str(out)[:120]}]}
        r = tools.call("list_files", {"limit": 5})
        out = "收束：共 %d 个顶层文件。" % len(r.get("output") or [])
        return {"output": out, "status": "done",
                "closure": {"lane": "all", "count": len(r.get("output") or [])},
                "tool_events": 1, "tools": ["list_files"],
                "tool_details": [{"tool": "list_files", "args": {"limit": 5},
                                  "ok": True, "summary": str(out)[:120]}]}

    return executor


def structural_review(answer: str) -> str:
    text = str(answer or "")
    if "工作区文件" in text and "收束：" in text:
        return "复核通过：工作区四层输出齐全，任务已完成。"
    return "复核未通过：缺少工作区文件或收束输出。"


_TASK_CHARS = max(500, int(os.getenv("DGTF_V2MAIN_TASK_CHARS", "2000") or 2400))
_ANSWER_CHARS = max(1000, int(os.getenv("DGTF_V2MAIN_ANSWER_CHARS", "3000") or 4000))
_REVIEW_TOKENS = max(100, int(os.getenv("DGTF_V2MAIN_REVIEW_TOKENS", "300") or 350))
_REPAIR_TOKENS = max(200, int(os.getenv("DGTF_V2MAIN_REPAIR_TOKENS", "600") or 800))


def make_phase_executor(llm, root, task, emit=None, max_tool_steps=4,
                        permission="workspace-write"):
    """Wire the existing Super Agent phase executor into V2 lanes."""
    from .autonomous import AutonomousPhaseExecutor, WorkspaceTools
    tools = WorkspaceTools(Path(root), permission=permission)
    emit = emit or (lambda ev: None)

    def executor(lane, context):
        ex = AutonomousPhaseExecutor(llm, tools, task, emit,
                                     max_tool_steps=max_tool_steps,
                                     role="V2主链-" + str(lane))
        prompt = with_soul("V2 主链阶段 %s：围绕任务完成本层工作，输出结论与证据。"
                           "任务：%s" % (lane, str(task)[:_TASK_CHARS]))
        out = ex._delegate_task({"task": prompt, "max_steps": max_tool_steps},
                                phase=str(lane))
        if out and out.get("ok") is False:
            return {"output": "", "status": "error",
                    "error": str(out.get("error") or "phase_failed"),
                    "closure": {"lane": lane},
                    "tool_events": len(getattr(ex, "evidence", []) or [])}
        text = str((out or {}).get("output") or "").strip()
        return {"output": text,
                "status": "done" if text else "error",
                "error": "" if text else "empty_phase_output",
                "closure": {"lane": lane},
                "tool_events": len(getattr(ex, "evidence", []) or [])}

    return executor


def make_llm_review(llm):
    def review(answer):
        r = llm.chat([
            {"role": "system", "content":
             with_soul("你是 Super Agent V2 主链最终复核器。只做复核，不修改答案。"
                       "检查：是否区分 0 未知/1 确定/ing 过程；"
                       "是否显形 & 张力与 (all) 收束；不确定处是否标注未生/待证。"
                       "若缺失关键结构，明确写负向结论。") +
             "输出 2-4 句简体中文复核。"},
            {"role": "user", "content": "最终答案：\n" + str(answer or "")[:_ANSWER_CHARS]},
        ], temperature=0.1, max_tokens=_REVIEW_TOKENS)
        return str(getattr(r, "content", "") or "").strip()
    return review


def make_llm_repair(llm):
    def repair(answer, review_text):
        r = llm.chat([
            {"role": "system", "content":
             with_soul("你是 Super Agent V2 主链自动修复器。保持 Mate-DGTF 0-1-ing 结构，"
                       "根据复核意见修订答案，") +
             "只输出修订后的答案。"},
            {"role": "user", "content": "原答案：\n%s\n复核：\n%s"
             % (str(answer or "")[:_ANSWER_CHARS], str(review_text or "")[:2000])},
        ], temperature=0.1, max_tokens=_REPAIR_TOKENS)
        return str(getattr(r, "content", "") or "").strip()
    return repair
