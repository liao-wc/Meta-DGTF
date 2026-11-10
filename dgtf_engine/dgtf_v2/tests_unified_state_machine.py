# -*- coding: utf-8 -*-
import unittest
from dgtf_v2.unified_state_machine import SCHEMA, UnifiedSuperAgentStateMachine


class UnifiedStateMachineTests(unittest.TestCase):
    def test_single_state_machine(self):
        sm = UnifiedSuperAgentStateMachine("r1", "q")
        sm.agent_phase("0", "done")
        sm.agent_phase("1", "done")
        sm.mainchain_layers(["0", "1", "both", "all"], {"decision": "ok"})
        sm.review({"ok": True, "review_repairs": 1})
        snap = sm.snapshot()
        self.assertEqual(snap["schema"], SCHEMA)
        self.assertTrue(snap["single_state_machine"])
        self.assertEqual(len(snap["execution"]["agent"]["phases"]), 2)
        self.assertEqual(snap["execution"]["mainchain"]["layers"],
                         ["0", "1", "both", "all"])
        self.assertTrue(snap["execution"]["agent"]["review"]["ok"])
        self.assertTrue(snap["layers"]["review"]["ok"])
        self.assertEqual(sm.close("done")["final_status"], "done")


if __name__ == "__main__":
    unittest.main()
