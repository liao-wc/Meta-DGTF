# -*- coding: utf-8 -*-
"""成本分账：按 run_id 归集真实跑成本，并把余额变化拆成「已归集 / 未归集」。

背景（2026-12-14 巡检）：API key 被巡检真跑与 SA 自主循环共用，单次跑记账为 0 时
无法判断余额下滑是谁造成的。本脚本提供两条腿：
  1) --snapshot：记录当前账户余额（带时间戳）到 dgtf_memory/cost_balance_snapshots.jsonl；
  2) --report  ：把 ledger.jsonl（每次 settle 落一条，含 run_id）按窗口汇总，
                用余额差值减去已归集成本，得到「未归集（后台/共享用量）」。

用法：
  python scripts/cost_attribution.py --snapshot
  python scripts/cost_attribution.py --report
  python scripts/cost_attribution.py --report --since 2026-12-14T00:00:00
"""
from __future__ import annotations

import argparse
import json
import ssl
import sys
import time
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TZ8 = timezone(timedelta(hours=8))
LEDGER = ROOT / 'docs' / 'cost_settlements' / 'ledger.jsonl'
SNAPS = ROOT / 'dgtf_memory' / 'cost_balance_snapshots.jsonl'
TOKEN = ROOT / 'dgtf_memory' / '.access_token'


def _iso(ts=None):
    return datetime.fromtimestamp(ts or time.time(), tz=TZ8).isoformat(timespec='seconds')


def _balance():
    try:
        tok = TOKEN.read_text(encoding='utf-8').strip()
        ctx = ssl.create_default_context(); ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        req = urllib.request.Request(
            'https://127.0.0.1:8765/api/health?t=' + tok,
            headers={'X-DGTF-Token': tok})
        with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
            d = json.loads(r.read().decode('utf-8', 'replace'))
        bg = d.get('balance_guard') or {}
        return float(bg.get('amount_cny') or 0.0), str(bg.get('low'))
    except Exception as exc:  # noqa: BLE001
        return None, str(exc)[:120]


def do_snapshot() -> int:
    amt, err = _balance()
    if amt is None:
        print(json.dumps({'ok': False, 'error': err}, ensure_ascii=False))
        return 1
    rec = {'ts': time.time(), 'ts_iso': _iso(), 'balance_cny': amt}
    SNAPS.parent.mkdir(parents=True, exist_ok=True)
    with SNAPS.open('a', encoding='utf-8') as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + chr(10))
    print(json.dumps({'ok': True, 'snapshot': rec}, ensure_ascii=False))
    return 0


def _read_jsonl(p: Path):
    out = []
    if not p.is_file():
        return out
    for ln in p.read_text(encoding='utf-8', errors='replace').splitlines():
        try:
            out.append(json.loads(ln))
        except Exception:
            continue
    return out


def do_report(since: str) -> int:
    ledger = _read_jsonl(LEDGER)
    snaps = _read_jsonl(SNAPS)
    def _ts(x):
        try:
            return datetime.fromisoformat(str(x)).timestamp()
        except Exception:
            return 0.0
    cut = _ts(since) if since else 0.0
    runs = [r for r in ledger if _ts(r.get('window_start') or r.get('ts')) >= cut]
    by_run = {}
    for r in runs:
        k = str(r.get('run_id') or r.get('packed'))
        e = by_run.setdefault(k, {'run_id': k, 'cost_cny': 0.0, 'tokens_total': 0,
                                  'runs': 0, 'packed': r.get('packed')})
        e['cost_cny'] = round(e['cost_cny'] + float(r.get('cost_cny') or 0), 6)
        e['tokens_total'] += int(r.get('tokens_total') or 0)
        e['runs'] += 1
    settled = round(sum(e['cost_cny'] for e in by_run.values()), 6)
    snaps = [s for s in snaps if _ts(s.get('ts_iso')) >= cut]
    delta = None
    if len(snaps) >= 2:
        snaps.sort(key=lambda s: _ts(s.get('ts_iso')))
        delta = round(float(snaps[0]['balance_cny']) - float(snaps[-1]['balance_cny']), 6)
    out = {'ok': True, 'since': since or 'all',
           'snapshots': len(snaps),
           'balance_delta_cny': delta,
           'settled_cny': settled,
           'unattributed_cny': (round(delta - settled, 6) if delta is not None else None),
           'runs': sorted(by_run.values(), key=lambda e: e['cost_cny'], reverse=True),
           'note': 'unattributed = 余额窗口差值 - 已 settle 的 run_id 成本；主要来自共享 key 的 SA 后台调用'}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--snapshot', action='store_true')
    ap.add_argument('--report', action='store_true')
    ap.add_argument('--since', default='')
    a = ap.parse_args()
    if a.snapshot:
        return do_snapshot()
    if a.report:
        return do_report(a.since)
    ap.print_help()
    return 2


if __name__ == '__main__':
    sys.exit(main())