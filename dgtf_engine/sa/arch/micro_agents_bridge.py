# -*- coding: utf-8 -*-
"""microAgents 编排桥（可选，2026-11-27）

microAgents 0.1.0 的真实 API 很小：`MicroAgent(llm, prompt, toolsList)` 只提供
`register_tool` / `get_tools_schema`，**没有 run**。所以它不是完整编排器，
链接里"路由逻辑在端到端脚本给出骨架"是对的。

本桥把它接成 SA 的**可选工具编排视图**：
  - 把 SA 现有的 `app_tools.TOOLS`（OpenAI function schema）转成 microAgents Tool
  - 用 `get_tools_schema()` 产出统一工具清单（同源读数）
  - LLM 指向现有 hybrid 链路（8081 Forge 或 8773 shim），不新增外部调用

**红线**：
1. 不改 SA 的实际 dispatch / LLM 调用；这里只做 schema 适配和只读快照。
2. `MICRO_AGENTS_BRIDGE=0` 时全部返回空，零行为变化。
3. 缺包不报错，只报 available=False。

用法：
    from dgtf_super_agent.src.dgtf_arch import micro_agents_bridge as mab
    snap = mab.snapshot()          # 工具清单 + LLM 端点
    tools = mab.build_tools()      # microAgents Tool 列表
"""
from __future__ import annotations

import os
from typing import Any

DEFAULT_BASE = "http://127.0.0.1:8081/v1"


def enabled() -> bool:
    v = str(os.getenv("MICRO_AGENTS_BRIDGE", "1")).strip().lower()
    return v not in ("0", "false", "off", "no")


def base_url() -> str:
    return os.getenv("DGTF_HYBRID_FORGE_URL", DEFAULT_BASE).rstrip("/")


def _import():
    try:
        import microAgents
        from microAgents import LLM, MicroAgent, Tool
        return microAgents, LLM, MicroAgent, Tool
    except Exception:
        return None, None, None, None


def _openai_tools() -> list[dict]:
    try:
        from dgtf_engine.sa.arch import app_tools
        return list(getattr(app_tools, "TOOLS", []) or [])
    except Exception:
        try:
            from dgtf_super_agent.src.dgtf_arch import app_tools
            return list(getattr(app_tools, "TOOLS", []) or [])
        except Exception:
            return []


def _noop(name: str):
    def _f(**kwargs):
        return {"tool": name, "status": "not_executed", "note": "schema only"}
    _f.__name__ = name
    return _f


def build_tools() -> list[Any]:
    """OpenAI tool schema → microAgents Tool（只建 schema，不执行）。"""
    if not enabled():
        return []
    _mod, _llm, _ma, Tool = _import()
    if Tool is None:
        return []
    out = []
    for t in _openai_tools():
        try:
            fn = t.get("function") or {}
            name = str(fn.get("name") or "tool")
            out.append(Tool(description=str(fn.get("description") or "")[:300],
                            func=_noop(name), name=name))
        except Exception:
            continue
    return out


def snapshot() -> dict:
    mod, LLM, MicroAgent, Tool = _import()
    tools = build_tools()
    schema = {}
    if MicroAgent is not None and tools:
        try:
            llm = LLM(base_url=base_url(), api_key="local-shim", model="local",
                      max_tokens=64)
            agent = MicroAgent(llm=llm, prompt="DNT/SA 工具编排视图",
                               toolsList=tools)
            schema = agent.get_tools_schema() or {}
        except Exception as e:
            schema = {"error": f"{type(e).__name__}: {str(e)[:120]}"}
    return {
        "enabled": enabled(),
        "available": mod is not None,
        "version": getattr(mod, "__version__", "?") if mod else None,
        "base_url": base_url(),
        "n_sa_tools": len(_openai_tools()),
        "n_micro_tools": len(tools),
        "schema": schema,
    }


if __name__ == "__main__":
    import json
    print(json.dumps(snapshot(), ensure_ascii=False, indent=2))
