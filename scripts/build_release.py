# -*- coding: utf-8 -*-
"""构建可安装发布包 dgtf_update_<version>.zip。"""
from __future__ import annotations
import argparse, hashlib, json, os, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXCLUDE_DIRS = {'.git', '__pycache__', '_audit_tmp', 'dgtf_memory', 'outputs', 'runs', 'docs',
                'cache', 'updates', 'backups', '_archive', 'archive', 'models',
                'local_model', 'dgtf_local_llm', 'llm_sft', 'bench', 'benchmarks',
                'research', '.workbuddy', 'node_modules', 'release_private', 'backups'}
EXCLUDE_FILE_SUFFIX = {'.pyc', '.pyo', '.log', '.tmp', '.pem', '.key'}

INSTALL = r'''param([switch]$NoDeps, [switch]$NoShortcut)
$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot
Write-Host "DGTF install: $Root"
if (-not $NoDeps) {
  python -m pip install -r (Join-Path $Root "requirements.txt")
  if ($LASTEXITCODE -ne 0) { throw "pip install failed" }
}
$Mem = Join-Path $Root "dgtf_memory"
New-Item -ItemType Directory -Force $Mem | Out-Null
foreach ($d in @("outputs", "runs", "docs")) { New-Item -ItemType Directory -Force (Join-Path $Root $d) | Out-Null }
$Token = Join-Path $Mem ".access_token"
if (-not (Test-Path $Token)) {
  $t = ([guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N"))
  Set-Content -LiteralPath $Token -Value $t -Encoding ASCII
}
if (-not $NoShortcut) {
  $ws = New-Object -ComObject WScript.Shell
  $desktop = [Environment]::GetFolderPath("Desktop")
  $lnk = $ws.CreateShortcut((Join-Path $desktop "Meta-DGTF 2.4.1.lnk"))
  $lnk.TargetPath = (Join-Path $Root "start.ps1")
  $lnk.WorkingDirectory = $Root
  $lnk.Save()
}
Write-Host "install ok; run start.ps1"
'''

START = r'''$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot
$Mem = Join-Path $Root "dgtf_memory"
New-Item -ItemType Directory -Force $Mem | Out-Null
foreach ($d in @("outputs", "runs", "docs")) { New-Item -ItemType Directory -Force (Join-Path $Root $d) | Out-Null }
$Token = Join-Path $Mem ".access_token"
if (-not (Test-Path $Token)) {
  $t = ([guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N"))
  Set-Content -LiteralPath $Token -Value $t -Encoding ASCII
}
python (Join-Path $Root "dgtf_app\launcher.py") --open
'''

def build(version: str, out_dir: Path, include_docs: bool = False):
    out_dir.mkdir(parents=True, exist_ok=True)
    name = "dgtf_update_%s.zip" % version
    path = out_dir / name
    files = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        rel_dir = Path(dirpath).relative_to(ROOT)
        if rel_dir.parts and rel_dir.parts[0] in EXCLUDE_DIRS:
            if not (include_docs and rel_dir.parts[0] == 'docs'):
                dirnames[:] = []; continue
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
        if any(p in EXCLUDE_DIRS for p in rel_dir.parts):
            continue
        for f in filenames:
            p = Path(dirpath) / f
            rel = p.relative_to(ROOT)
            if p.suffix.lower() in EXCLUDE_FILE_SUFFIX:
                continue
            if rel.name in ('.access_token',):
                continue
            files.append((p, rel))
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for p, rel in files:
            if rel.as_posix() == 'VERSION':
                continue
            z.write(p, rel.as_posix())
        z.writestr('VERSION', version + '\n')
        z.writestr('install.ps1', INSTALL)
        z.writestr('start.ps1', START)
        # clean docs: only public bootstrap configs + empty external libs
        for rel in ('tsa_config.json', 'users.json', 'update_config.json'):
            src = ROOT / 'docs' / rel
            if src.is_file():
                z.write(src, 'docs/' + rel)
        empties = {
            'rules': {'schema': 'dgtf.external.rules.v1', 'results': []},
            'ai': {'schema': 'dgtf.external.ai.v1', 'results': []},
            'benchmark': {'schema': 'dgtf.external.benchmark.v1', 'results': [], 'summary': {}},
        }
        for name, obj in empties.items():
            z.writestr('docs/external_libs/%s.json' % name,
                       json.dumps(obj, ensure_ascii=False, indent=2))
        z.writestr('RELEASE.json', json.dumps({
            'schema': 'dgtf.release.v1', 'version': version,
            'created_at': __import__('datetime').datetime.now(
                __import__('datetime').timezone.utc).isoformat(timespec='seconds')},
            ensure_ascii=False, indent=2))
    data = path.read_bytes()
    return {'path': str(path), 'bytes': len(data),
            'sha256': hashlib.sha256(data).hexdigest(), 'files': len(files)}

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--version', default='2.4.1')
    ap.add_argument('--out-dir', default='_audit_tmp/release')
    ap.add_argument('--include-docs', action='store_true', help='dev only: include local docs data')
    a = ap.parse_args()
    print(json.dumps(build(a.version, ROOT / a.out_dir, include_docs=a.include_docs), ensure_ascii=False, indent=2))
