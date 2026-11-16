# -*- coding: utf-8 -*-
"""追加当日工作记录（append-only）。"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent
P = ROOT / ".workbuddy" / "memory" / "2026-11-16.md"

NOTE = """

## 第十五批：run_cmd 受控跑命令（App 2.11.271）

- `ACTION_OPS` 增 `run_cmd`，四重硬约束：① 白名单（`CMD_RULES` 程序+子命令双匹配，只放 `py_compile`/`compileall`/`json.tool`、只读 git、`node --check`、`--version`；`CMD_DENY_PROGS` + `CMD_DENY_FLAGS` + shell 元字符三重兜底）；② 超时默认 30s、上限 120s，超时 `taskkill /F /T` 杀进程树；③ stdout/stderr 各截 8KB，**保留头尾**并标注省略字符数；④ cwd 固定仓库根 + `ENV_KEEP` 最小环境，密钥类变量天然不透传。
- ★ `check_paths()`：白名单挡程序挡不住 `py_compile ../outside.py` 这类**参数越界**，执行侧按 root 再校一次；`validate_action` 拿不到 root，这个不对称是有意的（接线判据用工作区外的真实文件，防"定义了没人调"）。
- `apply_action(root, action, detail=None)` **纯增量**带出 rc/stdout/stderr；`preview_actions()` 对 run_cmd **只校验不执行**；模板库加 `git_check`/`py_compile`；UI 动作提示补 `run_cmd`。
- ★ 超时下限原写 `max(1.0, ...)`，会把请求的 0.5s 悄悄抬到 1.0s —— 改成 0.2s。判据用**心跳文件**（命令永不自己退出，只看超时后还写不写）：`taskkill` 本身在这台机器约 0.4s，固定 deadline 会变成"看谁先到"，假绿/假红。
- ★ 变异体 7/7 杀死。两个变异体起初"存活"都是**构造错了**：META 那条选的例子被"规则前缀不匹配"兜住；OUT_LIMIT 用文件末尾追加覆盖，改不动 def 时已固化的默认参数。修变异体而不是放宽判据。
- 判据：`tests_sim` **42/42**（新增 `TestRunCmd` 12 条）；SA 套件 170/172（2 条 `test_route_kernel` 已知 false-red，未修）；`fast_gate` **32/0**；`app_version_check` 0；变异体 **7/7**。
- 真机（任务入口级，任务表重定向临时目录、不污染 `dgtf_memory`）：`start(actions=[run_cmd])` → `done/budget_steps step=1`，流水 note `git status --short rc=0（119ms，输出 680 字符）`；危险命令入口拒绝；preview 显示"预览不执行"；`template=git_check` 同样 done。
- ★ 门禁坑重演：managed python 跑出 28/4 且污染 `docs/fast_gate_latest.json`，**必须用系统 python（Python313）**。自指锁破环顺序更正为：`sync --write` → `file_integrity_check.py`（刷新记录）→ `fast_gate` → `sync --check`；漏掉中间那步会反复卡在 31/1。
- ★ 并发写入者：本轮期间工作区被另一路改动推到 **2.11.272**（UI 归位/侧边栏/logo 穿透），其 CHANGELOG 条目置顶；run_cmd 记在 2.11.271 条目。未覆盖其文件，提交时一并纳入并已在报告中说明。
"""


def main() -> int:
    before = P.read_bytes()
    assert b"\r" not in before, "工作记录应纯 LF"
    with P.open("a", encoding="utf-8", newline="") as f:
        f.write(NOTE)
    after = P.read_bytes()
    assert len(after) > len(before) and after.startswith(before), "必须是 append-only"
    print("[ok] 追加工作记录 %d 字节" % (len(after) - len(before)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
