# -*- coding: utf-8 -*-
"""全局混合模式兼容自检：App/SA/引擎/快慢通道/检索/编排/无头/退役链。

只读探测，不启动/停止服务；输出 JSON 供交付报告引用。
"""
from __future__ import annotations

import json
import os
import socket
import ssl
import time
import urllib.request
from pathlib import Path

os.environ["DGTF_LOCAL_CHAIN"] = "hybrid"
os.environ.setdefault("DGTF_HYBRID_AUTO", "1")
os.environ.setdefault("DGTF_HYBRID_POLICY", "balanced")
os.environ.setdefault("DGTF_HYBRID_UPSTREAM", "llama")
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "reports" / "hybrid_global_compat_latest.json"
TOKEN = ROOT / "dgtf_memory" / ".access_token"
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE
CHECKS: dict = {}


def _rec(name, ok, **kw):
    CHECKS[name] = {"ok": bool(ok), **kw}
    return bool(ok)


def _http(url, data=None, timeout=25):
    req = urllib.request.Request(
        url, data=(json.dumps(data).encode() if data is not None else None),
        headers={"Content-Type": "application/json"},
        method="POST" if data is not None else "GET")
    with urllib.request.urlopen(req, context=CTX, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _port(n):
    s = socket.socket()
    s.settimeout(1.2)
    try:
        return s.connect_ex(("127.0.0.1", n)) == 0
    finally:
        s.close()


def _tok():
    try:
        return TOKEN.read_text(encoding="utf-8").strip()
    except Exception:
        return ""


def _pid_ports():
    try:
        import psutil
    except Exception:
        return {}
    out = {}
    for c in psutil.net_connections(kind="inet"):
        if c.status == psutil.CONN_LISTEN and c.laddr and c.laddr.port in (8080, 8081, 8765, 8774, 11434):
            out[c.laddr.port] = c.pid
    return out


def _visible(pids):
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        found = []
        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def cb(hwnd, _):
            if user32.IsWindowVisible(hwnd):
                pid = wintypes.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if pid.value in pids:
                    found.append(pid.value)
            return True
        user32.EnumWindows(cb, 0)
        return sorted(set(found))
    except Exception:
        return None


def main():
    t0 = time.time()
    tok = _tok()
    base = "https://127.0.0.1:8765"
    req = [8080, 8081, 11434, 8774, 8765]
    opens = {p: _port(p) for p in req}
    _rec("ports_required", all(opens.values()), ports=opens)
    _rec("retired_0_5b", not _port(8772) and not _port(8773),
         p8772=_port(8772), p8773=_port(8773))

    health = {}
    if tok:
        try:
            health = _http(base + "/api/health?t=" + tok, timeout=25)
        except Exception as e:
            health = {"error": f"{type(e).__name__}: {e}"}
    hc = health.get("hybrid_chain") or {}
    _rec("app_health", bool(health.get("ok")) and hc.get("mode") == "hybrid",
         version=(health.get("app") or {}).get("version"), mode=hc.get("mode"),
         llama=(hc.get("llama") or {}).get("ok"),
         forge=(hc.get("forge") or {}).get("ok"),
         ollama=(hc.get("ollama") or {}).get("ok"),
         local_mode=(health.get("local_chain") or {}).get("watchdog", {}).get("mode"))

    eco = {}
    if tok:
        try:
            eco = _http(base + "/api/self/hybrid_ecosystem?t=" + tok + "&refresh=1", timeout=40)
        except Exception as e:
            eco = {"error": f"{type(e).__name__}: {e}"}
    comp = eco.get("compatibility") or {}
    items = eco.get("checklist") or []
    _rec("ecosystem", bool(eco.get("ok")) and comp.get("hybrid_ready") is True
         and not comp.get("blocking")
         and sum(1 for i in items if i.get("ok")) == len(items) and len(items) >= 10,
         checklist=f"{sum(1 for i in items if i.get('ok'))}/{len(items)}",
         blocking=comp.get("blocking"), mode=eco.get("mode"))

    # 引擎/选择策略：简单 -> 快通道，复杂 -> 35B
    try:
        import dgtf_app.hybrid_chain as hcmod
        simple_task = "1+1等于几？只回答数字"
        complex_task = "请分析混合系统架构取舍、证据链、多步实现路径与动态调优方案，并比较两种方案的长期风险。"
        simple = hcmod.select(task=simple_task)
        complex_sel = hcmod.select(task=complex_task)
        simp_ov = hcmod.engine_overrides(task=simple_task)
        cplx_ov = hcmod.engine_overrides(task=complex_task)
        _rec("lane_simple", simple.get("upstream") in ("forge", "shim")
             and "8081" in str(simple.get("base_url")),
             upstream=simple.get("upstream"), base=simple.get("base_url"),
             complexity=simple.get("task_complexity"))
        _rec("lane_complex", complex_sel.get("upstream") == "llama"
             and "8080" in str(complex_sel.get("base_url")),
             upstream=complex_sel.get("upstream"), base=complex_sel.get("base_url"),
             complexity=complex_sel.get("task_complexity"))
        _rec("engine_simple", "8081" in str(simp_ov.get("api.base_url"))
             and "4b" in str(simp_ov.get("api.default_model")),
             override={k: simp_ov.get(k) for k in ("api.base_url", "api.default_model")})
        _rec("engine_complex", "8080" in str(cplx_ov.get("api.base_url"))
             and "qwen3.6" in str(cplx_ov.get("api.default_model")),
             override={k: cplx_ov.get(k) for k in ("api.base_url", "api.default_model")})
    except Exception as e:
        for n in ("lane_simple", "lane_complex", "engine_simple", "engine_complex"):
            _rec(n, False, error=f"{type(e).__name__}: {e}")

    # 快/慢通道真实推理
    def chat(port, model, prompt, timeout=120):
        t = time.time()
        d = _http(f"http://127.0.0.1:{port}/v1/chat/completions", {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 8, "temperature": 0,
            "chat_template_kwargs": {"enable_thinking": False},
        }, timeout=timeout)
        txt = ((d.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        return txt.strip(), round((time.time() - t) * 1000, 1)

    try:
        txt, ms = chat(8081, "qwen3:4b-instruct-cpu", "只回答一个数字：1+1等于几？")
        _rec("fast_forge_4b", bool(txt), content=txt[:40], ms=ms)
    except Exception as e:
        _rec("fast_forge_4b", False, error=f"{type(e).__name__}: {e}")
    try:
        txt, ms = chat(8080, "qwen3.6-35b-a3b", "只回答一个数字：1+1等于几？")
        _rec("main_wackmall_35b", bool(txt), content=txt[:40], ms=ms)
    except Exception as e:
        _rec("main_wackmall_35b", False, error=f"{type(e).__name__}: {e}")

    # 检索/编排/SA
    try:
        ret = _http("http://127.0.0.1:8774/health", timeout=10)
        _rec("lodedb_cuda", bool(ret.get("ok")) and (ret.get("gpu_ok") is True
                                                     or ret.get("effective_device") == "cuda"),
             device=ret.get("effective_device"), gpu_ok=ret.get("gpu_ok"))
    except Exception as e:
        _rec("lodedb_cuda", False, error=f"{type(e).__name__}: {e}")
    try:
        import microAgents as ma
        _rec("micro_agents", True, version=getattr(ma, "__version__", "?"))
    except Exception as e:
        _rec("micro_agents", False, error=f"{type(e).__name__}: {e}")
    try:
        cred = _http(base + "/api/super_agent/llm_credentials?t=" + tok, timeout=20)
        _rec("sa_global_lane", "8080" in str(cred.get("base_url"))
             and "qwen3.6" in str(cred.get("model")),
             base_url=cred.get("base_url"), model=cred.get("model"))
    except Exception as e:
        _rec("sa_global_lane", False, error=f"{type(e).__name__}: {e}")

    # 纯本地硬门：hybrid 下不得回退云
    try:
        from dgtf_app import local_only as _lo
        from dgtf_app import backend_router as _br
        _pts = {"cloud": {"quality_mean": 0.99, "n": 99, "tokens_mean": 100},
                "hybrid": {"quality_mean": 0.10, "n": 99, "tokens_mean": 999}}
        _br_res = _br.select_backend(tier="quality", local_ok=True, points=_pts)
        _rec("local_only_guard", bool(_lo.enabled())
             and _br_res.get("backend") != "cloud"
             and "local-only" in str(_br_res.get("reason")),
             local_only=_lo.enabled(), backend=_br_res.get("backend"),
             reason=_br_res.get("reason"),
             local_base=_lo.local_base())
    except Exception as e:
        _rec("local_only_guard", False, error=f"{type(e).__name__}: {e}")

    # 无头：链路端口 PID 无可见窗口
    pids = _pid_ports()
    vis = _visible(set(pids.values())) if pids else None
    _rec("headless", vis == [], pids=pids, visible=vis)
    _rec("retired_ports", not _port(8772) and not _port(8773))

    ok = all(v.get("ok") for v in CHECKS.values())
    out = {"schema": "hybrid_global_compat_v1", "ok": ok,
           "at": time.time(), "at_iso": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "elapsed_s": round(time.time() - t0, 1), "checks": CHECKS}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for n, v in CHECKS.items():
        print(("PASS " if v.get("ok") else "FAIL ") + n)
    print("GLOBAL COMPAT " + ("PASS" if ok else "FAIL"))
    print("report:", OUT)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())