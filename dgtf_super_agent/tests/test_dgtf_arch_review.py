# -*- coding: utf-8 -*-
import unittest

from dgtf_super_agent.src.dgtf_arch import review


class TestReview(unittest.TestCase):
    def test_negative_markers(self):
        self.assertTrue(review.review_is_negative("复核未通过：答案截断"))
        self.assertFalse(review.review_is_negative("复核通过，未发现遗漏"))
        self.assertFalse(review.review_is_negative("未发现关键步骤遗漏"))

    def test_repair_loop(self):
        calls = []

        def rf(a):
            return "复核未通过" if "坏" in a else "复核通过"

        def repair(a, why):
            calls.append(why)
            return a.replace("坏", "好")

        out = review.review_and_repair("坏答案", rf, repair, max_repairs=2)
        self.assertEqual(out["answer"], "好答案")
        self.assertEqual(out["review_repairs"], 1)
        self.assertTrue(out["repair_deltas"])
        self.assertFalse(out["negative"])
        self.assertEqual(len(calls), 1)

    def test_repair_limit(self):
        def rf(a):
            return "复核未通过"

        def repair(a, why):
            return a + "x"

        out = review.review_and_repair("a", rf, repair, max_repairs=1)
        self.assertEqual(out["review_repairs"], 1)
        self.assertTrue(out["negative"])

    def test_empty_repair_not_counted(self):
        def rf(a):
            return "复核未通过"

        def repair(a, why):
            return a

        out = review.review_and_repair("a", rf, repair, max_repairs=2)
        self.assertEqual(out["review_repairs"], 0)
        self.assertEqual(out["answer"], "a")

    def test_review_exception_is_not_silent_success(self):
        def rf(a):
            raise RuntimeError("boom")

        out = review.review_and_repair("a", rf, None)
        self.assertEqual(out["review_repairs"], 0)
        self.assertTrue(out["reviews"][0].get("error"))


if __name__ == "__main__":
    unittest.main()