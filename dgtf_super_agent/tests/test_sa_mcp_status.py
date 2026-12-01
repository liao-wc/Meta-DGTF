# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src import sa_mcp_server as s  # noqa: E402


def test_status_dynamic_version():
    r = s._status()
    assert r['ok'] is True
    assert r.get('version')
    assert r.get('app') == 'Meta-DGTF ' + r['version']
    assert isinstance(r.get('pending_actions'), int)
