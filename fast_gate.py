# -*- coding: utf-8 -*-
"""快速门禁：并行跑关键语法/模块/审计检查，缩短反馈；完整门禁仍用 _run_gate。

★ 动态引擎发现（2026-10-28 起，task-3）—— 门禁不再钉死任何引擎版本：
  每次运行都把「生产引擎」直接交给 **App 的唯一选版真相源**
  `dgtf_app/engine_runner.py::find_engine()`（import 后调用，**不复制** glob/正则/
  排序/DGTF_APP_ENGINE 覆盖逻辑 —— 复制必漂移）。
  本脚本只额外负责三条「门禁自己的」不变量：
    1) 无候选 ⇒ **判红**：App 在候选 glob 全空时会回落到硬编码旧版；
       这里用一个不存在的假 PROJECT_ROOT 反推该兜底路径形态并识别回落，拒不接受
       （绝不静默检查旧引擎 —— 历史缺陷：compile/audit70 钉死 V2.2.3，
        从 V2.2.4 起 12/12 全绿其实是「旧引擎在绿灯」）。
    2) 选中的文件必须存在（is_file）。
    3) `engine_alignment`：本脚本最终检查的文件 == App find_engine() 现在选中的文件，
       且选版入口就是 App 的 find_engine 函数对象（函数对象同一性 / 注入委托判据，
       见 scripts/tests_acceptance_semantics.py 的 A7「把 App.find_engine 换成桩，
       本脚本必须跟着桩走」——若哪天有人把选版逻辑复制进来，该判据立刻红）。
  输出首行打印 `ENGINE <路径> (V<版本>, source=glob|env)`，让「门在检查哪个引擎」可审计。

零 GPU / 零真实服务；秒级。用法：
    python fast_gate.py                 # 并行跑全部门禁检查
    python fast_gate.py --print-engine  # 只打印解析到的生产引擎后退出（供脚本/CI 消费）
"""
from __future__ import annotations
import argparse
import atexit
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent
APP_DIR = ROOT / "dgtf_app"
_GATE_LOCK = ROOT / "dgtf_memory" / ".fast_gate.lock"


def _gate_lock_release():
    try:
        if _GATE_LOCK.is_file() and _GATE_LOCK.read_text(encoding="utf-8").strip() == str(os.getpid()):
            _GATE_LOCK.unlink()
    except Exception:
        pass


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        import ctypes
        _k = ctypes.windll.kernel32
        _h = _k.OpenProcess(0x1000, False, int(pid))  # QUERY_LIMITED_INFORMATION
        if _h:
            _k.CloseHandle(_h)
            return True
        return int(_k.GetLastError() or 0) == 5  # ACCESS_DENIED ⇒ 进程在
    except Exception:
        return True


def _gate_lock_acquire(wait_s: float = 30.0) -> bool:
    """single-flight：同一时刻只允许一个 fast_gate。

    并发门禁会同时测 App 延迟/启动预算，互相把对方拖红；更严重时
    watchdog 看到 App 慢会重启控制面，正在跑的任务直接 404。
    """
    try:
        _GATE_LOCK.parent.mkdir(parents=True, exist_ok=True)
    except Exception:
        return True
    deadline = time.time() + max(1.0, float(wait_s))
    while time.time() < deadline:
        try:
            fd = os.open(str(_GATE_LOCK), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            try:
                os.write(fd, str(os.getpid()).encode("ascii"))
            finally:
                os.close(fd)
            atexit.register(_gate_lock_release)
            return True
        except FileExistsError:
            alive = True
            try:
                pid = int(_GATE_LOCK.read_text(encoding="utf-8").strip())
                _age = time.time() - _GATE_LOCK.stat().st_mtime
                # 直接校验持锁 PID：进程已死就立即清锁，避免“被杀进程
                # 留下的锁文件”在 120s 窗口内把后续门禁全部判 BUSY。
                # 持锁者一定已存在（锁由它自己创建），不存在启动窗口。
                alive = _pid_alive(pid) if _age >= 1.0 else True
            except Exception:
                alive = False
            if not alive:
                try:
                    _GATE_LOCK.unlink(missing_ok=True)
                except Exception:
                    pass
                continue
            time.sleep(0.5)
        except Exception:
            return True
    return False

# ★ 子进程统一用进程树安全终止：普通 subprocess.run 超时后若孙进程持有管道，
#   收尾等待会无限阻塞（实测验收/train_guard 挂 30 分钟+）。fast_gate 是 pre-commit
#   钩子，一旦挂住会卡死所有提交。
sys.path.insert(0, str(ROOT / "scripts"))
from _subproc_safe import run_safe  # noqa: E402

from _child_python import child_python as _child_python  # noqa: E402

_PY_CHILD = None


def child_py() -> str:
    """门禁子进程统一用它：一个真能 import 项目依赖的解释器。

    历史缺陷（2026-11-24）：全部检查都用「当前解释器」起子进程。当 fast_gate 被
    PATH 上的精简解释器拉起（managed python 无 yaml）时，6 项检查成片假红、
    app_startup_budget 白等两轮预算窗口，整门禁 18 分 13 秒。解释器解析唯一
    真相源见 scripts/_child_python.py（同一语义不在此处再解析一份）。
    """
    global _PY_CHILD
    if _PY_CHILD is None:
        _PY_CHILD = _child_python()
    return _PY_CHILD

_APP_MOD = None


# ── App 唯一选版真相源（直接 import，不复制实现）────────────────────
def _app_module():
    """导入 dgtf_app/engine_runner.py（幂等）。失败 = App 域坏了，门禁应判红。"""
    global _APP_MOD
    if _APP_MOD is not None:
        return _APP_MOD
    app_str = str(APP_DIR)
    if app_str not in sys.path:
        sys.path.insert(0, app_str)
    import engine_runner  # noqa: PLC0415 —— 唯一真相源，必须在调用时导入
    _APP_MOD = engine_runner
    return engine_runner


def _app_find_engine_fn():
    """本脚本的选版入口 = App 的 find_engine 函数对象（测试做同一性/注入委托判据）。"""
    return _app_module().find_engine


def app_find_engine():
    """直接调用 App 的 find_engine()。"""
    return Path(_app_find_engine_fn()())


def _fallback_rel(app) -> Path | None:
    """反推 App「候选为空」时的兜底路径形态（不复制版本号常量、不复制 glob）。

    做法：把 App 模块的 PROJECT_ROOT 临时指向一个不存在的假根，调一次它的
    find_engine()；此时候选 glob 必然全空，返回值就是兜底路径。取相对路径即可在
    真实根上识别「本次是否发生了静默回落」。异常/环境覆盖时返回 None（跳过该判据）。
    """
    saved = app.PROJECT_ROOT
    probe_root = Path(saved) / "__dgtf_fast_gate_no_candidate_probe__"
    try:
        app.PROJECT_ROOT = probe_root
        try:
            fb = Path(app.find_engine())
        except Exception:  # noqa: BLE001
            return None
    finally:
        app.PROJECT_ROOT = saved
    try:
        return fb.relative_to(probe_root)
    except ValueError:
        return None   # 环境变量覆盖等非兜底返回 ⇒ 无法从兜底形态推断，跳过该判据


def resolve_engine():
    """解析生产引擎 → (Path|None, source, err)。source ∈ {"env", "glob"}。

    唯一真相源 = App find_engine()。本函数只加「门禁不变量」：
    无候选（检测到 App 兜底回落）/ 选中文件不存在 ⇒ 返回 None + 原因。
    """
    override = str(os.environ.get("DGTF_APP_ENGINE") or "").strip()
    source = "env" if override else "glob"
    try:
        app = _app_module()
        eng = Path(app.find_engine())
    except Exception as exc:  # noqa: BLE001
        return None, source, ("无法调用 App engine_runner.find_engine()：%s: %s"
                              % (type(exc).__name__, exc))
    if not override:
        rel = _fallback_rel(app)
        if rel is not None:
            try:
                fallback = (Path(app.PROJECT_ROOT) / rel).resolve()
                hit = os.path.normcase(str(eng.resolve())) == os.path.normcase(str(fallback))
            except OSError:
                hit = False
            if hit:
                return None, source, (
                    "App 候选引擎 glob 无命中，find_engine() 静默回落到硬编码旧版 %s；"
                    "门禁不接受回落（检查 dgtf_engine/dgtf_v2/engine/ 与 App glob）"
                    % eng.name)
    if not eng.is_file():
        return None, source, ("App find_engine() 选中的引擎文件不存在：%s（source=%s）"
                              % (eng, source))
    return eng, source, ""


def discover_engine():
    """动态发现的便捷入口 → Path|None（详细判红原因见 resolve_engine）。"""
    eng, _source, _err = resolve_engine()
    return eng


def engine_version_str() -> str:
    """引擎版本号 —— 走 App 自己的 engine_capabilities()，不复制版本正则。"""
    try:
        return str((_app_module().engine_capabilities() or {}).get("version") or "")
    except Exception:  # noqa: BLE001
        return ""


# ── 与 App 选版对齐（防再漂移的牙）─────────────────────────────────
def check_engine_alignment(engine=None):
    """本脚本的引擎 == App find_engine() 的引擎？返回 (ok, 原因)。"""
    try:
        app = _app_module()
    except Exception as exc:  # noqa: BLE001
        return False, "无法导入 dgtf_app.engine_runner：%s: %s" % (type(exc).__name__, exc)
    if engine is None:
        engine, source, err = resolve_engine()
        if engine is None:
            return False, "本脚本未解析出生产引擎：" + err
    else:
        source = "explicit"
    # 判据 1：选版入口必须是 App 的 find_engine 函数对象（复制实现 ⇒ 函数对象不同）
    fn = _app_find_engine_fn()
    if fn is not app.find_engine or getattr(fn, "__module__", "") != "engine_runner":
        return False, ("选版入口不是 dgtf_app.engine_runner.find_engine"
                       "（函数对象同一性判据失败：出现复制/替换实现）")
    # 判据 2：本脚本检查的文件 == App 现在选中的文件
    try:
        app_engine = Path(app.find_engine())
        mine_key = os.path.normcase(str(Path(engine).resolve()))
        app_key = os.path.normcase(str(app_engine.resolve()))
    except OSError as exc:  # noqa: BLE001
        return False, "路径解析失败：%s: %s" % (type(exc).__name__, exc)
    if mine_key != app_key:
        return False, ("引擎选版漂移：fast_gate=%s ≠ App=%s"
                       % (Path(engine).name, Path(app_engine).name))
    return True, ("与 App find_engine() 同一生产引擎：%s（source=%s）"
                  % (Path(engine).name, source))


# ── 子进程检查清单（由当前引擎动态拼装）────────────────────────────
_DISCOVERY_PROBE = (
    "import sys, fast_gate\n"
    "p, source, err = fast_gate.resolve_engine()\n"
    "if p is None:\n"
    "    print(err or '未解析出生产引擎')\n"
    "    sys.exit(1)\n"
    "print('engine=%s  source=%s' % (p, source))\n"
    "sys.exit(0)\n"
)
_ALIGN_PROBE = (
    "import sys, fast_gate\n"
    "ok, why = fast_gate.check_engine_alignment()\n"
    "print(why)\n"
    "sys.exit(0 if ok else 1)\n"
)


def _fail_cmd(msg: str) -> list:
    """一条「必然判红」的占位命令：用于应跑却没条件跑的检查（不许静默跳过）。"""
    return [child_py(), "-c",
            "import sys;print(%r);sys.exit(1)" % str(msg)]


_STABILITY_PROBE = r"""
import sys, pathlib
root = pathlib.Path(sys.argv[1])
lock = root / "scripts" / "local_model" / "_serial_lock.py"
assert lock.is_file(), "缺少 _serial_lock.py"
txt = lock.read_text(encoding="utf-8")
assert "DGTF_SERIAL_LOCK_HELD" in txt, "串行锁缺少可重入环境变量"
heavy = ["test_fused_full_chain.py", "test_fused_optimal.py",
         "test_dynamic_opt.py", "e2e_app_local.py", "probe_layer_goals.py",
         "test_daosheng_unified.py", "test_auto_mode_local.py",
         "scripts/final_acceptance.py", "scripts/run_v2_tests.py",
         "scripts/app_selftest_gate.py"]
for rel in heavy:
    q = (root / "scripts" / "local_model" / rel
         if "/" not in rel else root / rel)
    s = q.read_text(encoding="utf-8")
    assert "acquire_serial_lock" in s, "未接串行锁: " + rel
doc = root / "docs" / "判据稳定性根因与修复_20261030.md"
assert doc.is_file(), "缺少判据稳定性根因文档"
dtxt = doc.read_text(encoding="utf-8")
for term in ("串行锁", "ffc", "未测出", "DGTF_SERIAL_LOCK_HELD"):
    assert term in dtxt, "稳定性文档缺关键词: " + term
readme = (root / "README.md").read_text(encoding="utf-8")
assert "判据稳定性根因" in readme, "README 未链接稳定性文档"
print("stability_guard ok (%d scripts + doc)" % len(heavy))
"""


# [guard-fix 2026-11-12] App 关键源码语法判据。
#   背景：有人改 dgtf_app/server.py 写下坏中间态（多一个 "'," ），
#   fast_gate 全绿、没有任何检查报警，直到 App 启动失败才暴露。
#   根因：compile 判据只编译「生产引擎」，App 源码不在其覆盖范围内。
#   有牙自检：文件缺失 / 目标列表为空 / 语法错，三种都判红。
_COMPILE_APP_PROBE = r"""
import os, py_compile, subprocess, sys
checker = sys.argv[1] if len(sys.argv) > 1 else ""
files = sys.argv[2:]
if not files:
    print("compile_app: 目标列表为空（判据范围为空，判红）")
    raise SystemExit(2)
bad = []
for f in files:
    if not os.path.isfile(f):
        print("compile_app: MISSING " + f)
        bad.append(f)
        continue
    try:
        py_compile.compile(f, doraise=True)
    except Exception as exc:
        print("compile_app: SYNTAX " + f + " -> " + str(exc))
        bad.append(f)
# ★ 20261118：前端 JS 也必须过语法门。
#   背景：app.js 里一个未闭合字符串（rows.join 后真实换行）让整份脚本不执行，
#   侧边栏/读数台全空白，而当时的门禁只 py_compile App 的 3 个 py 文件。
if checker and os.path.isfile(checker):
    r = subprocess.run([os.environ.get("DGTF_GATE_PY") or sys.executable,
                            checker, "--quiet"],
                       capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=120)
    out = ((r.stdout or "") + (r.stderr or "")).strip()
    if out:
        print("compile_app: " + out.splitlines()[-1][:800])
    if r.returncode != 0:
        bad.append("javascript")
else:
    print("compile_app: JS 检查脚本缺失 -> " + str(checker))
    bad.append("javascript")
print("compile_app: %d py files, %d bad" % (len(files), len(bad)))
raise SystemExit(1 if bad else 0)
"""


def build_checks(engine=None) -> list:
    """返回 [(name, cmd)]。engine=None ⇒ compile/audit70 用会判红的占位命令。"""
    checks = [
        # 动态发现本身也是一条判据：无候选 / 回落 / 文件不存在 ⇒ 判红
        ("engine_discovery", [child_py(), "-c", _DISCOVERY_PROBE]),
        # 与 App find_engine() 对齐：函数对象同一性 + 选中文件相等
        ("engine_alignment", [child_py(), "-c", _ALIGN_PROBE]),
        # [guard-fix 2026-11-12] App 关键源码语法。这三个文件不在引擎发现范围内，
        #   写坏了以前没有任何门会红 —— 必须单独编译。
        ("compile_app", [child_py(), "-c", _COMPILE_APP_PROBE,
                         str(ROOT / "scripts" / "js_syntax_check.py")]
         + [str(ROOT / p) for p in
            ("dgtf_app/server.py", "dgtf_app/engine_runner.py", "dgtf_app/v2_online.py")]),
        # [guard-fix 2026-11-12] 完整性记录必须仍描述当前文件。
        #   背景：docs/file_integrity_latest.json 曾停在 09:18、记 size=735152，
        #   而磁盘上早已是 735701 —— 看记录会误以为「检查过了」。
        #   红了的修法就一句：python scripts/file_integrity_check.py
        ("file_integrity_fresh", [child_py(),
         str(ROOT / "scripts" / "file_integrity_check.py"), "--check-fresh"]),
        # ★ 2026-12-02：「守护加载旧代码」是真实事故——12-01 加进 supervisor 的
        #   语法预检因进程未重启而从未生效。该检查比对「运行中守护指纹」与磁盘
        #   脚本 sha；无守护在跑时跳过（不判红），旧代码则在跑就判红并给出重启命令。
        ("supervisor_fresh", [child_py(),
         str(ROOT / "scripts" / "check_supervisor_fresh.py")]),
        # DGTF 完整架构契约：11 层 / 无引擎内核依赖 / App 接线 / 时间线
        ("sa_architecture_contract", [child_py(),
         str(ROOT / "scripts" / "test_sa_architecture_contract.py")]),
        # ★ 2026-12-21：402 余额不足是永久错误，重试只会把 HTTP handler 卡住数分钟。
        ("sa_llm_retry", [child_py(),
         str(ROOT / "scripts" / "tests_sa_llm_retry.py")]),
        # ★ 2026-12-23：自反馈清理容错 + tick 兜底必写 last_run（防无限重试刷屏）
        ("sa_self_feedback", [child_py(),
         str(ROOT / "scripts" / "tests_self_feedback.py")]),
        # DGTF V2 内核完整移植：133 模块 + 当前引擎快照 + 原版保真比对
        ("sa_kernel_port", [child_py(),
         str(ROOT / "scripts" / "test_dgtf_kernel_port.py")]),
        # ★ 2026-12-12：kernel 快照必须与主引擎最新版一致（发版自动同步）。
        #   历史事故：硬编码 V2.4.1 而主引擎到 V2.4.6，SA 静默落后 5 版。
        ("kernel_snapshot", [child_py(),
         str(ROOT / "scripts" / "sync_kernel_engine_snapshot.py"), "--check"]),
        # M0：32 条纯对话 golden，逐字答案/11 层/审计/发布
        ("sa_chat_parity", [child_py(),
         str(ROOT / "scripts" / "test_sa_chat_parity.py")]),
        # M3：四层/真实审计接管：坏答案阻断，纯对话逐字
        ("sa_engine_takeover", [child_py(),
         str(ROOT / "scripts" / "test_sa_engine_takeover.py")]),
        # DGTF 1:1 native：原版 LayerScheduler/JumpStack/四层契约
        ("dgtf_native", [child_py(),
         str(ROOT / "scripts" / "test_dgtf_native.py")]),
    ]
    if engine is not None:
        checks.append(("compile", [child_py(), "-c",
            "import py_compile,sys;py_compile.compile(sys.argv[1],doraise=True)",
            str(engine)]))
        probe = ROOT / "_probe_v1232_audit.py"
        if probe.is_file():
            checks.append(("audit70", [child_py(), str(probe), str(engine)]))
        else:
            checks.append(("audit70", _fail_cmd("缺少审计探针 _probe_v1232_audit.py")))
    else:
        _msg = "未解析出生产引擎（动态发现为空），compile/audit70 未执行"
        checks.append(("compile", _fail_cmd(_msg)))
        checks.append(("audit70", _fail_cmd(_msg)))
    checks += [
        ("input_sanity", [child_py(), "-c",
         "import dgtf_v2.tests_input_sanity as t;raise SystemExit(t.main())"]),
        ("facet", [child_py(), "-c", "import dgtf_v2.tests_facet_ledger as t;raise SystemExit(t.main())"]),
        ("structural_diversity", [child_py(), "-c",
         "import dgtf_v2.tests_structural_diversity as t;raise SystemExit(t.main())"]),
        ("self_feedback", [child_py(), "-c", "import dgtf_v2.tests_self_feedback as t;raise SystemExit(t.test())"]),
        ("api_policy", [child_py(), "-c", "import dgtf_v2.tests_api_policy as t;raise SystemExit(t.main())"]),
        ("vision", [child_py(), "-c", "import dgtf_v2.tests_vision_input as t;raise SystemExit(t.main())"]),
        # ★ 2026-12-14：答案语言守卫。真 API 曾整句输出日文且 answer_ready=True；
        #   V2.2.79 只在证据选择降权，最终答案层无守卫 —— 这条锁末端。
        ("answer_language", [child_py(), "-c", "import dgtf_v2.tests_answer_language as t;raise SystemExit(t.main())"]),
        # ★ 2026-12-14：答案卫生门。guard() 是唯一能把 answer_ready 打掉的机制
        #   （模板泄漏/危险标记/自陈换题），此前**零判据** —— 坏了没人知道。
        ("answer_hygiene", [child_py(), "-c", "import dgtf_v2.tests_answer_hygiene as t;raise SystemExit(t.main())"]),
        # ★ 2026-12-14：四层契约硬闸。validate_result 守着三条红线（0 层不许给
        #   答案 / both 层不许删败方 / all 层必须写 not_do+residual_risks），
        #   被 6 个模块依赖却**零判据** —— 架构约束可能静默失效。
        ("contracts", [child_py(), "-c", "import dgtf_v2.tests_contracts as t;raise SystemExit(t.main())"]),
        # ★ 2026-12-14：DSH 未运行时的降级契约。DSH 没起曾导致
        #   /api/dsh/current/status 返 500 → 浏览器 SEVERE → ui_audit 判红。
        #   「没起」不是「坏」，必须给可降级信号。
        ("dsh_unavailable", [child_py(),
         str(ROOT / "scripts" / "tests_dsh_unavailable.py")]),
        # ★ 2026-12-14：红证据监控。fast_gate 零服务，不消费 ui_audit/app_audit，
        #   曾出现「门禁 PASS 60 但 ui_audit ok=False（status 500）」的分层矛盾，
        #   只能靠人肉核对发现。这条把它变成判据：只对**新产生的红**判红
        #   （基线记指纹，证据刷新后仍红才算）。
        ("stale_red_evidence", [child_py(),
         str(ROOT / "scripts" / "check_stale_red_evidence.py")]),
        ("agent_bridge", [child_py(), "-c", "import dgtf_v2.tests_agent_bridge as t;raise SystemExit(t.main())"]),
        ("agent_worker", [child_py(), "-c", "import dgtf_v2.tests_agent_worker as t;raise SystemExit(t.main())"]),
        ("agent_repair", [child_py(), "-c", "import dgtf_v2.tests_agent_repair as t;raise SystemExit(t.main())"]),
        ("agent_daemon", [child_py(),
         str(ROOT / "dgtf_engine" / "dgtf_v2" / "tests_agent_daemon.py")]),
        # [2026-11-24] 签核请求按内容指纹去重：
        #   同题同答每跑一次就堆一个待签核（实测 90 个里前 5 个问题占 58%）。
        ("signoff_dedup", [child_py(),
         str(ROOT / "scripts" / "test_signoff_dedup.py")]),
        # task-3 判据：快速门禁自身的语义（动态发现 + 对齐 + acceptance 三态）
        ("acceptance_semantics", [child_py(),
         str(ROOT / "scripts" / "tests_acceptance_semantics.py")]),
        # 2026-12-09 阶段一：动作/门禁映射 + 结构化错误回灌 + 重试链
        ("gate_loop", [child_py(),
         str(ROOT / "scripts" / "tests_gate_loop.py")]),
        # 2026-12-09 阶段二：四层上下文 + L1 pin 死 + L3 压缩
        ("context_layers", [child_py(),
         str(ROOT / "scripts" / "tests_context_layers.py")]),
        # 2026-12-09 阶段三：复杂度三档 3/7/15 步 + DAG
        ("task_complexity", [child_py(),
         str(ROOT / "scripts" / "tests_task_complexity.py")]),
        # 2026-12-09 接线：三模块进执行路径，且默认行为不变
        ("sa_wiring", [child_py(),
         str(ROOT / "scripts" / "tests_sa_wiring.py")]),
        # 2026-12-09 阶段四：task_class × model 路由统计与建议（样本不足不编排名）
        ("route_stats", [child_py(),
         str(ROOT / "scripts" / "tests_route_stats.py")]),
        # 2026-12-09 阶段五折中：只读工具并发执行（单模型 + 并行工具）
        ("tool_parallel", [child_py(),
         str(ROOT / "scripts" / "tests_tool_parallel.py")]),
        # 2026-12-09 policy.next_ready 前提校验（跳过 premise_dead）
        ("stale_goals", [child_py(),
         str(ROOT / "scripts" / "tests_stale_goals.py")]),
        ("stale_gate", [child_py(),
         str(ROOT / "scripts" / "tests_stale_gate.py")]),
        # 2026-12-09 policy 链式验证（真实导入路径，不 monkeypatch）
        ("stale_chain", [child_py(),
         str(ROOT / "scripts" / "tests_stale_chain.py")]),
        # 2026-12-09 判据自身卫生：不得锚在会变的外部状态（git/mtime/端口/真实数据）
        ("gate_state_deps", [child_py(),
         str(ROOT / "scripts" / "audit_gate_state_deps.py")]),
        # 2026-12-11 子进程不得弹控制台窗口（用户实测「又弹命令窗口」）
        ("no_console_window", [child_py(),
         str(ROOT / "scripts" / "tests_no_console_window.py")]),
        # [2026-11-20 §28] App 关键接口性能预算（真实 HTTP；App 未运行则 SKIP 不判红）：
        #   26 轮优化后若无预算门，任何一次改动都能把接口悄悄拖回百毫秒级而全绿。
        ("app_perf_budget", [child_py(),
         str(ROOT / "scripts" / "app_perf_budget_check.py")]),
        # [2026-11-24] 冷启动预算：SA 全权限授权不得再同步阻塞 serve。
        ("app_startup_budget", [child_py(),
         str(ROOT / "scripts" / "app_startup_budget_check.py")]),
        # [2026-11-24] 首屏静态资源预算：app.js/style/index 不得无限膨胀。
        ("app_static_budget", [child_py(),
         str(ROOT / "scripts" / "app_static_budget_check.py")]),
        # [2026-11-23] 用户要求：配置页遮罩透明度锁定 rgba(3,6,16,.40)，
        #   任何后续 UI 改动不得把背景改成不透明/其他 alpha。
        ("ui_theme_invariants", [child_py(),
         str(ROOT / "scripts" / "ui_theme_invariants.py")]),
        # [V2.2.18] 发布流程门自检：版本/文档/证据/标签/N-A 分类的构造性判据
        ("release_process_selftest", [child_py(),
         str(ROOT / "scripts" / "tests_release_process.py")]),
        # [V2.2.55] README 实测数字必须与证据一致（防发布门数字漂移）
        ("readme_numbers", [child_py(),
         str(ROOT / "scripts" / "sync_readme_numbers.py"), "--check"]),
        # 大模型 API 凭据统一：所有调用必须使用 Super Agent 的 KEY（.env 别名不得漂移）
        ("llm_credentials", [child_py(),
         str(ROOT / "scripts" / "llm_credentials_check.py"), "--check"]),
        # [V2.2.62] 判据稳定性护栏：串行锁模块 + 重资源脚本接线（防重构静默丢失）
        ("stability_guard", [child_py(), "-c", _STABILITY_PROBE, str(ROOT)]),
        # [V2.2.75] 动态配置决策矩阵（纯函数，零 API；防 tier/web/engine_mode 配置回归）
        ("dynamic_matrix", [child_py(),
         str(ROOT / "scripts" / "local_model" / "audit_dynamic_matrix.py")]),
        # [V2.2.81] 产物质量一致性（新包无矛盾/无跨位置 answer_ready 不一致）
        ("outputs_consistency", [child_py(),
         str(ROOT / "scripts" / "outputs_quality_consistency.py")]),
        # [V2.2.82] v2_events 层质量与 packed 重算一致（动态调度读它）
        ("v2_quality_consistency", [child_py(),
         str(ROOT / "scripts" / "recompute_v2_layer_quality.py"), "--check"]),
        # [V2.2.85] v2_online 契约（结构化 route/rounds 必须可无损转 CLI 串；
        #   防 V2.2.77 那类「Python repr 透传 ⇒ 四层全跳过」回归）
        ("v2_online_contract", [child_py(),
         str(ROOT / "scripts" / "local_model" / "audit_v2_online.py")]),
        # [V2.2.86] 计划 → opts → CLI 全链路契约（route/rounds/web/profile 不丢失不变味）
        ("plan_pipeline_contract", [child_py(),
         str(ROOT / "scripts" / "local_model" / "audit_plan_pipeline.py")]),
        # [V2.2.87] App 透传 flag 必须都在当前引擎 argparse 里（否则任务当场失败）
        ("flag_alignment", [child_py(),
         str(ROOT / "scripts" / "local_model" / "audit_flag_alignment.py")]),
        # [V2.2.88] 证据文件命名 ↔ 内容一致（防 choice 写进 reasoning 文件类污染）
        ("evidence_naming", [child_py(),
         str(ROOT / "scripts" / "local_model" / "audit_evidence_naming.py")]),
        # [V2.2.95] 配置键卫生：preset/主配置里的陈旧键必须为 0（防 V1 遗留键静默堆积）
        ("config_keys", [child_py(),
         str(ROOT / "scripts" / "local_model" / "audit_config_keys.py")]),
        # [V2.2.100] 状态快照数字必须与各门禁最新证据一致（防「标题升版、正文旧数字」）
        ("snapshot_numbers", [child_py(),
         str(ROOT / "scripts" / "local_model" / "audit_snapshot_numbers.py")]),
        # [V2.2.106] 各门禁最新证据必须处于 PASS 状态（防失败证据被后续沿用）
        ("evidence_health", [child_py(),
         str(ROOT / "scripts" / "local_model" / "audit_evidence_health.py")]),
        # [V2.2.125] 源码头部不得写补丁/变更日志（只留版本/用途/文档入口）
        ("engine_header_clean", [child_py(),
         str(ROOT / "scripts" / "engine_header_check.py")]),
        # [2.16.604] 前端链路互通：app.js 死 DOM 引用只许减不许增（防 UI 删除后
        #   JS 静默失效累积 —— 2.16.593 误删 4 个执行器状态块就是这类事故）
        ("dead_dom_refs", [child_py(),
         str(ROOT / "scripts" / "check_dead_dom_refs.py")]),
    ]
    return checks


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="快速门禁（App 同源动态选版，零 GPU）")
    ap.add_argument("--print-engine", action="store_true",
                    help="只打印解析到的生产引擎路径/版本后退出")
    args = ap.parse_args(argv)

    engine, source, engine_err = resolve_engine()
    if engine is None:
        print("ENGINE <未解析出生产引擎>  %s" % (engine_err or ""))
    else:
        print("ENGINE %s  (V%s, source=%s)"
              % (engine, engine_version_str(), source))
    if args.print_engine:
        return 0 if engine is not None else 1

    # single-flight：并发门禁会互相污染延迟测量，并可能触发 watchdog 重启 App。
    _wait = float(os.getenv("DGTF_FAST_GATE_WAIT", "30") or 30)
    if not _gate_lock_acquire(_wait):
        print("FAST GATE BUSY：已有另一轮门禁在跑，跳过本轮（等待 %.0fs）。" % _wait)
        return 0

    checks = build_checks(engine)
    bad = []
    child_env = dict(os.environ)
    child_env["PYTHONUTF8"] = "1"
    child_env["PYTHONIOENCODING"] = "utf-8"
    child_env["DGTF_GATE_PY"] = child_py()
    child_env["PYTHONPATH"] = (str(ROOT) + os.pathsep
                               + str(ROOT / "dgtf_engine")
                               + os.pathsep + child_env.get("PYTHONPATH", ""))

    # ★ 2026-11-24：连真实 App 的预算判据必须**独占测量**。
    #   它们测的是 App 响应时间，与另外 38 项同池并行时会被 CPU 竞争污染
    #   （实测每轮都有一项要 RETRY 才过；重试也失败即假红 —— 发版后那轮
    #   app_perf_budget RETRY FAIL，单独跑却 18/18 全过）。
    #   与「测量前确认没有孤儿进程」同一条纪律：被测对象的测量环境要干净。
    #   阈值一律不动，只把测量时点挪到最后串行。
    _SERIAL_TAIL = ("app_perf_budget", "app_static_budget", "app_startup_budget")
    par_checks = [(n, c) for n, c in checks if n not in _SERIAL_TAIL]
    ser_checks = [(n, c) for n, c in checks if n in _SERIAL_TAIL]

    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(run_safe, cmd, cwd=ROOT, env=child_env,
                          timeout=900): name
                for name, cmd in par_checks}
        for f in as_completed(futs):
            name = futs[f]
            try:
                rc, out = f.result()
                ok = (rc == 0)
            except Exception:  # noqa: BLE001
                ok = False
                rc, out = "error", ""
            print(("PASS " if ok else "FAIL ") + name)
            if not ok:
                bad.append(name)
                if out:
                    print((out or "")[-800:])
    # ── 独占测量段：此刻其他检查已全部结束，机器空闲 ──
    for name, cmd in ser_checks:
        try:
            rc, out = run_safe(cmd, cwd=ROOT, env=child_env, timeout=900)
            ok = (rc == 0)
        except Exception:  # noqa: BLE001
            ok, rc, out = False, "error", ""
        print(("PASS " if ok else "FAIL ") + name + " (独占测量)")
        if not ok:
            bad.append(name)
            if out:
                print((out or "")[-800:])

    # ★ 并发环境下的瞬时失败重试：文件写入竞态 / 负载抖动 / 编码环境差异
    #   会让个别检查偶发红。对失败项串行重试一次（短退避），仍失败才算真失败。
    if bad:
        _retry_bad = list(bad)
        _cmd_map = {name: cmd for name, cmd in checks}
        time.sleep(2.0)
        for _name in _retry_bad:
            try:
                _rc, _out = run_safe(_cmd_map[_name], cwd=ROOT, env=child_env,
                                     timeout=900)
            except Exception:  # noqa: BLE001
                continue
            if _rc == 0:
                bad.remove(_name)
                print("RETRY PASS " + _name)
            else:
                print(("RETRY FAIL " if _rc != 0 else "") + _name)
    print("\nFAST GATE PASS %d / FAIL %d" % (len(checks) - len(bad), len(bad)))
    # ★ [V2.2.18] 证据出口：release_process_check 用它校验「门有没有新鲜跑过」
    #   以及 README 的「当前版本实测」数字是否与真实结果一致（防文档漂移）。
    try:
        _now = time.time()
        _ev = {
            "schema": "dgtf.fast_gate.v1",
            "ts": _now,
            "iso": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(_now)),
            "engine": str(engine) if engine else "",
            "engine_name": Path(engine).name if engine else "",
            "engine_version": engine_version_str() if engine else "",
            "engine_source": source,
            "total": len(checks),
            "passed": len(checks) - len(bad),
            "failed": len(bad),
            "failed_names": list(bad),
            "ok": not bad,
        }
        _p = ROOT / "docs" / "fast_gate_latest.json"
        _p.parent.mkdir(parents=True, exist_ok=True)
        _p.write_text(json.dumps(_ev, ensure_ascii=False, indent=1),
                      encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
