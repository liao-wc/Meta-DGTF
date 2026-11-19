# -*- coding: utf-8 -*-
"""EML 归档/GC 测试。"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from dgtf_super_agent.src.dgtf_arch.eml_maintenance import gc_memory
from dgtf_super_agent.src.dgtf_v2_port.memory import MemoryLake


def _read_ids(path: Path) -> list[str]:
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            out.append(str(json.loads(line).get("id") or ""))
        except Exception:
            pass
    return out


class TestEMLGC(unittest.TestCase):
    def _lake(self, td: str):
        lake = MemoryLake(Path(td) / "memory.jsonl")
        old = lake.append(run_id="r-old", plane="episodic", layer="1",
                          kind="step", key="old", payload={"x": 1})
        lake.append(run_id="r-old2", plane="episodic", layer="1",
                    kind="step", key="old2", payload={"x": 2})
        lake.append(run_id="r-sem", plane="semantic", layer="1",
                    kind="belief", key="k", payload={"v": 1},
                    provenance=[old.id], support=[old.id])
        for i in range(4):
            lake.append(run_id="r-new", plane="episodic", layer="1",
                        kind="step", key="new-%d" % i, payload={"i": i})
        return lake

    def test_gc_keeps_semantic_and_provenance(self):
        with tempfile.TemporaryDirectory() as td:
            self._lake(td)
            p = Path(td) / "memory.jsonl"
            out = gc_memory(p, keep_days=0, keep_last=1,
                            keep_latest_per_key=False)
            self.assertFalse(out["dry_run"])
            ids = _read_ids(p)
            # semantic 事件永远保留；被 provenance 引用的 episodic 保留。
            self.assertIn("evt-000001", ids)
            self.assertIn("evt-000003", ids)
            self.assertTrue(Path(out["archive"]).is_file())
            lake = MemoryLake(p)
            self.assertTrue(lake.beliefs(include_defeated=True))

    def test_gc_dry_run_does_not_write(self):
        with tempfile.TemporaryDirectory() as td:
            self._lake(td)
            p = Path(td) / "memory.jsonl"
            before = p.read_bytes()
            out = gc_memory(p, keep_days=0, keep_last=1,
                            keep_latest_per_key=False, dry_run=True)
            self.assertTrue(out["dry_run"])
            self.assertEqual(p.read_bytes(), before)

    def test_gc_is_idempotent_for_archive(self):
        with tempfile.TemporaryDirectory() as td:
            self._lake(td)
            p = Path(td) / "memory.jsonl"
            a = gc_memory(p, keep_days=0, keep_last=1,
                          keep_latest_per_key=False)
            b = gc_memory(p, keep_days=0, keep_last=1,
                          keep_latest_per_key=False)
            self.assertEqual(b["archived"], 0)
            self.assertEqual(a["archive"], b["archive"])


class TestSemanticCompaction(unittest.TestCase):
    def test_keeps_latest_semantic_and_archives_old(self):
        with tempfile.TemporaryDirectory() as td:
            lake = MemoryLake(Path(td) / "memory.jsonl")
            e1 = lake.append(run_id="r", plane="semantic", layer="1",
                             kind="belief", key="k", payload={"v": 1})
            e2 = lake.append(run_id="r", plane="semantic", layer="1",
                             kind="revision", key="k", payload={"v": 2},
                             supersedes=e1.id)
            p = Path(td) / "memory.jsonl"
            out = gc_memory(p, keep_days=0, keep_last=10,
                            compact_semantic=True)
            lake2 = MemoryLake(p)
            beliefs = lake2.beliefs(include_defeated=True)
            archive = Path(out["archive"]).read_text(encoding="utf-8")
        self.assertTrue(out["semantic_archived"] >= 1)
        self.assertEqual(beliefs["k"].payload.get("v"), 2)
        self.assertIn(e1.id, archive)
        self.assertNotIn(e2.id, archive)


if __name__ == "__main__":
    unittest.main()
