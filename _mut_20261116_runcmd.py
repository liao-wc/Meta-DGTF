# -*- coding: utf-8 -*-
"""变异体自检：逐个敲掉 run_cmd 的约束，确认对应判据会红（判据有牙）。

做法：把 executor_port.py 源码按变异改一份，exec 成独立模块再验 —— 不动原文件。
判定口径：fn(mutant) 返回 True = 变异体被抓住（原判据会失败）。
"""
from __future__ import annotations

import os
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
SRC = ROOT / "dgtf_super_agent" / "src" / "executor_port.py"


def load_mutant(tag: str, replacements=(), append: str = ""):
    src = SRC.read_text(encoding="utf-8")
    for old, new in replacements:
        assert old in src, "[%s] 变异锚点不存在：%s" % (tag, old[:70])
        src = src.replace(old, new)
    if append:
        src = src + "\n" + append + "\n"
    name = "dgtf_super_agent.src._mut_" + tag
    mod = types.ModuleType(name)
    mod.__file__ = str(SRC)
    # dataclass 装饰器要去 sys.modules 里找 cls.__module__，不注册就会炸
    sys.modules[name] = mod
    try:
        exec(compile(src, "<mut:%s>" % tag, "exec"), mod.__dict__)
    except Exception:
        sys.modules.pop(name, None)
        raise
    return mod


def _tmpdir() -> Path:
    return Path(tempfile.mkdtemp(prefix="mut_"))


def m_deny_flags(mod) -> bool:
    ok, _ = mod.validate_action({"op": "run_cmd", "cmd": "git log --output=x.txt"})
    return ok is True


def m_rules(mod) -> bool:
    ok, _ = mod.validate_action({"op": "run_cmd", "cmd": "git status --short"})
    return ok is False


def m_meta(mod) -> bool:
    # 注意不能用 "git status; rm -rf /"：去掉 CMD_META 后它仍会被"规则前缀不匹配"挡住
    # （token 变成 "status;"）。要选"去掉 META 就真能过"的写法。
    probes = ["git status | more", "git status > out.txt", "git status $(id)"]
    return any(mod.validate_action({"op": "run_cmd", "cmd": c})[0] for c in probes)


def m_out_limit(mod) -> bool:
    _out, dropped = mod._truncate("x" * 20000)
    return dropped == 0


def m_cwd(mod) -> bool:
    root = _tmpdir()
    r = mod.run_argv(str(root), [sys.executable, "-c", "import os;print(os.getcwd())"], 30)
    return r["stdout"].strip().replace("\\", "/").lower() != \
        str(root.resolve()).replace("\\", "/").lower()


def m_wiring(mod) -> bool:
    root = _tmpdir()
    outside = _tmpdir() / "o.py"
    outside.write_text("x = 1\n", encoding="utf-8")
    ok, _ = mod.run_cmd(str(root), {"op": "run_cmd", "argv": [
        sys.executable, "-m", "py_compile", outside.as_posix()]})
    return ok is True


def m_env(mod) -> bool:
    os.environ["Super_Agent_API_KEY"] = "MUT_SECRET_LEAK"
    try:
        r = mod.run_argv(str(_tmpdir()),
                         [sys.executable, "-c",
                          "import os;print(os.getenv('Super_Agent_API_KEY','MISSING'))"], 30)
    finally:
        os.environ.pop("Super_Agent_API_KEY", None)
    return "MUT_SECRET_LEAK" in (r["stdout"] or "")


CASES = [
    ("deny_flags", "清空 CMD_DENY_FLAGS", (), "CMD_DENY_FLAGS = ()",
     m_deny_flags, "test_whitelist_rejects"),
    ("rules", "清空 CMD_RULES", (), "CMD_RULES = ()",
     m_rules, "test_whitelist_accepts"),
    ("meta", "清空 CMD_META", (), "CMD_META = ()",
     m_meta, "test_whitelist_rejects"),
    ("out_limit", "放大 CMD_OUT_LIMIT",
     (("CMD_OUT_LIMIT = 8192", "CMD_OUT_LIMIT = 10 ** 9"),), "",
     m_out_limit, "test_output_truncated"),
    ("cwd", "删掉 cwd=str(base)",
     (("cwd=str(base), env=build_env(),", "env=build_env(),"),), "",
     m_cwd, "test_cwd_is_workspace_root"),
    ("wiring", "删掉 check_paths 调用",
     (("    okp, whyp = check_paths(root, argv)\n    if not okp:\n        return False, whyp\n", ""),),
     "", m_wiring, "test_check_paths_rejects_escape"),
    ("env", "把 env=build_env() 换成 env=None",
     (("env=build_env(),", "env=None,"),), "",
     m_env, "test_env_whitelist_hides_secrets"),
]


def main() -> int:
    killed = 0
    for tag, desc, repl, append, fn, test in CASES:
        try:
            mod = load_mutant(tag, repl, append)
            survived = bool(fn(mod))
        except Exception as exc:  # noqa: BLE001
            print("[ERR ] %-10s %s -> 变异体构造失败：%s" % (tag, desc, exc))
            continue
        mark = "KILLED" if survived else "SURVIVED"
        print("[%s] %-10s %-28s 对应判据 %s" % (mark, tag, desc, test))
        killed += 1 if survived else 0
    total = len(CASES)
    print("\n变异体 %d/%d 被杀死" % (killed, total))
    return 0 if killed == total else 1


if __name__ == "__main__":
    sys.exit(main())
