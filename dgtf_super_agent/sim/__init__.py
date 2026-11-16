"""Super Agent 仿真台（P1）。

目标：不依赖 DSH / 不花钱 / 不看系统时钟，把 SA 的决策与策略层跑成可重放的批。
入口：
    python -m dgtf_super_agent.sim.runner --selftest
    python -m dgtf_super_agent.sim.runner --matrix --json-out docs/sim_report_latest.json
"""
from __future__ import annotations

SIM_VERSION = "0.1.0"

__all__ = ["SIM_VERSION"]
