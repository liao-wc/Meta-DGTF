# -*- coding: utf-8 -*-
import tempfile
import unittest
from pathlib import Path

from dgtf_super_agent.src.runtime import DryRunExecutor
from dgtf_super_agent.src.service import AgentService
from dgtf_super_agent.src.team import (AgentTeam, HierarchicalTeam, StatefulChainTeam,
                                 V1ChainTeam, phase_plan)
from dgtf_super_agent.src.team_state import TeamStateMachine


class TestTeam(unittest.TestCase):
    def test_parallel_agents(self):
        root = Path(tempfile.mkdtemp())
        agents = [
            ("a", AgentService(DryRunExecutor(), state_dir=root / "a")),
            ("b", AgentService(DryRunExecutor(), state_dir=root / "b")),
        ]
        out = AgentTeam(agents, max_workers=2).run("团队并行测试")
        self.assertEqual(out["schema"], "meta_dgtf_agent.team.v1")
        self.assertEqual(out["n"], 2)
        self.assertEqual(out["done"], 2)
        self.assertEqual(out["failed"], 0)
        for name in ("a", "b"):
            self.assertEqual(out["agents"][name]["report"]["status"], "done")

    def test_target_route_and_frames(self):
        sm = TeamStateMachine(route=["0", "1", "both", "all"],
                              target_route=["0", "1", "both", "all"])
        self.assertEqual(sm.target_route, ["0", "1", "both", "all"])
        root = sm.current_frame
        child = sm.push_subroute(["0", "1"], "测试子路线")
        self.assertEqual(sm.current_subroute, child)
        self.assertEqual(sm.current_frame.parent_id, root.fid)
        self.assertEqual(sm.parent_frame.fid, root.fid)
        self.assertEqual(sm.next_phase(), "0")
        self.assertTrue(sm.pop_subroute("子路线结束"))
        self.assertEqual(sm.current_frame.fid, root.fid)
        self.assertTrue(any(x["action"] == "frame_enter" for x in sm.trace))
        self.assertTrue(any(x["action"] == "frame_exit" for x in sm.trace))

    def test_stateful_subroute(self):
        class Rec:
            def __init__(self, phase):
                self.phase = phase
                self.n = 0

            def execute(self, step, state):
                from dgtf_super_agent.src.contracts import StepResult
                self.n += 1
                data = {}
                if self.phase == "1" and self.n == 1:
                    data = {"subroute": ["0", "1"], "subroute_why": "测试"}
                return StepResult(step.step_id, True, summary="ok", data=data)

        ex = {p: Rec(p) for p in ("0", "1", "both", "all")}
        out = StatefulChainTeam(ex).run("子路线测试")
        sm = out["state_machine"]
        self.assertEqual(sm["target_route"], ["0", "1", "both", "all"])
        self.assertTrue(any(x["action"] == "frame_enter" for x in sm["trace"]))
        self.assertTrue(any(x["action"] == "frame_exit" for x in sm["trace"]))
        self.assertGreaterEqual(len(out["chain_order"]), 3)

    def test_stateful_on_step(self):
        events = []

        class Rec:
            def execute(self, step, state):
                from dgtf_super_agent.src.contracts import StepResult
                return StepResult(step.step_id, True, summary="ok", data={})

        def cb(kind, step, state, **data):
            events.append((kind, step.step_id))

        ex = {p: Rec() for p in ("0", "1", "both", "all")}
        out = StatefulChainTeam(ex).run("进度测试", on_step=cb)
        self.assertEqual(out["total"]["status"], "done")
        self.assertIn(("start", "0"), events)
        self.assertIn(("end", "0"), events)
        self.assertLess(events.index(("start", "0")), events.index(("end", "0")))

    def test_stateful_cross_round_carry(self):
        seen = []

        class Rec:
            def execute(self, step, state):
                from dgtf_super_agent.src.contracts import StepResult
                seen.append((step.step_id, list(state.carry or [])))
                return StepResult(step.step_id, True, summary="ok",
                                  carry=["carry-" + step.step_id], data={})

        ex = {p: Rec() for p in ("0", "1", "both", "all")}
        out = StatefulChainTeam(ex, rounds=2).run("跨轮 carry")
        self.assertEqual(out["rounds"], 2)
        self.assertEqual(out["round_index"], 1)
        self.assertEqual(seen[0][0], "0")
        self.assertEqual(seen[2][0], "0")
        self.assertIn("carry-1", seen[2][1])
        self.assertEqual(out["total"]["status"], "done")

    def test_stateful_multi_round(self):
        class Rec:
            def execute(self, step, state):
                from dgtf_super_agent.src.contracts import StepResult
                return StepResult(step.step_id, True, summary="ok", data={})

        ex = {p: Rec() for p in ("0", "1", "both", "all")}
        out = StatefulChainTeam(ex, rounds=2).run("两轮测试")
        self.assertEqual(out["total"]["status"], "done")
        self.assertEqual([s["step_id"] for s in out["total"]["steps"]],
                         ["0", "1", "0", "1"])
        self.assertTrue(any(x["action"] == "round_begin"
                            for x in out["state_machine"]["trace"]))
        self.assertEqual(out["total"]["stop_reason"], "rounds_done")

    def test_stateful_token_budget(self):
        class T:
            def execute(self, step, state):
                from dgtf_super_agent.src.contracts import StepResult
                return StepResult(step.step_id, True, summary="ok",
                                  tokens=10, data={})

        ex = {p: T() for p in ("0", "1", "both", "all")}
        out = StatefulChainTeam(ex, max_tokens=15).run("token测试")
        self.assertEqual(out["total"]["status"], "blocked")
        self.assertEqual(out["total"]["stop_reason"], "token_budget")
        self.assertGreaterEqual(len(out["total"]["steps"]), 2)

    def test_stateful_wall_timeout(self):
        import time

        class Slow:
            def execute(self, step, state):
                from dgtf_super_agent.src.contracts import StepResult
                time.sleep(0.02)
                return StepResult(step.step_id, True, summary="ok", data={})

        ex = {p: Slow() for p in ("0", "1", "both", "all")}
        team = StatefulChainTeam(ex, max_wall_seconds=0.005)
        out = team.run("墙钟测试")
        self.assertEqual(out["total"]["status"], "blocked")
        self.assertEqual(out["total"]["stop_reason"], "wall_timeout")

    def test_stateful_checkpoint_resume(self):
        class Rec:
            def execute(self, step, state):
                from dgtf_super_agent.src.contracts import StepResult
                return StepResult(step.step_id, True, summary="ok", data={})

        tmp = Path(tempfile.mkdtemp()) / "ck.json"
        ex = {p: Rec() for p in ("0", "1", "both", "all")}
        t1 = StatefulChainTeam(ex, max_steps=2, checkpoint_path=tmp)
        out1 = t1.run("检查点测试")
        self.assertEqual(out1["total"]["status"], "blocked")
        self.assertEqual(out1["total"]["stop_reason"], "max_steps")
        self.assertTrue(tmp.is_file())
        t2 = StatefulChainTeam(ex, max_steps=16, checkpoint_path=tmp)
        out2 = t2.run("检查点测试", resume=True)
        self.assertEqual(out2["total"]["status"], "done")
        self.assertEqual([s["step_id"] for s in out2["total"]["steps"]],
                         ["0", "1"])

    def test_stateful_skip(self):
        class Rec:
            def __init__(self):
                self.calls = []

            def execute(self, step, state):
                from dgtf_super_agent.src.contracts import StepResult
                self.calls.append(step.step_id)
                return StepResult(step.step_id, True, summary="ok", data={})

        ex = Rec()
        team = StatefulChainTeam({p: ex for p in ("0", "1", "both", "all")})
        out = team.run("状态机跳过测试")
        self.assertEqual(out["chain_order"], ["0", "1"])
        self.assertEqual([s["step_id"] for s in out["total"]["steps"]], ["0", "1"])
        self.assertEqual(out["state_machine"]["executed"], ["0", "1"])
        self.assertTrue(any(x["action"] == "skip" for x in out["state_machine"]["trace"]))
        self.assertEqual(out["synthesis"]["schema"],
                         "meta_dgtf_agent.team_synthesis.v1")
        self.assertEqual(out["synthesis"]["executed"], ["0", "1"])
        self.assertEqual(out["synthesis"]["skipped"], ["both", "all"])
        self.assertTrue(out["synthesis"]["answer"])

    def test_stateful_tension_and_reentry(self):
        class Rec:
            def __init__(self, phase):
                self.phase = phase
                self.calls = 0

            def execute(self, step, state):
                from dgtf_super_agent.src.contracts import StepResult
                self.calls += 1
                data = {}
                if self.phase == "0":
                    data = {"suspensions": ["u1"], "threads": ["t1"],
                            "candidates": ["c1"]}
                elif self.phase == "1":
                    data = {"candidates": [{"id": "Q1", "answer": "a"}]}
                elif self.phase == "both":
                    data = {"threads": ["t1"], "candidates": ["c1"]}
                elif self.phase == "all":
                    data = {"actions": ["act1"], "decision": "keep"}
                return StepResult(step.step_id, True, summary="ok", data=data)

        ex = {p: Rec(p) for p in ("0", "1", "both", "all")}
        out = StatefulChainTeam(ex).run("状态机张力测试")
        self.assertEqual(out["chain_order"][:3], ["0", "1", "both"])
        self.assertIn("all", out["chain_order"])
        self.assertIn("0", out["chain_order"][3:])
        self.assertIn("all", out["state_machine"]["executed"])
        self.assertTrue(out["state_machine"]["state"]["tension_seen"])

    def test_v1_chain_team(self):
        calls = []
        carries = []

        class Rec:
            def __init__(self, name):
                self.name = name

            def execute(self, step, state):
                from dgtf_super_agent.src.contracts import StepResult
                calls.append(step.step_id)
                carries.append(list(getattr(state, "carry", []) or []))
                return StepResult(step.step_id, True, summary="layer-" + step.step_id,
                                  carry=["after-" + step.step_id])

        execs = {p: Rec(p) for p in ("0", "1", "both", "all")}
        out = V1ChainTeam(execs, state_dir=Path(tempfile.mkdtemp())).run("V1链测试")
        self.assertEqual(out["schema"], "meta_dgtf_agent.v1_chain_team.v1")
        self.assertTrue(out["total"]["status"] == "done")
        self.assertEqual([s["step_id"] for s in out["total"]["steps"]],
                         ["0", "1", "both", "all"])
        self.assertEqual(calls, ["0", "1", "both", "all"])
        self.assertEqual(out["chain_order"], ["0", "1", "both", "all"])
        self.assertEqual(set(out["phase_results"].keys()), {"0", "1", "both", "all"})
        # 上一层 carry 进入下一层
        self.assertIn("after-0", carries[1])

    def test_hierarchical_team(self):
        root = Path(tempfile.mkdtemp())
        execs = {p: DryRunExecutor() for p in ("0", "1", "both", "all")}
        team = HierarchicalTeam.create(execs, DryRunExecutor(), root)
        out = team.run("四子 Agent 测试")
        self.assertEqual(out["schema"], "meta_dgtf_agent.hierarchical.v1")
        self.assertTrue(out["total_done"])
        self.assertEqual(out["total_steps"], ["0", "1", "both", "all"])
        self.assertEqual(out["phase_done"], 4)
        self.assertEqual(out["phase_failed"], 0)
        for p in ("0", "1", "both", "all"):
            self.assertEqual(out["phases"][p]["status"], "done")
            self.assertEqual(len(out["phases"][p]["steps"]), 1)


if __name__ == "__main__":
    unittest.main()
