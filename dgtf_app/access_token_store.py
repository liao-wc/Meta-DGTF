# -*- coding: utf-8 -*-
"""Stable local App access token: reuse existing token, generate only if absent."""
from __future__ import annotations

import re
import secrets
from pathlib import Path

_CLEAN = re.compile(r'[^A-Za-z0-9_-]')


def _normalize(value: str) -> str:
    return _CLEAN.sub('', str(value or '').strip())


def resolve_default_token(token_path, env_token: str = '',
                          generator=None) -> str:
    """Env token wins; otherwise reuse persisted token; generate only if missing."""
    raw = _normalize(env_token)
    if len(raw) >= 6:
        return raw
    try:
        path = Path(token_path)
        if path.is_file():
            prev = _normalize(path.read_text(encoding='utf-8', errors='replace'))
            if len(prev) >= 6:
                return prev
    except Exception:  # noqa: BLE001
        pass
    gen = generator or (lambda: secrets.token_urlsafe(24))
    raw = _normalize(gen())
    if len(raw) < 6:
        raw = _normalize(secrets.token_urlsafe(24))
    return raw


def write_token(token_path, token: str) -> None:
    try:
        p = Path(token_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(_normalize(token) + chr(10), encoding='utf-8')
    except Exception:  # noqa: BLE001
        pass


__all__ = ['resolve_default_token', 'write_token']