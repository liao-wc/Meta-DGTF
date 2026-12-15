# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
cold=json.loads((ROOT/'docs/cold_start_tsa_latest.json').read_text(encoding='utf-8-sig'))
assert cold.get('ok') and cold.get('cold_start_app_8899') and cold.get('tsa_autostart') and cold.get('tsa_health')
key=json.loads((ROOT/'docs/key_backup_restore_latest.json').read_text(encoding='utf-8-sig'))
assert key.get('ok') and key['actual_key']['sha256']==key['actual_key']['restored_sha256']
assert key['actual_key']['ledger_signature_verified'] is True
assert key['drill']['signed_before_backup'] and key['drill']['signed_after_restore']
pkg=json.loads((ROOT/'docs/private_package_latest.json').read_text(encoding='utf-8-sig'))
assert pkg.get('ok') and pkg.get('public') is False and pkg.get('bytes',0)>70_000_000
assert (ROOT/pkg['path']).is_file()
multi=json.loads((ROOT/'docs/multi_reviewer_samples_latest.json').read_text(encoding='utf-8-sig'))
assert multi.get('ok') and set(multi.get('reviewers') or [])=={'reviewerA','reviewerB'}
assert set(multi.get('labels') or [])=={'solved','partial','unsolved'}
assert multi.get('signed_count')==3
api=json.loads((ROOT/'docs/backup_api_latest.json').read_text(encoding='utf-8-sig'))
assert api.get('ok') is True and api['verify']['verify']['ok'] is True
assert '备份与恢复' in (ROOT/'dgtf_app/static/index.html').read_text(encoding='utf-8')
ui=json.loads((ROOT/'docs/backup_restore_ui_latest.json').read_text(encoding='utf-8-sig'))
assert ui.get('ok') and ui.get('has_list')
assert (ROOT/'docs/backup_restore_ui.png').is_file()
readme=(ROOT/'README.md').read_text(encoding='utf-8')
# 2026-12-16：README 现文案为「不再发布 App Release」「无公开 GitHub Pages」，
# 判据按其语义更新（仍需明确声明不再公开发布，且不得出现 github.io）。
_public_closed = ('不再公开' in readme or '不再发布 App Release' in readme
                  or '无公开 GitHub Pages' in readme)
assert _public_closed and 'github.io' not in readme
assert (ROOT/'docs/HISTORICAL_DOCS.md').is_file()
print('TOTAL 0 FAIL P1/P2: cold TSA, key backup/restore, private pkg, multi-sign, backup UI, docs cleanup')
