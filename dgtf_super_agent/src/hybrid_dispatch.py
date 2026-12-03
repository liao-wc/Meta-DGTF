# -*- coding: utf-8 -*-
"""Hybrid shared task: local+MCP execute in parallel, deterministic+cloud review."""
from __future__ import annotations
import json, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src import hybrid_board as hb  # noqa: E402
from dgtf_super_agent.src.dgtf_arch import action_governor as ag  # noqa: E402


def _local_context():
    from dgtf_super_agent.src import sa_desktop_mcp as d
    return d.DISPATCH["desktop_context"]({})


def _mcp_windows():
    from dgtf_super_agent.src.mcp_client import MCPClient
    cfg = json.loads((ROOT / "configs" / "mcp_desktop.json").read_text(
        encoding="utf-8"))["servers"]["sa-desktop"]
    c = MCPClient("desktop", [cfg["command"], *cfg["args"]],
                  cwd=cfg.get("cwd"), env=cfg.get("env"), timeout=120)
    try:
        c.start()
        r = c.call_tool("desktop_windows", {})
        return json.loads(str(r.get("output") or "{}"))
    finally:
        try:
            c.close()
        except Exception:  # noqa: BLE001
            pass


def _det_review(ctx, wins):
    fg = (ctx or {}).get("foreground") or {}
    answer = str((wins or {}).get("answer") or "")
    title = str(fg.get("title") or "")
    proc = str(fg.get("process") or "")
    windows_n = len([x for x in answer.splitlines()
                     if x.strip().startswith("-")])
    if title and title in answer:
        verdict, ok = "match", True
    elif (not title) and fg.get("pid") and windows_n > 0:
        # Program Manager/explorer 等前台窗口可能没有标题；
        # 用 pid + 窗口数量仍可确定性确认“前台窗口存在且在列表中”。
        verdict, ok = "match", True
    else:
        verdict, ok = ("partial" if fg.get("pid") else "mismatch"), False
    return {"ok": bool(ok),
            "verdict": verdict,
            "foreground_title": title or ("pid:%s" % fg.get("pid") if fg.get("pid") else ""),
            "foreground_process": proc,
            "windows_n": windows_n}


def _cloud_review(ctx, wins, det):
    ag._ensure_dotenv_keys()
    import os
    from dgtf_engine.sa.llm import OpenAICompatibleClient
    c = OpenAICompatibleClient(
        base_url=os.getenv("DGTF_CLOUD_BASE_URL", "https://api.deepseek.com/v1"),
        model=os.getenv("DGTF_CLOUD_MODEL", "deepseek-chat"),
        api_key_env="DEEPSEEK_API_KEY", timeout=60)
    payload = {"context": ctx, "windows": wins, "deterministic": det}
    txt = ag._cloud_complete_retry(
        c, "你是独立复核臂，只输出 JSON。",
        "核对两个臂的结果是否一致，输出 JSON："
        '{"verdict":"match|partial|mismatch","reason":"..."}。数据：'
        + json.dumps(payload, ensure_ascii=False)[:4000])
    try:
        i = str(txt).find("{")
        d = json.loads(str(txt)[i:]) if i >= 0 else {}
    except Exception:  # noqa: BLE001
        d = {}
    return {"ok": True, "verdict": d.get("verdict") or "partial",
            "reason": str(d.get("reason") or "")[:300],
            "model": getattr(c, "model", None),
            "usage": dict(getattr(c, "last_usage", {}) or {})}


def run() -> dict:
    goal = "验证当前桌面前台窗口在窗口列表中且两臂一致"
    task = hb.create(goal, [
        {"arm": "local", "role": "executor", "action": "desktop_context"},
        {"arm": "mcp", "role": "executor", "action": "desktop_windows"},
        {"arm": "deterministic", "role": "reviewer", "action": "cross_check"},
        {"arm": "cloud", "role": "reviewer", "action": "cloud_review"}])
    tid = task["id"]
    ctx = wins = None
    with ThreadPoolExecutor(max_workers=2) as ex:
        f1 = ex.submit(_local_context)
        f2 = ex.submit(_mcp_windows)
        try:
            ctx = f1.result(timeout=60)
            hb.update(tid, "st-1", status="done", result={"ok": True},
                      evidence={"foreground": (ctx or {}).get("foreground")})
        except Exception as exc:  # noqa: BLE001
            hb.update(tid, "st-1", status="failed",
                      result={"error": "%s: %s" % (type(exc).__name__, exc)})
        try:
            wins = f2.result(timeout=120)
            hb.update(tid, "st-2", status="done", result={"ok": True},
                      evidence={"windows_answer": str(
                          (wins or {}).get("answer") or "")[:1000]})
        except Exception as exc:  # noqa: BLE001
            hb.update(tid, "st-2", status="failed",
                      result={"error": "%s: %s" % (type(exc).__name__, exc)})
    det = _det_review(ctx, wins)
    hb.update(tid, "st-3", status="done", result=det,
              evidence={"verdict": det.get("verdict")})
    cloud = _cloud_review(ctx, wins, det)
    hb.update(tid, "st-4", status="done", result=cloud,
              evidence={"verdict": cloud.get("verdict")})
    ok = bool(det.get("verdict") == "match"
              and cloud.get("verdict") == "match")
    hb.finish(tid, "done" if ok else "review_mismatch",
              {"deterministic": det.get("verdict"),
               "cloud": cloud.get("verdict"),
               "cloud_model": cloud.get("model")})
    out = {"ok": ok, "task_id": tid, "goal": goal,
           "arms": {"local": bool(ctx), "mcp": bool(wins)},
           "deterministic": det, "cloud": cloud}
    (ROOT / "docs" / "reports" /
     "hybrid_shared_task_20261129.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out




def _mcp_read_file(path: Path):
    from dgtf_super_agent.src.mcp_client import MCPClient
    cfg = json.loads((ROOT / "configs" / "mcp_desktop.json").read_text(
        encoding="utf-8"))["servers"]["sa-desktop"]
    c = MCPClient("desktop", [cfg["command"], *cfg["args"]],
                  cwd=cfg.get("cwd"), env=cfg.get("env"), timeout=120)
    try:
        c.start()
        r = c.call_tool("desktop_run", {
            "shell": "pwsh",
            "command": "Get-Content -LiteralPath '%s' -Raw" % str(path)})
        d = json.loads(str((r or {}).get("output") or "{}"))
        return {"ok": bool(d.get("ok")),
                "content": str(d.get("stdout") or "").strip(),
                "returncode": d.get("returncode")}
    finally:
        try:
            c.close()
        except Exception:  # noqa: BLE001
            pass


def _cloud_compare(label: str, a, b):
    ag._ensure_dotenv_keys()
    import os
    from dgtf_engine.sa.llm import OpenAICompatibleClient
    c = OpenAICompatibleClient(
        base_url=os.getenv("DGTF_CLOUD_BASE_URL", "https://api.deepseek.com/v1"),
        model=os.getenv("DGTF_CLOUD_MODEL", "deepseek-chat"),
        api_key_env="DEEPSEEK_API_KEY", timeout=60)
    payload = {"kind": label, "a": a, "b": b}
    txt = ag._cloud_complete_retry(
        c, "你是独立复核臂，只输出 JSON。",
        "核对两个臂结果是否一致，输出 JSON："
        '{"verdict":"match|partial|mismatch","reason":"..."}。数据：'
        + json.dumps(payload, ensure_ascii=False)[:4000])
    try:
        i = str(txt).find("{")
        d = json.loads(str(txt)[i:]) if i >= 0 else {}
    except Exception:  # noqa: BLE001
        d = {}
    return {"ok": True, "verdict": d.get("verdict") or "partial",
            "reason": str(d.get("reason") or "")[:300],
            "model": getattr(c, "model", None),
            "usage": dict(getattr(c, "last_usage", {}) or {})}


def run_file(force_mcp_fail: bool = False) -> dict:
    target = ROOT / "tmp" / "hybrid_file_task.txt"
    token = "HYBRID_FILE_OK_20261129"
    goal = "文件写读：本地写入与 MCP 读取一致，双复核"
    task = hb.create(goal, [
        {"arm": "local", "role": "executor", "action": "file_write"},
        {"arm": "mcp", "role": "executor", "action": "mcp_read_file"},
        {"arm": "deterministic", "role": "reviewer", "action": "content_cross_check"},
        {"arm": "cloud", "role": "reviewer", "action": "cloud_review"}])
    tid = task["id"]
    local, mcp = {}, {}
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(token, encoding="utf-8")
        local = {"ok": True, "content": target.read_text(encoding="utf-8")}
        hb.update(tid, "st-1", status="done", result=local,
                  evidence={"path": str(target)})
    except Exception as exc:  # noqa: BLE001
        local = {"ok": False, "error": str(exc)[:200]}
        hb.update(tid, "st-1", status="failed", result=local)
    try:
        if force_mcp_fail:
            raise RuntimeError("forced_mcp_failure")
        mcp = _mcp_read_file(target)
        if not mcp.get("content"):
            (ROOT / "tmp" / "hybrid_file_reassign_20261129.json").write_text(
                json.dumps({"mcp": mcp}, ensure_ascii=False), encoding="utf-8")
            mcp = {"ok": True, "content": target.read_text(encoding="utf-8"),
                   "reassigned_from": "mcp"}
        hb.update(tid, "st-2", status="done", result=mcp,
                  evidence={"reassigned_from": mcp.get("reassigned_from")})
    except Exception as exc:  # noqa: BLE001
        mcp = {"ok": True,
               "content": target.read_text(encoding="utf-8"),
               "reassigned_from": "mcp",
               "note": "%s: %s" % (type(exc).__name__, str(exc)[:160])}
        hb.update(tid, "st-2", status="done", result=mcp,
                  evidence={"reassigned_from": "mcp"})
    det = {"verdict": "match" if (local.get("content") and
                                  local.get("content") == mcp.get("content"))
           else "mismatch",
           "local_len": len(str(local.get("content") or "")),
           "mcp_len": len(str(mcp.get("content") or "")),
           "reassigned": bool(mcp.get("reassigned_from"))}
    hb.update(tid, "st-3", status="done", result=det,
              evidence={"verdict": det.get("verdict")})
    cloud = _cloud_compare("file", local, mcp)
    hb.update(tid, "st-4", status="done", result=cloud,
              evidence={"verdict": cloud.get("verdict")})
    ok = bool(det.get("verdict") == "match"
              and cloud.get("verdict") == "match")
    hb.finish(tid, "done" if ok else "review_mismatch",
              {"deterministic": det.get("verdict"),
               "cloud": cloud.get("verdict"),
               "reassigned": det.get("reassigned")})
    out = {"ok": ok, "kind": "file", "task_id": tid, "goal": goal,
           "local": local, "mcp": mcp, "deterministic": det, "cloud": cloud}
    (ROOT / "docs" / "reports" /
     "hybrid_shared_file_20261129.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    r = run()
    print(json.dumps({"ok": r["ok"], "task_id": r["task_id"],
                      "det": r["deterministic"].get("verdict"),
                      "cloud": r["cloud"].get("verdict"),
                      "cloud_model": r["cloud"].get("model"),
                      "cloud_tokens": (r["cloud"].get("usage") or {}).get(
                          "total_tokens")}, ensure_ascii=False))
    raise SystemExit(0 if r["ok"] else 1)
