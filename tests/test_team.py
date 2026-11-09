# -*- coding: utf-8 -*-
import tempfile
import unittest
from pathlib import Path

from meta_dgtf_agent.runtime import DryRunExecutor
from meta_dgtf_agent.service import AgentService
from meta_dgtf_agent.team import AgentTeam


class TestTeam(unittest.TestCase):
    def test_parallel_agents(self):
        root = Path(tempfile.mkdtemp())
        agents = [
            ("a", AgentService(DryRunExecutor(), state_dir=root / "a")),
            ("b", AgentService(DryRunExecutor(), state_dir=root / "b")),
        ]
        out = AgentTeam(agents, max_workers=2).run("团队并行测试")
        self.assertEqual(out["schema"], "meta_dgtf_agent.team.v1")
        self.assertEqual(out["n"], 2)
        self.assertEqual(out["done"], 2)
        self.assertEqual(out["failed"], 0)
        for name in ("a", "b"):
            self.assertEqual(out["agents"][name]["report"]["status"], "done")


if __name__ == "__main__":
    unittest.main()
