# -*- coding: utf-8 -*-
"""最终验收串跑器（Round 73 起；2026-10-28 三态化 —— task-3）。

一条命令跑完所有零成本验收与护栏。**核心语义：「没跑」和「跑了判红」必须分开。**

三态（PASS / SKIP / FAIL）
--------------------------
- PASS：退出码 0，且（服务型/数据型步骤）没有显式的「SKIP」标记；
- SKIP：**没跑** —— 显式打印原因（前置服务未起 exit=2 / 输出 `SKIP:` 行 /
  `--skip-service` 显式跳过）。SKIP 在汇总里单列，默认**不算失败**，但绝不冒充绿；
- FAIL：跑了判红，或「没跑但当前模式要求必须跑」（`--with-service` 下的服务型步骤）。

历史缺陷（task-3 B）：e2e_app_local 的 exit=2 是「8772/8773 未起=没跑」，旧版当 FAIL
（假红）；而 judge_fastfail / generate_batch / graph_decode 在服务不可达时 exit 0 且
打印 `SKIP: 服务不可达`，旧版当 PASS（**假绿**）。现在两条都有明确归属。

用法：
  python scripts/final_acceptance.py                    # 不含本地服务检查（服务可能停机训练）
  python scripts/final_acceptance.py --with-service     # 含服务检查；服务缺失时服务型步骤判 FAIL
  python scripts/final_acceptance.py --skip-service     # 显式跳过依赖本地服务的步骤（记 SKIP，不执行；
                                                        # 用于 GPU 窗口/服务被其他任务独占时防误跑）
  python scripts/final_acceptance.py --require-all      # SKIP 也按失败处理（CI/有服务环境的严格模式）
  python scripts/final_acceptance.py --list-steps       # 只打印步骤清单与三态策略

退出码：0 = 没有 FAIL（默认 SKIP 不算失败）；1 = 有 FAIL 或 --require-all 下有 SKIP。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ★ 子进程用进程树安全终止（超时杀整棵树，避免孙进程持管道导致验收无限挂起）。
sys.path.insert(0, str(ROOT / "scripts"))
from _subproc_safe import run_safe  # noqa: E402

# [V2.2.60] 重资源判据串行锁（验收/V2/App selftest 与手动测试并发时互斥）
try:
    import sys as _s
    _s.path.insert(0, str(ROOT / "scripts" / "local_model"))
    from _serial_lock import acquire_serial_lock as _asl
    # ★ 语义测试等「不跑真实步骤」的场景用 DGTF_ACCEPTANCE_SKIP_LOCK=1 跳过串行锁：
    #   否则 fast_gate → tests_acceptance_semantics 会在锁上等 900s（探针/引擎长跑时
    #   把 pre-commit 钩子挂死 15 分钟）。
    if os.environ.get("DGTF_ACCEPTANCE_SKIP_LOCK") == "1":
        _LOCK = -1
    else:
        _LOCK = _asl("local_chain")
except Exception:  # noqa: BLE001
    _LOCK = -1

PASS, SKIP, FAIL = "PASS", "SKIP", "FAIL"

#: 步骤三态策略
#:   strict  —— 只认 exit 0 = PASS；其它一律 FAIL（默认；不吞任何「没跑」）
#:   service —— 依赖本地服务（8772/8773）：exit 0 且有 SKIP 标记 = SKIP；
#:              exit 2 = 服务未起/不可达（没跑）= SKIP；--with-service 时 SKIP 升级为 FAIL
#:   data    —— 依赖历史数据（packs 等）：exit 0 且有 SKIP 标记 = SKIP（与 mode 无关）
POLICY_STRICT = "strict"
POLICY_SERVICE = "service"
POLICY_DATA = "data"
_POLICY_LABEL = {POLICY_STRICT: "必须通过", POLICY_SERVICE: "依赖本地服务",
                 POLICY_DATA: "依赖历史数据"}

STEPS = [
    ("fast_gate", ["fast_gate.py"], POLICY_STRICT),
    # [2026-11-20 §30] App 关键接口真实 HTTP 延迟预算（12 项）：把「性能不退化」
    #   纳入验收证据。App 未运行 => 脚本打印 SKIP、exit 0 => 本步骤记 SKIP（不假绿）。
    ("app_perf_budget", ["scripts/app_perf_budget_check.py"], POLICY_SERVICE),
    # [guard-fix 2026-11-12] 新增判据的有牙自检：变异体证明「坏文件必须判红」，
    #   防 compile_app / file_integrity_fresh 退化成恒绿。串行执行，避免争用
    #   docs/file_integrity_latest.json（fresh_selftest 会临时改写再还原）。
    ("guard_fix_selftest", ["_mk_guard_fix_selftest.py"], POLICY_STRICT),
    ("fresh_selftest", ["_mk_fresh_selftest.py"], POLICY_STRICT),
    ("v2_tests", ["scripts/run_v2_tests.py"], POLICY_STRICT),
    # [方向 A] 可插拔质量真值源：纯函数 + 真入口链 + 变异体有牙自检（零 GPU/API）
    ("quality_judge_plugin", ["scripts/test_quality_judge_plugin.py"], POLICY_STRICT),
    # [方向 B+C] graph 回退可观测 + 确定性短路（纯函数 + 变异体有牙，零 GPU/API）
    ("optimization_bcd", ["scripts/test_optimization_directions.py"], POLICY_STRICT),
    # [方向 D] bandit 影子模式（只读模拟，不启用、不改调度；陈旧状态告警）
    ("bandit_shadow", ["scripts/test_bandit_shadow.py"], POLICY_STRICT),
    # [V2.4.4] 元层补刀收敛：真调 DGTF._probe_meta 走四条链，
    #   并用 V2.4.3 变异体证明末圈门 / text 必填 / or 优先级三项修复有牙。
    ("meta_fallback_v244", ["scripts/test_meta_fallback_v244.py"], POLICY_STRICT),
    # [V2.4.5] 零信息量链：text 复述 target 视同未交代，必须重问。
    ("meta_fallback_v245", ["scripts/test_meta_fallback_v245.py"], POLICY_STRICT),
    ("replay_guard", ["scripts/lead_offline_fact_replay.py"], POLICY_STRICT),
    ("process_gate_guard", ["scripts/lead_process_gate_audit.py"], POLICY_STRICT),
    ("app_plan_matrix", ["scripts/app_plan_matrix_check.py"], POLICY_STRICT),
    ("app_dual_judge_guard", ["scripts/app_dual_judge_guard_check.py"], POLICY_STRICT),
    ("compare_eval_selftest", ["scripts/local_model/test_compare_eval.py"], POLICY_STRICT),
    # 本地后端必须垫底（用户要求「本地模型降为兜底」，2026-11-17）
    ("local_ranks_last", ["scripts/test_local_ranks_last.py"], POLICY_STRICT),
    ("train_guard", ["scripts/local_model/test_train_guard.py"], POLICY_STRICT),
    ("app_cache_bypass", ["scripts/local_model/test_app_cache_bypass.py"], POLICY_STRICT),
    # ★ 依赖 8772：服务不可达时脚本 exit 0 + `SKIP: 服务不可达`（旧版被当 PASS = 假绿）。
    ("judge_fastfail", ["scripts/local_model/test_judge_fastfail.py"], POLICY_SERVICE),
    ("generate_batch", ["scripts/local_model/test_generate_batch.py"], POLICY_SERVICE),
    ("graph_decode", ["scripts/local_model/test_graph_decode.py"], POLICY_SERVICE),
    ("probe_cover_wide", ["scripts/local_model/test_probe_cover_wide.py"], POLICY_STRICT),
    ("ab_repeat_guard", ["scripts/local_model/test_ab_repeat_guard.py"], POLICY_STRICT),
    ("outputs_consistency", ["scripts/outputs_quality_consistency.py"], POLICY_STRICT),
    # 历史 packs 缺失时脚本自己 SKIP（没跑，不是假绿）
    ("fx_anchor_replay", ["scripts/fx_anchor_replay_check.py"], POLICY_DATA),
    ("scenario_matrix_guard", ["scripts/update_scenario_matrix.py"], POLICY_STRICT),
    # 零 API / 零 GPU / 不占端口：适配层协议判据（引擎 ↔ 本地服务互通）
    ("openai_shim", ["scripts/local_model/test_openai_shim.py"], POLICY_STRICT),
    # [V2.2.15] 本地服务 graph 采样/复用：零 GPU/零 HTTP（纯函数 + 源码结构 + 变异体自检）
    ("graph_sampling", ["scripts/local_model/test_graph_sampling.py"], POLICY_STRICT),
    # [V2.2.16] JSON 约束解码通道：零 GPU（纯函数 json_done/首token集合 + 三处接线 + 变异体）
    ("json_force", ["scripts/local_model/test_json_force.py"], POLICY_STRICT),
    # 显存碎片回收判据（纯函数 + 构造性验证；服务在线时只读 /metrics）
    ("mem_reclaim", ["scripts/local_model/test_mem_reclaim.py"], POLICY_STRICT),
    # 生成长度按 stage 压缩判据（纯函数 + 构造性证明打真 Handler）
    ("max_new_cap", ["scripts/local_model/test_max_new_cap.py"], POLICY_STRICT),
    # [V2.2.18] App selftest 自动门（自起临时 server；起不来 exit=2 = 没跑）
    ("app_selftest", ["scripts/app_selftest_gate.py"], POLICY_SERVICE),
    # [V2.2.24] 全链路动态配置优化 + 动态依赖调整（route 闭包/预算多目标）
    ("dynamic_opt", ["scripts/local_model/test_dynamic_opt.py"],
     POLICY_STRICT),
    # [V2.2.22] 融合"更优"与动态最优配置：能力对等 + 实测矩阵对比 + 引擎 tick
    ("fused_optimal", ["scripts/local_model/test_fused_optimal.py"],
     POLICY_STRICT),
    # [V2.2.21] 融合后全链路真跑：App(auto→daosheng) → 引擎 → 本地模型 → 产物 → 读数
    ("fused_full_chain", ["scripts/local_model/test_fused_full_chain.py"],
     POLICY_SERVICE),
    # [V2.2.20] 道生支路接入统一模式体系（方案 A）：统一配置/rounds_locked/mode 透传
    ("daosheng_unified", ["scripts/local_model/test_daosheng_unified.py"],
     POLICY_STRICT),
    # [V2.2.19] 自动模式真跑：--mode auto 由题面选 fast / 专属配置落参 / 最优性可审计
    ("auto_mode_local", ["scripts/local_model/test_auto_mode_local.py"],
     POLICY_SERVICE),
    # ★ APP → 引擎 → 本地模型 端到端（零 API 成本；服务未起时退出码 2 = 没跑）
    ("e2e_app_local", ["scripts/local_model/e2e_app_local.py"], POLICY_SERVICE),
    # [2.11.288] Super Agent 动态调度：意图分流 + 质量优先 + mission 无假成功
    ("sa_dispatch_policy", ["scripts/test_sa_dispatch_policy.py"], POLICY_STRICT),
    # [2.12.0] DGTF 完整架构契约：11 层 / 无引擎内核依赖 / App 接线
    ("sa_architecture_contract", ["scripts/test_sa_architecture_contract.py"], POLICY_STRICT),
    # [2.16.661] 402 余额不足不得重试；429 限流仍退避（自带变异体）
    ("sa_llm_retry", ["scripts/tests_sa_llm_retry.py"], POLICY_STRICT),
    # [2.16.662] 自反馈清理容错 + tick 兜底必写 last_run（防 600s 节流失效）
    ("sa_self_feedback", ["scripts/tests_self_feedback.py"], POLICY_STRICT),
    # [2.13.0] DGTF V2 内核完整移植：模块完整性 + 编译/导入 + 原版保真
    ("sa_kernel_port", ["scripts/test_dgtf_kernel_port.py"], POLICY_STRICT),
    # [M0] 纯对话 golden：32 条逐字答案/11 层/审计/发布不漂移
    ("sa_chat_parity", ["scripts/test_sa_chat_parity.py"], POLICY_STRICT),
    # [M3] 四层/真实审计接管
    ("sa_engine_takeover", ["scripts/test_sa_engine_takeover.py"], POLICY_STRICT),
    # [M4] 性能门禁（相对 M0 基线；App 不在线时 app 项 SKIP）
    ("sa_perf", ["scripts/perf_sa_gate.py"], POLICY_STRICT),
    # [DGTF native] 1:1 原版状态机/跳转栈/四层契约
    ("dgtf_native", ["scripts/test_dgtf_native.py"], POLICY_STRICT),
    # [2.11.288] Super Agent 过程视图：others 渲染 + 本次 timeline + 过程按钮
    ("sa_process_view", ["scripts/test_sa_process_view.py"], POLICY_STRICT),
    # [2.11.291] Super Agent 满血：多轮上下文 + 实时过程 + 联网（外网不通时 SKIP）
    ("sa_full_power", ["scripts/test_sa_full_power.py"], POLICY_STRICT),
    # [2.11.293] 官方能力合规：模型名 deepseek-flash + 思考模式 + Vision
    ("sa_official_capability", ["scripts/test_sa_official_capability.py"], POLICY_STRICT),
    # [2.11.294] 图片上传→Vision 全链路：前端分流 + 视觉路由 + 后端 vision
    ("sa_vision_pipeline", ["scripts/test_sa_vision_pipeline.py"], POLICY_STRICT),
    # [2.11.295] deepseek_web 思考/联网开关：toggle 感知 + 互斥二选一 + 结果驱动自校正
    ("dsweb_flags", ["scripts/test_dsweb_flags.py"], POLICY_STRICT),
    # [2.11.296] 全能力：官方工具集（文件解析/OCR/语音/时段）+ 预算模式动态最优
    ("sa_all_capabilities", ["scripts/test_sa_all_capabilities.py"], POLICY_STRICT),
    # [2.11.297] 语音(TTS/ASR)+web_tools+网页版双开关+DSH提速
    ("sa_voice_webtools", ["scripts/test_sa_voice_webtools.py"], POLICY_STRICT),
    # [2.12.0] 架构 E2E：App 重启后 dry_run 走 11 层 + 发布 + 签署（服务不在线 SKIP）
    ("sa_arch_e2e", ["scripts/test_sa_arch_e2e.py"], POLICY_SERVICE),
    # [2026-11-18] 登录探测零成本：禁掉每 5 分钟一条账单（真跑「只回复 OK」）
    ("zerocost_login_probe", ["scripts/test_zerocost_login_probe.py"], POLICY_STRICT),
    # [2026-11-18] SA 六项关键空白补齐：常驻/复杂验收/问人/外部/战略/安全
    ("sa_autonomy_gaps", ["scripts/test_sa_autonomy_gaps.py"], POLICY_STRICT),
    # [2026-11-25 本机融合] 五项 opt-in 能力的判据，全部零 API/默认关。
    ("token_router", ["scripts/test_token_router.py"], POLICY_STRICT),
    ("error_correction", ["scripts/test_error_correction_capture.py"], POLICY_STRICT),
    ("adapter_pool", ["scripts/test_adapter_pool.py"], POLICY_STRICT),
    ("workbuddy_skills", ["scripts/test_workbuddy_skills.py"], POLICY_STRICT),
    ("audit_recorder", ["scripts/test_audit_recorder.py"], POLICY_STRICT),
]

#: --with-service 时追加：服务在线性检查（服务不可达 ⇒ FAIL）
LOCAL_SERVICE_STEP = ("local_service", ["scripts/check_local_service.py"], POLICY_STRICT)

STEP_TIMEOUT = 1800

#: --fast 快速档跳过的真实引擎长跑步骤（本地 LLM 排队时单步可 10-20min）。
FAST_SKIP_STEPS = {"fused_full_chain", "e2e_app_local", "auto_mode_local"}
MAX_REASON = 160
SKIP_LINE_RE = re.compile(r"^\s*(?:·\s*)?SKIP\b")


def _env() -> dict:
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONPATH"] = (str(ROOT / "dgtf_engine") + os.pathsep + str(ROOT)
                         + os.pathsep + env.get("PYTHONPATH", ""))
    return env


def _last_line(out: str) -> str:
    for line in reversed((out or "").splitlines()):
        if line.strip():
            return line.strip()
    return ""


def _skip_line(out: str) -> str:
    """子进程自己打印的「没跑」标记（行首 SKIP / · SKIP）→ 原因；没有返回空串。"""
    for line in (out or "").splitlines():
        if SKIP_LINE_RE.match(line):
            return "[SKIP 标记] " + line.strip()[:MAX_REASON]
    return ""


def _no_run_reason(out: str) -> str:
    """exit=2 时从输出里挖出「为什么没跑」（e2e 打 ⚠ 行 / 含未起、不可达）。"""
    for line in (out or "").splitlines():
        s = line.strip()
        if s.startswith("⚠") or "未起" in s or "不可达" in s:
            return s[:MAX_REASON]
    return ""


def classify_step(rc: int, out: str = "", policy: str = POLICY_STRICT):
    """纯函数三段分类 → (PASS|SKIP|FAIL, reason)。不跑进程、不读环境（可被测试直打）。"""
    out = out or ""
    if rc == 0:
        if policy in (POLICY_SERVICE, POLICY_DATA):
            reason = _skip_line(out)
            if reason:
                return SKIP, reason
        return PASS, ""
    if rc == 2 and policy == POLICY_SERVICE:
        why = _no_run_reason(out)
        return SKIP, ("exit=2 前置服务未起/不可达（没跑）"
                      + (("：" + why) if why else ""))
    tail = _last_line(out)
    return FAIL, "exit=%d" % rc + (("：" + tail[:MAX_REASON]) if tail else "")


def apply_service_requirement(status: str, reason: str, policy: str,
                              with_service: bool):
    """--with-service 语义：服务型步骤的 SKIP 升级为 FAIL（服务缺失必须判红）。"""
    if status == SKIP and with_service and policy == POLICY_SERVICE:
        return FAIL, "--with-service 要求服务可用，但该步骤没跑：" + reason
    return status, reason


def build_steps(with_service: bool = False) -> list:
    steps = list(STEPS)
    if with_service:
        steps.append(LOCAL_SERVICE_STEP)
    return steps


def run_step(name: str, argv: list, policy: str, with_service: bool,
             skip_service: bool):
    """跑一个步骤 → (status, reason, 墙钟秒)。--skip-service 时服务型步骤不执行。"""
    if skip_service and policy == POLICY_SERVICE:
        return SKIP, "--skip-service 显式跳过（未执行）", 0.0
    t0 = time.time()
    try:
        # ★ run_safe：超时杀整个进程树并返回 "timeout"，避免 subprocess.run 的
        #   管道回收二次阻塞（实测 train_guard 曾因此把验收挂死 30 分钟+）。
        code, out = run_safe(
            [sys.executable] + [str(ROOT / a) for a in argv],
            cwd=ROOT, env=_env(), timeout=STEP_TIMEOUT)
    except OSError as exc:  # 脚本不存在 / 无法启动：不是「没跑」，是配置坏
        return (FAIL, "%s: %s" % (type(exc).__name__, exc),
                round(time.time() - t0, 1))
    if code == "timeout":
        return (FAIL, "timeout %ds（已杀进程树）" % STEP_TIMEOUT,
                round(time.time() - t0, 1))
    status, reason = classify_step(code, out, policy)
    status, reason = apply_service_requirement(status, reason, policy, with_service)
    return status, reason, round(time.time() - t0, 1)


def _write_evidence(results, args, npass: int, nskip: int, nfail: int) -> None:
    """把本次验收结果写 docs/acceptance_latest.json（失败不阻断验收）。

    ★ DGTF_ACCEPTANCE_NO_EVIDENCE=1 时不写：tests_acceptance_semantics 会用打补丁的
      STEPS 直接调 main() 做三态判据，若允许写证据会把生产 evidence 覆盖成
      「PASS 2」的假读数（本轮真实事故：pre-commit 钩子跑 fast_gate → 语义测试 →
      docs/acceptance_latest.json 被污染成 PASS 2，发布流程门当场判红）。
    """
    if os.environ.get("DGTF_ACCEPTANCE_NO_EVIDENCE") == "1":
        return
    # ★ 第二十四轮：--fast 快速档不写验收证据（避免把带 SKIP 的快速跑覆盖成
    #   docs/acceptance_latest.json，导致快照数字/发布门禁误判）。
    if getattr(args, "fast", False):
        return
    try:
        now = time.time()
        ev = {
            "schema": "dgtf.acceptance.v1",
            "ts": now,
            "iso": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(now)),
            "with_service": bool(getattr(args, "with_service", False)),
            "skip_service": bool(getattr(args, "skip_service", False)),
            "require_all": bool(getattr(args, "require_all", False)),
            "passed": int(npass),
            "skipped": int(nskip),
            "failed": int(nfail),
            "steps": [{"name": n, "status": s, "sec": c, "reason": r}
                      for n, s, c, r in results],
            "ok": bool(nfail == 0 and not (
                getattr(args, "require_all", False) and nskip)),
        }
        # 失败验收不污染 latest（否则 fast_gate 会把 snapshot 判红，形成
        # “失败一次→后续每轮 fast_gate 都失败”的连锁）；失败单独留档。
        _ok = bool(ev.get("ok"))
        p = ROOT / "docs" / (
            "acceptance_latest.json" if _ok
            else "acceptance_failed_latest.json")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(ev, ensure_ascii=False, indent=1),
                     encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


def _print_steps(steps: list) -> None:
    for i, (name, argv, policy) in enumerate(steps, 1):
        print("%2d  %-24s %-8s %-6s  %s"
              % (i, name, policy, _POLICY_LABEL[policy], " ".join(argv)))


def _presync() -> bool:
    """跑 README/快照数字同步（写模式）；失败只告警，不阻断验收。"""
    import os as _os
    if _os.environ.get("DGTF_ACCEPTANCE_NO_EVIDENCE") == "1":
        return False
    ok = True
    for script in ("scripts/sync_readme_numbers.py",
                   "scripts/sync_snapshot_numbers.py"):
        p = ROOT / script
        if not p.is_file():
            continue
        try:
            code, out = run_safe([sys.executable, str(p), "--write"],
                                 cwd=ROOT, env=_env(), timeout=120)
            tail = (out or "").strip().splitlines()
            print("PRE-SYNC %s: %s" % (Path(script).name,
                                       tail[-1] if tail else "rc=%s" % code))
            ok = ok and code == 0
        except Exception as exc:  # noqa: BLE001
            print("PRE-SYNC %s 失败（不阻断）：%s" % (Path(script).name, exc))
            ok = False
    return ok


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    ap = argparse.ArgumentParser(description="最终验收串跑器（三态：PASS / SKIP / FAIL）")
    ap.add_argument("--with-service", action="store_true",
                    help="含本地服务检查；服务缺失时服务型步骤判 FAIL")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--skip-service", action="store_true",
                      help="显式跳过依赖本地服务的步骤（记 SKIP、不执行；防 GPU 误跑）")
    mode.add_argument("--require-all", action="store_true",
                      help="SKIP 也按失败处理（严格模式）")
    ap.add_argument("--list-steps", action="store_true",
                    help="只打印步骤清单与三态策略，不执行")
    ap.add_argument("--fast", action="store_true",
                    help="快速档：跳过真实引擎长跑步骤（记 SKIP，不更新验收证据），"
                         "用于日常快速回归（~10min vs 完整 ~35min）")
    args = ap.parse_args(argv)

    steps = build_steps(args.with_service)
    if args.list_steps:
        print("STEPS %d（--with-service 时 %d）"
              % (len(steps), len(build_steps(True))))
        _print_steps(steps)
        return 0

    # ★ [V2.2.110] 首步 fast_gate 之前自动 pre-sync（README/快照数字 ↔ 证据）。
    #   防「fg 通过后未 sync → acceptance 首步 readme_numbers 失败」自伤重演。
    _pre_synced = _presync()

    results = []
    for name, step_argv, policy in steps:
        if getattr(args, "fast", False) and name in FAST_SKIP_STEPS:
            status, reason, cost = (SKIP,
                                    "[--fast 快速档] 跳过真实引擎长跑（本地 LLM 排队时"
                                    "会拖 10-20min；完整验收请去掉 --fast）", 0.0)
        else:
            status, reason, cost = run_step(name, step_argv, policy,
                                            args.with_service, args.skip_service)
        results.append((name, status, cost, reason))
        print("%-4s  %-24s %6.1fs  %s" % (status, name, cost, reason))

    npass = sum(1 for _, st, _, _ in results if st == PASS)
    nskip = sum(1 for _, st, _, _ in results if st == SKIP)
    nfail = sum(1 for _, st, _, _ in results if st == FAIL)
    # ★ [V2.2.18] 证据出口：release_process_check 用它校验「验收新鲜度 + 三态计数」，
    #   同时让 README 的「一键验收 PASS/SKIP/FAIL」数字可被机器核对（防文档漂移）。
    _write_evidence(results, args, npass, nskip, nfail)
    print("\nFINAL ACCEPTANCE: PASS %d / SKIP %d / FAIL %d  (%d steps)"
          % (npass, nskip, nfail, len(results)))
    if nskip:
        print("SKIPPED（没跑，默认不算失败；原因见下）:")
        for name, st, _, reason in results:
            if st == SKIP:
                print("  - %-24s %s" % (name, reason))
    skipped = [name for name, st, _, _ in results if st == SKIP]
    failed = [name for name, st, _, _ in results if st == FAIL]
    if failed:
        print("FAILED:", failed)
        return 1
    if args.require_all and skipped:
        print("STRICT FAIL（--require-all）: %d 个 SKIP = %s" % (len(skipped), skipped))
        return 1
    if skipped:
        print("ALL GUARDS PASS（含 %d 个 SKIP 单列；--require-all 可把 SKIP 当失败）"
              % len(skipped))
    else:
        print("ALL GUARDS PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
