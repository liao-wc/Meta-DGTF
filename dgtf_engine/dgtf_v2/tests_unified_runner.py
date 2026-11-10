# -*- coding: utf-8 -*-
import unittest
from dgtf_v2.unified_runner import UnifiedMainchainRunner


class UnifiedRunnerTests(unittest.TestCase):
    def test_run_without_review(self):
        out = UnifiedMainchainRunner().run("测试主链")
        snap = out["snapshot"]
        self.assertTrue(snap["single_state_machine"])
        self.assertEqual(snap["final_status"], "done")
        self.assertGreaterEqual(len(snap["execution"]["mainchain"]["layers"]), 1)

    def test_run_with_review(self):
        n = {"i": 0}
        def review(a):
            n["i"] += 1
            return "复核未通过：不完整。" if n["i"] == 1 else "复核通过：任务已完成。"
        out = UnifiedMainchainRunner().run("测试主链复核", review,
                                           lambda a, r: a + " 补充。")
        snap = out["snapshot"]
        self.assertTrue(snap["execution"]["agent"]["review"].get("ok"))
        self.assertEqual(snap["execution"]["agent"]["review"].get("review_repairs"), 1)
        self.assertEqual(snap["final_status"], "done")


if __name__ == "__main__":
    unittest.main()
