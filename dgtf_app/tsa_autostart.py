# -*- coding: utf-8 -*-
from __future__ import annotations
import json, os, subprocess, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _health(url, timeout=1.0):
    try:
        import ssl as _ssl
        ctx = None
        if str(url).startswith("https://"):
            from dgtf_v2.tsa_tls import client_context
            ctx = client_context()
        with urllib.request.urlopen(str(url).rstrip('/') + '/api/health',
                                    timeout=timeout, context=ctx) as r:
            return r.status == 200
    except Exception:
        return False


def _taskkill(pid):
    try:
        if os.name == "nt":
            # taskkill 在中文 Windows 输出 GBK；text=True 用 locale 解码，
            # 遇到非 locale 字节会抛 UnicodeDecodeError 把「已杀进程」误判成
            # kill_failed。这里只加 errors="replace"（保留 locale 编码，避免
            # 中文诊断信息变成乱码），只读诊断不参与逻辑判断。
            r = subprocess.run(["taskkill", "/PID", str(int(pid)), "/F"],
                               capture_output=True, text=True, timeout=5,
                               errors="replace")
            return r.returncode == 0
        os.kill(int(pid), 9)
        return True
    except Exception:
        return False


def _cleanup_stale_pid(root, health_url):
    pid_file = root / "dgtf_memory" / "tsa_lan.pid"
    if not pid_file.is_file():
        return
    try:
        pid = int(pid_file.read_text(encoding="ascii").strip())
    except Exception:
        pid = 0
    if pid and not _health(health_url):
        _taskkill(pid)
    try:
        pid_file.unlink()
    except Exception:
        pass


def ensure_lan_tsa(root=None):
    root = Path(root or ROOT)
    cfg_path = root / 'docs' / 'tsa_config.json'
    try:
        cfg = json.loads(cfg_path.read_text(encoding='utf-8')) if cfg_path.is_file() else {}
    except Exception:
        cfg = {}
    prov = str(cfg.get('provider') or '')
    url = str(cfg.get('tsa_url') or '').rstrip('/')
    if prov != 'lan':
        fb = cfg.get('fallback') or {}
        if str(fb.get('provider') or '').lower() == 'lan':
            url = str(fb.get('tsa_url') or '').rstrip('/')
        else:
            return {'started': False, 'reason': 'provider_not_lan'}
    if not url:
        return {'started': False, 'reason': 'missing_url'}
    if _health(url):
        return {'started': False, 'reason': 'already_running', 'url': url}
    _cleanup_stale_pid(root, url)
    try:
        from urllib.parse import urlparse
        u = urlparse(url)
        host = u.hostname or '127.0.0.1'
        port = u.port or 8788
    except Exception:
        return {'started': False, 'reason': 'bad_url'}
    bind = '127.0.0.1' if host in ('127.0.0.1', 'localhost', '::1') else '0.0.0.0'
    script = root / 'scripts' / 'tsa_lan_server.py'
    if not script.is_file():
        return {'started': False, 'reason': 'script_missing'}
    exe = sys.executable
    if exe.lower().endswith('python.exe'):
        cand = Path(exe).with_name('pythonw.exe')
        if cand.exists():
            exe = str(cand)
    flags = 0
    if os.name == 'nt':
        flags = 0x00000008 | 0x00000200 | 0x08000000
    out = open(root / '_tsa_lan_out.log', 'ab', buffering=0)
    err = open(root / '_tsa_lan_err.log', 'ab', buffering=0)
    try:
        _args = [exe, '-u', str(script), '--host', bind, '--port', str(port)]
        if str(url).startswith('https://'):
            _args.append('--tls')
        p = subprocess.Popen(_args,
                             cwd=str(root), env=dict(os.environ),
                             stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                             close_fds=True, creationflags=flags)
    except Exception as e:
        return {'started': False, 'reason': 'spawn_failed', 'error': str(e)}
    try:
        (root / 'dgtf_memory').mkdir(parents=True, exist_ok=True)
        (root / 'dgtf_memory' / 'tsa_lan.pid').write_text(str(p.pid), encoding='ascii')
    except Exception:
        pass
    for _ in range(40):
        if _health(url, timeout=1.0):
            return {'started': True, 'pid': p.pid, 'url': url, 'bind': bind}
        time.sleep(0.25)
    return {'started': True, 'pid': p.pid, 'url': url, 'bind': bind, 'warning': 'health_timeout'}


def stop_lan_tsa(root=None):
    root = Path(root or ROOT)
    pid_file = root / "dgtf_memory" / "tsa_lan.pid"
    if not pid_file.is_file():
        return {"stopped": False, "reason": "no_pid"}
    try:
        pid = int(pid_file.read_text(encoding="ascii").strip())
    except Exception:
        return {"stopped": False, "reason": "bad_pid"}
    try:
        import subprocess as _sp
        if os.name == "nt":
            # 同上：解码失败不能让 stop() 抛错，否则 PID 文件不会被清理。
            r = _sp.run(["taskkill", "/PID", str(pid), "/F"],
                        capture_output=True, text=True, timeout=5,
                        errors="replace")
            if r.returncode != 0:
                return {"stopped": False, "reason": "taskkill_failed",
                        "output": (r.stdout or r.stderr or "")[:200]}
        else:
            os.kill(pid, 9)
    except Exception as e:
        return {"stopped": False, "reason": "kill_failed", "error": str(e)}
    try:
        pid_file.unlink()
    except Exception:
        pass
    return {"stopped": True, "pid": pid}
