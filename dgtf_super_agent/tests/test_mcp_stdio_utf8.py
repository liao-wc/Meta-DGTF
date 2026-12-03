# -*- coding: utf-8 -*-
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _call():
    q = '本机总内存是多少 GB？'
    msgs = [
        {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
         'params': {'protocolVersion': '2024-11-05', 'capabilities': {},
                    'clientInfo': {'name': 'utf8-test', 'version': '1'}}},
        {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call',
         'params': {'name': 'sa_memory_search', 'arguments': {'query': q}}},
    ]
    payload = (chr(10).join(json.dumps(m, ensure_ascii=False) for m in msgs)
               + chr(10)).encode('utf-8')
    proc = subprocess.Popen(
        [sys.executable, '-m', 'dgtf_engine.sa.sa_mcp_server'],
        cwd=str(ROOT), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE)
    out, err = proc.communicate(payload, timeout=30)
    return q, out, err


def test_mcp_stdio_utf8_roundtrip():
    q, out, err = _call()
    text = out.decode('utf-8', 'replace')
    lines = [x for x in text.splitlines() if x.strip()]
    assert len(lines) >= 2, (text, err.decode('utf-8', 'replace')[:500])
    resp = json.loads(lines[1])
    assert resp.get('id') == 2
    content = resp['result']['content'][0]['text']
    body = json.loads(content)
    assert body.get('query') == q, body.get('query')
    assert '内存' in (body.get('tokens') or []), body.get('tokens')
    assert body.get('results')

def test_mcp_protocol_is_ascii_safe():
    q, out, err = _call()
    text = out.decode('utf-8', 'replace')
    assert text.isascii(), 'protocol should be ASCII-safe for any codepage'
    lines = [x for x in text.splitlines() if x.strip()]
    assert len(lines) >= 2
    assert json.loads(lines[1]).get('id') == 2
