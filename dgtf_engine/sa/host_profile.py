# -*- coding: utf-8 -*-
"""Local machine learning: inventory the host and persist a usable profile.

Read-only inspection only. No credentials are collected. The profile is used
by Self Kernel answers and by the skill lifecycle as a reusable host-check
trajectory.
"""
from __future__ import annotations

import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROFILE_PATH = ROOT / "dgtf_memory" / "self" / "host_profile.json"
MAX_APPS = 80


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _ps_json(script: str, timeout: int = 25):
    try:
        ps = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
              "$ErrorActionPreference='SilentlyContinue';" + script)
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy",
                            "Bypass", "-Command", ps],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout)
        out = (r.stdout or "").strip()
        if not out:
            return None
        return json.loads(out)
    except Exception:
        return None


def _cmd_version(cmd: list, timeout: int = 4) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
        return ((r.stdout or "") + " " + (r.stderr or "")).strip().splitlines()[0][:200]
    except Exception:
        return ""


def _platform_facts() -> dict:
    data = {"os": {}, "computer": {}, "gpu": [], "network": []}
    ps = _ps_json(
        "$os=Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,BuildNumber,OSArchitecture;"
        "$cs=Get-CimInstance Win32_ComputerSystem | Select-Object Manufacturer,Model,TotalPhysicalMemory,Domain;"
        "$gpu=Get-CimInstance Win32_VideoController | Select-Object Name,AdapterRAM,DriverVersion;"
        "$net=Get-CimInstance Win32_NetworkAdapterConfiguration | Where-Object {$_.IPEnabled} | Select-Object Description,DHCPEnabled,IPAddress,DefaultIPGateway,DNSServerSearchOrder;"
        "[pscustomobject]@{os=$os;cs=$cs;gpu=@($gpu);net=@($net)} | ConvertTo-Json -Depth 4")
    if isinstance(ps, dict):
        data["os"] = ps.get("os") or {}
        data["computer"] = ps.get("cs") or {}
        data["gpu"] = [x for x in (ps.get("gpu") or []) if isinstance(x, dict)]
        data["network"] = [x for x in (ps.get("net") or []) if isinstance(x, dict)]
    try:
        import pyautogui
        w, h = pyautogui.size()
        data["screen"] = {"width": int(w), "height": int(h)}
    except Exception:
        data["screen"] = {}
    try:
        import psutil
        data["cpu"] = {"logical": psutil.cpu_count(logical=True),
                       "physical": psutil.cpu_count(logical=False)}
        vm = psutil.virtual_memory()
        data["memory"] = {"total_gb": round(vm.total / 1e9, 2),
                          "available_gb": round(vm.available / 1e9, 2)}
        data["disks"] = []
        for p in psutil.disk_partitions(all=False):
            try:
                u = shutil.disk_usage(p.mountpoint)
                data["disks"].append({"device": p.device,
                                      "fstype": p.fstype,
                                      "total_gb": round(u.total / 1e9, 1),
                                      "free_gb": round(u.free / 1e9, 1)})
            except Exception:
                pass
        bat = psutil.sensors_battery()
        data["battery"] = ({"percent": bat.percent,
                            "plugged": bool(bat.power_plugged)}
                           if bat else {})
    except Exception:
        pass
    data["hostname"] = socket.gethostname()
    data["user"] = os.environ.get("USERNAME") or ""
    data["platform"] = platform.platform()
    data["python"] = sys.version.split()[0]
    return data


def _installed_apps() -> list:
    try:
        import winreg
    except Exception:
        return []
    roots = [
        (winreg.HKEY_LOCAL_MACHINE,
         r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE,
         r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER,
         r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]
    apps = {}
    for hive, sub in roots:
        try:
            key = winreg.OpenKey(hive, sub)
        except Exception:
            continue
        for i in range(4000):
            try:
                name = winreg.EnumKey(key, i)
                k = winreg.OpenKey(key, name)
                disp = winreg.QueryValueEx(k, "DisplayName")[0]
                if not disp or str(disp).strip().lower().startswith("kb"):
                    continue
                ver = ""
                try:
                    ver = str(winreg.QueryValueEx(k, "DisplayVersion")[0])
                except Exception:
                    pass
                pub = ""
                try:
                    pub = str(winreg.QueryValueEx(k, "Publisher")[0])
                except Exception:
                    pass
                apps[str(disp).strip()] = {"name": str(disp).strip(),
                                           "version": ver, "publisher": pub}
            except Exception:
                continue
    return sorted(apps.values(), key=lambda x: x["name"].lower())[:200]


def _startup() -> list:
    out = []
    try:
        import winreg
    except Exception:
        return out
    for hive, sub in [
        (winreg.HKEY_CURRENT_USER,
         r"Software\Microsoft\Windows\CurrentVersion\Run"),
        (winreg.HKEY_LOCAL_MACHINE,
         r"Software\Microsoft\Windows\CurrentVersion\Run"),
    ]:
        try:
            k = winreg.OpenKey(hive, sub)
            for i in range(100):
                try:
                    n, v, _ = winreg.EnumValue(k, i)
                    out.append({"name": n, "command": str(v)[:300]})
                except Exception:
                    break
        except Exception:
            pass
    return out[:80]


def _browsers() -> list:
    cand = [
        ("Microsoft Edge", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        ("Microsoft Edge", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
        ("Google Chrome", r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        ("Google Chrome", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
        ("Mozilla Firefox", r"C:\Program Files\Mozilla Firefox\firefox.exe"),
    ]
    seen = set()
    out = []
    for name, p in cand:
        if name in seen:
            continue
        if Path(p).is_file():
            out.append({"name": name, "path": p})
            seen.add(name)
    return out


def _dev_tools() -> dict:
    return {
        "python": sys.version.split()[0],
        "python_exe": sys.executable,
        "pip": _cmd_version([sys.executable, "-m", "pip", "--version"]),
        "git": _cmd_version(["git", "--version"]),
        "node": _cmd_version(["node", "--version"]),
        "npm": _cmd_version(["npm", "--version"]),
        "powershell": _cmd_version(["powershell", "-NoProfile", "-Command",
                                    "$PSVersionTable.PSVersion.ToString()"]),
    }


def _dgtf_facts() -> dict:
    deps = Path(r"D:\DGTF_runtime_deps")
    cache = Path(r"D:\DGTF_cache")
    return {"workspace": str(ROOT), "workspace_exists": ROOT.is_dir(),
            "deps_dir": str(deps), "deps_exists": deps.is_dir(),
            "deps_entries": (len(list(deps.glob("*"))) if deps.is_dir() else 0),
            "cache_dir": str(cache), "cache_exists": cache.is_dir(),
            "memory_dir": str(ROOT / "dgtf_memory")}


def collect() -> dict:
    errors = []
    facts = {}
    for name, fn in (("platform", _platform_facts),
                     ("apps", _installed_apps),
                     ("startup", _startup),
                     ("browsers", _browsers),
                     ("dev", _dev_tools),
                     ("dgtf", _dgtf_facts)):
        try:
            facts[name] = fn()
        except Exception as exc:  # noqa: BLE001
            facts[name] = None
            errors.append("%s: %s" % (name, type(exc).__name__))
    profile = {"schema": "meta_dgtf.host.v1", "collected_at": _now(),
               "facts": facts, "errors": errors,
               "confidence": "high" if not errors else "partial"}
    return profile


def summary(profile=None) -> str:
    p = profile or load()
    if not p:
        return "还没有本机档案；运行 host_profile.collect() 学习这台电脑。"
    f = p.get("facts") or {}
    plat = f.get("platform") or {}
    osd = plat.get("os") or {}
    cs = plat.get("computer") or {}
    cpu = plat.get("cpu") or {}
    mem = plat.get("memory") or {}
    disks = plat.get("disks") or []
    gpus = [g.get("Name") for g in (plat.get("gpu") or []) if g.get("Name")]
    dev = f.get("dev") or {}
    browsers = [b.get("name") for b in (f.get("browsers") or [])]
    apps = f.get("apps") or []
    startup = f.get("startup") or []
    lines = [
        "这台电脑：" + " / ".join(x for x in [
            str(osd.get("Caption") or plat.get("platform") or ""),
            str(plat.get("hostname") or ""),
            str(cs.get("Manufacturer") or "") + " " + str(cs.get("Model") or ""),
        ] if x),
        "CPU：" + str(cpu.get("physical") or "?") + " 核 / "
        + str(cpu.get("logical") or "?") + " 线程；内存约 "
        + str(mem.get("total_gb") or "?") + " GB",
        "显卡：" + ("、".join(gpus[:3]) or "未识别"),
        "磁盘：" + "；".join("%s %.1fGB 可用/%.1fGB"
                            % (d.get("device"), float(d.get("free_gb") or 0),
                               float(d.get("total_gb") or 0)) for d in disks),
        "开发环境：" + " | ".join(str(x) for x in [
            "Python " + str(dev.get("python") or ""),
            str(dev.get("git") or ""), str(dev.get("node") or ""),
        ] if x),
        "浏览器：" + ("、".join(browsers) or "未发现"),
        "已安装软件：%d 个（登记前 80）；启动项 %d 个" % (len(apps), len(startup)),
        "屏幕：" + (("%dx%d" % (plat.get("screen", {}).get("width", 0),
                               plat.get("screen", {}).get("height", 0)))
                   if plat.get("screen") else "未识别"),
        "DGTF：工作区 %s；D 盘依赖 %s；缓存 %s" % (
            (f.get("dgtf") or {}).get("workspace_exists"),
            (f.get("dgtf") or {}).get("deps_exists"),
            (f.get("dgtf") or {}).get("cache_exists")),
        "边界：这是只读盘点；凭据未采集，安装/修改类操作仍需执行前验证。",
    ]
    return "\n".join(lines)


def load() -> dict:
    try:
        return json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save(profile: dict) -> Path:
    PROFILE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = PROFILE_PATH.with_name(PROFILE_PATH.name + ".tmp")
    tmp.write_text(json.dumps(profile, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    tmp.replace(PROFILE_PATH)
    return PROFILE_PATH


def refresh(record: bool = True) -> dict:
    profile = collect()
    old = load()
    profile["scans"] = int(old.get("scans") or 0) + 1
    profile["summary"] = summary(profile)
    save(profile)
    result = {"ok": True, "profile": profile, "path": str(PROFILE_PATH),
              "summary": profile["summary"]}
    if record:
        try:
            from dgtf_super_agent.src import self_kernel
            self_kernel.append_journal({"type": "host_learning",
                                        "scans": profile["scans"],
                                        "summary": profile["summary"][:1000]})
        except Exception:
            pass
        try:
            from dgtf_super_agent.src import skill_lifecycle
            proposed = skill_lifecycle.propose(
                "本机电脑资产盘点",
                "盘点本机 CPU/内存/显卡/磁盘/软件/浏览器/开发环境并给出摘要",
                ["读取系统信息", "枚举磁盘", "枚举已安装软件", "读取开发环境版本", "生成摘要"],
                ["powershell", "winreg", "psutil", "python"],
                "summary contains hostname and disk",
                [str(PROFILE_PATH)])
            sid = (proposed.get("skill") or {}).get("id")
            if sid:
                skill_lifecycle.validate(sid, True, str(PROFILE_PATH),
                                         note="host scan completed")
            result["skill"] = (proposed.get("skill") or {}).get("id")
        except Exception as exc:  # noqa: BLE001
            result["skill_error"] = str(exc)[:300]
    return result


def maybe_learn(text: str) -> dict:
    """Explicit learn/refresh intent from chat. Questions do not trigger a scan."""
    t = str(text or "")
    if not re.search(r"(学习|刷新|更新|扫描|盘点)", t):
        return {"handled": False}
    if not re.search(r"(本机|电脑|硬件|系统|配置|设备)", t):
        return {"handled": False}
    res = refresh(record=True)
    prof = res.get("profile") or {}
    skill = res.get("skill")
    line = ("已完成本机学习：第 %s 次扫描；技能「本机电脑资产盘点」%s。\n\n"
            % (prof.get("scans") or "?",
               "已登记" if skill else "未登记"))
    return {"handled": True, "kind": "host_learning",
            "answer": line + str(res.get("summary") or ""),
            "scans": prof.get("scans"), "skill": skill,
            "evidence": [str(PROFILE_PATH)]}


def answer(text: str) -> dict:
    t = str(text or "")
    if not re.search(r"(本机|电脑|电脑配置|硬件|操作系统|系统配置|系统信息|"
                    r"显卡|内存|硬盘|磁盘|软件|浏览器|屏幕|开发环境|设备)", t):
        return {"handled": False}
    p = load()
    if not p:
        p = collect()
        p["summary"] = summary(p)
        save(p)
    f = p.get("facts") or {}
    if re.search(r"(显卡|GPU|gpu)", t):
        ans = "显卡：" + ("、".join(g.get("Name") or "" for g in (f.get("platform", {}).get("gpu") or [])) or "未识别")
    elif re.search(r"(内存|RAM|ram)", t):
        ans = "内存：" + json.dumps(f.get("platform", {}).get("memory") or {}, ensure_ascii=False)
    elif re.search(r"(硬盘|磁盘|存储)", t):
        ans = "磁盘：" + "；".join("%s %.1fGB 可用" % (d.get("device"), float(d.get("free_gb") or 0))
                                  for d in (f.get("platform", {}).get("disks") or []))
    elif re.search(r"(软件|安装了什么|应用)", t):
        apps = f.get("apps") or []
        ans = "已安装软件 %d 个。示例：%s" % (len(apps), "、".join(a.get("name", "") for a in apps[:25]))
    elif re.search(r"(浏览器|edge|chrome|firefox)", t, re.I):
        ans = "浏览器：" + ("、".join(b.get("name") or "" for b in (f.get("browsers") or [])) or "未发现")
    else:
        ans = summary(p)
    return {"handled": True, "kind": "host", "answer": ans,
            "evidence": [str(PROFILE_PATH)]}


__all__ = ["collect", "summary", "refresh", "load", "save", "answer",
           "PROFILE_PATH"]
