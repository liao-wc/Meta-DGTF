# -*- coding: utf-8 -*-
"""Agent 控制台 ⇄ App 的受控桥接层。

只做三件事：
1. 懒加载仓库根的 meta_dgtf_agent（dry / v2 两种后端）；
2. 跑 V1 式团队状态机（四子 Agent + 总 Agent）；
3. 返回可直接 JSON 序列化的报告。

不触碰 App 的任务链、引擎配置和 V1 主链。
"""
from __future__ import annotations

import os
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE_DIR = ROOT / "dgtf_memory" / "agent_console"
_LOCK = threading.Lock()


def _ensure_path():
    import sys
    for p in (str(ROOT), str(ROOT / "dgtf_engine")):
        if p not in sys.path:
            sys.path.insert(0, p)


def _version() -> str:
    _ensure_path()
    try:
        from meta_dgtf_agent.version import VERSION
        return str(VERSION)
    except Exception:  # noqa: BLE001
        return "unknown"


def _v2_configured() -> bool:
    if not (ROOT / "meta_dgtf_agent" / "v2_team_runner.py").is_file():
        return False
    if os.getenv("DGTF_API_KEY") or os.getenv("OPENAI_API_KEY"):
        return True
    env = ROOT / ".env"
    if not env.is_file():
        return False
    try:
        text = env.read_text(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        return False
    return ("API_KEY" in text) and ("=" in text)


def health() -> dict:
    return {
        "ok": True,
        "service": "meta-dgtf-agent",
        "version": _version(),
        "backends": {"dry": True, "v2": _v2_configured()},
        "modes": ["team"],
        "state_dir": str(STATE_DIR.relative_to(ROOT).as_posix()),
        "note": "Agent 控制台为独立页面与独立 API；不接管 App 的 V1 生产链。",
    }


def _build_team(backend: str, rounds: int, max_tokens: int = 0,
                max_wall_seconds: float = 0.0):
    _ensure_path()
    from meta_dgtf_agent.team import StatefulChainTeam
    backend = (backend or "dry").strip().lower()
    if backend == "v2":
        from meta_dgtf_agent.runtime_factory import build_v2_step_executor
        adapter, _llm = build_v2_step_executor(
            project_root=ROOT, env_root=ROOT, use_v1_prompts=False)
        execs = {p: adapter for p in ("0", "1", "both", "all")}
    else:
        from meta_dgtf_agent.runtime import DryRunExecutor
        execs = {p: DryRunExecutor() for p in ("0", "1", "both", "all")}
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    return StatefulChainTeam(
        execs,
        rounds=max(1, min(6, int(rounds or 1))),
        max_tokens=max(0, int(max_tokens or 0)),
        max_wall_seconds=max(0.0, float(max_wall_seconds or 0)),
        checkpoint_path=STATE_DIR / ("team_" + backend + ".json"),
    )


def _run_v2_subprocess(question: str, rounds: int, max_tokens: int,
                         max_wall_seconds: float) -> dict:
    import json
    import subprocess
    import sys
    runner = ROOT / "meta_dgtf_agent" / "v2_team_runner.py"
    if not runner.is_file():
        raise RuntimeError("agent_v2_runner_missing")
    cmd = [sys.executable, str(runner),
           "--question", question,
           "--rounds", str(max(1, min(6, int(rounds or 1)))),
           "--max-tokens", str(max(0, int(max_tokens or 0))),
           "--max-wall", str(max(0.0, float(max_wall_seconds or 0)))]
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        proc = subprocess.run(cmd, cwd=str(ROOT), env=env,
                              capture_output=True, text=True,
                              encoding="utf-8", errors="replace",
                              timeout=max(120.0, float(max_wall_seconds or 0) + 180.0))
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("agent_v2_timeout") from exc
    out = (proc.stdout or "").strip()
    if proc.returncode != 0 or not out:
        tail = (proc.stderr or proc.stdout or "")[-1200:]
        raise RuntimeError("agent_v2_failed: " + tail.replace("\n", " | "))
    try:
        data = json.loads(out.splitlines()[-1])
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError("agent_v2_bad_json: " + out[-500:]) from exc
    if not data.get("ok"):
        raise RuntimeError("agent_v2_failed: " + str(data.get("error") or ""))
    return data


def run_team(question: str, backend: str = "dry", rounds: int = 1,
             max_tokens: int = 0, max_wall_seconds: float = 0.0) -> dict:
    q = str(question or "").strip()
    if not q:
        raise ValueError("question_required")
    if len(q) > 4000:
        raise ValueError("question_too_long")
    backend = (backend or "dry").strip().lower()
    if backend not in ("dry", "v2"):
        raise ValueError("bad_backend")
    # 默认给 App 侧一个总成本/墙钟上限；调用方显式给值则覆盖。
    if int(max_tokens or 0) <= 0:
        max_tokens = int(os.getenv("DGTF_AGENT_MAX_TOKENS", "80000") or 80000)
    if float(max_wall_seconds or 0) <= 0:
        max_wall_seconds = float(os.getenv("DGTF_AGENT_MAX_WALL", "300") or 300)
    # 串行化真实后端，避免同时多请求放大成本。
    with _LOCK:
        if backend == "v2":
            data = _run_v2_subprocess(q, rounds, max_tokens, max_wall_seconds)
            out = dict(data.get("team") or {})
            usage = dict(data.get("usage") or {})
        else:
            team = _build_team(backend, rounds, max_tokens, max_wall_seconds)
            out = team.run(q)
            usage = {"calls": 0, "tokens": 0}
    return {
        "ok": bool((out.get("total") or {}).get("status") == "done"),
        "schema": "meta_dgtf_app.agent_console.v1",
        "backend": backend,
        "usage": usage,
        "team": out,
    }