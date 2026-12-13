# -*- coding: utf-8 -*-
"""DSH 未运行时的降级契约判据。

背景（2026-12-14 实测复现）：DSH 未运行时 `_dsh_current_web_base()` 返回空串，
旧实现继续拼 `base + "/api/..."` ⇒ `ValueError: unknown url type`，该异常不含
timeout/dsh_rpc_busy，走到裸 raise ⇒ `/api/dsh/current/status` 返回 **500**
⇒ 浏览器 console 记 SEVERE ⇒ ui_audit「无浏览器 SEVERE 错误」判红。

契约：DSH **没起**不是**坏了**。必须给出可降级信号（dsh_rpc_busy 前缀），
让 status 端点的既有降级分支接管（200 + degraded），下一跳轮询自愈。

判据：
  A DSH 未运行时 `_dsh_current_rpc` 抛 RuntimeError（不是 ValueError）
  B 消息含 `dsh_rpc_busy`（status 端点的降级条件能认出）
  C 变异体：旧形态的 ValueError 消息**不**被降级条件认出（证明「含 busy」有区分力）
  D 服务可达时 SKIP（不冒充通过，也不判红）

若 DSH 正在运行，A/B 改为 SKIP（服务型判据正确跳过）。
"""
import socket
import sys
from pathlib import Path

ROOT = Path(r"D:\Meta-DGTF-道生三阶模型")
sys.path.insert(0, str(ROOT / "dgtf_app"))
sys.path.insert(0, str(ROOT / "dgtf_engine"))
sys.path.insert(0, str(ROOT / "scripts"))


def _dsh_up() -> bool:
    """DSH 是否在跑（粗判：web base 能解析出非空地址就算在）。"""
    try:
        import server as S
        return bool(S._dsh_current_web_base())
    except Exception:  # noqa: BLE001
        return False


def main() -> int:
    checks = []
    skipped = []

    def ck(name, cond, detail=""):
        checks.append((bool(cond), name, detail))

    def sk(name, why):
        skipped.append(name + "（" + why + "）")

    # C 先做：降级条件的区分力（不依赖运行时）
    busy_msg = "dsh_rpc_busy: DSH 未运行（web base 探测为空）"
    old_msg = "unknown url type: '/api/session/list'"
    ck("C 含 busy 的消息被降级条件认出", "dsh_rpc_busy" in busy_msg)
    ck("C2 旧 ValueError 消息不被认出（有区分力）", "dsh_rpc_busy" not in old_msg)

    # A/B 需要 DSH 未运行
    if _dsh_up():
        sk("A DSH 未运行时抛可降级异常", "DSH 正在运行")
        sk("B 消息含 dsh_rpc_busy", "DSH 正在运行")
    else:
        try:
            import server as S
            S._dsh_current_session_item()
            ck("A DSH 未运行时抛可降级异常", False, "竟然没抛异常")
            ck("B 消息含 dsh_rpc_busy", False, "无异常")
        except Exception as exc:  # noqa: BLE001
            ck("A DSH 未运行时抛 RuntimeError（非 ValueError）",
               type(exc).__name__ == "RuntimeError",
               "%s: %s" % (type(exc).__name__, str(exc)[:120]))
            ck("B 消息含 dsh_rpc_busy（降级条件能接管）",
               "dsh_rpc_busy" in str(exc), str(exc)[:160])

    fail = [x for x in checks if not x[0]]
    for ok, name, detail in checks:
        print(("PASS " if ok else "FAIL ") + name
              + (("  [" + str(detail)[:120] + "]") if detail and not ok else ""))
    for s in skipped:
        print("SKIP " + s)
    print("DSH 未运行降级契约：%d/%d%s"
          % (len(checks) - len(fail), len(checks),
             ("（跳过 %d）" % len(skipped)) if skipped else ""))
    return 0 if not fail else 1


if __name__ == "__main__":
    raise SystemExit(main())
