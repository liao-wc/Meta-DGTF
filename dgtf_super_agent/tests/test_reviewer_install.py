# -*- coding: utf-8 -*-
import unittest
from dgtf_engine.sa.autonomy.review import Reviewer


class TestReviewerInstall(unittest.TestCase):
    def test_pip_install_verified(self):
        ev = [{"type": "shell", "ok": True, "returncode": 0,
               "command": "python -m pip install --user --quiet \"qrcode[pil]\"",
               "output": "Successfully installed qrcode-8.2"}]
        r = Reviewer(required=True).review(
            {"title": "安装QR工具链", "objective": "安装 qrcode 工具链"},
            {"evidence": ev}, {"ok": True, "evidence": ev}, use_model=False)
        self.assertTrue(r.get("ok"), r)
        self.assertIn("install_shell_evidence", r.get("reasons") or [])


if __name__ == "__main__":
    unittest.main()
