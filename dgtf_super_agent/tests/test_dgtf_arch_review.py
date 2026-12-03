# -*- coding: utf-8 -*-
import unittest

from dgtf_engine.sa.arch import review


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


GOOD_QUALITY = {"score": 90, "checks": {"not_process": True}}
GOOD_CLOSURE = {"decision": 1, "actions": 1, "not_do": 1,
                "residual_risks": 1, "provenance": 1}


class TestQualityJudge(unittest.TestCase):
    def test_default_zero_behavior_diff(self):
        """不注入 judge：输出逐字段与旧版一致，且无 quality_judge 键。"""
        out = review.native_contract_review("完整答案", GOOD_QUALITY, GOOD_CLOSURE)
        self.assertFalse(out["negative"])
        self.assertNotIn("quality_judge", out)
        fn, source, note = review.resolve_quality_judge()
        self.assertIsNone(fn)
        self.assertEqual(source, "default")
        self.assertEqual(note, "")

    def test_resolve_callable_and_builtin(self):
        j = lambda a, q, c, ctx: {"negative": False}
        fn, src, note = review.resolve_quality_judge(j)
        self.assertIs(fn, j)
        self.assertEqual(src, "injected:callable")
        fn, src, _ = review.resolve_quality_judge("rule")
        self.assertTrue(callable(fn))
        self.assertEqual(src, "builtin:rule")
        _, src, note = review.resolve_quality_judge("not-registered")
        self.assertTrue(src.startswith("unresolved:"))
        self.assertTrue(note)

    def test_injected_judge_veto_is_recorded(self):
        """外部真值源判否 ⇒ 总 negative 取并集 + 来源留痕。"""
        def veto(a, q, c, ctx):
            return {"negative": True, "reason": "外部真值源认为不完整",
                    "score": 10}

        out = review.native_contract_review(
            "完整答案", GOOD_QUALITY, GOOD_CLOSURE, judge=veto)
        self.assertTrue(out["negative"])
        row = out["quality_judge"]
        self.assertEqual(row["source"], "injected:callable")
        self.assertEqual(row["schema"], "dgtf.quality_judge.v1")
        self.assertTrue(row["negative"])
        self.assertIn("外部真值源", out["reviews"][-1]["review"])

    def test_injected_judge_negative_union_with_builtin(self):
        """内置已判否时，外部判过也不能翻案（并集，不是覆盖）。"""
        allow = lambda a, q, c, ctx: {"negative": False, "reason": "ok"}
        out = review.native_contract_review("", GOOD_QUALITY, GOOD_CLOSURE,
                                            judge=allow)
        self.assertTrue(out["negative"])  # 内置规则仍判否
        self.assertFalse(out["quality_judge"]["negative"])

    def test_judge_exception_leaves_trace_and_downgrades(self):
        def boom(a, q, c, ctx):
            raise RuntimeError("judge-down")

        out = review.native_contract_review(
            "完整答案", GOOD_QUALITY, GOOD_CLOSURE, judge=boom)
        self.assertFalse(out["negative"])  # 降级规则源：本例规则通过
        self.assertIn("judge-down", out["quality_judge"]["error"])
        self.assertIn("降级规则源", out["quality_judge"]["reason"])

    def test_non_dict_verdict_leaves_trace(self):
        out = review.native_contract_review(
            "完整答案", GOOD_QUALITY, GOOD_CLOSURE, judge=lambda *a: "oops")
        self.assertIn("不是 dict", out["quality_judge"]["error"])

    def test_registry_injection(self):
        def strong(a, q, c, ctx):
            return {"negative": "强模型" in str(ctx.get("hint") or ""),
                    "reason": "registry judge"}

        out = review.native_contract_review(
            "完整答案", GOOD_QUALITY, GOOD_CLOSURE, judge="strong",
            registry={"strong": strong}, ctx={"hint": "强模型"})
        self.assertTrue(out["negative"])
        self.assertEqual(out["quality_judge"]["source"], "injected:strong")


if __name__ == "__main__":
    unittest.main()