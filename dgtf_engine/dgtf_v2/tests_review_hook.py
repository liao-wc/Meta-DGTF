# -*- coding: utf-8 -*-
import os, unittest
from dgtf_v2.review_hook import ENV, mainchain_review_enabled, maybe_review


class ReviewHookTests(unittest.TestCase):
    def tearDown(self):
        os.environ.pop(ENV, None)

    def test_disabled_by_default(self):
        os.environ.pop(ENV, None)
        self.assertFalse(mainchain_review_enabled())
        out = maybe_review("q", "a", lambda x: "复核未通过")
        self.assertFalse(out["enabled"])
        self.assertEqual(out["reason"], "disabled")

    def test_enabled_without_reviewer(self):
        os.environ[ENV] = "1"
        out = maybe_review("q", "a")
        self.assertTrue(out["enabled"])
        self.assertEqual(out["reason"], "no_review_fn")

    def test_enabled_reviews(self):
        os.environ[ENV] = "on"
        n = {"i": 0}
        def review(a):
            n["i"] += 1
            return "复核未通过：不完整。" if n["i"] == 1 else "复核通过：任务已完成。"
        out = maybe_review("q", "a", review, lambda a, r: a + " 补充。")
        self.assertTrue(out["ok"])
        self.assertEqual(out["review_repairs"], 1)
        self.assertEqual(out["reason"], "reviewed")


if __name__ == "__main__":
    unittest.main()
