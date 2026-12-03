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

动作型任务（state.actions）走 `ActionExecutor`：不调模型，逐条执行确定性动作。
`run_cmd` 也在其中，但它受**四重硬约束**（命令白名单 / 超时杀进程 / 输出截断 /
固定工作目录 + 最小环境），见 `CMD_RULES` 与 `resolve_cmd`。
"""
from __future__ import annotations

from dataclasses import dataclass, field

READ_ONLY = "read-only"
WORKSPACE_WRITE = "workspace-write"


@dataclass
class StepResult:
    ok: bool = False
    progress: bool = False
    note: str = ""
    output: str = ""
    plan_ms: int = 0
    backend: str = ""
    attempts: list = field(default_factory=list)
    # 执行器原始结果（例如 run_autonomous 的 total/synthesis），
    # 供架构层读取四层过程；不进入 as_dict，避免污染现有 JSON 契约。
    raw: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {"ok": bool(self.ok), "progress": bool(self.progress),
                "note": str(self.note), "output": str(self.output)[:4000],
                "plan_ms": int(self.plan_ms or 0),
                "backend": str(self.backend or ""),
                "attempts": list(self.attempts or [])[:6]}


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
        from dgtf_super_agent.src.autonomy_driver import step_local_mission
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
        from dgtf_engine.sa.llm import OpenAICompatibleClient
        return OpenAICompatibleClient(base_url=self.llm_base_url,
                                      model=self.llm_model,
                                      api_key_env="DGTF_LOCAL_KEY",
                                      timeout=120.0)

    def available(self, state: dict) -> bool:
        try:
            from dgtf_super_agent.src.autonomy_driver import probe_local_model
            return bool(probe_local_model())
        except Exception:
            return False

    def run(self, state: dict, timeout_s: float = 90.0) -> StepResult:
        from dgtf_super_agent.src.autonomous import run_autonomous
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
                instructions=str(state.get("instructions") or ""),
                approval_mode=str(state.get("approval_mode") or "never"),
                model=self.llm_model, plan_only=bool(state.get("plan_only")))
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
ACTION_OPS = ("read_file", "list_dir", "status_probe", "window_list",
              "process_list", "disk_probe", "system_probe", "screenshot",
              "web_fetch", "office_read", "local_answer", "app_launch",
              "context_probe", "write_file", "append_file", "mkdir",
              "edit_file", "copy_file", "delete_file", "run_cmd")
READ_ONLY_OPS = ("read_file", "list_dir", "status_probe", "window_list",
                 "process_list", "disk_probe", "system_probe", "screenshot",
                 "web_fetch", "office_read", "local_answer", "context_probe")
READ_ONLY_EXTRA_ROOTS = ("docs/",)
READ_ONLY_CMD_PREFIXES = (
    ("git", ("status",)), ("git", ("rev-parse",)),
    ("git", ("ls-files",)), ("git", ("log",)), ("git", ("show",)),
    ("git", ("diff", "--stat")), ("git", ("diff", "--name-only")),
    ("python", ("--version",)), ("py", ("--version",)),
    ("node", ("--version",)),
)


# ── 跑命令（run_cmd）────────────────────────────────────────────────
# 四条硬约束，缺一不可：
#   1. 命令白名单：只放"验证类"命令（编译检查 / 只读 git / 语法检查），程序+子命令双匹配；
#   2. 超时：默认 30s，超时连进程树一起杀（不留孤儿）；
#   3. 输出截断：stdout/stderr 各自 ≤8KB，保留头尾（头有第一个错，尾有最后结论）；
#   4. 固定工作目录 + 最小环境：cwd 永远是工作区根；环境变量走白名单，密钥类一律不透传。
# 不经过 shell（shell=False），管道/重定向/通配符一概不可用 —— 这是故意的。
CMD_TIMEOUT_DEFAULT = 30.0
CMD_TIMEOUT_MAX = 120.0
CMD_OUT_LIMIT = 8192
CMD_TAIL_KEEP = 1536
CMD_MAX_LEN = 512
CMD_MAX_ARGS = 32

CMD_RULES = (
    ("python", ("-m", "py_compile"), "语法编译检查"),
    ("python", ("-m", "compileall"), "批量编译检查"),
    ("python", ("-m", "json.tool"), "JSON 校验（只读）"),
    ("python", ("--version",), "查版本"),
    ("py", ("-m", "py_compile"), "语法编译检查"),
    ("py", ("-m", "compileall"), "批量编译检查"),
    ("py", ("--version",), "查版本"),
    ("git", ("status",), "工作区状态（只读）"),
    ("git", ("rev-parse",), "取引用/根目录（只读）"),
    ("git", ("ls-files",), "列已跟踪文件（只读）"),
    ("git", ("log",), "提交历史（只读）"),
    ("git", ("show",), "查看对象（只读）"),
    ("git", ("diff", "--stat"), "改动统计（只读）"),
    ("git", ("diff", "--name-only"), "改动文件列表（只读）"),
    ("node", ("--check",), "JS 语法检查"),
    ("node", ("--version",), "查版本"),
)

# 就算某天有人往 CMD_RULES 里加规则，这些程序也永不放行
CMD_DENY_PROGS = ("rm", "del", "erase", "rd", "rmdir", "format", "mkfs", "dd",
                  "shutdown", "reboot", "taskkill", "kill", "pkill", "reg",
                  "schtasks", "certutil", "bitsadmin", "chmod", "chown", "sudo",
                  "cmd", "powershell", "pwsh", "bash", "sh", "zsh", "cscript",
                  "wscript", "mshta", "rundll32", "curl", "wget", "nc", "ssh",
                  "scp", "pip", "pip3", "npm", "npx", "yarn", "pnpm")

# 会写文件 / 会去执行别的程序的参数：落在白名单子命令里也要拒
CMD_DENY_FLAGS = ("--output", "--exec", "--upload-pack", "--receive-pack",
                  "--open-files-in-pager", "--config", "--config-env",
                  "--ext-diff", "--textconv", "--no-index", "-O")

# 命令串里出现这些字符一律拒绝：没有 shell，它们不会生效，但不该给人错觉
CMD_META = (";", "|", "&", ">", "<", "`", "$", "\n", "\r")

# 只带够程序跑起来的最小环境；密钥类变量因为按白名单挑，天然被挡在外面
ENV_KEEP = ("PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP",
            "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "LANG", "LC_ALL",
            "PROCESSOR_ARCHITECTURE", "NUMBER_OF_PROCESSORS")


def build_env() -> dict:
    """最小环境：按白名单挑变量 + 关掉分页/交互/颜色。"""
    import os
    env = {}
    for k in ENV_KEEP:
        v = os.environ.get(k)
        if v:
            env[k] = v
    env.update({"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8",
                "GIT_PAGER": "cat", "PAGER": "cat",
                "GIT_TERMINAL_PROMPT": "0", "NO_COLOR": "1"})
    return env


def _split_cmd(text) -> list:
    """按空白/引号切参数。posix=False 保留反斜杠，Windows 路径不会被打碎。"""
    import shlex
    try:
        toks = shlex.split(str(text or ""), posix=False)
    except Exception:
        return []
    out = []
    for t in toks:
        if len(t) >= 2 and t[0] == t[-1] and t[0] in ("'", '"'):
            t = t[1:-1]
        out.append(t)
    return out


def resolve_cmd(action: dict) -> tuple:
    """把 run_cmd 动作解析成 argv 并过白名单。返回 (ok, reason, argv)。

    纯函数、不执行；validate / preview / apply 三处共用这一份判定，
    避免"校验放行、执行时另有一套规则"的两处定义。
    """
    if not isinstance(action, dict):
        return False, "动作必须是对象", []
    argv = action.get("argv")
    if isinstance(argv, (list, tuple)):
        argv = [str(x) for x in argv]
    else:
        raw = str(action.get("cmd") or "").strip()
        if not raw:
            return False, "run_cmd 需要 cmd 或 argv", []
        for ch in CMD_META:
            if ch in raw:
                return False, "不支持 shell 语法（发现 %r）" % ch, []
        argv = _split_cmd(raw)
    if not argv:
        return False, "命令解析为空（引号是否配对？）", []
    if len(argv) > CMD_MAX_ARGS:
        return False, "参数过多（%d > %d）" % (len(argv), CMD_MAX_ARGS), []
    if len(" ".join(argv)) > CMD_MAX_LEN:
        return False, "命令过长（>%d 字符）" % CMD_MAX_LEN, []
    prog = argv[0].replace("\\", "/").split("/")[-1].lower()
    if prog.endswith(".exe"):
        prog = prog[:-4]
    if prog in CMD_DENY_PROGS:
        return False, "程序被禁止：%s" % prog, []
    hit = False
    for name, prefix, _desc in CMD_RULES:
        if prog == name and tuple(argv[1:1 + len(prefix)]) == prefix:
            hit = True
            break
    if not hit:
        return False, "不在命令白名单：%s %s" % (prog, " ".join(argv[1:3])), []
    for tok in argv[1:]:
        low = tok.lower()
        for bad in CMD_DENY_FLAGS:
            if low == bad or low.startswith(bad + "="):
                return False, "参数被禁止：%s" % tok, []
            if bad.startswith("-") and not bad.startswith("--") and low.startswith(bad.lower()):
                return False, "参数被禁止：%s" % tok, []
    return True, "", argv


def check_paths(root, argv) -> tuple:
    """命令参数里出现的路径必须落在工作区内。返回 (ok, reason)。

    白名单只挡"程序 + 子命令"，挡不住 `py_compile ../outside.py` 这类**参数越界**
    —— 那会把 __pycache__ 写到工作区外面。所以执行侧再按 root 校一遍。
    """
    from pathlib import Path as _P
    base = _P(root).resolve()
    for tok in list(argv or [])[1:]:
        t = str(tok)
        if not t or t == "-" or t.startswith("-"):
            continue
        norm = t.replace("\\", "/")
        if norm.startswith("/") or (len(norm) > 1 and norm[1] == ":" and norm[0].isalpha()):
            return False, "参数里有绝对路径：%s" % t
        if ".." in norm.split("/"):
            return False, "参数里有 .. 越界：%s" % t
        try:
            (base / norm).resolve().relative_to(base)
        except Exception:
            return False, "参数路径越出工作区：%s" % t
    return True, ""


def _decode(b) -> str:
    """UTF-8 优先，其次 GBK（Windows 原生工具），都不行就替换式解码。"""
    data = b or b""
    for enc in ("utf-8", "gbk"):
        try:
            return data.decode(enc)
        except Exception:
            continue
    return data.decode("utf-8", errors="replace")


def _truncate(text, limit: int = CMD_OUT_LIMIT) -> tuple:
    """超长输出保留头尾。返回 (text, dropped_chars)。"""
    s = str(text or "")
    limit = int(limit)
    if len(s) <= limit:
        return s, 0
    # limit 很小时尾部不能把整份额度吃掉（否则"截断"反而变长）
    tail_n = min(CMD_TAIL_KEEP, max(0, limit // 3))
    head = max(0, limit - tail_n)
    dropped = len(s) - head - tail_n
    return s[:head] + "\n…（已省略 %d 字符）…\n" % dropped + s[-tail_n:], dropped


def _kill_tree(proc) -> None:
    """杀进程；Windows 上连子进程一起杀（不赌命令不派生）。"""
    import os
    import subprocess
    if os.name == "nt":
        try:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=5, creationflags=0x08000000)
            return
        except Exception:
            pass
    try:
        proc.kill()
    except Exception:
        pass


def run_argv(root, argv, timeout_s: float = CMD_TIMEOUT_DEFAULT) -> dict:
    """真跑一条命令。**调用方必须先过 resolve_cmd**（本函数不做白名单判定）。

    返回 dict：ok / rc / timed_out / timeout_s / stdout / stderr / output / dropped / ms。
    """
    import os
    import subprocess
    import time as _t
    from pathlib import Path as _P
    base = _P(root).resolve()
    # 下限 0.2s：再小就没法观察了；但别再往上抬 —— 悄悄放大用户给的超时是隐患
    t = max(0.2, min(float(timeout_s or CMD_TIMEOUT_DEFAULT), CMD_TIMEOUT_MAX))
    flags = 0x08000000 if os.name == "nt" else 0   # CREATE_NO_WINDOW：App 无窗口，别弹控制台
    t0 = _t.time()
    try:
        proc = subprocess.Popen([str(x) for x in argv], cwd=str(base), env=build_env(),
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, shell=False, creationflags=flags)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "rc": -1, "timed_out": False, "timeout_s": t,
                "stdout": "", "stderr": "", "output": "启动失败：%s" % str(exc)[:200],
                "dropped": 0, "ms": int((_t.time() - t0) * 1000)}
    timed_out = False
    try:
        out_b, err_b = proc.communicate(timeout=t)
    except subprocess.TimeoutExpired:
        timed_out = True
        _kill_tree(proc)
        try:
            out_b, err_b = proc.communicate(timeout=3)
        except Exception:
            out_b, err_b = b"", b""
    out_s, drop_o = _truncate(_decode(out_b))
    err_s, drop_e = _truncate(_decode(err_b))
    combined = out_s
    if err_s.strip():
        combined = (out_s + "\n[stderr]\n" + err_s).strip()
    ms = int((_t.time() - t0) * 1000)
    rc = -1 if timed_out else int(proc.returncode if proc.returncode is not None else -1)
    return {"ok": (not timed_out) and rc == 0, "rc": rc, "timed_out": timed_out,
            "timeout_s": t, "stdout": out_s, "stderr": err_s,
            "output": _truncate(combined)[0], "dropped": drop_o + drop_e, "ms": ms}


def run_cmd(root, action: dict, detail: dict = None) -> tuple:
    """执行一条 run_cmd 动作。返回 (ok, note)；detail 可选，带出完整读数。"""
    ok, why, argv = resolve_cmd(action)
    if not ok:
        return False, why
    try:
        t = float(action.get("timeout_s") if action.get("timeout_s") is not None
                  else CMD_TIMEOUT_DEFAULT)
    except Exception:
        return False, "timeout_s 必须是数字"
    okp, whyp = check_paths(root, argv)
    if not okp:
        return False, whyp
    r = run_argv(root, argv, t)
    if detail is not None:
        detail.update(r)
    cmd_s = " ".join(argv)
    extra = ("，截断 %d 字符" % r["dropped"]) if r["dropped"] else ""
    if r["timed_out"]:
        return False, "命令超时（%.0fs）已杀：%s" % (r["timeout_s"], cmd_s[:160])
    if r["rc"] != 0:
        head = (r["output"] or "").replace("\n", " ")[:200]
        return False, "%s 退出码 %d（%dms%s）：%s" % (cmd_s[:160], r["rc"], r["ms"], extra, head)
    return True, "%s rc=0（%dms，输出 %d 字符%s）" % (cmd_s[:160], r["ms"],
                                                 len(r["output"]), extra)


def validate_action(action: dict, allow_roots=ALLOW_ROOTS) -> tuple:
    """校验一条结构化动作。返回 (ok, reason)。零成本、纯函数、可单测。"""
    if not isinstance(action, dict):
        return False, "动作必须是对象"
    op = str(action.get("op") or "").strip()
    if op not in ACTION_OPS:
        return False, "op 不在白名单：%s" % (op or "(空)")
    if op in ("run_cmd", "status_probe", "window_list", "process_list",
              "disk_probe", "system_probe", "screenshot", "web_fetch",
              "office_read", "local_answer", "app_launch", "context_probe"):
        # 这两类没有 path；run_cmd 另走命令白名单。
        if op == "run_cmd":
            okc, whyc, _argv = resolve_cmd(action)
            return (True, "") if okc else (False, whyc)
        return True, ""
    path = str(action.get("path") or "").strip().replace("\\", "/")
    if not path:
        return False, "path 为空"
    if path.startswith("/") or ":" in path:
        return False, "必须是仓库内相对路径"
    if ".." in path.split("/"):
        return False, "不允许 .. 越界"
    _roots_eff = tuple(allow_roots)
    if op in READ_ONLY_OPS:
        _roots_eff = tuple(allow_roots) + tuple(READ_ONLY_EXTRA_ROOTS)
    if not any(path == r.rstrip("/") or path.startswith(r) for r in _roots_eff):
        return False, "路径不在允许范围（%s）" % ", ".join(_roots_eff)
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


def is_read_only_action(action: dict) -> bool:
    """True only for pure-read actions (read_file / safe run_cmd)."""
    if not isinstance(action, dict):
        return False
    op = str(action.get("op") or "")
    if op in READ_ONLY_OPS:
        return True
    if op != "run_cmd":
        return False
    ok, _why, argv = resolve_cmd(action)
    if not ok or not argv:
        return False
    prog = argv[0].replace("\\", "/").split("/")[-1].lower()
    if prog.endswith(".exe"):
        prog = prog[:-4]
    for name, prefix in READ_ONLY_CMD_PREFIXES:
        if prog == name and tuple(argv[1:1 + len(prefix)]) == prefix:
            return True
    return False


def apply_action(root, action: dict, detail: dict = None,
                 permission: str = "workspace-write") -> tuple:
    """执行一条已校验的动作。返回 (ok, note)。

    `detail` 是**纯增量**出口：run_cmd 把 rc/stdout/stderr 等读数填进去，
    其它动作不碰它 —— 老调用点一个都不用改。
    """
    from pathlib import Path as _P
    if (str(permission or "") == "read-only"
            and not is_read_only_action(action or {})):
        return False, "read_only_permission"
    ok, why = validate_action(action)
    if not ok:
        return False, why
    if str(action.get("op") or "") == "run_cmd":
        return run_cmd(root, action, detail=detail)
    base = _P(root).resolve()
    if str(action.get("op") or "") == "context_probe":
        try:
            from dgtf_super_agent.src import sa_desktop_mcp as _dm_cp
            _ctx_cp = _dm_cp.DISPATCH["desktop_context"]({})
        except Exception as _exc_cp:  # noqa: BLE001
            return False, "context_probe 失败：%s" % str(_exc_cp)[:160]
        _fg_cp = _ctx_cp.get("foreground") or {}
        _cur_cp = _ctx_cp.get("cursor") or {}
        _sum = ("前台窗口：%s（%s）\n光标：(%s,%s)\n"
                "剪贴板头部：%s\n自主状态：%s" % (
                    str(_fg_cp.get("title") or ""),
                    str(_fg_cp.get("process") or ""),
                    _cur_cp.get("x"), _cur_cp.get("y"),
                    str(_ctx_cp.get("clipboard_head") or "")[:300],
                    str((_ctx_cp.get("autonomy") or {}).get("state") or "")))
        if detail is not None:
            detail["output"] = _sum
            detail["foreground"] = _fg_cp
            detail["cursor"] = _cur_cp
            detail["clipboard_head"] = _ctx_cp.get("clipboard_head")
        return True, _sum
    if str(action.get("op") or "") == "app_launch":
        _app_al = str(action.get("app") or "").strip()
        if not _app_al:
            return False, "app_launch 需要 app"
        try:
            from dgtf_super_agent.src import sa_desktop_mcp as _dm_al
            _res_al = _dm_al.DISPATCH["desktop_app_launch"]({"app": _app_al})
        except Exception as _exc_al:  # noqa: BLE001
            return False, "app_launch 失败：%s" % str(_exc_al)[:160]
        _sum = "已启动应用：%s\n%s" % (_app_al, str(_res_al)[:500])
        if detail is not None:
            detail["output"] = _sum
            detail["app"] = _app_al
            detail["ok"] = bool(_res_al.get("ok"))
        return bool(_res_al.get("ok")), _sum
    if str(action.get("op") or "") == "local_answer":
        _q_la = str(action.get("question") or action.get("text") or "").strip()
        if not _q_la:
            return False, "local_answer 需要 question"
        try:
            from dgtf_engine.sa.backend_impls import LocalHybridBackend as _LHB_la
            _r_la = _LHB_la().run(_q_la, {})
            _ans_la = str(getattr(_r_la, "answer", "") or "").strip()
            _ok_la = bool(getattr(_r_la, "ok", False) and _ans_la)
        except Exception as _exc_la:  # noqa: BLE001
            return False, "local_answer 失败：%s" % str(_exc_la)[:160]
        _sum = "本地回答（%s）：\n%s" % (
            str(getattr(_r_la, "note", "") or "local_hybrid"),
            _ans_la[:1200])
        if detail is not None:
            detail["output"] = _sum
            detail["question"] = _q_la
            detail["answer"] = _ans_la
            detail["verified"] = bool(_ok_la)
        return bool(_ok_la), _sum
    if str(action.get("op") or "") == "office_read":
        _path_orf = str(action.get("path") or "").strip()
        if not _path_orf:
            return False, "office_read 需要 path"
        _p_orf = base / _path_orf
        _suf = _p_orf.suffix.lower()
        _app_orf = str(action.get("app") or ("Word" if _suf == ".docx" else "Excel"))
        _val = ""
        _ok_orf = False
        try:
            if _suf == ".docx":
                from docx import Document as _Doc_orf
                _doc = _Doc_orf(str(_p_orf))
                _parts = [str(x.text or "") for x in _doc.paragraphs
                          if str(x.text or "").strip()]
                for _t in _doc.tables:
                    for _row in _t.rows:
                        _parts.append("\t".join(str(c.text or "").strip()
                                                for c in _row.cells))
                _val = "\n".join(_parts)
                _ok_orf = True
            elif _suf in (".xlsx", ".xlsm"):
                import openpyxl as _ox_orf
                _wb = _ox_orf.load_workbook(str(_p_orf), read_only=True,
                                           data_only=True)
                try:
                    _ws = _wb.active
                    _cell = str(action.get("cell") or "A1")
                    _val = str(_ws[_cell].value if _ws[_cell].value is not None else "")
                finally:
                    _wb.close()
                _ok_orf = True
        except Exception:  # noqa: BLE001
            _ok_orf = False
        if not _ok_orf:
            try:
                from dgtf_super_agent.src import sa_desktop_mcp as _dm_orf
                _res_orf = _dm_orf.DISPATCH["desktop_office"]({
                    "app": _app_orf, "action": "read", "path": _path_orf,
                    "cell": str(action.get("cell") or "A1")})
                _val = str(_res_orf.get("value") or _res_orf.get("answer") or "")
                _ok_orf = bool(_res_orf.get("ok"))
            except Exception as _exc_orf:  # noqa: BLE001
                return False, "office_read 失败：%s" % str(_exc_orf)[:160]
        _sum = "Office 读取：%s %s\n%s" % (_app_orf, _path_orf, _val[:800])
        if detail is not None:
            detail["output"] = _sum
            detail["value"] = _val[:4000]
            detail["verified"] = bool(_ok_orf)
        return bool(_ok_orf), _sum
    if str(action.get("op") or "") == "web_fetch":
        _url_wf = str(action.get("url") or "").strip()
        if not _url_wf.lower().startswith(("http://", "https://")):
            return False, "web_fetch 需要 http(s) URL"
        try:
            import re as _re_wf
            import urllib.request as _ur_wf
            _rq = _ur_wf.Request(_url_wf, headers={
                "User-Agent": "Mozilla/5.0 Meta-DGTF-SA"})
            with _ur_wf.urlopen(_rq, timeout=12) as _rs_wf:
                _html_wf = _rs_wf.read(300000).decode("utf-8", "replace")
        except Exception as _exc_wf:  # noqa: BLE001
            return False, "web_fetch 失败：%s" % str(_exc_wf)[:160]
        _tm = _re_wf.search(r"<title[^>]*>(.*?)</title>", _html_wf,
                            _re_wf.S | _re_wf.I)
        _title_wf = (_tm.group(1).strip() if _tm else "")
        _text_wf = _re_wf.sub(r"<script.*?</script>|<style.*?</style>", " ",
                              _html_wf, flags=_re_wf.S | _re_wf.I)
        _text_wf = _re_wf.sub(r"<[^>]+>", " ", _text_wf)
        _text_wf = _re_wf.sub(r"\s+", " ", _text_wf).strip()
        _sum = ("网页已读取：%s\n标题：%s\n正文：%s"
                % (_url_wf, _title_wf or "(无)", _text_wf[:800]))
        if detail is not None:
            detail["output"] = _sum
            detail["url"] = _url_wf
            detail["title"] = _title_wf
            detail["text"] = _text_wf[:4000]
        return True, _sum
    if str(action.get("op") or "") == "screenshot":
        try:
            import time as _t_ss
            from PIL import ImageGrab as _IG_ss
            _dir_ss = base / "dgtf_memory" / "autonomy" / "screenshots"
            _dir_ss.mkdir(parents=True, exist_ok=True)
            _path_ss = _dir_ss / ("mission_%d.png" % int(_t_ss.time()))
            _img_ss = _IG_ss.grab()
            _img_ss.save(str(_path_ss))
        except Exception as _exc_ss:  # noqa: BLE001
            return False, "screenshot 失败：%s" % str(_exc_ss)[:160]
        _sum = "截屏已保存：%s（%dx%d）" % (
            _path_ss, _img_ss.size[0], _img_ss.size[1])
        if detail is not None:
            detail["output"] = _sum
            detail["path"] = str(_path_ss)
            detail["width"] = int(_img_ss.size[0])
            detail["height"] = int(_img_ss.size[1])
        return True, _sum
    if str(action.get("op") or "") == "system_probe":
        try:
            import psutil as _ps_sp
            _cpu_sp = float(_ps_sp.cpu_percent(interval=0.5))
            _mem_sp = _ps_sp.virtual_memory()
            _sum = ("CPU 使用率 %.1f%%；内存 %.2f/%.2fGB（%.1f%%）"
                    % (_cpu_sp, _mem_sp.used / (1024 ** 3),
                       _mem_sp.total / (1024 ** 3), float(_mem_sp.percent)))
        except Exception as _exc_sp:  # noqa: BLE001
            return False, "system_probe 失败：%s" % str(_exc_sp)[:160]
        if detail is not None:
            detail["output"] = _sum
            detail["cpu_percent"] = round(_cpu_sp, 1)
            detail["memory_percent"] = float(_mem_sp.percent)
        return True, _sum
    if str(action.get("op") or "") == "disk_probe":
        import shutil as _sh_du
        try:
            _u = _sh_du.disk_usage(str(base))
        except Exception as _exc_du:  # noqa: BLE001
            return False, "disk_probe 失败：%s" % str(_exc_du)[:160]
        _sum = ("磁盘剩余 %.1fGB / 总 %.1fGB（已用 %.1f%%）"
                % (_u.free / (1024 ** 3), _u.total / (1024 ** 3),
                   (_u.used / _u.total * 100) if _u.total else 0))
        if detail is not None:
            detail["output"] = _sum
            detail["free_gb"] = round(_u.free / (1024 ** 3), 2)
            detail["total_gb"] = round(_u.total / (1024 ** 3), 2)
        return True, _sum
    if str(action.get("op") or "") == "process_list":
        try:
            from dgtf_super_agent.src import sa_desktop_mcp as _dm_pl
            _pr = _dm_pl.DISPATCH["desktop_process"]({})
            _procs = _pr.get("processes") or []
            _lines = ["运行中进程 %d 个（前 30）：" % len(_procs)]
            for _p in _procs[:30]:
                _lines.append("- %s pid=%s mem=%sMB" % (
                    _p.get("name") or _p.get("process") or "?",
                    _p.get("pid"),
                    round(float(_p.get("memory_mb") or _p.get("mem_mb") or 0), 1)))
            _sum = chr(10).join(_lines)
        except Exception as _exc_pl:  # noqa: BLE001
            return False, "process_list 失败：%s" % str(_exc_pl)[:160]
        if detail is not None:
            detail["output"] = _sum
            detail["processes"] = [p.get("name") for p in _procs[:30]]
        return True, "process_list %d 个" % len(_procs)
    if str(action.get("op") or "") == "window_list":
        try:
            from dgtf_super_agent.src import sa_desktop_mcp as _dm_wl
            _wr = _dm_wl.DISPATCH["desktop_context"]({})
            _wins = _wr.get("windows") or []
            _lines = ["可见窗口 %d 个：" % len(_wins)]
            for _w in _wins[:40]:
                _lines.append("- %s [%s,%s,%s,%s]%s" % (
                    _w.get("title") or "?", _w.get("x"), _w.get("y"),
                    _w.get("width"), _w.get("height"),
                    "（当前）" if _w.get("active") else ""))
            _sum = chr(10).join(_lines)
        except Exception as _exc_wl:  # noqa: BLE001
            return False, "window_list 失败：%s" % str(_exc_wl)[:160]
        if detail is not None:
            detail["output"] = _sum
            detail["windows"] = [w.get("title") for w in _wins]
        return True, "window_list %d 个" % len(_wins)
    if str(action.get("op") or "") == "status_probe":
        import json as _json_st
        import time as _time_st
        _mem = base / "dgtf_memory" / "autonomy"
        def _load_hb(_name):
            try:
                _d = _json_st.loads((_mem / _name).read_text(encoding="utf-8"))
                _age = round(_time_st.time() - float(_d.get("ts") or 0), 1)
                return _d, _age
            except Exception:  # noqa: BLE001
                return {}, None
        _d, _age = _load_hb("daemon_heartbeat.json")
        _g, _gage = _load_hb("guardian_heartbeat.json")
        _summary = ("SA 状态：autonomy daemon 心跳 %s 秒前（ticks=%s），"
                    "guard 心跳 %s 秒前（ticks=%s）"
                    % (_age if _age is not None else "?",
                       _d.get("ticks"),
                       _gage if _gage is not None else "?",
                       _g.get("ticks")))
        if detail is not None:
            detail["text"] = _summary
            detail["output"] = _summary
            detail["daemon_heartbeat_age"] = _age
            detail["guard_heartbeat_age"] = _gage
        return True, _summary
    if str(action.get("op") or "") == "list_dir":
        target_ld = (base / str(action["path"]).replace("\\", "/")).resolve()
        try:
            target_ld.relative_to(base)
        except Exception:
            return False, "list_dir 越出工作区"
        if not target_ld.is_dir():
            return False, "list_dir 目标不是目录"
        _names = sorted(x.name for x in target_ld.iterdir())[:200]
        if detail is not None:
            detail["entries"] = _names
            detail["count"] = len(_names)
            detail["output"] = chr(10).join(_names[:200])
        return True, "list %s (%d 项)" % (action["path"], len(_names))
    if str(action.get("op") or "") == "read_file":
        target_ro = (base / str(action["path"]).replace("\\", "/")).resolve()
        try:
            target_ro.relative_to(base)
        except Exception:
            return False, "read_file 越出工作区"
        if not target_ro.is_file():
            return False, "read_file 目标不存在"
        try:
            _txt = target_ro.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:  # noqa: BLE001
            return False, "read_file 失败：%s" % str(exc)[:120]
        if detail is not None:
            detail["content_head"] = _txt[:4000]
            detail["chars"] = len(_txt)
            detail["output"] = _txt[:8000]
        return True, "read %s (%d B)" % (action["path"],
                                          len(_txt.encode("utf-8")))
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
            # 不硬删：移到 dgtf_memory/trash/，保留可追溯 + 可回滚元数据
            if not target.exists():
                return False, "目标不存在"
            trash = (base / "dgtf_memory" / "trash").resolve()
            trash.mkdir(parents=True, exist_ok=True)
            dest = trash / ("%d_%s" % (int(__import__("time").time()), target.name))
            target.replace(dest)
            try:
                import json as _json
                meta = dest.with_name(dest.name + ".json")
                meta.write_text(_json.dumps({
                    "path": str(action["path"]),
                    "ts": __import__("time").time(),
                }, ensure_ascii=False), encoding="utf-8")
            except Exception:
                pass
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


def restore_trash(root, target: str = "") -> tuple:
    """从 trash 回滚最近一条删除，恢复原始路径。返回 (ok, note)。"""
    import json as _json
    from pathlib import Path as _P
    base = _P(root).resolve()
    trash = base / "dgtf_memory" / "trash"
    if not trash.is_dir():
        return False, "trash 不存在"
    metas = sorted([f for f in trash.glob("*.json")],
                   key=lambda f: f.stat().st_mtime, reverse=True)
    for meta in metas:
        try:
            d = _json.loads(meta.read_text(encoding="utf-8"))
            orig = str(d.get("path") or "")
            if target and target not in orig:
                continue
            src = trash / meta.name[:-5]
            if not src.is_file():
                continue
            dest = (base / orig.replace("\\", "/")).resolve()
            try:
                dest.relative_to(base)
            except Exception:
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(src.read_bytes())
            src.unlink(missing_ok=True)
            meta.unlink(missing_ok=True)
            return True, "restore %s" % orig
        except Exception:
            continue
    return False, "没有可恢复的 trash 记录"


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
                    if src_f.is_dir() and not dst_f.exists():
                        # list_dir 需要临时根里有同名目录，
                        # 否则预览会误报“目标不是目录”。
                        dst_f.mkdir(parents=True, exist_ok=True)
                    elif src_f.is_file() and not dst_f.exists():
                        if src_f.stat().st_size <= max_stage_bytes:
                            dst_f.parent.mkdir(parents=True, exist_ok=True)
                            shutil.copy2(src_f, dst_f)
                except Exception:
                    pass
        for a, (ok0, why0) in zip(acts, ok_flags):
            item = {"op": str(a.get("op") or ""), "path": str(a.get("path") or ""),
                    "ok": True, "why": "", "effect": ""}
            if str(a.get("op") or "") == "run_cmd":
                # 预览绝不执行命令：命令仍可能有副作用（写 __pycache__、动索引）
                _argv = resolve_cmd(a)[2]
                item["effect"] = "将执行：%s（预览不执行）" % " ".join(_argv)
                _okp, _whyp = check_paths(root, _argv)
                if not _okp:
                    item["ok"], item["why"] = False, _whyp
                out.append(item)
                continue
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
        det = {}
        ok, note = apply_action(
            str(state.get("root") or "."), a, detail=det,
            permission=str(state.get("permission") or "workspace-write"))
        return StepResult(ok, ok, note, str(det.get("output") or ""))


class DSHExecutor(ExecutorPort):
    """读写：交给 DSH（它有工具链）。DSH 自己的权限设置是真正的闸门。"""
    name = "dsh"

    def available(self, state: dict) -> bool:
        try:
            from dgtf_engine.sa import dsh_client
            return bool(dsh_client.available(timeout=2))
        except Exception:
            return False

    def run(self, state: dict, timeout_s: float = 90.0) -> StepResult:
        from dgtf_engine.sa import dsh_client
        goal = str(state.get("goal") or "")
        try:
            r = dsh_client.submit(goal, timeout=float(timeout_s or 90))
        except Exception as exc:  # noqa: BLE001
            return StepResult(False, False, "DSH 执行失败：%s" % str(exc)[:160])
        answer = str((r or {}).get("answer") or "")
        return StepResult(bool(r.get("ok")), bool(answer.strip()),
                          "dsh %s" % ((r or {}).get("mode") or "?"), answer)


_STEP_PROBE_CACHE = {}


def _probe_steps_remote(goal: str, timeout_s: float = 6.0) -> int:
    """让模型自己说「这任务要几步」。返回 0 表示没拿到可用答案。

    为什么不用本地模型：本机 8773 是**固定提示词的 QA 校验器**，
    实测问「你好」和「说出三个水果」都回
    `{"suspicious_candidates":[...]}` —— 它只做校验，不接任意 prompt。
    所以只能问 remote（一次约 8 token，成本可忽略但要说明）。

    成本控制：只对**复杂任务**调用（见 estimate_steps 的 gate），且结果缓存。
    失败一律返回 0，由调用方回退启发式 —— 探针不能影响主流程。
    """
    g = str(goal or "").strip()
    if not g:
        return 0
    key = g[:200]
    if key in _STEP_PROBE_CACHE:
        return _STEP_PROBE_CACHE[key]
    try:
        import json as _json
        import urllib.request as _ur
        from dgtf_super_agent.src.executor_port import RemoteExecutor as _RE  # 同模块，取密钥
        k = _RE()._key()
        if not k:
            return 0
        prompt = (
            "估算完成下面这个任务需要几轮「思考-行动」循环（1-8）。"
            "只回一个阿拉伯数字，不要解释。任务：" + g[:300]
        )
        body = _json.dumps({
            "model": "deepseek-flash",
            "messages": [{"role": "user", "content": prompt}],
            # ★ max_tokens 不能给 8：deepseek-flash 是**推理模型**，
            #   8 个 token 全被 reasoning 吃光，content 返回空串（实测）。
            #   给 64 留出思考空间，仍是很小的调用。
            "max_tokens": 64, "temperature": 0,
        }).encode("utf-8")
        req = _ur.Request("https://api.deepseek.com/v1/chat/completions",
                          data=body,
                          headers={"Content-Type": "application/json",
                                   "Authorization": "Bearer " + k},
                          method="POST")
        raw = _ur.urlopen(req, timeout=float(timeout_s or 6.0)).read().decode("utf-8", "replace")
        _msg = ((_json.loads(raw).get("choices") or [{}])[0].get("message") or {})
        # ★ 只认 `content`，且要求它很短 —— 推理模型的 `reasoning_content` 会
        #   复述提示词（含「1-8」字样），从里面抓数字会稳定抓到 1（实测三次全是 1）。
        #   宁可拿不到（返回 0 回退启发式）也不要给错值。
        txt = str(_msg.get("content") or "").strip()
        if not txt or len(txt) > 24:
            return 0
        import re as _re
        m = _re.search(r"(?<![0-9])([1-8])(?![0-9])", txt)
        if not m:
            return 0
        n = int(m.group(1))
        _STEP_PROBE_CACHE[key] = n
        return n
    except Exception:  # noqa: BLE001
        return 0


def estimate_steps(goal: str, ctx: dict = None) -> tuple:
    """按任务复杂度估 (max_steps, max_tool_steps)。

    为什么要动态
    ------------
    `max_steps=3` 对"你好"这类问题够用，但"重构这个模块"三步绝对跑不完 ——
    模型会在第 3 步被硬停，产出半成品。反过来，简单问题给 8 步是浪费 token。

    判据
    ----
    · 调用方显式给了 `step_max_steps` 就用它（确定性优先）；
    · 否则按「复杂度关键词 + 任务长度」分四档；
    · 宁可给多不给少 —— 步数用不完不会扣分，被截断会毁掉整轮。
    """
    c = dict(ctx or {})
    if c.get("step_max_steps"):
        try:
            s = int(c["step_max_steps"])
            return s, int(c.get("step_max_tools") or max(2, s - 1))
        except Exception:  # noqa: BLE001
            pass
    g = str(goal or "")
    n = len(g)
    # ★ 模型自评：只对**复杂任务**问（简单问题问一次不值得延迟与成本）。
    #   allow_probe=False 可整体关闭（成本敏感场景）。
    if c.get("allow_step_probe") is not False:
        _deep_hint = any(k in g for k in (
            "重构", "审计", "实现", "排查", "修复", "迁移", "全量", "所有",
            "逐个", "端到端", "系统性", "完整", "梳理", "评估"))
        if _deep_hint or n > 120:
            _p = _probe_steps_remote(g)
            if _p > 0:
                return max(2, _p), max(2, _p - 2)
    deep = ("重构", "审计", "实现", "排查", "修复", "迁移", "全量", "所有",
            "逐个", "端到端", "系统性", "完整", "梳理", "评估")
    acts = ("读取", "运行", "执行", "检查", "测试", "构建", "跑", "写入",
            "生成", "对比", "分析", "总结")
    if any(k in g for k in deep) or n > 200:
        return 8, 6
    if any(k in g for k in acts) or n > 80:
        return 5, 4
    if n > 30:
        return 3, 3
    return 2, 2


def _official_tools() -> dict:
    """把 DeepSeek 官方能力注册成 Agent 可调用的工具。

    Agent 遇到「这份 PDF 讲了什么」「这张图里的表格数据」时，能自己选 OCR
    还是文档解析，而不是只能 read_file 看到二进制。
    """
    def _parse_doc(args):
        from dgtf_engine.sa import official_tools as _ot
        p = str((args or {}).get("path") or "").strip()
        if not p:
            return {"ok": False, "error": "path_required"}
        fid, st = _ot.upload_document(p, rich_layout=bool((args or {}).get("rich_layout")))
        if not fid:
            return {"ok": False, "error": st}
        return {"ok": True, "output": "file_id=%s（%s）" % (fid, st),
                "file_id": fid}

    def _peak(args):
        from dgtf_engine.sa import official_tools as _ot
        return {"ok": True,
                "output": "当前%s，价格系数 %.1f"
                          % ("半价时段" if _ot.is_offpeak() else "高峰时段",
                             _ot.price_factor())}

    return {
        "parse_document": {
            "spec": {"type": "function", "function": {
                "name": "parse_document",
                "description": "用官方 Files API 解析文档并返回 file_id，供后续对话引用。"
                               "适合需要反复追问的长文档。",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string", "description": "本地文件路径"},
                    "rich_layout": {"type": "boolean",
                                    "description": "是否让模型看到文档里的图"}},
                    "required": ["path"]}}},
            "call": _parse_doc,
        },
        "billing_window": {
            "spec": {"type": "function", "function": {
                "name": "billing_window",
                "description": "查询当前是否处于官方半价时段（周一至五 9-12/14-18 为高峰）。"
                               "批量任务可据此择时。",
                "parameters": {"type": "object", "properties": {}}}},
            "call": _peak,
        },
    }


class RemoteExecutor(ExecutorPort):
    """读写：远程 OpenAI 兼容 API（DeepSeek 支持 function calling）。要花钱。"""
    name = "remote"

    def __init__(self, base_url: str = "https://api.deepseek.com/v1",
                 model: str = "deepseek-flash",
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

    def run(self, state: dict, timeout_s: float = 90.0, emit=None) -> StepResult:
        from dgtf_super_agent.src.autonomous import run_autonomous
        from dgtf_engine.sa.llm import OpenAICompatibleClient
        key = self._key()
        if not key:
            return StepResult(False, False, "缺少远端密钥（%s）" % self.key_env)
        llm = OpenAICompatibleClient(base_url=self.base_url, model=self.model,
                                     api_key_env=self.key_env, timeout=120.0)
        events = []
        # ★ 过程外透：执行器内部的思考/工具调用原来只收进本地 events 从不外传，
        #   导致前端「执行过程」只有一条调度链。这里同步转发给调用方。
        def _on_ev(ev):
            events.append(ev)
            if emit is not None:
                try:
                    emit(ev)
                except Exception:
                    pass
        try:
            # ★ 联网：注入 Bing 搜索（免费）。原来 search_fn=None ⇒ web_search
            #   工具永远返回 web_search_disabled，Agent 只能靠记忆答题。
            #   state["allow_web"]=False 可关闭（离线/隐私场景）。
            _search = None
            if state.get("allow_web", True):
                try:
                    from dgtf_engine.sa import web_search as _ws
                    _search = lambda q, n=5: _ws.search(q, max_results=n)  # noqa: E731
                except Exception:
                    _search = None
            res = run_autonomous(str(state.get("goal") or ""), llm,
                                 str(state.get("root") or "."), _on_ev,
                                 permission=str(state.get("permission")
                                                or WORKSPACE_WRITE),
                                 max_steps=self.max_steps,
                                 max_tool_steps=self.max_tool_steps,
                                 max_wall_seconds=float(timeout_s or 90),
                                 memory=str(state.get("memory") or ""),
                                 instructions=str(state.get("instructions") or ""),
                                 route=state.get("route"),
                                 target_route=state.get("target_route"),
                                 search_fn=_search,
                                 external_tools=_official_tools(),
                                 self_review=False, model=self.model,
                                 approval_mode=str(state.get("approval_mode") or "never"),
                                 plan_only=bool(state.get("plan_only")))
        except Exception as exc:  # noqa: BLE001
            return StepResult(False, False, "远程执行异常：%s" % str(exc)[:160])
        total = (res or {}).get("total") or {}
        status = str(total.get("status") or "")
        answer = str(total.get("answer") or "")
        raw = dict(res or {})
        raw["_events"] = events[-200:]
        return StepResult(status == "done", bool(answer.strip()),
                          "remote %s" % (status or "?"), answer, raw=raw)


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
    if perm.lower() in ("full", "danger-full-access", "unrestricted"):
        perm = WORKSPACE_WRITE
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


def _state_to_ctx(state: dict, timeout_s: float) -> dict:
    """把 driver 的 state 适配成调度层 ctx（纯函数）。"""
    s = dict(state or {})
    ctx = {"root": str(s.get("root") or "."), "timeout_s": float(timeout_s or 90)}
    if s.get("dry_run"):
        ctx["dry_run"] = True
    if s.get("actions"):
        ctx["actions"] = list(s.get("actions") or [])
        # ★ 分步语义：driver 每一步只跑一条动作
        ctx["step"] = int(s.get("step") or 0)
        # ★ 显式动作必须照单执行：不能让调度层把它当对话任务送去网页版，
        #   也不能失败后降级到别的后端（那会把同一步重复做一遍）。
        ctx["backend"] = "actions"
    want = str(s.get("executor") or "").strip().lower()
    if want in ("dry", "actions", "mission", "dsh", "remote", "local"):
        ctx["backend"] = want
    for _k in ("permission", "autonomy", "autonomy_mode", "allow_web",
               "allowed_tools", "native_tools", "actions", "needs_tools",
               "write_intent", "orchestration", "max_tokens", "max_steps"):
        if s.get(_k) is not None:
            ctx[_k] = s.get(_k)
    if str(s.get("permission") or "").lower() in (
            "full", "danger-full-access", "unrestricted"):
        ctx["permission"] = "workspace-write"
        ctx["autonomy"] = "full"
        ctx["allow_web"] = True
        ctx["allowed_tools"] = list(ctx.get("allowed_tools") or ["*"])
    return ctx


def run_step(state: dict, timeout_s: float = 90.0) -> StepResult:
    """驱动默认入口：**统一走 backend_dispatch**。

    旧的 `pick()` 与六种 ExecutorPort 保留给外部调用与判据，但驱动不再
    自己维护第二套决策——新增后端只需在 backend_impls 注册一次。
    """
    from dgtf_engine.sa import backend_dispatch as bd
    from dgtf_engine.sa.backend_impls import build_registry
    import time as _t_step
    _t0_step = _t_step.time()
    ctx = _state_to_ctx(state, timeout_s)
    try:
        out = bd.dispatch(str((state or {}).get("goal") or ""), ctx,
                          build_registry(ctx))
    except Exception as exc:  # noqa: BLE001
        return StepResult(False, False, "调度层异常：%s" % str(exc)[:200],
                          plan_ms=int((_t_step.time() - _t0_step) * 1000))
    _plan_ms = int((_t_step.time() - _t0_step) * 1000)
    _atts = out.get("attempts") or []
    backend = str(out.get("backend") or "")
    note = backend + (":" + str(out.get("stop_reason") or "")
                      if not out.get("ok") else ":ok")
    if not out.get("ok"):
        failed = [a for a in _atts if not a.get("ok")]
        if failed:
            note += "；" + str(failed[-1].get("note") or "")[:160]
        return StepResult(False, False, note[:300], plan_ms=_plan_ms,
                          backend=backend, attempts=_atts)
    # 命令类动作的真输出在 dispatch.output，answer 只是执行摘要
    payload = out.get("output") or out.get("answer") or ""
    return StepResult(True, bool(str(out.get("answer") or "").strip()),
                      note[:300], str(payload), plan_ms=_plan_ms,
                      backend=backend, attempts=_atts)
