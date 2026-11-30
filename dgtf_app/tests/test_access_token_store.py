# -*- coding: utf-8 -*-
"""Stable token regression: restart must reuse token."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dgtf_app import access_token_store as ats  # noqa: E402


def test_reuses_existing_token(tmp_path):
    p = tmp_path / '.access_token'
    p.write_text('old-token_123\n', encoding='utf-8')
    got = ats.resolve_default_token(p, env_token='',
                                    generator=lambda: 'NEWGEN')
    assert got == 'old-token_123'
    assert p.read_text(encoding='utf-8').strip() == 'old-token_123'


def test_generates_when_missing(tmp_path):
    p = tmp_path / '.access_token'
    got = ats.resolve_default_token(p, generator=lambda: 'generated_42')
    assert got == 'generated_42'


def test_env_wins(tmp_path):
    p = tmp_path / '.access_token'
    p.write_text('file_token', encoding='utf-8')
    assert ats.resolve_default_token(p, env_token='env_token') == 'env_token'


def test_write_token_roundtrip(tmp_path):
    p = tmp_path / '.access_token'
    ats.write_token(p, 'abc_123')
    assert p.read_text(encoding='utf-8').strip() == 'abc_123'