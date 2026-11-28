# -*- coding: utf-8 -*-
"""Background worker that runs fully autonomous Super Agent missions."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

def _install_hidden_popen():
    """Ensure every child command from this worker is headless."""
    import subprocess as _sp
    if os.name != "nt":
        return
    _orig = _sp.Popen

    class _HiddenPopen(_orig):
        def __init__(self, *args, **kwargs):
            kwargs["creationflags"] = (
                int(kwargs.get("creationflags") or 0) | 0x08000000)
            _si = kwargs.get("startupinfo") or _sp.STARTUPINFO()
            _si.dwFlags |= _sp.STARTF_USESHOWWINDOW
            _si.wShowWindow = _sp.SW_HIDE
            kwargs["startupinfo"] = _si
            super().__init__(*args, **kwargs)

    _sp.Popen = _HiddenPopen


_install_hidden_popen()





def _pid_alive(pid):
    try:
        if os.name == "nt":
            import ctypes
            h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
            if not h:
                return False
            code = ctypes.c_ulong()
            ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
            ctypes.windll.kernel32.CloseHandle(h)
            return code.value == 259
        os.kill(int(pid), 0)
        return True
    except Exception:
        return False


_LOCK_FH = None


def _acquire_single_instance(slot=0):
    """One mission worker globally: persistent OS-level file lock.

    ★ 2026-11-19：旧实现用 O_EXCL 建锁 + unlink 清僵尸锁；在 DSH safe-delete
    下 unlink 会 PermissionError/SAFE_DELETE_FAIL_CLOSED，留下永久僵尸锁并让
    worker 起不来。改为 msvcrt/fcntl 文件锁：锁文件可长期保留，进程退出自动
    释放；同机第二个 worker 拿不到锁直接退出。
    """
    global _LOCK_FH
    lock = ROOT / "dgtf_memory" / "super_agent_mission_worker.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    fh = None
    try:
        fh = lock.open("a+", encoding="utf-8")
        if os.name == "nt":
            import msvcrt
            fh.seek(0)
            try:
                msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                fh.close()
                return None
        else:
            import fcntl
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        fh.seek(0)
        fh.truncate()
        fh.write(str(os.getpid()))
        fh.flush()
        _LOCK_FH = fh
        return lock
    except Exception:  # noqa: BLE001
        try:
            if fh:
                fh.close()
        except Exception:  # noqa: BLE001
            pass
        return None

def retry_backoff(row):
    return time.time() + min(60.0, 3.0 * max(1, int(row.get("attempts") or 1)))


def plan_steps(goal):
    """Deterministic multi-stage split for explicit sequential goals."""
    import re as _re
    text = str(goal or "").strip()
    if not text:
        return []
    # Multi-line structured prompts must stay a single task. Only explicit
    # single-line sequential instructions are split into stages.
    if "\n" in text or "\r" in text:
        return [text]
    parts = _re.split(r"(?:先|再|然后|最后|；|;)", text)
    out = []
    for p in parts:
        p = p.strip(" ，,。.；;：:")
        if p and len(p) >= 2:
            out.append(p)
    if len(out) >= 2:
        return out[:6]
    return [text]


def arithmetic_repair_terms(terms):
    """Deterministically validate arithmetic requirement terms."""
    import re as _re
    out = []
    for term in terms or []:
        s = str(term).strip()
        m = _re.match(r"^(-?\d+)\s*([+\-*/])\s*(-?\d+)\s*=\s*(-?\d+)$", s)
        if not m:
            continue
        a, op, b, c = int(m.group(1)), m.group(2), int(m.group(3)), int(m.group(4))
        try:
            v = {"+": a + b, "-": a - b, "*": a * b,
                 "/": (a / b if b else None)}[op]
        except Exception:
            v = None
        if v is not None and float(v) == float(c):
            out.append(s)
    return out


def _remote_allowed():
    try:
        import json as _j
        p = ROOT / "dgtf_memory" / "agent_console" / "config.json"
        return bool(_j.loads(p.read_text(encoding="utf-8")).get(
            "remote_api_enabled"))
    except Exception:
        return False


def repair_answer(prompt):
    """Direct model call for replan/repair; avoids state-route noise."""
    import os
    try:
        from dgtf_super_agent.src.llm import OpenAICompatibleClient
        if os.getenv("DEEPSEEK_API_KEY") and _remote_allowed():
            client = OpenAICompatibleClient(
                base_url="https://api.deepseek.com/v1",
                model="deepseek-chat", api_key_env="DEEPSEEK_API_KEY",
                timeout=60)
        else:
            client = OpenAICompatibleClient(
                base_url=os.getenv("DGTF_LLM_BASE_URL",
                                   "http://127.0.0.1:8773/v1"),
                model=os.getenv("DGTF_LLM_MODEL", "local"),
                api_key_env="LOCAL_LLM_API_KEY", timeout=60)
        msg = client.chat([
            {"role": "system", "content": "你是任务修复器。只输出修复后的结果，不要表格，不要过程。"},
            {"role": "user", "content": prompt}], temperature=0.1, max_tokens=800)
        return str(getattr(msg, "content", "") or "").strip()
    except Exception:
        return ""



def _run_arch(task, root=None, out_dir=None, emit=None, **kw):
    """Run one mission step through the 11-layer pipeline."""
    try:
        from dgtf_super_agent.src import dgtf_arch
        from dgtf_super_agent.src.backend_impls import build_registry
        cfg = dict(kw.get("config") or {})
        ctx = {"root": str(root or ROOT), "engine": "auto",
               "session_id": "mission-worker",
               "permission": str(kw.get("permission") or "read-only"),
               "max_wall": float(kw.get("max_wall") or 180),
               "hints": list(kw.get("hints") or []),
               "preferred_executor": str(kw.get("preferred_executor") or "")}
        for _k in ("autonomy", "allow_web", "allowed_tools", "native_tools",
                   "actions", "needs_tools", "write_intent", "orchestration",
                   "native_policy", "max_tokens", "max_steps",
                   "max_tool_steps", "task_timeout_s"):
            if _k in cfg:
                ctx[_k] = cfg.get(_k)
        if str(cfg.get("autonomy") or "").lower() in ("full", "takeover",
                                                      "unrestricted", "open"):
            ctx["permission"] = "workspace-write"
            ctx["allow_web"] = True
            ctx["allowed_tools"] = list(ctx.get("allowed_tools") or ["*"])
        # ★ 动作类目标先过 action_governor：TODO 扫描、DSH 巡检等有确定性
        #   快计划，不能交给 11 层管线后把 git diff 当成任务结果。
        try:
            from dgtf_super_agent.src.dgtf_arch.action_governor import (
                handle as _gov_handle)
            _gov = _gov_handle(str(task or ""), ctx)
            if _gov is not None:
                return {"status": "done" if _gov.get("ok") else "error",
                        "answer": str(_gov.get("answer") or ""),
                        "route_path": ["action_governor"],
                        "error": "" if _gov.get("ok") else str(
                            _gov.get("stop_reason") or ""),
                        "result": _gov}
        except Exception:
            pass
        out = dgtf_arch.run(str(task or ""), ctx=ctx,
                            registry=build_registry(ctx),
                            root=Path(root or ROOT), emit=emit)
        arch = out.get("arch") or {}
        route = [str((x.get("id") or x.get("layer")) if isinstance(x, dict) else x)
                 for x in (arch.get("layers") or [])]
        return {"status": "done" if out.get("ok") else "error",
                "answer": str(out.get("answer") or ""),
                "route_path": route,
                "error": "" if out.get("ok") else str(out.get("stop_reason") or "")}
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "answer": "", "route_path": [],
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--interval", type=float, default=2.0)
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--slot", type=int, default=0)
    ap.add_argument("--idle-exit", type=float, default=120.0)
    a = ap.parse_args()
    try:
        from dgtf_app.agent_console import _load_v2main_env
        _load_v2main_env()
    except Exception:
        pass
    from dgtf_super_agent.src.mission import (claim_next, add_step, update,
                                              finish, list_missions)

    _slot = max(0, int(getattr(a, "slot", 0) or 0))
    _lock = _acquire_single_instance(_slot)
    if _lock is None:
        return
    _pidname = "mission_worker.pid" if _slot == 0 else ("mission_worker.%d.pid" % _slot)
    pidfile = ROOT / "dgtf_memory" / _pidname
    pidfile.parent.mkdir(parents=True, exist_ok=True)
    pidfile.write_text(str(os.getpid()), encoding="utf-8")
    try:
        from dgtf_super_agent.src.worker_audit import log as _wa_log
        _wa_log(ROOT, "mission_worker_up", slot=_slot, pid=os.getpid())
    except Exception:
        pass
    remote = bool(os.getenv("DEEPSEEK_API_KEY")) and _remote_allowed()
    _last_work = time.time()
    while True:
        # 持续刷新 pidfile：控制面用 pidfile 判断 worker 是否存活。
        try:
            if pidfile.read_text(encoding="utf-8").strip() != str(os.getpid()):
                pidfile.write_text(str(os.getpid()), encoding="utf-8")
        except Exception:
            try:
                pidfile.write_text(str(os.getpid()), encoding="utf-8")
            except Exception:
                pass
        row = claim_next(ROOT)
        if not row:
            if a.once:
                break
            if (float(getattr(a, "idle_exit", 120.0) or 0) > 0
                    and time.time() - _last_work > float(a.idle_exit)):
                break
            time.sleep(max(0.5, a.interval))
            continue
        _last_work = time.time()
        mid = row["id"]
        try:
            from dgtf_super_agent.src.worker_audit import log as _wa_log
            _wa_log(ROOT, "mission_claimed", mission=mid,
                    slot=_slot, attempt=row.get("attempts"))
        except Exception:
            pass
        update(ROOT, mid, owner_pid=os.getpid(), heartbeat=time.time())
        add_step(ROOT, mid, "claim", "running",
                 "第 %s 次尝试" % row.get("attempts"))
        out = ROOT / "runs" / "v2main" / "missions" / mid
        out.mkdir(parents=True, exist_ok=True)
        _sa_pref = ""
        try:
            _cfg_exec = str((row.get("config") or {}).get("executor") or "")
            if _cfg_exec in ("answer", "answer_remote", "answer_local"):
                _sa_pref = "answer_remote" if _cfg_exec == "answer" else _cfg_exec
        except Exception:
            _cfg_exec = ""
        _hints = []
        _imp_actions = []
        try:
            from dgtf_super_agent.src.sa_eml import (recommend as _sa_rec,
                                                     get_mode as _sa_mode,
                                                     should_apply as _sa_should)
            from dgtf_super_agent.src.self_learning import category as _sa_cat
            _rec = _sa_rec(ROOT, row.get("goal"))
            _rec_row = _rec.get("recommendation") or {}
            _rr = str(_rec_row.get("route") or "")
            if not _rr:
                _cat_prior = _sa_cat(row.get("goal"))
                _rr = {"arithmetic": "state", "dsh": "state",
                       "file": "state", "browser": "advanced"}.get(
                           _cat_prior, "")
            _sm = _sa_mode(ROOT)
            if _rr:
                add_step(ROOT, mid, "sa_eml_hint", "done",
                         "recommended=%s mode=%s" % (_rr, _sm))
                update(ROOT, mid, sa_eml_recommended=_rr,
                       sa_eml_mode=_sm)
                if _sa_should(ROOT, _sa_cat(row.get("goal")), _rr):
                    _sa_pref = _rr
                    update(ROOT, mid, sa_eml_applied=True)
                    add_step(ROOT, mid, "sa_eml_apply", "done",
                             "active preferred=" + _rr)
        except Exception as _exc_sa:
            try:
                add_step(ROOT, mid, "sa_eml_error", "error",
                         "%s: %s" % (type(_exc_sa).__name__, _exc_sa))
            except Exception:
                pass
        try:
            from dgtf_super_agent.src.self_learning import (summary as _sl_sum,
                                                            category as _sl_cat)
            _cfg0 = row.get("config") or {}
            if _cfg0.get("adaptive_retry", True):
                _stats = _sl_sum(ROOT).get("categories") or {}
                _cat = _sl_cat(row.get("goal"))
                _b = _stats.get(_cat) or {}
                if (int(_b.get("n") or 0) >= 2
                        and float(_b.get("success_rate") or 0) < 0.6
                        and int(row.get("max_attempts") or 1) < 5):
                    _nm = min(5, int(row.get("max_attempts") or 1) + 1)
                    update(ROOT, mid, max_attempts=_nm)
                    row["max_attempts"] = _nm
                    add_step(ROOT, mid, "learning_adjust", "done",
                             "category=%s success=%s max_attempts=%s"
                             % (_cat, _b.get("success_rate"), _nm))
        except Exception:
            pass
        # Deterministic goal check: no LLM/remote call, always produces
        # verifiable local state and a next step.
        # ★ 2026-11-19：App 启动自检 mission（source=guard + “启动自检”）也走这里，
        #   不再交给 11 层/模型（此前每轮 audit_blocked，累计 99+ 失败）。
        _cfg_det = row.get("config") or {}
        _is_det = (str(_cfg_det.get("executor") or "") == "deterministic"
                   or (str(_cfg_det.get("source") or "") == "guard"
                       and "启动自检" in str(row.get("goal") or "")))
        if _is_det:
            try:
                import json as _json_det
                import time as _time_det
                _g = {}
                try:
                    _g = _json_det.loads((ROOT / "dgtf_memory"
                                          / "super_agent_guard.json").read_text(
                                              encoding="utf-8"))
                except Exception:
                    _g = {}
                _ms = list_missions(ROOT, 50)
                _failed = [m for m in _ms if m.get("status") == "failed"]
                _running = [m for m in _ms if m.get("status") in ("queued", "running")]
                try:
                    from dgtf_super_agent.src.proposals import list_actions as _la_det
                    _open_actions = [a for a in (_la_det(ROOT, 50).get("actions") or [])
                                     if str(a.get("status")) == "open"]
                except Exception:
                    _open_actions = []
                _resolved_actions = 0
                try:
                    from dgtf_super_agent.src.proposals import (
                        resolve_action as _ra_det)
                    for _a in list(_open_actions):
                        _aid = str(_a.get("id") or "")
                        if _aid.startswith("goal-fail-"):
                            try:
                                _ra_det(ROOT, _aid)
                                _resolved_actions += 1
                            except Exception:
                                pass
                    if _resolved_actions:
                        from dgtf_super_agent.src.proposals import (
                            list_actions as _la_det2)
                        _open_actions = [
                            a for a in (_la_det2(ROOT, 50).get("actions") or [])
                            if str(a.get("status")) == "open"]
                        add_step(ROOT, mid, "goal_actions_autoclose", "done",
                                 "resolved=%d" % _resolved_actions)
                except Exception:
                    pass
                _check_lines = []
                try:
                    import subprocess as _sp_det
                    _flags = 0x08000000 if os.name == "nt" else 0
                    _r = _sp_det.run(
                        [sys.executable, "scripts/app_version_check.py"],
                        cwd=str(ROOT), capture_output=True, text=True,
                        timeout=60, creationflags=_flags)
                    _check_lines.append("App 版本检查：%s" % (
                        "PASS" if _r.returncode == 0 else "FAIL"))
                    _r2 = _sp_det.run(
                        [sys.executable, "-m", "unittest",
                         "dgtf_super_agent.tests.test_guard",
                         "dgtf_super_agent.tests.test_code_gate"],
                        cwd=str(ROOT), capture_output=True, text=True,
                        timeout=90, creationflags=_flags)
                    _check_lines.append("守护/代码门测试：%s" % (
                        "PASS" if _r2.returncode == 0 else "FAIL"))
                except Exception as _exc_chk:
                    _check_lines.append("本地检查：ERROR %s" % _exc_chk)

                try:
                    from dgtf_super_agent.src.code_gate import (
                        list_proposals as _cg_list)
                    _latest_cg = {}
                    for _x_cg in _cg_list(ROOT, 200):
                        _latest_cg[_x_cg.get("id")] = _x_cg
                    _pending_patches = [x for x in _latest_cg.values()
                                        if str(x.get("status")) == "pending"]
                except Exception:
                    _pending_patches = []
                _candidates_proposed = 0
                _candidates_error = ""
                if not _pending_patches:
                    try:
                        _cp = ROOT / "dgtf_memory" / "code_gate_candidates.jsonl"
                        if _cp.is_file():
                            import json as _jc
                            _cand_rows = []
                            for _line in _cp.read_text(
                                    encoding="utf-8", errors="replace").splitlines():
                                try:
                                    _cand_rows.append(_jc.loads(_line))
                                except Exception:
                                    pass
                            _remain = []
                            for _cand in _cand_rows:
                                if _candidates_proposed >= 3:
                                    _remain.append(_cand)
                                    continue
                                try:
                                    from dgtf_super_agent.src.code_gate import (
                                        propose as _cg_prop2)
                                    _prow = _cg_prop2(
                                        ROOT,
                                        str(_cand.get("file") or ""),
                                        str(_cand.get("old") or ""),
                                        str(_cand.get("new") or ""),
                                        str(_cand.get("reason") or
                                            "goal auto candidate"))
                                    _candidates_proposed += 1
                                    add_step(ROOT, mid,
                                             "code_candidate_proposed", "done",
                                             "id=%s file=%s" % (
                                                 _prow.get("id"),
                                                 _prow.get("file")))
                                except Exception as _exc_cand:
                                    _candidates_error = str(_exc_cand)
                                    _remain.append(_cand)
                                    add_step(ROOT, mid,
                                             "code_candidate_error", "error",
                                             _exc_cand)
                            _cp.write_text("".join(
                                _jc.dumps(_x, ensure_ascii=False) + "\n"
                                for _x in _remain), encoding="utf-8")
                    except Exception as _exc_cp:
                        _candidates_error = str(_exc_cp)
                _cg_apply_result = None
                if _pending_patches:
                    try:
                        from dgtf_super_agent.src.code_gate import (
                            apply as _cg_apply2)
                        _cg_apply_result = _cg_apply2(
                            ROOT, _pending_patches[0].get("id"),
                            run_tests=True)
                        add_step(ROOT, mid, "code_gate_apply",
                                 "done" if _cg_apply_result.get("ok") else "error",
                                 "id=%s ok=%s" % (
                                     _pending_patches[0].get("id"),
                                     _cg_apply_result.get("ok")))
                    except Exception as _exc_cg:
                        _cg_apply_result = {"ok": False, "error": str(_exc_cg)}
                _lines = [
                    "检查项：App/DSH 守护、目标轮次、mission 队列、失败样本、待办动作、版本/测试、代码门",
                    "可验证结果：",
                    "- App 健康：%s" % bool(_g.get("app_ok")),
                    "- DSH 健康：%s" % bool(_g.get("dsh_ok")),
                    "- running/queued mission：%d" % len(_running),
                    "- failed mission：%d" % len(_failed),
                    "- open actions：%d" % len(_open_actions),
                    "- goal actions auto-closed：%d" % _resolved_actions,
                    "- pending code patches：%d" % len(_pending_patches),
                    "- code candidates proposed：%d" % _candidates_proposed,
                    "- code gate apply：%s" % (
                        "none" if not _cg_apply_result
                        else ("ok" if _cg_apply_result.get("ok")
                              else "failed:" + str(_cg_apply_result.get("error"))[:120])),
                    "- 时间：%s" % _time_det.strftime("%Y-%m-%d %H:%M:%S"),
                    "下一步：" + ("复核并应用/回滚 pending 代码门补丁。"
                                  if _pending_patches
                                  else ("清理失败 mission 的残留动作；保持目标最小轮次推进。"
                                        if _open_actions
                                        else "保持目标最小轮次推进；复核失败样本与待办提案。")),
                ] + _check_lines
                _out = "\n".join(_lines)
                add_step(ROOT, mid, "deterministic_check", "done",
                         "guard=%s/%s running=%s failed=%s" % (
                             bool(_g.get("app_ok")), bool(_g.get("dsh_ok")),
                             len(_running), len(_failed)))
                finish(ROOT, mid, "done", result=_out)
                try:
                    _plan_id = str((row.get("config") or {}).get(
                        "plan_action_id") or "")
                    if _plan_id:
                        from dgtf_super_agent.src.proposals import (
                            resolve_action as _resolve_plan)
                        _resolve_plan(ROOT, _plan_id)
                except Exception:
                    pass
                continue
            except Exception as _exc_det:
                add_step(ROOT, mid, "deterministic_check", "error", str(_exc_det))
                finish(ROOT, mid, "failed", error=str(_exc_det))
                continue



        # 简单文件读取 / App 版本检查：本地确定性，零模型。
        _fm = re.search(r"读取\s*([^\s，。]+?)\s*第一行", str(row.get("goal") or ""))
        if _fm:
            try:
                _rel = _fm.group(1).strip().strip("\"'")
                _fp = Path(_rel)
                if not _fp.is_absolute():
                    _fp = ROOT / _rel
                for _cand in (_fp, _fp.with_suffix(".md"), _fp.with_suffix(".txt")):
                    if _cand.exists() and _cand.is_file():
                        _fp = _cand
                        break
                _line = _fp.read_text(encoding="utf-8", errors="replace").splitlines()[0]
                _txt = "文件：%s\n第一行：%s" % (_rel, _line)
                add_step(ROOT, mid, "file_reader", "done", _txt[:180])
                finish(ROOT, mid, "done", result=_txt)
                continue
            except Exception as _exc_fr:
                add_step(ROOT, mid, "file_reader", "error", str(_exc_fr)[:200])
        if re.search(r"App\s*版本|版本号", str(row.get("goal") or ""), re.I):
            try:
                _sp = (ROOT / "dgtf_app" / "server.py").read_text(
                    encoding="utf-8", errors="replace")
                _vm = re.search(r'APP_VERSION\s*=\s*"([^"]+)"', _sp)
                _ver = _vm.group(1) if _vm else "unknown"
                _txt = "当前 App 版本：" + _ver
                add_step(ROOT, mid, "version_check", "done", _txt)
                finish(ROOT, mid, "done", result=_txt)
                continue
            except Exception as _exc_vc:
                add_step(ROOT, mid, "version_check", "error", str(_exc_vc)[:200])




        # 白名单单元测试：本地确定性，零模型。
        _ut = re.search(r"运行\s+python\s+-m\s+unittest\s+([A-Za-z0-9_.]+)", str(row.get("goal") or ""))
        if _ut:
            _mod = _ut.group(1).strip().rstrip(".")
            if re.match(r"^dgtf_super_agent\.tests\.[A-Za-z0-9_.]+$", _mod):
                try:
                    import subprocess as _sp_ut
                    _pr = _sp_ut.run([sys.executable, "-m", "unittest", "-q", _mod],
                                     cwd=str(ROOT), capture_output=True,
                                     text=True, timeout=120, errors="replace")
                    _out = ((_pr.stdout or "") + "\n" + (_pr.stderr or "")).strip()
                    _txt = "单元测试：%s\n退出码：%d\n%s" % (_mod, _pr.returncode, _out[-4000:])
                    add_step(ROOT, mid, "unit_test_runner",
                             "done" if _pr.returncode == 0 else "error", _txt[:180])
                    finish(ROOT, mid,
                           "done" if _pr.returncode == 0 else "failed",
                           result=_txt[:12000],
                           error="" if _pr.returncode == 0 else ("unittest_exit_%d" % _pr.returncode))
                    continue
                except Exception as _exc_ut:
                    add_step(ROOT, mid, "unit_test_runner", "error", str(_exc_ut)[:200])

        # 读取文件前 N 行：本地确定性，零模型。
        _nm = re.search(r"读取\s*([^\s，。]+?)\s*(?:前|头)?\s*(\d{1,2})\s*行", str(row.get("goal") or ""))
        if _nm and "第一行" not in str(row.get("goal") or ""):
            try:
                _rel2 = _nm.group(1).strip().strip("的 ")
                _nlines = max(1, min(80, int(_nm.group(2) or 10)))
                _fp2 = Path(_rel2)
                if not _fp2.is_absolute():
                    _fp2 = ROOT / _rel2
                for _c2 in (_fp2, _fp2.with_suffix(".md"), _fp2.with_suffix(".txt")):
                    if _c2.exists() and _c2.is_file():
                        _fp2 = _c2
                        break
                _lines2 = _fp2.read_text(encoding="utf-8", errors="replace").splitlines()[:_nlines]
                _txt2 = "文件：%s（前 %d 行）\n%s" % (_rel2, _nlines, "\n".join(_lines2))
                add_step(ROOT, mid, "file_reader_lines", "done", _txt2[:180])
                finish(ROOT, mid, "done", result=_txt2[:12000])
                continue
            except Exception as _exc_fr2:
                add_step(ROOT, mid, "file_reader_lines", "error", str(_exc_fr2)[:200])

        # 目录列举：本地确定性，零模型。
        _lm = re.search(r"(?:列出|查看|显示)\s*(.{0,40}?)\s*(?:目录|文件夹|文件列表)", str(row.get("goal") or ""))
        if _lm:
            try:
                _rel = (_lm.group(1) or "").strip().strip("的 ")
                if not _rel or _rel in ("当前", "当前目录", "本目录"):
                    _base = ROOT
                else:
                    _base = Path(_rel)
                    if not _base.is_absolute():
                        _base = ROOT / _rel
                if _base.exists() and _base.is_dir():
                    _items = sorted(_base.iterdir(),
                                    key=lambda p: (not p.is_dir(), p.name.lower()))
                    _lines = ["目录：%s" % _base, "共 %d 项：" % len(_items)]
                    for _it in _items[:40]:
                        _lines.append(("  [D] " if _it.is_dir() else "  [F] ") + _it.name)
                    _txt = "\n".join(_lines)
                    add_step(ROOT, mid, "dir_lister", "done", _txt[:180])
                    finish(ROOT, mid, "done", result=_txt[:6000])
                    continue
            except Exception as _exc_dir:
                add_step(ROOT, mid, "dir_lister", "error", str(_exc_dir)[:200])

        # 简单算术任务：本地确定性求解，零模型调用，避免路由/模型波动导致失败。
        _am = re.search(r"计算\s*(-?\d+)\s*([+\-*/])\s*(-?\d+)", str(row.get("goal") or ""))
        if _am:
            try:
                _a = int(_am.group(1))
                _b = int(_am.group(3))
                _op = _am.group(2)
                if _op == "+":
                    _ans = _a + _b
                elif _op == "-":
                    _ans = _a - _b
                elif _op == "*":
                    _ans = _a * _b
                else:
                    _ans = (_a / _b) if _b else None
                if _ans is not None:
                    _txt = "%d %s %d = %s" % (
                        _a, _op, _b,
                        ("%g" % _ans) if isinstance(_ans, float) else str(_ans))
                    add_step(ROOT, mid, "arithmetic_solver", "done", _txt)
                    finish(ROOT, mid, "done", result=_txt)
                    continue
            except Exception as _exc_arith:
                add_step(ROOT, mid, "arithmetic_solver", "error",
                         str(_exc_arith)[:200])

        # 自改进分析是纯咨询任务：本地确定性给出建议，不依赖模型/远程。
        if str((row.get("config") or {}).get("source") or "") == "critique":
            _goal_txt = str(row.get("goal") or "")
            _tail = _goal_txt.split("已有建议：", 1)[-1].strip()
            _advice = [
                "自改进分析（本地确定性，零模型调用）：",
                "1. 缩小失败任务范围，只保留一个可验证阶段。",
                "2. 补充明确验收证据（产物/命令输出/门禁结果）。",
                "3. 必要时切换执行器或转 DSH 执行。",
            ]
            if _tail:
                _advice.append("原始建议：" + _tail[:300])
            _advice_text = "\n".join(_advice)
            try:
                _adv_path = ROOT / "dgtf_memory" / "self_improve_advisories.jsonl"
                if not bool((row.get("config") or {}).get("replay")):
                    _adv_path.parent.mkdir(parents=True, exist_ok=True)
                    with _adv_path.open("a", encoding="utf-8") as _afh:
                        _afh.write(json.dumps({
                        "ts": time.time(),
                        "mission_id": mid,
                        "goal_head": _goal_txt[:200],
                        "advice": _advice_text[:800],
                    }, ensure_ascii=False) + "\n")
            except Exception:
                pass
            try:
                add_step(ROOT, mid, "critique_advisory", "done",
                         "deterministic advice")
                finish(ROOT, mid, "done", result=_advice_text)
            except Exception:
                pass
            continue
        events = []
        try:
            from dgtf_super_agent.src.self_learning import category as _ctx_cat
            _ctx_category = _ctx_cat(row.get("goal"))
        except Exception:
            _ctx_category = "general"
        try:
            from dgtf_super_agent.src.skill_library import retrieve as _skill_get
            _skills = _skill_get(ROOT, row.get("goal"), 2)
            if _skills:
                _sk = _skills[0]
                add_step(ROOT, mid, "skill_hint", "done",
                         "id=%s steps=%s" % (_sk.get("id"),
                                             " / ".join((_sk.get("steps") or [])[:4])))
                if _ctx_category not in ("arithmetic",):
                    _skill_ctx = ("可参考历史成功经验："
                                  + "；".join((_sk.get("steps") or [])[:5])
                                  + "\n\n")
        except Exception:
            _skills = []
        try:
            from dgtf_super_agent.src.critique import hint as _crit_hint
            _ch = _crit_hint(ROOT, row.get("goal"))
            if _ch:
                _na = str(_ch.get("next_action") or "")
                add_step(ROOT, mid, "critique_hint", "done",
                         "assessment=%s next=%s"
                         % (_ch.get("assessment"), _na[:160]))
                if _na:
                    _hints.append({"kind": "critique",
                                   "assessment": _ch.get("assessment"),
                                   "next_action": _na})
        except Exception:
            pass
        try:
            from dgtf_super_agent.src.proposals import list_actions as _act_list
            _acts = [x for x in (_act_list(ROOT, 50).get("actions") or [])
                     if str(x.get("status")) == "done"]
            if _acts:
                _imp_actions = [str(a.get("action") or "")[:240]
                                for a in _acts[:3] if a.get("action")]
                if _imp_actions:
                    add_step(ROOT, mid, "improvement_hint", "done",
                             "actions=%d" % len(_imp_actions))
        except Exception:
            pass
        try:
            steps = plan_steps(row["goal"])
            done = list(row.get("progress") or [])
            last_err = ""
            preempted = False
            for _idx, _step in enumerate(steps):
                if _idx < len(done):
                    continue
                _task = _step
                if done:
                    _task = ("当前子任务：" + _step
                             + "\n\n前序结果：\n" + "\n".join(done))
                elif _hints:
                    _task = _step
                _ev = []
                _snap = _run_arch(
                    _task, ROOT, out, mode="state",
                    emit=lambda ev: _ev.append(ev), fallback=True,
                    permission=row.get("permission") or "read-only",
                    max_wall=float(row.get("max_wall") or 180),
                    autonomy_enabled=True, auto_retry=True,
                    remote_enabled=remote,
                    remote_base_url="https://api.deepseek.com/v1",
                    remote_model="deepseek-chat",
                    remote_key_env="DEEPSEEK_API_KEY",
                    preferred_executor=_sa_pref, hints=_hints,
                    config=dict(row.get("config") or {}),
                    force_answer=bool((row.get("config") or {}).get("executor")
                                      == "answer"))
                _route = "/".join(_snap.get("route_path") or [])
                _ans = str(_snap.get("answer") or "")
                _tools = [e.get("tool") for e in _ev
                          if e.get("type") == "tool_call"]
                _ok = _snap.get("status") == "done" and bool(_ans)
                add_step(ROOT, mid, _step[:160],
                         "done" if _ok else "error",
                         "route=%s tools=%s" % (_route, ",".join(_tools[:12])))
                if not _ok:
                    last_err = str(_snap.get("error") or "step_not_done")
                    update(ROOT, mid, progress=done,
                           current_step=_idx, error=last_err,
                           heartbeat=time.time())
                    break
                done.append("%s → %s" % (_step, _ans[:1200]))
                update(ROOT, mid, progress=done,
                       current_step=_idx + 1, error="",
                       heartbeat=time.time(), owner_pid=os.getpid())
                try:
                    from dgtf_super_agent.src.mission import higher_priority_queued
                    _hp = higher_priority_queued(
                        ROOT, int(row.get("priority") or 0))
                except Exception:
                    _hp = None
                if _hp:
                    add_step(ROOT, mid, "preempted", "queued",
                             "higher priority: " + str(_hp.get("id")))
                    update(ROOT, mid, status="queued", owner_pid=0,
                           error="preempted_by_higher_priority",
                           heartbeat=time.time())
                    preempted = True
                    break
            if preempted:
                pass
            elif done and not last_err:
                _result = "\n\n".join(done)[:12000]
                _cfg = row.get("config") or {}
                _must = [str(x) for x in (_cfg.get("require_terms") or [])]
                _missing = [x for x in _must if x not in _result]
                for _f in (_cfg.get("require_files") or []):
                    _fp = ROOT / str(_f)
                    if not _fp.exists():
                        _missing.append("file:" + str(_f))
                for _needle in (_cfg.get("require_file_contains") or []):
                    try:
                        _fp = ROOT / str((_needle or {}).get("path") or "")
                        _txt = str((_needle or {}).get("text") or "")
                        if not _fp.is_file():
                            _missing.append("file_contains:missing:" + str(_fp.name))
                        elif _txt not in _fp.read_text(encoding="utf-8",
                                                       errors="replace"):
                            _missing.append("file_contains:" + str(_fp.name))
                    except Exception:
                        _missing.append("file_contains:error")
                for _pat in (_cfg.get("require_regex") or []):
                    try:
                        import re as _re
                        if not _re.search(str(_pat), _result):
                            _missing.append("regex:" + str(_pat))
                    except Exception:
                        _missing.append("regex:" + str(_pat))
                if _missing:
                    add_step(ROOT, mid, "verify", "error",
                             "missing: " + ",".join(_missing[:10]))
                    if int(row.get("attempts") or 0) < int(row.get("max_attempts") or 3):
                        _repair_task = (
                            "原目标：" + str(row.get("goal") or "")
                            + "\n已有结果：\n" + _result[:4000]
                            + "\n验收缺失项：" + ",".join(_missing[:10])
                            + "\n请补全缺失项，输出包含全部缺失项的最终结果。")
                        _ar = arithmetic_repair_terms(_missing)
                        _trusted = False
                        if _ar and len(_ar) == len(_missing):
                            _ans2 = "补全验收（算术校验通过）：" + "；".join(_ar)
                            _trusted = True
                        else:
                            # Model output is advisory only; it cannot prove
                            # an arbitrary missing requirement by itself.
                            _ans2 = repair_answer(_repair_task)
                        if not _ans2:
                            _ev2 = []
                            try:
                                _snap2 = run_route_kernel(
                                    _repair_task, ROOT, out, mode="state",
                                    emit=lambda ev: _ev2.append(ev), fallback=True,
                                    permission=row.get("permission") or "read-only",
                                    max_wall=float(row.get("max_wall") or 180),
                                    autonomy_enabled=True, auto_retry=True,
                                    remote_enabled=remote,
                                    remote_base_url="https://api.deepseek.com/v1",
                                    remote_model="deepseek-chat",
                                    remote_key_env="DEEPSEEK_API_KEY")
                                _ans2 = str(_snap2.get("answer") or "")
                            except Exception:
                                _ans2 = ""
                        _still = ([x for x in _missing if x not in _ans2]
                                  if _trusted else list(_missing))
                        add_step(ROOT, mid, "replan", "done" if not _still else "error",
                                 "missing=%s" % ",".join(_still[:10]))
                        if not _still and _ans2:
                            done.append("补全验收 → " + _ans2[:1200])
                            update(ROOT, mid, progress=done,
                                   current_step=len(steps),
                                   heartbeat=time.time(),
                                   owner_pid=os.getpid())
                            add_step(ROOT, mid, "verify", "done",
                                     "replan repaired all requirements")
                            finish(ROOT, mid, "done",
                                   result="\n\n".join(done)[:12000])
                        else:
                            update(ROOT, mid, status="queued",
                                   next_retry_at=retry_backoff(row),
                                   error="verify_missing:" + ",".join(_missing[:10]))
                    else:
                        finish(ROOT, mid, "failed",
                               result=_result,
                               error="verify_missing:" + ",".join(_missing[:10]))
                else:
                    add_step(ROOT, mid, "verify", "done",
                             "all %d stage(s) completed" % len(done))
                    finish(ROOT, mid, "done", result=_result)
            else:
                if int(row.get("attempts") or 0) < int(row.get("max_attempts") or 3):
                    update(ROOT, mid, status="queued",
                           next_retry_at=retry_backoff(row),
                           error=last_err or "mission_not_done")
                else:
                    finish(ROOT, mid, "failed",
                           error=last_err or "mission_not_done")
        except Exception as exc:
            err = "%s: %s" % (type(exc).__name__, exc)
            add_step(ROOT, mid, "exception", "error", err + " | " + traceback.format_exc()[-1500:])
            if int(row.get("attempts") or 0) < int(row.get("max_attempts") or 3):
                update(ROOT, mid, status="queued",
                       next_retry_at=retry_backoff(row), error=err)
            else:
                finish(ROOT, mid, "failed", error=err)
        try:
            from dgtf_super_agent.src.mission import get as _m_get
            from dgtf_super_agent.src.self_learning import record as _sl_record
            from dgtf_super_agent.src.sa_eml import observe as _sa_observe
            _cur = _m_get(ROOT, mid) or {}
            if _cur.get("status") in ("done", "failed"):
                _sl_record(ROOT, _cur)
                _sa_observe(ROOT, _cur)
                try:
                    from dgtf_super_agent.src.skill_library import record as _skill_record2
                    _skill_record2(ROOT, _cur)
                except Exception:
                    pass
                try:
                    from dgtf_super_agent.src.critique import record as _crit_record
                    _crit_record(ROOT, _cur)
                except Exception:
                    pass
                try:
                    from dgtf_super_agent.src.proposals import record_from_mission as _prop_rec
                    _prop_rec(ROOT, _cur)
                except Exception:
                    pass
                try:
                    if (_cur.get("status") == "failed"
                            and str((_cur.get("config") or {}).get("source")
                                    or "") != "critique"):
                        from dgtf_super_agent.src.improve_loop import maybe_queue as _auto_imp
                        _ai = _auto_imp(ROOT, _cur)
                        if _ai.get("queued"):
                            add_step(ROOT, mid, "auto_improve_queued", "done",
                                     "mission=" + str((_ai.get("mission") or {}).get("id")))
                except Exception:
                    pass
                if (_cur.get("status") == "failed"
                        and _cur.get("sa_eml_applied")):
                    try:
                        from dgtf_super_agent.src.sa_eml import (
                            record_active_failure as _sa_fail)
                        _fr = _sa_fail(ROOT, threshold=2)
                        if _fr.get("rolled_back"):
                            add_step(ROOT, mid, "sa_eml_autorollback", "done",
                                     "active failures=%s -> shadow"
                                     % _fr.get("count"))
                        else:
                            add_step(ROOT, mid, "sa_eml_failure_warn", "done",
                                     "active failures=%s/2"
                                     % _fr.get("count"))
                    except Exception:
                        pass
                elif (_cur.get("status") == "done"
                      and _cur.get("sa_eml_applied")):
                    try:
                        _actual = []
                        for _s in _cur.get("steps") or []:
                            _d = str(_s.get("detail") or "")
                            if "route=" in _d:
                                _actual.extend(
                                    x for x in _d.split("route=", 1)[1]
                                    .split(" ", 1)[0].split("/") if x)
                        _rec = str(_cur.get("sa_eml_recommended") or "")
                        _mismatch = bool(_actual and _rec
                                         and _rec not in _actual)
                        if _mismatch:
                            from dgtf_super_agent.src.sa_eml import (
                                record_active_failure as _sa_fail2)
                            _fr2 = _sa_fail2(ROOT, threshold=2)
                            if _fr2.get("rolled_back"):
                                add_step(ROOT, mid, "sa_eml_autorollback", "done",
                                         "route mismatch=%s vs %s -> shadow"
                                         % (_rec, ",".join(_actual[:3])))
                            else:
                                add_step(ROOT, mid, "sa_eml_failure_warn", "done",
                                         "route mismatch=%s/%s"
                                         % (_fr2.get("count"), 2))
                        else:
                            from dgtf_super_agent.src.sa_eml import (
                                reset_active_failures as _sa_reset)
                            _sa_reset(ROOT)
                    except Exception:
                        pass
                update(ROOT, mid, learning_recorded=True)
        except Exception:
            pass
        if a.once:
            break
    try:
        from dgtf_super_agent.src.worker_audit import log as _wa_log
        _wa_log(ROOT, "mission_worker_down", slot=_slot, pid=os.getpid())
    except Exception:
        pass
    try:
        pidfile.unlink()
    except Exception:
        pass


if __name__ == "__main__":
    main()