# -*- coding: utf-8 -*-
"""App 系统整体状态检查（DSH 守护每轮运行）。

用法：
  python scripts/app_system_check.py
  python scripts/app_system_check.py --repair
  python scripts/app_system_check.py --json-out docs/system_audit_latest.json
"""
from __future__ import annotations
import argparse, json, os, re, shutil, socket, ssl, subprocess, sys, time
from pathlib import Path
from urllib import request, error
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token")
BASE = "https://127.0.0.1:8765"
LOCAL = "http://127.0.0.1:8772"
BGE = "http://127.0.0.1:8771"
CTX = ssl._create_unverified_context()


def _tok():
    try:
        return TOKEN.read_text(encoding="utf-8").strip()
    except Exception:
        return ""


def _req(url, timeout=8, ctx=None, headers=None):
    try:
        with request.urlopen(request.Request(url, headers=headers or {}),
                             timeout=timeout, context=ctx) as r:
            return r.status, r.read().decode("utf-8", "replace"), ""
    except error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:300], ""
    except Exception as e:
        return None, "", "%s: %s" % (type(e).__name__, e)


def _req_auth(path, timeout=20, tries=2):
    """带令牌轮换重试的 App 鉴权请求。

    .access_token 会被 App 在会话/守护轮换时重写，进程启动时读一次再复用就会
    401；高负载时 /api/status/sidebar 聚合也会超过 8s。这里每次尝试前重读令牌，
    只对「无响应 / 401 / 429」重试，避免把令牌轮换或瞬时负载误判成系统故障。
    """
    code, body, err = None, "", ""
    for _ in range(max(1, int(tries))):
        tok = _tok()
        sep = "&" if "?" in path else "?"
        code, body, err = _req(BASE + path + sep + "t=" + tok, timeout=timeout,
                               ctx=CTX, headers={"X-DGTF-Token": tok})
        if code is not None and code not in (401, 429):
            break
    return code, body, err


def _port_open(port):
    s = socket.socket(); s.settimeout(0.7)
    try:
        return s.connect_ex(("127.0.0.1", int(port))) == 0
    finally:
        s.close()


def _size(path, skip=()):
    """统计目录字节数。

    ★ 2026-12-16 实测：原实现 `path.rglob("*")` 扫 dgtf_memory 要数分钟 ——
    其中有 evals/work* 下几十个评测仓库副本（>10 万文件），pathlib 逐文件
    构造对象在 Windows 上极慢，导致 app_system_check 整体卡在最后一行，
    docs/system_audit_latest.json 长期停在旧时间。改为 os.scandir 栈式遍历，
    不构造 Path，实测从 >5 分钟降到 ~几秒；口径（全部文件字节和）不变。
    """
    try:
        p = Path(path)
        if p.is_file():
            return p.stat().st_size
        _skip = tuple(str(s).rstrip("\\/") for s in (skip or ()))
        total = 0
        stack = [str(p)]
        while stack:
            d = stack.pop()
            if _skip and any(d == s or d.startswith(s + os.sep) for s in _skip):
                continue
            try:
                with os.scandir(d) as it:
                    for e in it:
                        try:
                            if e.is_dir(follow_symlinks=False):
                                _ep = e.path
                                if not (_skip and any(
                                        _ep == s or _ep.startswith(s + os.sep)
                                        for s in _skip)):
                                    stack.append(_ep)
                            else:
                                total += e.stat(follow_symlinks=False).st_size
                        except OSError:
                            continue
            except OSError:
                continue
        return total
    except Exception:
        return 0


def _pid_alive(pid) -> bool:
    try:
        pid = int(pid or 0)
    except Exception:  # noqa: BLE001
        return False
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes
            h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
            if not h:
                return False
            code = wintypes.DWORD()
            ok = ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
            ctypes.windll.kernel32.CloseHandle(h)
            return bool(ok) and int(code.value) == 259
        except Exception:  # noqa: BLE001
            return False
    try:
        os.kill(pid, 0)
        return True
    except Exception:  # noqa: BLE001
        return False


def _chief_state() -> dict:
    """App 总守护（SA 自主层 guard-only daemon）状态。"""
    auto = ROOT / "dgtf_memory" / "autonomy"
    hb = {}
    guard = {}
    try:
        hb = json.loads((auto / "guardian_heartbeat.json").read_text(
            encoding="utf-8"))
    except Exception:  # noqa: BLE001
        pass
    try:
        guard = json.loads((auto / "guard.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        pass
    ts = float(hb.get("ts") or 0)
    age = (time.time() - ts) if ts else None
    stopped = bool(hb.get("stopped")) or (auto / "STOP").exists()
    online = bool(ts and age is not None and age <= 90 and not stopped
                  and _pid_alive(hb.get("pid")))
    return {"online": online, "stopped": stopped,
            "role": str(hb.get("role") or guard.get("role") or ""),
            "age_s": (round(age, 1) if age is not None else None),
            "pid": hb.get("pid"), "guard": guard, "heartbeat": hb}


def _repair_local():
    py = ROOT / "local_model" / "envs" / "dgtf_llm_env" / "Scripts" / "python.exe"
    svc = ROOT / "dgtf_local_llm" / "service.py"
    if not py.is_file() or not svc.is_file():
        return False, "local env/service missing", None
    log = ROOT / "outputs" / "_lead_audit" / "local_llm_system_repair.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.update({"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8",
                "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"})
    try:
        f = log.open("a", encoding="utf-8", errors="replace")
        f.write(chr(10) + "[system-check] start " + time.strftime("%Y-%m-%d %H:%M:%S") + chr(10))
        f.flush()
        proc = subprocess.Popen([str(py), str(svc), "--port", "8772"], cwd=str(ROOT),
                                env=env, stdout=f, stderr=subprocess.STDOUT,
                                creationflags=0x08000000 if os.name == "nt" else 0,
                                close_fds=False)
        _write_repair_meta(proc.pid, log)
        return True, str(log), proc
    except Exception as e:
        return False, "%s: %s" % (type(e).__name__, e), None


# ── 8772 修复单飞锁 + 就绪判定 ────────────────────────────────
# 旧实现每次系统检查都可能 spawn 一个 8772，然后死等固定 45s：并发检查会重复
# 启动互相抢显存；进程崩溃也要等满 45s 才发现。这里改成：
#   1) OS 文件锁单飞（进程退出自动释放，不留死锁）；
#   2) 连续 2 次 ready + 进程 PID 不变才算就绪（区分「加载慢」与「崩溃重启」）；
#   3) 崩溃证据只看「自己 spawn 的进程已退出 / 已知 PID 死亡」，端口暂时没开
#      不算崩溃（service.py 是先加载引擎、后监听端口）；仍保留 --wait 硬超时。
_REPAIR_LOCK = ROOT / "outputs" / "_lead_audit" / "local_llm_repair.lock"
_REPAIR_META = ROOT / "outputs" / "_lead_audit" / "local_llm_repair_meta.json"


def _acquire_repair_lock():
    """拿 8772 修复单飞锁；拿不到返回 None（调用方只观察，不重复启动）。"""
    try:
        _REPAIR_LOCK.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(_REPAIR_LOCK), os.O_CREAT | os.O_RDWR)
    except OSError:
        return None
    try:
        if os.fstat(fd).st_size == 0:
            os.write(fd, b"0")
        os.lseek(fd, 0, os.SEEK_SET)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return fd
    except OSError:
        try:
            os.close(fd)
        except OSError:
            pass
        return None


def _release_repair_lock(fd):
    if fd is None:
        return
    try:
        os.lseek(fd, 0, os.SEEK_SET)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_UN)
    except OSError:
        pass
    finally:
        try:
            os.close(fd)
        except OSError:
            pass


def _write_repair_meta(pid, log=""):
    try:
        _REPAIR_META.parent.mkdir(parents=True, exist_ok=True)
        _REPAIR_META.write_text(json.dumps(
            {"pid": int(pid or 0), "ts": time.time(), "log": str(log)},
            ensure_ascii=False), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


def _repair_meta_pid() -> int:
    """读上一次修复启动的服务 PID；已退出则返回 0（不拿死 PID 当真）。"""
    try:
        d = json.loads(_REPAIR_META.read_text(encoding="utf-8"))
        pid = int(d.get("pid") or 0)
    except Exception:  # noqa: BLE001
        return 0
    return pid if pid > 0 and _pid_alive(pid) else 0


def _json_obj(body) -> dict:
    try:
        d = json.loads(body)
        return d if isinstance(d, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _url_port(url: str) -> int:
    try:
        p = urlsplit(url).port
        return int(p) if p else 0
    except Exception:  # noqa: BLE001
        return 0


def _wait_local_ready(proc=None, timeout=45.0, url=None, poll_s=2.0,
                      need=2):
    """等 8772 就绪，区分「加载慢」与「崩溃」。

    判就绪：连续 `need` 次 `status=ready`，且进程身份不变（spawn 的 Popen
    还活着 / meta 里的 PID 还活着 / uptime 不回退）。
    判崩溃：自己 spawn 的进程已退出，或已知 PID 已死亡；端口暂时没开只算
    「启动中」（service.py 先加载引擎后监听），不据此误杀加载慢的进程。
    硬超时：`timeout` 秒后仍未就绪 ⇒ False（不会无限等）。
    返回 (ready, detail_dict)。
    """
    base = (url or LOCAL).rstrip("/")
    health = base + "/health"
    port = _url_port(base)
    t0 = time.time()
    deadline = t0 + max(5.0, float(timeout))
    pid = int(getattr(proc, "pid", 0) or 0) if proc is not None else 0
    pid_source = "spawn" if pid else "none"
    if not pid:
        pid = _repair_meta_pid()
        pid_source = "meta" if pid else "none"
    streak = restarts = 0
    streak_pid = 0          # 连续 ready 期间的进程身份（PID 变了就重新计数）
    last_status = "unknown"
    last_uptime = None

    def _detail(outcome, **kw):
        d = {"outcome": outcome, "pid": pid, "pid_source": pid_source,
             "ready_streak": streak, "streak_pid": streak_pid,
             "restarts": restarts, "last_status": last_status,
             "elapsed_s": round(time.time() - t0, 1)}
        d.update(kw)
        return d

    while True:
        remain = deadline - time.time()
        if remain <= 0:
            return False, _detail("timeout",
                                  detail="硬超时 %.0fs 内未取得连续 %d 次 ready"
                                         % (max(5.0, float(timeout)), need))
        if proc is not None:
            rc = proc.poll()
            if rc is not None:
                code, body, _err = _req(health, timeout=3)
                data = _json_obj(body)
                if code == 200 and data.get("status") == "ready":
                    return True, _detail("recovered_by_other", exit_code=rc,
                                         detail="启动进程已退出，但 8772 已由其它守护拉起")
                return False, _detail("crashed", exit_code=rc,
                                      detail="修复进程已退出（崩溃）")
        elif pid and not _pid_alive(pid):
            # 观察模式下 meta 可能已被另一个修复流程更新：先看新 PID，
            # 只有确实没有存活的新进程才判崩溃。
            fresh = _repair_meta_pid()
            if fresh and fresh != pid and _pid_alive(fresh):
                restarts += 1
                pid, pid_source = fresh, "meta"
                streak = 0
                streak_pid = 0
            else:
                return False, _detail("crashed",
                                      detail="修复进程 PID %d 已退出" % pid)
        if port and not _port_open(port):
            streak = 0
            streak_pid = 0
            last_status = "port_closed"
            time.sleep(min(poll_s, max(0.2, remain)))
            continue
        code, body, _err = _req(health, timeout=3)
        data = _json_obj(body)
        status = str(data.get("status") or "")
        last_status = status or ("http_%s" % code)
        if code == 200 and status == "ready":
            try:
                uptime = float(data.get("uptime_sec"))
            except (TypeError, ValueError):
                uptime = None
            # 当前服务进程身份：spawn 的进程用 Popen.pid（不会变）；观察模式
            # 每次都重读 meta，运行中 PID 变了才能被发现。
            if proc is not None:
                cur_pid = int(getattr(proc, "pid", 0) or 0)
            else:
                cur_pid = _repair_meta_pid() or pid
                if cur_pid:
                    pid, pid_source = cur_pid, "meta"
            if not cur_pid:
                cur_pid = _repair_meta_pid()
                if cur_pid:
                    pid, pid_source = cur_pid, "meta"
            restarted = False
            if (last_uptime is not None and uptime is not None
                    and uptime + 1.0 < last_uptime):
                restarts += 1          # uptime 回退 = 进程重启过
                restarted = True
            last_uptime = uptime
            alive = True
            if proc is not None:
                alive = proc.poll() is None
            elif cur_pid:
                alive = _pid_alive(cur_pid)
            if not alive:
                restarts += 1          # 进程已退出 = 崩溃
                streak = 0
                streak_pid = 0
                pid, pid_source = 0, "none"
            elif restarted:
                # 重启后的第一次 ready 不能续接旧进程的连续计数。
                streak = 1
                streak_pid = cur_pid
            else:
                if streak_pid and cur_pid and streak_pid != cur_pid:
                    restarts += 1      # PID 变了 = 崩溃后被重新拉起
                    streak = 1
                else:
                    streak += 1
                streak_pid = cur_pid
            if streak >= need:
                return True, _detail("ready")
        else:
            streak = 0
            streak_pid = 0
        time.sleep(min(poll_s, max(0.2, remain)))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repair", action="store_true")
    ap.add_argument("--json-out", default="")
    ap.add_argument("--wait", type=float, default=45.0)
    args = ap.parse_args()
    checks, fails, warns, repairs = [], [], [], []

    def ck(name, ok, detail="", hard=True):
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})
        if not ok:
            (fails if hard else warns).append(name + (": " + str(detail)[:200] if detail else ""))

    # App HTTP
    code, body, err = _req_auth("/api/health")
    ck("App 8765 /api/health", code == 200, "code=%s %s" % (code, err))
    code2, body2, err2 = _req_auth("/api/status/sidebar")
    ck("App /api/status/sidebar", code2 == 200, "code=%s %s" % (code2, err2))
    code3, body3, err3 = _req_auth("/api/dsh/guard")
    try:
        g = json.loads(body3) if code3 == 200 else {}
    except Exception:
        g = {}
    ck("DSH guard", code3 == 200 and bool(g.get("enabled")),
       "code=%s enabled=%s" % (code3, g.get("enabled")))
    chief = _chief_state()
    _cg = chief.get("guard") or {}
    ck("App 总守护（SA 自主层）", chief.get("online") or chief.get("stopped"),
       "online=%s role=%s age_s=%s stopped=%s daemon_pid=%s "
       "app_pid=%s uptime_s=%s pid_changes=%s external_pid_changes=%s "
       "pid_changes_1h=%s external_1h=%s outages=%s outages_1h=%s "
       "flapping=%s last_outage_s=%s"
       " repairs=llm%s/bge%s/tsa%s automation=headless%s/selenium%s/bge%s "
       "version_enters=%s latest=%s busy=%s"
       % (chief.get("online"), chief.get("role"), chief.get("age_s"),
          chief.get("stopped"), chief.get("pid"), _cg.get("app_pid"),
          _cg.get("app_uptime_s"), _cg.get("app_pid_changes"),
          _cg.get("external_app_pid_changes") or 0,
          _cg.get("app_pid_changes_1h") or 0,
          _cg.get("external_pid_changes_1h") or 0,
          _cg.get("app_outages"), _cg.get("app_outages_1h") or 0,
          _cg.get("app_flapping"), _cg.get("last_outage_s"),
          (chief.get("heartbeat") or {}).get("local_llm_repairs") or 0,
          (chief.get("heartbeat") or {}).get("bge_repairs") or 0,
          (chief.get("heartbeat") or {}).get("tsa_repairs") or 0,
          _cg.get("headless_count") or 0,
          _cg.get("selenium_procs") or 0,
          _cg.get("bge_procs") or 0,
          _cg.get("version_enters") or 0,
          _cg.get("version_latest_seen") or "",
          _cg.get("version_busy_retries") or 0),
       hard=not chief.get("stopped"))
    _pj = _cg.get("project_ok")
    if _pj is not None:
        _pa = _cg.get("project_anomalies") or []
        ck("项目全域健康（总守护视角）", bool(_pj),
           "project_ok=%s anomalies=%s" % (_pj, _pa[:6]),
           hard=False)

    # local LLM + watchdog
    # ★ 2026-12-16：hybrid 模式下 legacy 0.5B 8772/8773 已退役（App 2.16.125 起），
    #   旧判据固定探 8772 ⇒ 每轮 4 条虚假软告警。hybrid 时改读 /api/health 里
    #   hybrid_chain 四通道真实读数（llama/forge HTTP 通 + retrieval gpu_ok）。
    try:
        _hb = json.loads(body) if code == 200 else {}
    except Exception:
        _hb = {}
    _hc = _hb.get("hybrid_chain") if isinstance(_hb, dict) else {}
    _hybrid = isinstance(_hc, dict) and str(_hc.get("mode") or "") == "hybrid"
    local_ready = False
    if _hybrid:
        _llama_ok = bool((_hc.get("llama") or {}).get("ok"))
        _forge_ok = bool((_hc.get("forge") or {}).get("ok"))
        _ret_ok = bool((_hc.get("retrieval") or {}).get("gpu_ok"))
        local_ready = bool(_llama_ok and _forge_ok and _ret_ok)
        ck("本地 LLM hybrid 通道", local_ready,
           "llama=%s forge=%s retrieval_gpu=%s"
           % (_llama_ok, _forge_ok, _ret_ok), hard=False)
        ck("本地 LLM ready", local_ready, "mode=hybrid", hard=False)
    else:
        codeL, bodyL, errL = _req(LOCAL + "/health", timeout=4)
        ck("本地 LLM 8772 /health", codeL == 200, "code=%s %s" % (codeL, errL), hard=False)
        try:
            local_ready = json.loads(bodyL).get("status") == "ready"
        except Exception:
            pass
        ck("本地 LLM ready", local_ready, "status=%s" % (codeL if not bodyL else "unknown"), hard=False)
        try:
            sb = json.loads(body) if code == 200 else {}
            wd = bool((sb.get("llm") or {}).get("watchdog_ok"))
        except Exception:
            wd = False
        ck("本地 LLM watchdog 状态", wd, "watchdog_ok=%s" % wd, hard=False)

    # BGE
    codeB, bodyB, errB = _req(BGE + "/health", timeout=4)
    ck("BGE 8771 /health", codeB == 200, "code=%s %s" % (codeB, errB), hard=False)

    # ports
    ck("App 8765 监听", _port_open(8765), "port closed")
    if _hybrid:
        ck("本地 LLM 8080 监听", _port_open(8080), "port closed", hard=False)
    else:
        ck("本地 LLM 8772 监听", _port_open(8772), "port closed", hard=False)

    # disk / size
    try:
        du = shutil.disk_usage(str(ROOT))
        free_gb = du.free / (1024 ** 3)
    except Exception:
        free_gb = 0.0
    ck("磁盘剩余 >= 2GB", free_gb >= 2.0, "free=%.1fGB" % free_gb)
    try:
        _sec = subprocess.run([sys.executable,
                               str(ROOT / "scripts" / "secret_scan.py")],
                              cwd=str(ROOT), capture_output=True,
                              text=True, timeout=120, encoding="utf-8", errors="replace")
        ck("tracked secret scan", _sec.returncode == 0,
           (_sec.stdout or _sec.stderr or "")[-200:])
    except Exception as _sec_e:  # noqa: BLE001
        ck("tracked secret scan", False, str(_sec_e)[:200], hard=False)
    ck("outputs 可写", os.access(ROOT / "outputs", os.W_OK), str(ROOT / "outputs"))
    ck("dgtf_memory 可写", os.access(ROOT / "dgtf_memory", os.W_OK), str(ROOT / "dgtf_memory"))

    # task/proposal from sidebar/API
    try:
        tcode, tbody, _ = _req_auth("/api/tasks")
        tasks = (json.loads(tbody).get("tasks") if tcode == 200 else []) or []
        running = [t for t in tasks if str(t.get("status")) in ("running", "queued")]
        ck("无 running/queued 任务", not running, "running=%d" % len(running), hard=False)
        # 401/超时时不能默认成 0 —— 旧实现会把「读不到」静默判成「没有待办」。
        ck("任务列表可读", tcode == 200, "code=%s" % tcode, hard=False)
    except Exception:
        running = []
    try:
        # 提案列表是大响应（~0.8MB / 300 条），App 繁忙时首包可超过 20s。
        pcode, pbody, _ = _req_auth("/api/dsh/proposals", timeout=45)
        props = (json.loads(pbody).get("proposals") if pcode == 200 else []) or []
        pending = [p for p in props if str(p.get("status")) == "pending"]
        ck("提案 pending <= 20", len(pending) <= 20, "pending=%d" % len(pending), hard=False)
        ck("提案列表可读", pcode == 200, "code=%s" % pcode, hard=False)
    except Exception:
        pending = []

    # log sizes / temp
    for name in ("_app_out_8765.log", "_app_err_8765.log"):
        p = ROOT / name
        sz = _size(p)
        ck(name + " < 10MB", sz < 10 * 1024 * 1024, "size=%dB" % sz, hard=False)
    tmp = ROOT / "_audit_tmp"
    ck("_audit_tmp 大小 < 100MB", _size(tmp) < 100 * 1024 * 1024,
       "size=%dB" % _size(tmp), hard=False)

    # audit freshness
    now = time.time()
    for rel in ("docs/app_audit_latest.json", "docs/outputs_audit_latest.json",
                "docs/proposals_reassess_latest.json"):
        p = ROOT / rel
        age = now - p.stat().st_mtime if p.is_file() else 1e9
        ck(rel + " 新鲜(<2h)", age < 7200, "age=%.0fs" % age, hard=False)

    # static cache consistency
    idx = ROOT / "dgtf_app" / "static" / "index.html"
    versions = set()
    if idx.is_file():
        versions = set(re.findall(r"\?v=([0-9A-Za-z._-]+)", idx.read_text(encoding="utf-8", errors="replace")))
    ck("静态缓存版本一致", len(versions) == 1, ",".join(sorted(versions)))

    # auto repair
    if args.repair and not chief.get("online") and not chief.get("stopped"):
        try:
            _r = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "autonomy_guardian.py"),
                 "--start"], cwd=str(ROOT), capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=60)
            repairs.append({"action": "start_autonomy_chief",
                            "ok": _r.returncode == 0,
                            "detail": (_r.stdout or _r.stderr or "")[-300:]})
        except Exception as _e:  # noqa: BLE001
            repairs.append({"action": "start_autonomy_chief", "ok": False,
                            "detail": "%s: %s" % (type(_e).__name__,
                                                  str(_e)[:200])})
        time.sleep(2)
        chief = _chief_state()
        ck("App 总守护自动修复", chief.get("online"),
           "online=%s pid=%s" % (chief.get("online"), chief.get("pid")))
    if args.repair and not local_ready and not _hybrid:
        _port_up = _port_open(8772)
        _lock = _acquire_repair_lock()
        _proc = None
        try:
            if _lock is None:
                repairs.append({"action": "start_local_llm", "ok": True,
                                "detail": "另一个修复流程持锁运行；本流程只观察，不重复启动"})
                _observe = True
            elif _port_up:
                repairs.append({"action": "start_local_llm", "ok": True,
                                "detail": "8772 端口已开但未 ready（加载中）；不重复启动，只观察"})
                _observe = True
            else:
                ok, info, _proc = _repair_local()
                repairs.append({"action": "start_local_llm", "ok": bool(ok),
                                "detail": str(info)})
                _observe = bool(ok)
            if _observe:
                local_ready, _wd = _wait_local_ready(
                    _proc, timeout=max(5.0, float(args.wait)))
                repairs.append({"action": "wait_local_ready", "ok": bool(local_ready),
                                "detail": json.dumps(_wd, ensure_ascii=False)})
        finally:
            _release_repair_lock(_lock)
        _rlast = repairs[-1] if repairs else {}
        ck("本地 LLM 自动修复", local_ready,
           "repair=%s" % str(_rlast.get("detail") or "")[:300])

    out = {"ok": not fails, "ts": time.time(), "root": str(ROOT),
           "checks": checks, "fails": fails, "warnings": warns,
           "repairs": repairs, "free_gb": round(free_gb, 1),
           "outputs_size_mb": round(_size(ROOT / "outputs") / 1024 / 1024, 1),
           # work_backup 是工程任务的临时回滚快照（历史累计 185 份、>60 万文件），
           # 扫描它会把整个系统检查拖到数分钟；体积读数明确排除并留痕。
           "memory_size_mb": round(_size(
               ROOT / "dgtf_memory",
               skip=(ROOT / "dgtf_memory" / "evals" / "work_backup",)
           ) / 1024 / 1024, 1),
           "memory_size_excludes": ["dgtf_memory/evals/work_backup"]}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    if args.json_out:
        op = ROOT / args.json_out
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print("JSON_OUT", op)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
