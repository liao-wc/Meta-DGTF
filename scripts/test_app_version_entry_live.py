# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/app_version_entry_live_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('app_version')=='2.3.13', d
assert d.get('latest')=='2.3.13', d
assert d.get('available') is False, d
assert d.get('backend_changed') is False, d
assert d.get('frontend_changed') is False, d
assert d.get('cache_tag')=='2.3.13-version-entry', d
assert d.get('has_busy_guard') is True, d
assert d.get('button_hidden_default') is True, d
assert d.get('has_hide_logic') is True, d
assert d.get('has_fresh_dashboard') is True, d
assert d.get('has_sync_live_readout') is True, d
assert d.get('has_dashboard_timeout') is True, d
assert d.get('has_live_placeholder') is True, d
assert d.get('has_button_hold') is True, d
assert d.get('footer_button_absolute') is True, d
assert d.get('button_small') is True, d
assert d.get('hint_hidden') is True, d
assert d.get('has_hover_title') is True, d
assert d.get('has_sidebar_button') is True, d
assert d.get('has_version_check') is True, d
assert d.get('has_enter_handler') is True, d
print('TOTAL 0 FAIL live App version entry')
