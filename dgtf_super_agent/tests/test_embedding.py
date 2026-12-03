# -*- coding: utf-8 -*-
"""embedding 客户端测试：注入 fake，不依赖本地服务。"""
from __future__ import annotations

import unittest

from dgtf_engine.sa.arch import embedding


class TestEmbedding(unittest.TestCase):
    def tearDown(self):
        embedding._EMBED_FN = None

    def test_fake_vectors(self):
        embedding._EMBED_FN = lambda ts: [[float(i), 1.0] for i, _ in enumerate(ts)]
        out = embedding.embed_cached(["a", "b"])
        self.assertEqual(len(out), 2)
        self.assertEqual(out[0], [0.0, 1.0])

    def test_empty(self):
        self.assertEqual(embedding.embed_cached([]), [])

    def test_stats_shape(self):
        s = embedding.stats()
        self.assertIn("enabled", s)
        self.assertIn("dim", s)
