# -*- coding: utf-8 -*-
"""CLI：自动安装/回滚 2.4.x 更新包。"""
from __future__ import annotations
import argparse, json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))


def _ps(script):
    return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                           "-File", str(ROOT / "scripts" / script)],
                          cwd=str(ROOT), capture_output=True, text=True, timeout=180,
                          encoding="utf-8", errors="replace")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--package", default="")
    ap.add_argument("--manifest", action="store_true", help="从 update_config 检查并下载")
    ap.add_argument("--sha256", default="", help="期望包 SHA256")
    ap.add_argument("--rollback", action="store_true")
    ap.add_argument("--backup", default="")
    ap.add_argument("--restart", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    from dgtf_v2 import updater

    if a.rollback:
        r = updater.rollback(root=ROOT, backup=a.backup or None)
        print(json.dumps(r, ensure_ascii=False))
        if a.restart:
            _ps("start_app.ps1")
        return 0

    if a.manifest:
        from dgtf_v2.update_check import check, download
        c = check()
        if not c.get("ok") or not c.get("available"):
            print(json.dumps({"ok": False, "error": "no_update", "check": c}, ensure_ascii=False))
            return 2
        d = download(c["manifest"])
        if not d.get("ok"):
            print(json.dumps(d, ensure_ascii=False)); return 3
        package = d["path"]
        expected = d.get("sha256")
    else:
        package = a.package
        expected = a.sha256
    if not package:
        print('{"ok": false, "error": "package_required"}'); return 2
    if expected:
        import hashlib
        got = hashlib.sha256(Path(package).read_bytes()).hexdigest()
        if got != expected:
            print(json.dumps({"ok": False, "error": "sha256_mismatch", "got": got}, ensure_ascii=False)); return 4
    if a.dry_run:
        print(json.dumps(updater.install_package(package, root=ROOT, dry_run=True), ensure_ascii=False)); return 0
    stopped = _ps("stop_app.ps1") if a.restart else None
    r = updater.install_package(package, root=ROOT)
    r["stopped"] = (stopped.stdout or "").strip()[-200:] if stopped else ""
    if a.restart:
        started = _ps("start_app.ps1")
        r["started"] = (started.stdout or "").strip()[-200:]
    print(json.dumps(r, ensure_ascii=False)); return 0


if __name__ == "__main__":
    raise SystemExit(main())
