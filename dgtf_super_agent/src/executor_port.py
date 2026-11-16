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


ALLOW_ROOTS = ("tmp/", "dgtf_memory/")
MAX_CONTENT = 65536
ACTION_OPS = ("write_file", "append_file", "mkdir", "edit_file",
              "copy_file", "delete_file")


def validate_action(action: dict, allow_roots=ALLOW_ROOTS) -> tuple:
    """校验一条结构化动作。返回 (ok, reason)。零成本、纯函数、可单测。"""
    if not isinstance(action, dict):
        return False, "动作必须是对象"
    op = str(action.get("op") or "").strip()
    if op not in ACTION_OPS:
        return False, "op 不在白名单：%s" % (op or "(空)")
    path = str(action.get("path") or "").strip().replace("\\", "/")
    if not path:
        return False, "path 为空"
    if path.startswith("/") or ":" in path:
        return False, "必须是仓库内相对路径"
    if ".." in path.split("/"):
        return False, "不允许 .. 越界"
    if not any(path == r.rstrip("/") or path.startswith(r) for r in allow_roots):
        return False, "路径不在允许范围（%s）" % ", ".join(allow_roots)
    if op in ("write_file", "append_file"):
        content = action.get("content")
        if not isinstance(content, str):
            return False, "content 必须是字符串"
        if len(content.encode("utf-8")) > MAX_CONTENT:
            return False, "content 超过 %d 字节" % MAX_CONTENT
    if op == "edit_file":
        old = action.get("old")
        new = action.get("new")
        if not isinstance(old, str) or not old:
            return False, "edit_file 需要非空 old"
        if not isinstance(new, str):
            return False, "edit_file 需要字符串 new"
        if len(new.encode("utf-8")) > MAX_CONTENT:
            return False, "new 超过 %d 字节" % MAX_CONTENT
    if op == "copy_file":
        src = str(action.get("src") or "").strip().replace("\\", "/")
        if not src:
            return False, "copy_file 需要 src"
        ok_src, why_src = validate_action({"op": "mkdir", "path": src}, allow_roots)
        if not ok_src:
            return False, "src " + why_src
    return True, ""


def apply_action(root, action: dict) -> tuple:
    """执行一条已校验的动作。返回 (ok, note)。"""
    from pathlib import Path as _P
    ok, why = validate_action(action)
    if not ok:
        return False, why
    base = _P(root).resolve()
    target = (base / str(action["path"]).replace("\\", "/")).resolve()
    try:
        target.relative_to(base)
    except Exception:
        return False, "解析后越出工作区"
    op = str(action["op"])
    try:
        if op == "mkdir":
            target.mkdir(parents=True, exist_ok=True)
            return True, "mkdir %s" % action["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        if op == "write_file":
            target.write_text(str(action["content"]), encoding="utf-8")
            return True, "write %s (%d B)" % (action["path"],
                                              len(str(action["content"]).encode("utf-8")))
        if op == "edit_file":
            if not target.is_file():
                return False, "edit_file 目标不存在"
            old = str(action["old"])
            text = target.read_text(encoding="utf-8", errors="replace")
            cnt = text.count(old)
            if cnt != 1:
                return False, "old 命中 %d 次（必须恰好 1 次）" % cnt
            target.write_text(text.replace(old, str(action["new"])), encoding="utf-8")
            return True, "edit %s（1 处）" % action["path"]
        if op == "copy_file":
            src = (base / str(action["src"]).replace("\\", "/")).resolve()
            try:
                src.relative_to(base)
            except Exception:
                return False, "src 越出工作区"
            if not src.is_file():
                return False, "src 不存在"
            target.write_bytes(src.read_bytes())
            return True, "copy %s -> %s" % (action["src"], action["path"])
        if op == "delete_file":
            # 不硬删：移到 dgtf_memory/trash/，保留可追溯
            if not target.exists():
                return False, "目标不存在"
            trash = (base / "dgtf_memory" / "trash").resolve()
            trash.mkdir(parents=True, exist_ok=True)
            dest = trash / ("%d_%s" % (int(__import__("time").time()), target.name))
            target.replace(dest)
            try:
                cleanup_trash(base)
            except Exception:
                pass
            return True, "trash %s -> %s" % (action["path"], dest.relative_to(base))
        with target.open("a", encoding="utf-8") as f:
            f.write(str(action["content"]))
        return True, "append %s" % action["path"]
    except Exception as exc:  # noqa: BLE001
        return False, "%s 失败：%s" % (op, str(exc)[:120])


TRASH_KEEP_DAYS = 14
TRASH_MAX_FILES = 200


def cleanup_trash(root, keep_days: int = TRASH_KEEP_DAYS,
                  max_files: int = TRASH_MAX_FILES) -> int:
    """清理 trash：超过保留天数或超出数量上限的旧文件删掉。返回删除数。"""
    import time as _t
    from pathlib import Path as _P
    base = _P(root).resolve() / "dgtf_memory" / "trash"
    if not base.is_dir():
        return 0
    files = sorted([f for f in base.iterdir() if f.is_file()],
                   key=lambda f: f.stat().st_mtime, reverse=True)
    removed = 0
    cutoff = _t.time() - max(1, int(keep_days)) * 86400
    for i, f in enumerate(files):
        try:
            if i >= int(max_files) or f.stat().st_mtime < cutoff:
                f.unlink()
                removed += 1
        except Exception:
            continue
    return removed


def preview_actions(root, actions, max_stage_bytes: int = 2 * 1024 * 1024) -> list:
    """预览：在临时目录里**串行模拟**整份动作清单，不碰真实工作区。

    为什么要模拟：按当前磁盘逐条判断时，"先写再改"的链式动作会被误判成失败。
    做法：把动作涉及的现存文件复制进临时根（单文件上限 2MB），在临时根上真跑一遍，
    这样既能看到链式结果，又不会改动真实文件。
    """
    import shutil
    import tempfile
    from pathlib import Path as _P
    acts = list(actions or [])
    base = _P(root).resolve()

    ok_flags = []
    for a in acts:
        ok, why = validate_action(a)
        ok_flags.append((ok, why))
    if not all(ok for ok, _ in ok_flags):
        return [{"op": str((a or {}).get("op") or ""), "path": str((a or {}).get("path") or ""),
                 "ok": ok, "why": why, "effect": ""}
                for a, (ok, why) in zip(acts, ok_flags)]

    out = []
    with tempfile.TemporaryDirectory(prefix="sa_preview_") as tmp:
        sim = _P(tmp)
        for a in acts:
            for key in ("path", "src"):
                rel = str(a.get(key) or "").strip().replace("\\", "/")
                if not rel:
                    continue
                src_f = (base / rel)
                dst_f = (sim / rel)
                try:
                    if src_f.is_file() and not dst_f.exists():
                        if src_f.stat().st_size <= max_stage_bytes:
                            dst_f.parent.mkdir(parents=True, exist_ok=True)
                            shutil.copy2(src_f, dst_f)
                except Exception:
                    pass
        for a, (ok0, why0) in zip(acts, ok_flags):
            item = {"op": str(a.get("op") or ""), "path": str(a.get("path") or ""),
                    "ok": True, "why": "", "effect": ""}
            existed = (sim / str(a.get("path") or "")).exists()
            ok, note = apply_action(sim, a)
            item["ok"], item["effect"] = bool(ok), note
            if not ok:
                item["why"] = note
            elif a.get("op") in ("write_file", "append_file", "edit_file", "copy_file"):
                item["effect"] = note + ("（覆盖已有）" if existed and a.get("op") == "write_file" else "")
            out.append(item)
    return out


class ActionExecutor(ExecutorPort):
    """结构化动作：按任务里声明的动作序列逐条执行，不调模型、不花钱。

    动作来源可以是人写的、模板生成的、或从别处"录"下来复用的；
    校验（op 白名单 + 路径白名单 + 大小上限）在执行前完成，所以它是确定性的。
    """
    name = "actions"

    def run(self, state: dict, timeout_s: float = 90.0) -> StepResult:
        acts = list(state.get("actions") or [])
        i = int(state.get("step") or 0)
        if i >= len(acts):
            return StepResult(True, True, "没有更多动作")
        a = acts[i]
        ok, note = apply_action(str(state.get("root") or "."), a)
        return StepResult(ok, ok, note)


class DSHExecutor(ExecutorPort):
    """读写：交给 DSH（它有工具链）。DSH 自己的权限设置是真正的闸门。"""
    name = "dsh"

    def available(self, state: dict) -> bool:
        try:
            from . import dsh_client
            return bool(dsh_client.available(timeout=2))
        except Exception:
            return False

    def run(self, state: dict, timeout_s: float = 90.0) -> StepResult:
        from . import dsh_client
        goal = str(state.get("goal") or "")
        try:
            r = dsh_client.submit(goal, timeout=float(timeout_s or 90))
        except Exception as exc:  # noqa: BLE001
            return StepResult(False, False, "DSH 执行失败：%s" % str(exc)[:160])
        answer = str((r or {}).get("answer") or "")
        return StepResult(bool(r.get("ok")), bool(answer.strip()),
                          "dsh %s" % ((r or {}).get("mode") or "?"), answer)


class RemoteExecutor(ExecutorPort):
    """读写：远程 OpenAI 兼容 API（DeepSeek 支持 function calling）。要花钱。"""
    name = "remote"

    def __init__(self, base_url: str = "https://api.deepseek.com/v1",
                 model: str = "deepseek-chat",
                 key_env: str = "Super_Agent_API_KEY",
                 max_steps: int = 3, max_tool_steps: int = 3):
        self.base_url = base_url
        self.model = model
        self.key_env = key_env
        self.max_steps = int(max_steps or 3)
        self.max_tool_steps = int(max_tool_steps or 3)

    def _key(self) -> str:
        """密钥来源：进程环境 → 项目根 .env（只读，不打印）。"""
        import os
        for name in (self.key_env, "DEEPSEEK_API_KEY", "DGTF_API_KEY"):
            v = str(os.getenv(name) or "").strip()
            if v:
                return v
        try:
            from pathlib import Path as _P
            env = _P(__file__).resolve().parents[2] / ".env"
            if env.is_file():
                for line in env.read_text(encoding="utf-8", errors="replace").splitlines():
                    s = line.strip()
                    if not s or s.startswith("#") or "=" not in s:
                        continue
                    k, v = s.split("=", 1)
                    k = k.strip().replace("export ", "")
                    v = v.strip().strip('"').strip("'")
                    if k in (self.key_env, "DEEPSEEK_API_KEY", "DGTF_API_KEY") and v:
                        os.environ[self.key_env] = v   # 供 OpenAICompatibleClient 读取
                        return v
        except Exception:
            pass
        return ""

    def available(self, state: dict) -> bool:
        return bool(self._key())

    def run(self, state: dict, timeout_s: float = 90.0) -> StepResult:
        from .autonomous import run_autonomous
        from .llm import OpenAICompatibleClient
        key = self._key()
        if not key:
            return StepResult(False, False, "缺少远端密钥（%s）" % self.key_env)
        llm = OpenAICompatibleClient(base_url=self.base_url, model=self.model,
                                     api_key_env=self.key_env, timeout=120.0)
        events = []
        try:
            res = run_autonomous(str(state.get("goal") or ""), llm,
                                 str(state.get("root") or "."), events.append,
                                 permission=WORKSPACE_WRITE,
                                 max_steps=self.max_steps,
                                 max_tool_steps=self.max_tool_steps,
                                 max_wall_seconds=float(timeout_s or 90),
                                 self_review=False, model=self.model)
        except Exception as exc:  # noqa: BLE001
            return StepResult(False, False, "远程执行异常：%s" % str(exc)[:160])
        total = (res or {}).get("total") or {}
        status = str(total.get("status") or "")
        answer = str(total.get("answer") or "")
        return StepResult(status == "done", bool(answer.strip()),
                          "remote %s" % (status or "?"), answer)


_REGISTRY = {DryRunExecutor.name: DryRunExecutor, ActionExecutor.name: ActionExecutor,
             MissionExecutor.name: MissionExecutor,
             AutonomousExecutor.name: AutonomousExecutor}


def pick(state: dict) -> ExecutorPort:
    """按任务属性选执行器（纯函数，可单测）。"""
    if state.get("dry_run"):
        return DryRunExecutor()
    if state.get("actions"):
        return ActionExecutor()
    want = str(state.get("executor") or "").strip().lower()
    if want in ("dsh", "remote", "mission", "local"):
        if want == "dsh":
            return DSHExecutor()
        if want == "remote":
            return RemoteExecutor(max_steps=int(state.get("step_max_steps") or 3),
                                  max_tool_steps=int(state.get("step_max_tools") or 3))
        if want == "local":
            return AutonomousExecutor(max_steps=int(state.get("step_max_steps") or 3),
                                      max_tool_steps=int(state.get("step_max_tools") or 3))
        return MissionExecutor()
    perm = str(state.get("permission") or READ_ONLY)
    if perm == WORKSPACE_WRITE:
        # 写路径优先 DSH（工具链现成、本机）；DSH 不在再试远端 API；都不行才退回本地（会失败但留痕）
        for cand in (DSHExecutor(),
                     RemoteExecutor(max_steps=int(state.get("step_max_steps") or 3),
                                    max_tool_steps=int(state.get("step_max_tools") or 3))):
            if cand.available(state):
                return cand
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
