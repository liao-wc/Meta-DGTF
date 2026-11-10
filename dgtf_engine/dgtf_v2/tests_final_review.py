# -*- coding: utf-8 -*-
import unittest

from dgtf_v2.final_review import is_negative, review_and_repair
from dgtf_v2.layer_state_machine import LayerScheduler
from dgtf_v2.orchestrator import Orchestrator


class FinalReviewTests(unittest.TestCase):
    def test_negative_markers(self):
        self.assertTrue(is_negative("复核未通过：任务未完成，关键步骤缺失。"))
        self.assertFalse(is_negative("复核通过：任务已完成，未发现遗漏。"))
        self.assertFalse(is_negative("并非未完成，整体任务完成。"))

    def test_repair_then_pass(self):
        calls = {"review": 0}

        def review(answer):
            calls["review"] += 1
            return "复核未通过：答案不完整。" if calls["review"] == 1 else "复核通过：任务已完成。"

        def repair(answer, review_text):
            return "修订后的答案，补充了关键步骤。"

        out = review_and_repair("任务", "原答案", review, repair)
        self.assertTrue(out["ok"])
        self.assertEqual(out["review_repairs"], 1)
        self.assertIn("修订后的答案", out["answer"])
        self.assertTrue(out["repair_deltas"][0] > 0)

    def test_repair_limit_blocks(self):
        def review(answer):
            return "复核未通过：任务未完成。"

        def repair(answer, review_text):
            return answer + " 补充。"

        out = review_and_repair("任务", "原答案", review, repair, max_repairs=2)
        self.assertFalse(out["ok"])
        self.assertEqual(out["review_repairs"], 2)

    def test_orchestrator_records_review(self):
        calls = {"review": 0}

        def review(answer):
            calls["review"] += 1
            return "复核未通过：答案不完整。" if calls["review"] == 1 else "复核通过：任务已完成。"

        def repair(answer, review_text):
            return answer + "\n补充。"

        rep = Orchestrator().run("测试主链复核", review_fn=review, repair_fn=repair)
        self.assertTrue(rep.review.get("ok"))
        self.assertEqual(rep.review.get("review_repairs"), 1)
        self.assertIn("补充", rep.markdown)
        sm = LayerScheduler("测试")
        sm.note_review(rep.review)
        self.assertTrue(sm.snapshot().get("review", {}).get("ok"))


if __name__ == "__main__":
    unittest.main()
