# -*- coding: utf-8 -*-
"""DGTF 数据备份/恢复：zip + manifest + 可选 AES-GCM 口令加密。"""
from __future__ import annotations
import base64, hashlib, json, os, secrets, zipfile
from datetime import datetime, timezone
from pathlib import Path

MAGIC = b'DGTFBAK1'


def _now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def default_files(root):
    root = Path(root)
    pats = ['docs/human_signoff_ledger.json', 'docs/human_signoff_signed/*.json',
            'docs/human_signoff_pending/*.json', 'docs/signoff_signature_annotations.json',
            'docs/tsa_config.json', 'dgtf_memory/human_signoff_keys/*.json',
            'dgtf_memory/human_signoff_key.json', 'dgtf_memory/tsa_lan_ed25519.pem',
            'dgtf_memory/tsa_lan.token', 'dgtf_memory/tsa_certs/*',
            'dgtf_memory/timestamp_mock.key']
    out = []
    for pat in pats:
        out.extend(sorted(p for p in root.glob(pat) if p.is_file()))
    return out


def create_backup(root='.', out_dir='backups', password='', files=None):
    root = Path(root).resolve(); out = Path(out_dir)
    if not out.is_absolute(): out = root / out
    out.mkdir(parents=True, exist_ok=True)
    fs = files if files is not None else default_files(root)
    manifest = {'schema': 'dgtf.backup.v1', 'created_at': _now(), 'files': {}}
    raw = {}
    for p in fs:
        p = Path(p)
        rel = str(p.resolve().relative_to(root)).replace('\\', '/')
        b = p.read_bytes(); raw[rel] = b
        manifest['files'][rel] = {'sha256': _sha(b), 'size': len(b)}
    manifest_b = json.dumps(manifest, ensure_ascii=False, indent=2).encode('utf-8')
    import io
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('MANIFEST.json', manifest_b)
        for rel, b in raw.items():
            z.writestr('payload/' + rel, b)
    data = bio.getvalue()
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    if password:
        salt = secrets.token_bytes(16); nonce = secrets.token_bytes(12)
        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        k = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=240000).derive(str(password).encode())
        ct = AESGCM(k).encrypt(nonce, data, MAGIC)
        blob = MAGIC + salt + nonce + ct
        path = out / ('dgtf_backup_%s.dgtfbak' % ts)
    else:
        blob = data
        path = out / ('dgtf_backup_%s.zip' % ts)
    path.write_bytes(blob)
    return {'ok': True, 'path': str(path), 'files': len(raw),
            'encrypted': bool(password), 'manifest_sha256': _sha(manifest_b)}


def _load_blob(path, password=''):
    b = Path(path).read_bytes()
    if not b.startswith(MAGIC): return b
    if not password: raise ValueError('password_required')
    salt, nonce, ct = b[8:24], b[24:36], b[36:]
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    k = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=240000).derive(str(password).encode())
    try: return AESGCM(k).decrypt(nonce, ct, MAGIC)
    except Exception: raise ValueError('bad_password')


def verify_backup(path, password=''):
    import io
    data = _load_blob(path, password)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        manifest = json.loads(z.read('MANIFEST.json').decode('utf-8'))
        bad = []
        for rel, meta in (manifest.get('files') or {}).items():
            try: b = z.read('payload/' + rel)
            except KeyError: bad.append(rel); continue
            if _sha(b) != meta.get('sha256'): bad.append(rel)
    return {'ok': not bad, 'schema': manifest.get('schema'), 'files': len(manifest.get('files') or {}), 'bad': bad}


def restore_backup(path, root='.', password='', force=False, dry_run=False):
    import io
    root = Path(root).resolve(); data = _load_blob(path, password)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        manifest = json.loads(z.read('MANIFEST.json').decode('utf-8'))
        restored = []; refused = []
        for rel, meta in (manifest.get('files') or {}).items():
            rel = rel.replace('\\', '/')
            if rel.startswith('/') or '..' in rel.split('/'): refused.append(rel); continue
            b = z.read('payload/' + rel)
            if _sha(b) != meta.get('sha256'): refused.append(rel); continue
            dest = root / rel
            if dest.exists() and not force: refused.append(rel); continue
            if not dry_run:
                dest.parent.mkdir(parents=True, exist_ok=True); dest.write_bytes(b)
            restored.append(rel)
    return {'ok': not refused, 'restored': restored, 'refused': refused, 'dry_run': dry_run}
