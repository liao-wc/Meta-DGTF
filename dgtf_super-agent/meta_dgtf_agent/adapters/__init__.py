"""V2 骨架适配层（不把 Agent 绑死在 dgtf_v2 上）。"""
from .v2_plane import V2PlaneBridge, V2StepExecutor
__all__ = ["V2PlaneBridge", "V2StepExecutor"]
