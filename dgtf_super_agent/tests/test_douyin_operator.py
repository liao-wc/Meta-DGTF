# -*- coding: utf-8 -*-
import unittest
from dgtf_engine.sa import douyin_operator as d


class TestDouyinOperator(unittest.TestCase):
    def test_metrics_parser(self):
        m = d._metrics("抖音号：56194174820\n用户688425845903\n关注 0\n粉丝 0\n获赞 0\n作品 0")
        self.assertEqual(m.get("douyin_id"), "56194174820")
        self.assertEqual(m.get("user"), "用户688425845903")
        for k in ("following", "fans", "likes", "works"):
            self.assertEqual(m.get(k), "0")

    def test_status_contract(self):
        s = d.status()
        self.assertTrue(s.get("ok"))
        self.assertIn("window", s)


if __name__ == "__main__":
    unittest.main()
