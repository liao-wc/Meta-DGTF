# -*- coding: utf-8 -*-
"""M3 gate: four-layer/real-audit takeover blocks bad answers, chat stays exact."""
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_engine.sa import backend_dispatch as bd  # noqa: E402
from dgtf_super_agent.src import dgtf_arch  # noqa: E402
from dgtf_super_agent.src.dgtf_arch import oracle  # noqa: E402


class Fake(bd.BackendPort):
    kind = bd.KIND_TOOLS
    name = "remote"

    def __init__(self, answer):
        self._answer = answer

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx, emit=None):
        return bd.BackendResult(True, answer=self._answer)


def _run(answer, run_id):
    reg = bd.BackendRegistry()
    reg.register(Fake(answer))
    return dgtf_arch.run("你好", ctx={"run_id": run_id},
                         registry=reg, root=Path(tempfile.mkdtemp()))


def _reg(answer):
    reg = bd.BackendRegistry()
    reg.register(Fake(answer))
    return reg


def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="sa_takeover_gate_"))
    try:
        bad = _run("我先读取文件，然后执行", "sa-gate-bad")
        good = _run("你好，这是正常回答。", "sa-gate-good")
        checks = {
            "bad_review_negative": bool((bad["arch"].get("review") or {}).get("negative")),
            "bad_audit_fail": bad["arch"]["audit"]["status"] == "fail",
            "bad_not_published": not bool((bad["arch"].get("publication") or {}).get("published")),
            "bad_stop_audit_blocked": bad["arch"]["stop_reason"] == "audit_blocked",
            "good_audit_pass": good["arch"]["audit"]["status"] == "pass",
            "good_published": bool((good["arch"].get("publication") or {}).get("published")),
            "good_answer_exact": good["answer"] == "你好，这是正常回答。",
            "layers_11": len(good["arch"]["layers"]) == 11,
            "deep_uses_native_auto": oracle.decide(
                {"task": "请做深度研究并给出完整报告", "root": ".",
                 "permission": "workspace-write", "ctx": {}},
                _reg("x"))["engine"] == "dgtf_native",
            "chat_has_no_full_review": not bool(
                (good["arch"].get("review") or {}).get("full_power")),
        }
    finally:
        shutil.rmtree(root, ignore_errors=True)
    bads = [k for k, v in checks.items() if not v]
    if bads:
        print("ENGINE TAKEOVER FAIL", ",".join(bads))
        return 1
    print("ENGINE TAKEOVER PASS (10 checks: bad blocked, plain chat exact, "
          "deep native_auto, no LLM review on chat, 11 layers)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())