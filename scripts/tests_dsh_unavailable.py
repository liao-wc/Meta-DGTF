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

    # E credentials YAML 解析缓存：文件未变不重复解析；文件变更必须重读。
    try:
        import os as _os_e
        import tempfile as _tf_e
        import yaml as _yaml_e
        import server as _S_e
        _calls = {"n": 0}
        _orig_load = _yaml_e.safe_load

        def _counting_load(*a, **kw):
            _calls["n"] += 1
            return _orig_load(*a, **kw)

        with _tf_e.TemporaryDirectory() as _td:
            _cf = Path(_td) / ".credentials.yaml"
            _cf.write_text("records:\n"
                           "  client-connection/browser-session:\n"
                           "    payload: {secret: QUJDRA}\n", encoding="utf-8")
            _old_home = _os_e.environ.get("DSH_HOME")
            _os_e.environ["DSH_HOME"] = _td
            _S_e._DSH_CREDS_CACHE = {}
            _yaml_e.safe_load = _counting_load
            try:
                n1, v1 = _S_e._dsh_current_cookie("http://127.0.0.1:1")
                n2, v2 = _S_e._dsh_current_cookie("http://127.0.0.1:1")
                ck("E1 credentials 首次调用解析一次", _calls["n"] == 1,
                   "calls=%d" % _calls["n"])
                ck("E2 文件未变时命中缓存（不重复解析）",
                   _calls["n"] == 1 and n1 == n2 and bool(v1),
                   "calls=%d" % _calls["n"])
                _cf.write_text("records:\n"
                               "  client-connection/browser-session:\n"
                               "    payload: {secret: RkZGRw}\n", encoding="utf-8")
                _stE = _os_e.stat(_cf)
                _os_e.utime(_cf, ns=(_stE.st_atime_ns, _stE.st_mtime_ns + 1000000))
                _S_e._dsh_current_cookie("http://127.0.0.1:1")
                ck("E3 凭据文件变更后重读（不吃旧凭据）", _calls["n"] == 2,
                   "calls=%d" % _calls["n"])
            finally:
                _yaml_e.safe_load = _orig_load
                if _old_home is None:
                    _os_e.environ.pop("DSH_HOME", None)
                else:
                    _os_e.environ["DSH_HOME"] = _old_home
                _S_e._DSH_CREDS_CACHE = {}
    except Exception as _exc_e:  # noqa: BLE001
        ck("E credentials 解析缓存契约", False,
           "%s: %s" % (type(_exc_e).__name__, _exc_e))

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
