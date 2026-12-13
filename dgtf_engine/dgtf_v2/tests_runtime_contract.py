# -*- coding: utf-8 -*-
"""B-P2 runtime 影子复判的判据（不调 LLM、不联网）。"""
import unittest

from dgtf_v2.runtime_shadow import artifacts_from_pack, attach_runtime_contract


def good_pack():
    return {
        "zero_contract": {
            "aspects": ["成本", "质量"], "suspensions": [],
            "probes": [], "novelty_curve": []},
        "one_contract": {
            "answers": [{"label": "decidable", "text": "t",
                         "citations": ["c"]}],
            "coverage": 1.0, "abstentions": [], "citations": [],
            "debt_set": []},
        "both_argument": {
            "argument_graph": {"defeated": ["x"], "undecided": ["y"],
                               "synthesis": "s"},
            "tension_set": ["x"]},
        "all_closure": {
            "decision": "d",
            "actions": [{"owner": "o", "deadline": "d",
                         "acceptance": "a", "rollback": "r"}],
            "not_do": ["n"], "residual_risks": ["r"], "provenance": ["p"],
            "confidence": 0.5},
        "layer_scheduler": {"state": {"tension_score": 0.7}},
    }


class RuntimeShadowTests(unittest.TestCase):
    def test_artifacts_cover_four_stages(self):
        arts = artifacts_from_pack(good_pack())
        self.assertEqual(sorted(arts), ["0", "1", "all", "both"])

    def test_good_pack_passes(self):
        pack = good_pack()
        out = attach_runtime_contract(pack)
        self.assertTrue(out["ok"])
        self.assertEqual(len(out["stages"]), 4)
        self.assertEqual(pack["runtime_contract"]["schema"],
                         "dgtf.runtime_shadow.v1")

    def test_bad_closure_reported_but_not_raised(self):
        pack = good_pack()
        pack["all_closure"]["actions"] = []
        out = attach_runtime_contract(pack)
        self.assertFalse(out["ok"])
        self.assertFalse(out["stages"]["all"]["ok"])
        self.assertIn("actions", out["stages"]["all"]["error"])

    def test_empty_pack_is_reported(self):
        out = attach_runtime_contract({})
        self.assertFalse(out["ok"])
        self.assertEqual(out["stages"], {})
        self.assertTrue(out["errors"])


if __name__ == "__main__":
    unittest.main()
