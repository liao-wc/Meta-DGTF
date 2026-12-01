# -*- coding: utf-8 -*-
"""DSH restart gate verifier: after approval, verify new DSH process and sa_* MCP."""
from __future__ import annotations
import json, os, ssl, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MEM = ROOT / 'dgtf_memory'
APPROVAL = MEM / 'dsh_mcp_restart_approval.json'
VERIFIED = MEM / 'dsh_mcp_restart_verified.json'
TOOL_PROOF = MEM / 'dsh_sa_tool_proof.json'


def _app(status: str, detail: str, extra=None) -> dict:
    return {'ok': status == 'verified', 'status': status, 'detail': detail,
            'at': time.strftime('%Y-%m-%dT%H:%M:%S'), **(extra or {})}


def main() -> int:
    if not APPROVAL.is_file():
        print(json.dumps(_app('no_approval', 'approval marker missing'), ensure_ascii=False))
        return 2
    try:
        ap = json.loads(APPROVAL.read_text(encoding='utf-8'))
    except Exception as exc:  # noqa: BLE001
        print(json.dumps(_app('bad_approval', str(exc)), ensure_ascii=False))
        return 2
    approved_at = float(ap.get('approved_at') or 0)
    try:
        import psutil
        starts = []
        for _p in psutil.process_iter(['name', 'create_time', 'cmdline']):
            try:
                _n = str(_p.info.get('name') or '').lower()
                _cl = ' '.join(_p.info.get('cmdline') or [])
                if _n != 'deepseek harness.exe':
                    continue
                if 'dsh-desktop-host' not in _cl:
                    continue
                starts.append(_p.info.get('create_time') or 0)
            except Exception:  # noqa: BLE001
                continue
    except Exception:  # noqa: BLE001
        starts = []
    newest = max(starts) if starts else 0
    if not newest:
        print(json.dumps(_app('dsh_not_running', 'restart DSH to load MCP'), ensure_ascii=False))
        return 3
    dsh_cfg = Path(os.environ.get('USERPROFILE', '')) / '.dsh' / 'profiles' / 'desktop' / 'cordis.patch.yml'
    try:
        _cfg_txt = dsh_cfg.read_text(encoding='utf-8', errors='replace')
    except Exception as exc:  # noqa: BLE001
        print(json.dumps(_app('config_unreadable', str(exc)[:200]), ensure_ascii=False))
        return 6
    if 'mcp-sa' not in _cfg_txt:
        print(json.dumps(_app('config_missing_mcp_sa', str(dsh_cfg)), ensure_ascii=False))
        return 6
    if newest < approved_at:
        print(json.dumps(_app('pending_restart', 'DSH process predates approval',
                             {'dsh_started_at': newest, 'approved_at': approved_at}),
                         ensure_ascii=False))
        return 4
    proof = {}
    try:
        if TOOL_PROOF.is_file():
            proof = json.loads(TOOL_PROOF.read_text(encoding='utf-8'))
    except Exception:  # noqa: BLE001
        proof = {}
    if not (proof.get('ok') is True and 'sa_status' in str(proof.get('tool') or '')):
        out = _app('config_verified_tool_unproven',
                   'DSH process/config verified; direct sa_status tool proof missing',
                   {'dsh_started_at': newest, 'approved_at': approved_at,
                    'verified_at_iso': time.strftime('%Y-%m-%dT%H:%M:%S'),
                    'ok': False})
        VERIFIED.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
        print(json.dumps(out, ensure_ascii=False))
        return 4
    token = (MEM / '.access_token').read_text(encoding='utf-8').strip()
    ctx = ssl._create_unverified_context()
    body = json.dumps({'tool': 'sa_status', 'args': {}}).encode('utf-8')
    req = urllib.request.Request('https://127.0.0.1:8765/api/self/sa_mcp?t=' + token,
                                 data=body, headers={'Content-Type': 'application/json'}, method='POST')
    try:
        with urllib.request.urlopen(req, context=ctx, timeout=60) as r:
            res = json.loads(r.read().decode('utf-8', 'replace'))
    except Exception as exc:  # noqa: BLE001
        print(json.dumps(_app('mcp_check_failed', str(exc)[:300]), ensure_ascii=False))
        return 5
    if not res.get('ok'):
        print(json.dumps(_app('mcp_check_failed', str(res)[:400]), ensure_ascii=False))
        return 5
    out = _app('verified', 'new DSH process + sa_status ok',
               {'dsh_started_at': newest, 'approved_at': approved_at,
                'verified_at_iso': time.strftime('%Y-%m-%dT%H:%M:%S'),
                'direct_tool_proof': True})
    VERIFIED.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())