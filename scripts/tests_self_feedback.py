# -*- coding: utf-8 -*-
"""自反馈判据：清理失败不得中断 practice；tick 逐阶段兜底且必写 last_run。

纯单测 + 临时目录，零网络、秒级；进 fast_gate 与 final_acceptance。
自带变异体：把 unlink 的 try 去掉、或去掉 tick 的兜底，本判据立即判红。
"""
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import dgtf_engine.sa as sa_pkg  # noqa: E402
from dgtf_engine.sa import self_feedback as sf  # noqa: E402


def _stub_vision():
    return types.SimpleNamespace(
        practice=lambda: {"eyes": {"ok": True}, "hands": {"ok": True},
                          "local_ocr_ok": True, "ocr_text": ""})


def main():
    checks = []

    def check(name, cond, detail=None):
        checks.append((name, bool(cond), detail))

    tmp = Path(tempfile.mkdtemp(prefix="dgtf_sf_"))
    orig = {
        "DIR": sf.DIR, "STATE_PATH": sf.STATE_PATH,
        "MEMORY_PATH": sf.MEMORY_PATH, "GAP_PATH": sf.GAP_PATH,
    }
    orig_attrs = {}
    orig_unlink = Path.unlink
    orig_pyautogui = sys.modules.get("pyautogui")
    try:
        sf.DIR = tmp / "practice"
        sf.STATE_PATH = tmp / "feedback_state.json"
        sf.MEMORY_PATH = tmp / "memory_summary.json"
        sf.GAP_PATH = tmp / "feedback_gaps.jsonl"

        for mod_name, stub in (
            ("local_vision", _stub_vision()),
            ("self_tooling",
             types.SimpleNamespace(tick=lambda force=False: {
                 "ok": True, "checks": []})),
        ):
            orig_attrs[mod_name] = getattr(sa_pkg, mod_name, None)
            setattr(sa_pkg, mod_name, stub)
        sys.modules["pyautogui"] = types.SimpleNamespace(
            screenshot=lambda *a, **k: None,
            size=lambda: (1920, 1080), position=lambda: (0, 0))

        # 1) unlink 被拒（safe-delete）时 practice 不得抛异常
        def _deny_unlink(self, *a, **k):
            raise PermissionError("safe-delete: bulk confirm required")

        Path.unlink = _deny_unlink
        try:
            out = sf.practice()
            raised = None
        except Exception as exc:  # noqa: BLE001
            out, raised = {}, exc
        finally:
            Path.unlink = orig_unlink
        fr = next((c for c in (out.get("checks") or [])
                   if c.get("name") == "file_roundtrip"), {})
        check("practice_tolerates_unlink_error",
              raised is None and fr.get("ok") is True,
              {"raised": repr(raised)[:120], "file_roundtrip_ok": fr.get("ok")})

        # 2) tick: practice 抛异常时仍要写 last_run / runs（让 600s 节流生效）
        def _boom():
            raise RuntimeError("practice boom")

        orig_practice = sf.practice
        sf.practice = _boom
        orig_quiz = sf.quiz
        sf.quiz = lambda: {"score": 5, "total": 5, "ok": True, "rows": []}
        orig_cons = sf.consolidate
        sf.consolidate = lambda: {"path": ""}
        orig_kernel = getattr(sa_pkg, "self_kernel", None)
        orig_messages = getattr(sa_pkg, "self_messages", None)
        sa_pkg.self_kernel = types.SimpleNamespace(
            append_journal=lambda *a, **k: None)
        sa_pkg.self_messages = types.SimpleNamespace(
            push_sa=lambda *a, **k: None)
        try:
            try:
                res = sf.tick(force=True)
                tick_raised = None
            except Exception as exc:  # noqa: BLE001
                res, tick_raised = {}, exc
        finally:
            sf.practice = orig_practice
            sf.quiz = orig_quiz
            sf.consolidate = orig_cons
            sa_pkg.self_kernel = orig_kernel
            sa_pkg.self_messages = orig_messages

        saved = {}
        try:
            import json
            saved = json.loads(sf.STATE_PATH.read_text(encoding="utf-8"))
        except Exception:
            saved = {}
        check("tick_saves_state_on_stage_failure",
              tick_raised is None and float(saved.get("last_run") or 0) > 0
              and int(saved.get("runs") or 0) == 1
              and (saved.get("last_practice") or {}).get("ok") is False,
              {"raised": repr(tick_raised)[:120],
               "last_run": saved.get("last_run"), "runs": saved.get("runs"),
               "practice_ok": (saved.get("last_practice") or {}).get("ok")})

        # 3) 失败也已写入 last_run ⇒ 非强制的下一轮必须被节流，不再刷屏
        res2 = sf.tick(force=False) if tick_raised is None else {}
        check("tick_throttles_after_failed_run",
              str(res2.get("skipped") or "") == "not_due",
              {"skipped": res2.get("skipped")})
    finally:
        Path.unlink = orig_unlink
        for k, v in orig.items():
            setattr(sf, k, v)
        for name, val in orig_attrs.items():
            if val is None:
                try:
                    delattr(sa_pkg, name)
                except Exception:
                    pass
            else:
                setattr(sa_pkg, name, val)
        if orig_pyautogui is None:
            sys.modules.pop("pyautogui", None)
        else:
            sys.modules["pyautogui"] = orig_pyautogui

    ok = all(c[1] for c in checks)
    for name, passed, detail in checks:
        print(("PASS " if passed else "FAIL ") + name, detail or "")
    print("self_feedback contract: %s (%d/%d)" % (
        "PASS" if ok else "FAIL", sum(c[1] for c in checks), len(checks)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
