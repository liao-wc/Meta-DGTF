# -*- coding: utf-8 -*-
"""EML 追加快路径 / 状态缓存回归测试（性能优化不得改变数据语义）。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from dgtf_engine.sa.arch import state_io  # noqa: E402
from dgtf_super_agent.src.dgtf_v2_port.memory import MemoryLake  # noqa: E402


def _spec(i=0):
    return {"run_id": "r%d" % i, "plane": "episodic", "layer": "meta",
            "kind": "run_outcome", "key": "sa:run:r%d" % i,
            "payload": {"x": i}, "confidence": 0.5,
            "provenance": ["test"]}


def test_append_direct_continues_ids_and_roundtrips(tmp_path):
    p = tmp_path / "memory.jsonl"
    assert MemoryLake.append_direct(p, [_spec(0), _spec(1)]) == 2
    rows = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()]
    assert [r["id"] for r in rows] == ["evt-000001", "evt-000002"]
    assert MemoryLake.tail_state(p)[0] == 2
    lake = MemoryLake(p)                      # 整湖回放仍能解析快写行
    assert len(lake.events) == 2
    assert lake._seq == 2
    # 再追加：id 必须从尾部续号，不重号
    assert MemoryLake.append_direct(p, [_spec(2)]) == 1
    rows = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()]
    assert [r["id"] for r in rows] == ["evt-000001", "evt-000002", "evt-000003"]
    assert MemoryLake.tail_state(p)[0] == 3


def test_append_direct_handles_missing_and_empty(tmp_path):
    p = tmp_path / "empty.jsonl"
    assert MemoryLake.append_direct(p, []) == 0
    assert not p.exists()
    assert MemoryLake.tail_state(p) == (0, 0.0)


def test_state_cache_invalidates_on_external_write(tmp_path):
    p = tmp_path / "q.json"
    p.write_text('{"a": 1}', encoding="utf-8")
    assert state_io.read_json(p) == {"a": 1}
    assert state_io.read_json(p) == {"a": 1}   # 命中缓存
    p.write_text('{"a": 2}', encoding="utf-8")  # 外部写入：stat 变化必须失效
    assert state_io.read_json(p) == {"a": 2}
    state_io.store_json(p, {"a": 3})            # 我方写入：写后立即可读
    assert state_io.read_json(p) == {"a": 3}
    # 返回值是可安全修改的副本，不会污染缓存
    got = state_io.read_json(p)
    got["a"] = 99
    assert state_io.read_json(p) == {"a": 3}


def test_state_line_count_and_note_append(tmp_path):
    p = tmp_path / "episodes.jsonl"
    p.write_text("a\nb\nc\n", encoding="utf-8")
    assert state_io.line_count(p) == 3
    with p.open("a", encoding="utf-8") as f:
        f.write("d\n")
    assert state_io.note_append(p, 1) == 4
    assert state_io.line_count(p) == 4
