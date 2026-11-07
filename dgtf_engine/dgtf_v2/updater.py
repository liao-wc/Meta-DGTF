# -*- coding: utf-8 -*-
"""2.4.1 自动安装/回滚：只替换代码目录，保留 docs 与 dgtf_memory。"""
from __future__ import annotations
import hashlib, json, shutil, tempfile, zipfile
from datetime import datetime, timezone
from pathlib import Path

CODE_DIRS = ('dgtf_app', 'dgtf_engine', 'scripts')
ROOT_FILES = ('requirements.txt',)
STATE_REL = 'dgtf_memory/install_state.json'


def _now():
    return datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_package(path):
    path = Path(path)
    if not path.is_file(): raise ValueError('package_missing')
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        bad = [n for n in names if n.startswith('/') or '..' in n.replace('\\', '/').split('/')]
        if bad: raise ValueError('unsafe_path')
        if 'VERSION' not in names: raise ValueError('missing_version')
        if 'dgtf_app/server.py' not in names: raise ValueError('missing_app')
        version = z.read('VERSION').decode('utf-8', 'replace').strip()
        return {'ok': True, 'version': version, 'sha256': _sha(path),
                'bytes': path.stat().st_size, 'files': len(names)}


def backup_current(root='.'):
    root = Path(root).resolve(); out = root / 'updates'; out.mkdir(parents=True, exist_ok=True)
    path = out / ('rollback_%s.zip' % _now())
    entries = {}
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for d in CODE_DIRS:
            src = root / d
            if not src.is_dir(): continue
            for p in src.rglob('*'):
                if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc':
                    rel = p.relative_to(root).as_posix(); z.write(p, rel); entries[rel] = _sha(p)
        for f in ROOT_FILES:
            p = root / f
            if p.is_file(): z.write(p, f); entries[f] = _sha(p)
        z.writestr('BACKUP_MANIFEST.json', json.dumps({'files': entries}, ensure_ascii=False))
    return {'path': str(path), 'sha256': _sha(path), 'entries': len(entries)}


def install_package(package, root='.', dry_run=False):
    root = Path(root).resolve(); info = verify_package(package)
    if dry_run: return {'ok': True, 'dry_run': True, **info}
    staging = root / 'updates' / ('staging_%s_%s' % (info['version'], _now()))
    if staging.exists(): shutil.rmtree(staging)
    staging.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(package) as z: z.extractall(staging)
    backup = backup_current(root)
    old = _current_version(root)
    for d in CODE_DIRS:
        src = staging / d; dst = root / d
        if src.is_dir():
            if dst.exists(): shutil.rmtree(dst)
            shutil.copytree(src, dst)
    for f in ROOT_FILES:
        if (staging / f).is_file(): shutil.copy2(staging / f, root / f)
    state = {'schema': 'dgtf.install_state.v1', 'previous_version': old,
             'installed_version': info['version'], 'backup': backup['path'],
             'installed_at': _now(), 'package_sha256': info['sha256']}
    sp = root / STATE_REL; sp.parent.mkdir(parents=True, exist_ok=True)
    sp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')
    shutil.rmtree(staging, ignore_errors=True)
    return {'ok': True, **info, 'installed_version': info['version'],
            'previous_version': old, 'backup': backup['path']}


def _current_version(root):
    try:
        import re
        s = (root / 'dgtf_app' / 'server.py').read_text(encoding='utf-8', errors='replace')
        m = re.search(r'APP_VERSION\s*=\s*"([^"]+)"', s)
        return m.group(1) if m else 'unknown'
    except Exception:
        return 'unknown'


def rollback(root='.', backup=None):
    root = Path(root).resolve(); state_path = root / STATE_REL
    try: state = json.loads(state_path.read_text(encoding='utf-8'))
    except Exception: state = {}
    backup = Path(backup or state.get('backup') or '')
    if not backup.is_file(): raise ValueError('backup_missing')
    with zipfile.ZipFile(backup) as z:
        manifest = json.loads(z.read('BACKUP_MANIFEST.json').decode('utf-8'))
        bad = [rel for rel, sha in (manifest.get('files') or {}).items()
               if hashlib.sha256(z.read(rel)).hexdigest() != sha]
        if bad: raise ValueError('backup_corrupt: ' + ','.join(bad[:3]))
        for d in CODE_DIRS:
            dst = root / d
            if dst.exists(): shutil.rmtree(dst)
        for rel in (manifest.get('files') or {}):
            dest = root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(z.read(rel))
    state['rolled_back_at'] = _now()
    state['rolled_back_to'] = state.get('previous_version')
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')
    return {'ok': True, 'backup': str(backup), 'version': _current_version(root)}
