# -*- coding: utf-8 -*-
"""Closed-loop ownership for browser test tabs.

Rules:
- Only tabs created by this guard are tracked and closed.
- Never close/claim user tabs; never enumerate+close by title.
- ``close_all`` verifies owned tabs are gone and writes a receipt.
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RECEIPT_DIR = ROOT / 'dgtf_memory' / 'test_tabs'


class TestTabGuard:
    """Create temporary test tabs and close only those owned by this guard."""

    def __init__(self, backend, browser_id: int = 1, label: str = 'sa-ui-test'):
        self.backend = backend
        self.browser_id = int(browser_id or 1)
        self.label = str(label or 'sa-ui-test')
        self.session_id = 'tabtest-' + uuid.uuid4().hex[:10]
        self.owned = []
        self.closed_ids = []
        self.receipts = []

    def open(self, url: str) -> int:
        r = self.backend.tabs_new({'browser_id': self.browser_id,
                                   'url': str(url),
                                   'marker': self.session_id})
        tid = int((r or {}).get('tab_id') or 0)
        if not tid:
            raise RuntimeError('test_tab_open_failed: %s' % str(r)[:200])
        self.owned.append(tid)
        return tid

    def close_owned(self, tab_id: int) -> dict:
        tid = int(tab_id or 0)
        if tid not in self.owned:
            return {'ok': False, 'tab_id': tid,
                    'error': 'not_owned_by_this_guard'}
        try:
            r = self.backend.tabs_close({'browser_id': self.browser_id,
                                          'tab_id': tid})
            self.owned.remove(tid)
            self.closed_ids.append(tid)
            return {'ok': True, 'tab_id': tid, 'raw': r}
        except Exception as exc:  # noqa: BLE001
            return {'ok': False, 'tab_id': tid,
                    'error': '%s: %s' % (type(exc).__name__, str(exc)[:200])}

    def close_all(self) -> dict:
        closed_now = []
        errors = []
        for tid in list(self.owned):
            r = self.close_owned(tid)
            if r.get('ok'):
                closed_now.append(tid)
            else:
                errors.append(r)
        remaining = list(self.owned)
        closed = list(self.closed_ids)
        receipt = {
            'schema': 'dgtf.test_tab_guard.v1',
            'session_id': self.session_id,
            'label': self.label,
            'browser_id': self.browser_id,
            'closed': closed,
            'closed_now': closed_now,
            'remaining': remaining,
            'errors': errors,
            'ok': not remaining and not errors,
            'finished_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
        }
        RECEIPT_DIR.mkdir(parents=True, exist_ok=True)
        p = RECEIPT_DIR / (self.session_id + '.json')
        p.write_text(json.dumps(receipt, ensure_ascii=False, indent=1),
                     encoding='utf-8')
        self.receipts.append(receipt)
        return receipt

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close_all()
        return False


__all__ = ['TestTabGuard', 'RECEIPT_DIR']