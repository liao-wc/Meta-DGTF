# -*- coding: utf-8 -*-
"""Browser keypress wrapper: normalized params and no empty input."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import browser_mcp as bm  # noqa: E402


def test_page_keypress_normalizes(monkeypatch):
    calls = []

    def fake(tool, args):
        calls.append((tool, args))
        return {"ok": True, "result": {}}

    monkeypatch.setattr(bm, "_session_call", fake)
    monkeypatch.setattr(bm, "_tab", lambda x=None: 7)
    out = bm.page_keypress("Enter")
    assert out["ok"] and out["keys"] == ["Enter"]
    assert calls[-1][0] == "cua_keypress"
    assert calls[-1][1]["tab_id"] == 7


def test_page_keypress_empty():
    out = bm.page_keypress([])
    assert not out["ok"]
    assert out["result"] == "keys_required"
