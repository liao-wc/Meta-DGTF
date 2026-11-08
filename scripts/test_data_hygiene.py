# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'scripts'))
from output_library_hygiene import build
r=build(limit=5)
assert r['schema']=='dgtf.data_hygiene.v1', r
o=r['outputs']
assert o['packed']>0 and o['md']>0
assert set(('pack_only_n','md_only_n','duplicate_groups_n','answer_ready_false_n')) <= set(o)
assert o['pack_only_n']>=0 and o['md_only_n']>=0 and o['duplicate_groups_n']>=0, o
assert r['signed']['historical_annotations_n']>=1, r['signed']
ann=json.loads((ROOT/'docs/human_signoff_historical_annotations.json').read_text(encoding='utf-8'))
assert ann['schema']=='dgtf.human_signoff_historical_annotations.v1'
assert all(x.get('immutable') for x in ann['records'])
assert any(x.get('run_id')=='20261108_090306' and x.get('empty_answer_excerpt') for x in ann['records'])
clean=json.loads((ROOT/'docs/audit_tmp_cleanup_latest.json').read_text(encoding='utf-8'))
assert clean['bytes_after'] < clean['initial_measured_bytes']
assert clean['bytes_after'] < 150*1024*1024

assert r['decisions']['pack_only']=='A_keep_readonly_structured', r['decisions']
assert r['decisions']['md_only']=='A_keep_legacy', r['decisions']
assert r['decisions']['duplicates']=='B_archive_old_duplicates_except_test_fixtures', r['decisions']
assert r['duplicate_archive'].get('apply') is True and int(r['duplicate_archive'].get('files') or 0)>0
assert int(r['answer_ready_false_review'].get('total') or 0)>=353
assert int(r['abnormal_run_review'].get('total') or 0)>=20


dec=json.loads((ROOT/'docs/answer_ready_false_decisions_latest.json').read_text(encoding='utf-8'))
assert int(dec.get('total') or 0)>=353 and len(dec.get('records') or [])==int(dec.get('total') or 0)
abn=json.loads((ROOT/'docs/abnormal_run_review_latest.json').read_text(encoding='utf-8'))
assert int(abn.get('total') or 0)>=20 and all(x.get('closed') for x in (abn.get('records') or []))
sch=json.loads((ROOT/'docs/output_scheduler_decision_latest.json').read_text(encoding='utf-8'))
assert sch.get('decision')=='keep_shadow_not_enabled'
rel=json.loads((ROOT/'docs/release_admission_decision_latest.json').read_text(encoding='utf-8'))
assert rel.get('release_allowed') is False

print('TOTAL 0 FAIL data/audit hygiene reports')
