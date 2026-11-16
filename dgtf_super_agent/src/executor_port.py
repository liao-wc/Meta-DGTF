"""执行器端口：把"跑一步"从驱动里拆出来，按权限选实现。

三种实现：
- `DryRunExecutor`      演练，不碰模型/文件（零成本，验链路）
- `MissionExecutor`     只读：投一条本地 mission（deterministic，零 API）
- `AutonomousExecutor`  读写：调 `autonomous.run_autonomous`，带 permission 与工具层

选择规则（`pick`）：
    dry_run             → DryRun
    permission=read-only→ Mission
    permission=workspace-write → Autonomous（llm 不可用则退回 Mission，并把原因写进 note）
    DSH 在跑且 prefer_dsh → 仍走 Mission（DSH 只作为 external tool，不接管整步）

为什么要有这一层：驱动只该知道"这一步成功/失败/有没有进展"，不该知道
是本地模型、mission 队列还是 DSH 在干活。加一种执行方式 = 加一个实现，不改驱动。
"""
from __future__ import annotations

from dataclasses import dataclass

READ_ONLY = "read-only"
WORKSPACE_WRITE = "workspace-write"


@dataclass
class StepResult:
    ok: bool = False
    progress: bool = False
    note: str = ""
    output: str = ""

    def as_dict(self) -> dict:
        return {"ok": bool(self.ok), "progress": bool(self.progress),
                "note": str(self.note), "output": str(self.output)[:4000]}


class ExecutorPort:
    name = "base"

    def available(self, state: dict) -> bool:
        return True

    def run(self, state: dict, timeout_s: float = 90.0) -> StepResult:
        raise NotImplementedError


class DryRunExecutor(ExecutorPort):
    """演练：只证明链路通。"""
    name = "dry_run"

    def run(self, state: dict, timeout_s: float = 90.0) -> StepResult:
        import time
        time.sleep(0.05)
        return StepResult(True, True, "dry-run 步")


class MissionExecutor(ExecutorPort):
    """只读：投一条本地 mission，等终态。零 API 成本。"""
    name = "mission"

    def available(self, state: dict) -> bool:
        try:
            from dgtf_app.agent_console import local_autonomy_mission  # noqa: F401
            return True
        except Exception:
            return False

    def run(self, state: dict, timeout_s: float = 90.0) -> StepResult:
        from .autonomy_driver import step_local_mission
        r = step_local_mission(state, timeout_s) or {}
        return StepResult(bool(r.get("ok")), bool(r.get("progress")),
                          str(r.get("note") or ""))


class AutonomousExecutor(ExecutorPort):
    """读写：走 SA 的自主执行器（工具层 + 权限）。"""
    name = "autonomous"

    def __init__(self, max_steps: int = 3, max_tool_steps: int = 3,
                 llm_base_url: str = "http://127.0.0.1:8773/v1",
                 llm_model: str = "local"):
        self.max_steps = int(max_steps or 3)
        self.max_tool_steps = int(max_tool_steps or 3)
        self.llm_base_url = str(llm_base_url or "")
        self.llm_model = str(llm_model or "local")

    def _llm(self):
        from .llm import OpenAICompatibleClient
        return OpenAICompatibleClient(base_url=self.llm_base_url,
                                      model=self.llm_model,
                                      api_key_env="DGTF_LOCAL_KEY",
                                      timeout=120.0)

    def available(self, state: dict) -> bool:
        try:
            from .autonomy_driver import probe_local_model
            return bool(probe_local_model())
        except Exception:
            return False

    def run(self, state: dict, timeout_s: float = 90.0) -> StepResult:
        from .autonomous import run_autonomous
        try:
            llm = self._llm()
        except Exception as exc:  # noqa: BLE001
            return StepResult(False, False, "llm 不可用：%s" % str(exc)[:120])
        events = []
        try:
            res = run_autonomous(
                str(state.get("goal") or ""), llm, str(state.get("root") or "."),
                events.append,
                permission=str(state.get("permission") or WORKSPACE_WRITE),
                max_steps=self.max_steps, max_tool_steps=self.max_tool_steps,
                max_wall_seconds=float(timeout_s or 90), self_review=False,
                model=self.llm_model)
        except Exception as exc:  # noqa: BLE001
            return StepResult(False, False, "执行异常：%s" % str(exc)[:160])
        total = (res or {}).get("total") or {}
        status = str(total.get("status") or (res or {}).get("status") or "")
        answer = str(total.get("answer") or (res or {}).get("answer") or "")
        if not status:
            return StepResult(False, False, "执行器未返回状态（out.total 缺失）", "")
        if answer.strip().startswith("{"):
            # 本地模型常见：把内部 JSON 当答案吐回来，说明它没走工具，也就没有真实动作。
            return StepResult(False, False, "模型只回了 JSON，未产生工具动作", answer)
        return StepResult(status == "done", bool(answer.strip()),
                          "autonomous %s" % status, answer)


_REGISTRY = {DryRunExecutor.name: DryRunExecutor,
             MissionExecutor.name: MissionExecutor,
             AutonomousExecutor.name: AutonomousExecutor}


def pick(state: dict) -> ExecutorPort:
    """按任务属性选执行器（纯函数，可单测）。"""
    if state.get("dry_run"):
        return DryRunExecutor()
    perm = str(state.get("permission") or READ_ONLY)
    if perm == WORKSPACE_WRITE:
        ex = AutonomousExecutor(max_steps=int(state.get("step_max_steps") or 3),
                                max_tool_steps=int(state.get("step_max_tools") or 3))
        if ex.available(state):
            return ex
        # 模型不可用时退回只读，并在 note 里留痕（不静默降级）
        ex2 = MissionExecutor()
        ex2._fallback_note = "写权限执行器不可用，退回只读"  # type: ignore[attr-defined]
        return ex2
    return MissionExecutor()


def run_step(state: dict, timeout_s: float = 90.0) -> StepResult:
    """驱动默认入口：选执行器并跑一步。"""
    ex = pick(state)
    res = ex.run(state, timeout_s)
    note = getattr(ex, "_fallback_note", "")
    if note:
        res.note = (note + "；" + res.note)[:200]
    return res
