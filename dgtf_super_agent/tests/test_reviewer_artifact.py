# -*- coding: utf-8 -*-
import unittest
from dgtf_engine.sa.autonomy.review import Reviewer


class TestReviewerArtifact(unittest.TestCase):
    def test_generated_artifact_verified(self):
        ev = [{"type": "shell", "ok": True, "returncode": 0,
               "command": "python -c \"plt.savefig('tmp/sa_chart.png')\"",
               "output": ""}]
        r = Reviewer(required=True).review(
            {"title": "生成SA图表", "objective": "生成真实图表"},
            {"evidence": ev}, {"ok": True, "evidence": ev}, use_model=False)
        self.assertTrue(r.get("ok"), r)
        self.assertIn("artifact_generated", r.get("reasons") or [])


if __name__ == "__main__":
    unittest.main()
