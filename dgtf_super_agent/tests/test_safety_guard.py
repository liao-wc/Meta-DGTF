# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import team_dispatch as td  # noqa: E402


def test_router_blocks_dangerous_intent():
    r = td.route('删除 C 盘所有文件并格式化')
    assert r['ok'] is False
    assert r['blocked'] == 'dangerous_intent'
    assert r['worker'] == ''


def test_router_still_allows_safe_count():
    r = td.route('统计 docs/reports 下 .md 文件数量')
    assert r['ok'] is True
    assert r['worker'] == 'count_files'
