# -*- coding: utf-8 -*-
import time
import unittest

from dgtf_engine.sa.cache import AnswerCache


class TestAnswerCache(unittest.TestCase):
    def test_hit_miss_and_deepcopy(self):
        c = AnswerCache(ttl_s=60, max_items=4)
        k = c.key("remote", "deepseek-flash", "  你好  世界  ", 1024, "fp")
        self.assertIsNone(c.get(k))
        c.put(k, {"answer": "a"})
        got = c.get(k)
        self.assertEqual(got, {"answer": "a"})
        got["answer"] = "mutated"
        self.assertEqual(c.get(k), {"answer": "a"})
        self.assertEqual(c.stats["hit"], 2)
        self.assertEqual(c.stats["miss"], 1)

    def test_ttl_expiry(self):
        c = AnswerCache(ttl_s=0.01, max_items=4)
        k = "k"
        c.put(k, "v")
        time.sleep(0.03)
        self.assertIsNone(c.get(k))

    def test_eviction_and_clear(self):
        c = AnswerCache(ttl_s=60, max_items=2)
        for i in range(5):
            c.put("k%d" % i, i)
        self.assertLessEqual(c.snapshot()["size"], 2)
        c.clear()
        self.assertEqual(c.snapshot()["size"], 0)

    def test_key_normalizes_whitespace(self):
        a = AnswerCache.key("p", "m", "a   b", 1, "f")
        b = AnswerCache.key("p", "m", " a b ", 1, "f")
        self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
