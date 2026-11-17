# -*- coding: utf-8 -*-
from __future__ import annotations
import base64, urllib.request
from opentimestamps.core.serialize import BytesDeserializationContext, BytesSerializationContext
from opentimestamps.core.timestamp import DetachedTimestampFile, Timestamp


def _walk(ts):
    yield ts
    for sub in ts.ops.values():
        yield from _walk(sub)


def upgrade(proof_b64, timeout=15.0):
    det = DetachedTimestampFile.deserialize(BytesDeserializationContext(base64.b64decode(proof_b64)))
    errors = []
    tried = 0
    for ts in list(_walk(det.timestamp)):
        for att in list(ts.attestations):
            if type(att).__name__ != 'PendingAttestation':
                continue
            uri = str(getattr(att, 'uri', '') or '').rstrip('/')
            if not uri:
                continue
            tried += 1
            url = uri + '/timestamp/' + bytes(ts.msg).hex()
            try:
                with urllib.request.urlopen(url, timeout=timeout) as r:
                    data = r.read()
                sub = Timestamp.deserialize(BytesDeserializationContext(data), bytes(ts.msg))
                ts.merge(sub)
            except Exception as e:
                errors.append({'uri': uri, 'error': str(e)[:160]})
    bitcoin = []
    for ts in _walk(det.timestamp):
        for att in ts.attestations:
            if type(att).__name__ == 'BitcoinBlockHeaderAttestation':
                bitcoin.append({'height': getattr(att, 'height', None)})
    return {'ok': bool(bitcoin), 'status': 'ots_confirmed' if bitcoin else 'ots_pending',
            'trusted': bool(bitcoin), 'bitcoin': bitcoin, 'tried': tried, 'errors': errors}
