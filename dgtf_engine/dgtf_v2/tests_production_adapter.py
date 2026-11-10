# -*- coding: utf-8 -*-
import unittest
from dgtf_v2.production_adapter import build_from_packed


class ProductionAdapterTests(unittest.TestCase):
    def test_build_from_packed(self):
        out = build_from_packed({
            "question": "q", "route": ["0", "1", "both", "all"],
            "all_closure": {"decision": "done"}, "rounds": 2,
            "self_text": "final answer"})
        self.assertEqual(out["schema"], "meta_dgtf.execution_state.v1")
        ex = out["execution"]
        self.assertEqual(ex["mainchain"]["layers"], ["0", "1", "both", "all"])
        self.assertEqual(len(ex["agent"]["phases"]), 4)
        self.assertEqual(out["answer"], "final answer")
        self.assertTrue(any(x["type"] == "packed" for x in ex["trace"]))
        self.assertTrue(out["review"]["ok"])
        self.assertFalse(out["review"]["negative"])

    def test_empty_answer_review_negative(self):
        out = build_from_packed({"question": "q", "route": [], "self_text": ""})
        self.assertFalse(out["review"]["ok"])
        self.assertTrue(out["review"]["negative"])
        self.assertGreaterEqual(len(out["review"].get("repair_hints") or []), 2)


if __name__ == "__main__":
    unittest.main()
