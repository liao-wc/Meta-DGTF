# -*- coding: utf-8 -*-
"""DSH profile 体检：防「node_modules 被当成插件源」复发。

背景（2026-11-12 实锤）
-----------------------
`~/.dsh/profiles/desktop/node_modules` 里装着 DSH 实现包（dsh-tools /
dsh-llm / dsh-mcp-client …）时，cordis loader 会把它们当成额外插件源加载，
与 bundle 自带的 tool-fs / tool-fs-search / tool-jobs / tool-skill / tool-goal
撞成**重复注册**，报 `tool "read" is already registered`，
导致 `session/create` 与 `session/prompt` 全失败 —— 表现为「App 里 Super Agent
每发必失败、界面一直转圈」。

判据（双向，都要有牙）
----------------------
- 危险的不是 `node_modules` 目录本身，而是**其中的 DSH 实现包**：
  `@deepseek-ai/dsh-*` 或顶层 `dsh-*` / `cordis`。它们会注册 tool/service
  或抢占模块解析，才是重复注册的来源；`cosmokit` / `schemastery` 这类纯工具库
  不注册任何 tool，只是依赖，出现不算风险。
- 但「裸 node_modules」仍判红：没有 `pnpm-lock.yaml` + `node_modules/.modules.yaml`
  的 node_modules 不是插件管理器装的，来源未知，按风险处理。
  ⇒ ok = (无危险包) and (无 node_modules or 是插件管理器安装的)。
- `node_modules.off` / `node_modules.<ts>.off` 存在**不算风险** ——
  否则修好的机器会永远红，等于没判据。
- `bundles_ok`（是否含基线 11 个）只作提示，不进 ok ——
  DSH 升级后 bundles 变更是正常的。

★ 2026-11-28 起 profile 合法带 node_modules：用插件管理器装了
  `ds-harness-remote`（声明在 dependencies + bundles 里），旧的「有 node_modules
  就红」判据把它误判成 profile_unsafe，进而让 `/api/dsh/governed` 全量拒收。
  本版把判据收窄到「危险包 + 非管理器安装」，既消误报也保留 11-12 事故的牙。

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

# 非 dsh- 前缀、但同样会与宿主框架撞身份的实现包。
_RISKY_EXACT = {"cordis"}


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


def _risky_name(name: str) -> bool:
    return name.startswith("dsh-") or name in _RISKY_EXACT


def _risky_packages(nm: Path, deps=None) -> list:
    """node_modules 里（及 dependencies 里）的 DSH 实现包名。"""
    risky = set()
    try:
        for p in nm.iterdir():
            if _risky_name(p.name):
                risky.add(p.name)
    except OSError:
        pass
    try:
        scope = nm / "@deepseek-ai"
        if scope.is_dir():
            for p in scope.iterdir():
                if _risky_name(p.name):
                    risky.add("@deepseek-ai/" + p.name)
    except OSError:
        pass
    if isinstance(deps, dict):
        for name in deps:
            short = str(name).rsplit("/", 1)[-1]
            if _risky_name(short):
                risky.add(str(name))
    return sorted(risky)


def inspect(profile_dir=None) -> dict:
    """只读体检。返回结构与 /api/dsh/health 的 profile 字段一致。"""
    pd = _as_path(profile_dir)
    out = {
        "ok": False, "profile_dir": str(pd), "checked_at": time.time(),
        "node_modules": False, "node_modules_off": False,
        "managed_install": False, "dangerous_packages": [],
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

    # 插件管理器安装的痕迹：pnpm lock + pnpm 自己的 .modules.yaml。
    # 两者都在 ⇒ node_modules 是 `plugin_manager`/pnpm 正常装出来的，
    # 不是 DSH 升级时顺手留下的未知来源目录。
    try:
        out["managed_install"] = bool(
            (pd / "pnpm-lock.yaml").is_file()
            and (nm / ".modules.yaml").is_file())
    except OSError:
        out["managed_install"] = False

    pkg = _read_pkg(pd)
    deps = pkg.get("dependencies") or {}
    out["deps_count"] = len(deps) if isinstance(deps, dict) else 0
    bundles = (((pkg.get("dsh") or {}).get("profile") or {}).get("bundles") or [])
    out["bundle_count"] = len(bundles) if isinstance(bundles, list) else 0
    out["bundles_ok"] = all(b in list(bundles) for b in BASE_BUNDLES)

    dangerous = _risky_packages(nm, deps) if out["node_modules"] else []
    out["dangerous_packages"] = dangerous
    out["suspects"] = list(dangerous)

    reasons = []
    if dangerous:
        reasons.append("node_modules 含 DSH 实现包（会被 cordis 当插件源/抢占解析，"
                       "导致 tool 重复注册）：" + ", ".join(dangerous[:6]))
    if out["node_modules"] and not out["managed_install"]:
        reasons.append("node_modules 不是插件管理器安装的（缺 pnpm-lock.yaml 或 "
                       ".modules.yaml），来源未知")
    out["reason"] = "；".join(reasons)
    out["ok"] = (not dangerous) and (not out["node_modules"]
                                     or out["managed_install"])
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
