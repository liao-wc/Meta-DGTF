# -*- coding: utf-8 -*-
"""外部系统适配层判据：mail/IM/CI/alert 四端口 + 本地 mock（有牙）。

防呆：
- "定义了没人调"与"调了没产出"两面都扫：四个端口都要 send 且落 receipt。
- 生产→消费：loop emit 的 question_requested/approval_requested 真被 Registry
  路由到端口并落盘（不是只测 Registry 自己）。
- 无凭据 build_port 返回 None（记 undecided），不伪造"已接入"。
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from dgtf_super_agent.src.autonomy.external_adapters import (  # noqa: E402
    LocalMockPort, Registry, VALID_KINDS, build_port, event_to_event_name)
from dgtf_super_agent.src.autonomy.goal_store import GoalStore  # noqa: E402
from dgtf_super_agent.src.autonomy.human_channel import HumanChannel  # noqa: E402
from dgtf_super_agent.src.autonomy.loop import AutonomyLoop  # noqa: E402
from dgtf_super_agent.src.autonomy.safety import SafetyGate  # noqa: E402

PASS = 0
FAIL = 0
CASES = []


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
    else:
        FAIL += 1
    CASES.append({"name": name, "ok": bool(cond), "detail": str(detail)[:400]})


def t_four_ports_produce():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        root = Path(td)
        reg = Registry(root)
        for kind in VALID_KINDS:
            port = build_port(kind, {"mock": True}, root=root)
            check("port:%s_built" % kind, isinstance(port, LocalMockPort))
            reg.subscribe(kind, port)  # 订阅事件名=kind，下面直接 dispatch
        for kind in VALID_KINDS:
            r = reg.dispatch(kind, {"x": kind})
            check("port:%s_delivered" % kind,
                  len(r) == 1 and r[0].get("ok"), r)
        lines = (root / "dgtf_memory" / "autonomy"
                 / "outbox_external.jsonl").read_text(encoding="utf-8").splitlines()
        check("port:all_4_written_to_disk", len(lines) == 4, len(lines))
        kinds = {json.loads(x).get("kind") for x in lines}
        check("port:all_4_kinds_present", kinds == set(VALID_KINDS), kinds)


def t_failure_injected_observable():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        root = Path(td)
        port = LocalMockPort(root, name="mock-fail", fail_rate=1.0)
        r = port.send("mail", "alert", {"msg": "x"})
        check("mock:injected_failure_marked", not r.get("ok")
              and r.get("error") == "injected_failure", r)
        lines = (root / "dgtf_memory" / "autonomy"
                 / "outbox_external.jsonl").read_text(encoding="utf-8").splitlines()
        check("mock:failure_also_logged", len(lines) == 1
              and not json.loads(lines[0]).get("ok"))
        check("mock:failure_counter", port.failed == 1 and port.sent == 0)


def t_no_credentials_undecided():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        root = Path(td)
        # 有配置但没实现真实适配器：必须返回 None（不假装接入）
        check("port:no_fake_real_smtp",
              build_port("mail", {"host": "smtp.example", "user": "x"},
                         root=root) is None)
        check("port:invalid_kind_none", build_port("carrier_pigeon", {},
                                                   root=root) is None)


def t_loop_emit_routed_to_ports():
    """生产→消费：loop 的 emit 事件真的投递到端口，不是摆设。"""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        root = Path(td)
        store = GoalStore(root)
        store.add("请示采用哪种方案", "询问人决定方案", priority=1)
        reg = Registry(root)
        port = LocalMockPort(root, name="mock-im")
        reg.subscribe("question_requested", port)
        reg.subscribe("awaiting_human", port)
        loop = AutonomyLoop(root, runner=lambda a: {"ok": True},
                            human_channel=HumanChannel(root),
                            safety_gate=SafetyGate(root),
                            external_registry=reg)
        loop.tick()
        lines = (root / "dgtf_memory" / "autonomy"
                 / "outbox_external.jsonl").read_text(encoding="utf-8").splitlines()
        events = {json.loads(x).get("event") for x in lines}
        check("route:question_requested_delivered",
              "question_requested" in events, events)
        check("route:awaiting_human_delivered",
              "awaiting_human" in events, events)
        check("route:at_least_2_deliveries", len(lines) >= 2, len(lines))


def t_event_mapping():
    check("map:awaiting_approval",
          event_to_event_name({"state": "awaiting_approval"})
          == "approval_requested")
    check("map:passthrough",
          event_to_event_name({"state": "goal_done"}) == "goal_done")


def main():
    t_four_ports_produce()
    t_failure_injected_observable()
    t_no_credentials_undecided()
    t_loop_emit_routed_to_ports()
    t_event_mapping()
    out = {"schema": "meta_dgtf.autonomy.external.test.v1",
           "pass": PASS, "fail": FAIL, "cases": CASES,
           "teeth": {"four_ports": 4, "disk_receipt": True,
                     "failure_injection": True, "loop_to_port_chain": True,
                     "no_credentials_undecided": True}}
    d = ROOT / "docs" / "reports"
    d.mkdir(parents=True, exist_ok=True)
    (d / "autonomy_external_test.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"pass": PASS, "fail": FAIL,
                      "failed": [c["name"] for c in CASES if not c["ok"]]},
                     ensure_ascii=False, indent=1))
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
