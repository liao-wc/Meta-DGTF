# -*- coding: utf-8 -*-
"""公网 RFC3161 时间戳判据。

修点（2026-12-12）：把「网络不可达」从判红改成 SKIP，其余失败仍判红。

原逻辑：anchor() 内部把公网 TSA 失败静默降级成 LAN 自签（有留痕），
脚本拿到 lan_verified 后直接 raise SystemExit ⇒ 原作者写的
「SKIP (network/TSA unavailable)」分支**从来走不到**——异常被 anchor 吞了。
这正是「零触发」里最难发现的一种：条件写了，通道断了。

现在：
  · fallback_reason 含 tsa_network_unreachable / ConnectTimeout ⇒ SKIP（rc=0）
  · 缺证书、验签失败、链不受信 ⇒ 仍判红（rc=1）
"""
import json
import sys
from pathlib import Path

ROOT = Path('.').resolve()
sys.path.insert(0, str(ROOT / 'dgtf_engine'))
from dgtf_v2.timestamp_anchor import anchor, verify  # noqa: E402

NET_MARKS = ('tsa_network_unreachable', 'ConnectTimeout', 'timed out',
             'Unable to send the request')


def _is_network_down(a):
    reason = str(a.get('fallback_reason') or '') + ' ' + str(a.get('error') or '')
    return any(m in reason for m in NET_MARKS)


try:
    a = anchor('dgtf-public-rfc3161-check', provider='rfc3161',
               tsa_url='https://freetsa.org/tsr')
    v = verify('dgtf-public-rfc3161-check', a)
    ok = (a.get('status') == 'rfc3161_verified' and a.get('trusted')
          and v.get('ok') and v.get('chain_ok'))
    if not ok:
        if _is_network_down(a):
            print('SKIP public RFC3161 (network unreachable): %s'
                  % str(a.get('fallback_reason') or '')[:160])
            raise SystemExit(0)
        raise SystemExit('rfc3161 verify failed: %r %r' % (a, v))
    out = {'ok': True, 'provider': a.get('provider'),
           'tsa_url': a.get('tsa_url'), 'timestamp_utc': a.get('timestamp_utc'),
           'chain_ok': a.get('chain_ok'),
           'tsa_cert_sha256': a.get('tsa_cert_sha256'),
           'token_len': len(a.get('token') or '')}
    (ROOT / 'docs/rfc3161_latest.json').write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
    print('TOTAL 0 FAIL public RFC3161: token+signature+imprint+chain verified')
except SystemExit:
    raise
except Exception as e:
    print('SKIP public RFC3161 (network/TSA unavailable): %s: %s'
          % (type(e).__name__, e))
