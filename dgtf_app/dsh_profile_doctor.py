# -*- coding: utf-8 -*-
"""DSH profile 体检：防「node_modules 被当成插件源」复发。

背景（2026-11-12 实锤）
-----------------------
`~/.dsh/profiles/desktop/node_modules` 被 cordis loader 当成额外插件源加载，
与 bundle 自带的 tool-fs / tool-fs-search / tool-jobs / tool-skill / tool-goal
撞成**重复注册**，报 `tool "read" is already registered`，
导致 `session/create` 与 `session/prompt` 全失败 —— 表现为「App 里 Super Agent
每发必失败、界面一直转圈」。

修法：把该目录改名（不删）+ `package.json` 的 `dependencies` 置空，
`bundles` 一项都不动。

但 DSH 升级、装插件、`pnpm install` 都可能把它重建回来，所以要有体检：
- App 启动时 `inspect()` 一次，坏了就写告警文件；
- `/api/dsh/health` 暴露 `profile` 字段；
- `/api/dsh/governed` **提交前**预检：坏了直接拒，把「必然失败的一次 25 秒提交」
  变成「3 毫秒拒绝」。这才是真正的防复发。

判据（双向，都要有牙）
---------------------
- ok = (node_modules 不存在) and (dependencies 为空)
- `node_modules.off` / `node_modules.<ts>.off` 存在**不算风险** ——
  否则修好的机器会永远红，等于没判据。
- `bundles_ok`（是否含基线 11 个）只作提示，不进 ok ——
  DSH 升级后 bundles 变更是正常的。

只读为主；`repair()` 是唯一写操作，且只做「改名 + 清 dependencies」两件事。
"""

from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path

# DSH 自带 desktop profile 的 bundle 基线（少一个只提示，不判红）
BASE_BUNDLES = (
    "@deepseek-ai/dsh-base",
    "@deepseek-ai/dsh-web-app",
    "@deepseek-ai/dsh-experimental-auto-review",
    "@deepseek-ai/dsh-experimental-session-search",
    "@deepseek-ai/dsh-experimental-terminal-bundle",
    "@deepseek-ai/dsh-experimental-cot-translation-bundle",
    "@deepseek-ai/dsh-experimental-tool-worktree",
    "@deepseek-ai/dsh-experimental-ralph-bundle",
    "@deepseek-ai/dsh-experimental-plugin-market-bundle",
    "@deepseek-ai/dsh-experimental-agent-team-profile",
    "@deepseek-ai/dsh-experimental-badge-skill-bundle",
)


def _as_path(profile_dir=None) -> Path:
    """把入参归一化成 Path；None 时按 DSH_HOME 推默认 profile 目录。"""
    if isinstance(profile_dir, Path):
        return profile_dir
    if profile_dir:
        return Path(str(profile_dir))
    home = Path(os.getenv("DSH_HOME") or (Path.home() / ".dsh"))
    return home / "profiles" / "desktop"


def _read_pkg(pd: Path) -> dict:
    try:
        raw = json.loads((pd / "package.json").read_text(encoding="utf-8",
                                                         errors="replace"))
        return raw if isinstance(raw, dict) else {}
    except (OSError, ValueError):
        return {}


def inspect(profile_dir=None) -> dict:
    """只读体检。返回结构与 /api/dsh/health 的 profile 字段一致。"""
    pd = _as_path(profile_dir)
    out = {
        "ok": False, "profile_dir": str(pd), "checked_at": time.time(),
        "node_modules": False, "node_modules_off": False,
        "deps_count": 0, "bundle_count": 0, "bundles_ok": False,
        "suspects": [], "reason": "",
    }
    if not pd.is_dir():
        out["reason"] = "profile 目录不存在"
        return out

    nm = pd / "node_modules"
    out["node_modules"] = nm.is_dir()
    # 已处理过的痕迹（改名后的目录）—— 负对照：存在**不算**风险，
    # 否则修好的机器会永远红，这条判据就废了。
    try:
        out["node_modules_off"] = bool(
            (pd / "node_modules.off").is_dir()
            or any(pd.glob("node_modules.*.off")))
    except OSError:
        out["node_modules_off"] = False

    if out["node_modules"]:
        try:
            scope = nm / "@deepseek-ai"
            if scope.is_dir():
                out["suspects"] = sorted(p.name for p in scope.iterdir()
                                         if p.is_dir())[:20]
        except OSError:
            pass

    pkg = _read_pkg(pd)
    deps = pkg.get("dependencies") or {}
    out["deps_count"] = len(deps) if isinstance(deps, dict) else 0
    bundles = (((pkg.get("dsh") or {}).get("profile") or {}).get("bundles") or [])
    out["bundle_count"] = len(bundles) if isinstance(bundles, list) else 0
    out["bundles_ok"] = all(b in list(bundles) for b in BASE_BUNDLES)

    reasons = []
    if out["node_modules"]:
        reasons.append("node_modules 存在（会被 cordis 当插件源，导致 tool 重复注册）")
    if out["deps_count"]:
        reasons.append("dependencies 非空（%d 项）" % out["deps_count"])
    out["reason"] = "；".join(reasons)
    out["ok"] = (not out["node_modules"]) and out["deps_count"] == 0
    return out


def repair(profile_dir=None) -> dict:
    """只做两件安全动作：改名 node_modules、清空 dependencies。绝不改 bundles。"""
    pd = _as_path(profile_dir)
    res = {"ok": False, "profile_dir": str(pd), "moved_to": "",
           "deps_before": -1, "deps_after": -1, "error": ""}
    if not pd.is_dir():
        res["error"] = "profile 目录不存在"
        return res

    nm = pd / "node_modules"
    if nm.is_dir():
        target = pd / ("node_modules.%s.off" % time.strftime("%Y%m%d_%H%M%S"))
        try:
            nm.rename(target)
            res["moved_to"] = str(target)
        except OSError as exc:
            res["error"] = "改名失败：%s" % exc
            return res

    pkg_path = pd / "package.json"
    pkg = _read_pkg(pd)
    deps = pkg.get("dependencies") or {}
    res["deps_before"] = len(deps) if isinstance(deps, dict) else 0
    if res["deps_before"]:
        try:
            shutil.copy2(pkg_path, pd / ("package.json.bak_%s"
                                         % time.strftime("%Y%m%d_%H%M%S")))
        except OSError:
            pass
        pkg["dependencies"] = {}
        try:
            tmp = pkg_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(pkg, ensure_ascii=False, indent=2),
                           encoding="utf-8")
            tmp.replace(pkg_path)
        except OSError as exc:
            res["error"] = "写 package.json 失败：%s" % exc
            return res
    res["deps_after"] = len((_read_pkg(pd).get("dependencies") or {}))
    res["ok"] = True
    return res
