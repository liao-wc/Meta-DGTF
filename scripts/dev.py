#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Meta-DGTF 开发者一键命令。

用法:
  dev.cmd status            查看分支 / 领先落后 / 改动
  dev.cmd check [--full]    密钥扫描 + 版本/完整性检查（--full 追加 fast_gate）
  dev.cmd ship -m "msg"     检查 -> add -> commit -s -> push
  dev.cmd sync              拉取远端并推送
  dev.cmd hooks             启用仓库自带 Git 钩子
  dev.cmd doctor            环境 / 远端 / 钩子自检
  dev.cmd open              打开 GitHub 仓库
"""
import argparse
import shutil
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO_URL = "https://github.com/liao-wc/Meta-DGTF"
PY = sys.executable


def say(msg=""):
    print(msg, flush=True)


def git(*args, timeout=900):
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=timeout,
    )


def run(script, *args, timeout=1800):
    started = time.time()
    proc = subprocess.run([PY, str(ROOT / script), *args], cwd=ROOT, timeout=timeout)
    return proc.returncode, time.time() - started


def current_branch():
    p = git("rev-parse", "--abbrev-ref", "HEAD")
    return p.stdout.strip() or "main"


def remote_url():
    p = git("remote", "get-url", "origin")
    return p.stdout.strip() or "(未配置 origin)"


def status():
    p = git("status", "--porcelain=v2", "--branch")
    if p.returncode != 0:
        say(p.stderr.strip())
        return 1
    ahead = behind = 0
    changed = untracked = 0
    for line in p.stdout.splitlines():
        if line.startswith("# branch.ab "):
            parts = line.split()
            ahead = int(parts[2].lstrip("+"))
            behind = int(parts[3].lstrip("-"))
        elif line.startswith(("1 ", "2 ", "u ")):
            changed += 1
        elif line.startswith("? "):
            untracked += 1
    say(f"分支: {current_branch()}    远端: {remote_url()}")
    say(f"领先远端: {ahead}    落后: {behind}    已跟踪改动: {changed}    未跟踪: {untracked}")
    log = git("log", "-3", "--pretty=format:%h %ad %s", "--date=short")
    say("")
    say("最近提交:")
    for line in log.stdout.splitlines():
        say("  " + line)
    if ahead:
        say("")
        say(f"提示: 有 {ahead} 个提交未推送，运行 dev.cmd sync")
    return 0


def check(full=False):
    checks = [
        ("密钥扫描", "scripts/secret_scan.py"),
        ("版本一致性", "scripts/app_version_check.py"),
        ("文件完整性", "scripts/file_integrity_check.py"),
    ]
    if full:
        checks.append(("引擎门禁 fast_gate", "fast_gate.py"))
    failed = []
    for name, script in checks:
        if not (ROOT / script).is_file():
            say(f"[SKIP] {name}: 缺少 {script}")
            continue
        code, seconds = run(script)
        say(f"[{'PASS' if code == 0 else 'FAIL'}] {name}  ({seconds:.1f}s)")
        if code != 0:
            failed.append(name)
    if failed:
        say("")
        say("失败项: " + ", ".join(failed))
        return 1
    say("")
    say("全部检查通过。")
    return 0


def ship(message, skip_check=False, no_push=False):
    branch = current_branch()
    if branch != "main":
        say(f"当前分支 {branch}，为安全起见 ship 只允许 main。")
        return 2
    if not skip_check:
        code = check(full=False)
        if code != 0:
            say("检查未通过，已停止提交。确需跳过可加 --skip-check。")
            return code
    add = git("add", "-A", timeout=600)
    if add.returncode != 0:
        say(add.stderr.strip())
        return 1
    if git("diff", "--cached", "--quiet").returncode == 0:
        say("没有需要提交的改动。")
    else:
        commit = git("commit", "-s", "-m", message)
        if commit.returncode != 0:
            say((commit.stdout + commit.stderr).strip())
            return 1
        first = (commit.stdout.strip().splitlines() or ["已提交"])[0]
        say(first)
    if no_push:
        say("已跳过推送（--no-push）。")
        return 0
    push = git("push", "origin", f"HEAD:{branch}", timeout=1800)
    if push.returncode != 0:
        say((push.stdout + push.stderr).strip())
        say("")
        say("推送失败：检查网络 / VPN 或运行 dev.cmd doctor。")
        return 1
    say((push.stdout + push.stderr).strip())
    say("")
    say(f"已推送: {REPO_URL}/commits/{branch}")
    return 0


def sync():
    branch = current_branch()
    fetch = git("fetch", "origin", timeout=600)
    if fetch.returncode != 0:
        say(fetch.stderr.strip())
        return 1
    pull = git("pull", "--rebase", "--autostash", "origin", branch, timeout=1800)
    say((pull.stdout + pull.stderr).strip())
    if pull.returncode != 0:
        say("拉取失败：先解决冲突再重试。")
        return 1
    push = git("push", "origin", f"HEAD:{branch}", timeout=1800)
    say((push.stdout + push.stderr).strip())
    if push.returncode != 0:
        return 1
    say("")
    say(f"已同步: {REPO_URL}")
    return 0


def hooks():
    p = git("config", "core.hooksPath", ".githooks")
    if p.returncode != 0:
        say(p.stderr.strip())
        return 1
    say("已启用 .githooks（pre-commit 发布门禁）。")
    say("仅在明确知道风险时可跳过：git commit --no-verify")
    return 0


def doctor():
    problems = []
    say(f"Python: {sys.version.split()[0]}  ({PY})")
    if shutil.which("git") is None:
        say("Git: 未找到")
        problems.append("git")
    else:
        say(f"Git: {git('--version').stdout.strip()}")
    say(f"仓库: {ROOT}")
    say(f"分支: {current_branch()}")
    say(f"远端: {remote_url()}")
    hooks_path = git("config", "--get", "core.hooksPath").stdout.strip() or "(未启用)"
    say(f"钩子: {hooks_path}")
    if hooks_path != ".githooks":
        say("  -> 建议运行 dev.cmd hooks")
    say("GitHub CLI: " + ("已安装" if shutil.which("gh") else "未安装（可选）"))
    started = time.time()
    ls = git("ls-remote", "--heads", "origin", timeout=60)
    if ls.returncode == 0:
        say(f"远端连通: OK ({time.time() - started:.1f}s)")
    else:
        say("远端连通: FAIL")
        say((ls.stderr or ls.stdout).strip()[:400])
        problems.append("remote")
    if problems:
        say("")
        say("环境自检未通过: " + ", ".join(problems))
        return 1
    say("")
    say("环境自检通过。")
    return 0


def main():
    parser = argparse.ArgumentParser(prog="dev", description="Meta-DGTF 开发者一键命令")
    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("status", help="查看状态")
    p_check = sub.add_parser("check", help="运行门禁检查")
    p_check.add_argument("--full", action="store_true", help="追加 fast_gate")
    p_ship = sub.add_parser("ship", help="检查、提交并推送")
    p_ship.add_argument("-m", "--message", required=True, help="提交说明")
    p_ship.add_argument("--skip-check", action="store_true")
    p_ship.add_argument("--no-push", action="store_true")
    sub.add_parser("sync", help="拉取并推送")
    sub.add_parser("hooks", help="启用仓库钩子")
    sub.add_parser("doctor", help="环境自检")
    sub.add_parser("open", help="打开 GitHub 仓库")
    args = parser.parse_args()
    if not args.cmd:
        parser.print_help()
        return 0
    if args.cmd == "status":
        return status()
    if args.cmd == "check":
        return check(args.full)
    if args.cmd == "ship":
        return ship(args.message, args.skip_check, args.no_push)
    if args.cmd == "sync":
        return sync()
    if args.cmd == "hooks":
        return hooks()
    if args.cmd == "doctor":
        return doctor()
    if args.cmd == "open":
        webbrowser.open(REPO_URL)
        say(REPO_URL)
        return 0
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130)
