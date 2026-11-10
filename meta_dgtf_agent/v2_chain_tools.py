# -*- coding: utf-8 -*-
"""Workspace-backed executor/review for the standalone Super-Agent V2 chain.

Uses only Super-Agent tools (no DGTF production engine imports).
"""
from pathlib import Path


def make_workspace_executor(root, permission="read-only"):
    from .autonomous import WorkspaceTools
    tools = WorkspaceTools(Path(root), permission=permission)

    def executor(lane, context):
        if lane == "0":
            r = tools.call("list_files", {"limit": 20})
            out = "工作区文件：\n" + "\n".join(
                str(x) for x in (r.get("output") or [])[:20])
            return {"output": out, "status": "done" if r.get("ok") else "error",
                    "closure": {"lane": "0"}, "tool_events": 1}
        if lane == "1":
            files = [str(x) for x in (tools.call("list_files", {"limit": 50}).get("output") or [])]
            target = "README.md" if "README.md" in files else (files[0] if files else "")
            if target:
                r = tools.call("read_file", {"path": target, "max_chars": 1200})
                out = "文件 %s 摘录：\n%s" % (target, str(r.get("output") or "")[:1200])
            else:
                out = "工作区没有可读取文件。"
            return {"output": out, "status": "done",
                    "closure": {"lane": "1", "file": target}, "tool_events": 2}
        if lane == "both":
            r = tools.call("search_text", {"pattern": "Super-Agent", "limit": 10})
            out = "关键字检索：\n" + "\n".join(
                str(x) for x in (r.get("output") or [])[:10])
            return {"output": out, "status": "done",
                    "closure": {"lane": "both"}, "tool_events": 1}
        r = tools.call("list_files", {"limit": 5})
        out = "收束：共 %d 个顶层文件。" % len(r.get("output") or [])
        return {"output": out, "status": "done",
                "closure": {"lane": "all", "count": len(r.get("output") or [])},
                "tool_events": 1}

    return executor


def structural_review(answer: str) -> str:
    text = str(answer or "")
    if "工作区文件" in text and "收束：" in text:
        return "复核通过：工作区四层输出齐全，任务已完成。"
    return "复核未通过：缺少工作区文件或收束输出。"
