# -*- coding: utf-8 -*-
"""Guard-fix selftest: freshness check must turn red on a stale record.

Runs against a TEMP COPY of the evidence file; never mutates the production
record (avoids sharing-violation races with guard/autopilot refreshers).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DOC = ROOT / "docs" / "file_integrity_latest.json"


def _run(doc: Path) -> int:
    env = dict(os.environ)
    env["DGTF_FILE_INTEGRITY_DOC"] = str(doc)
    return subprocess.run(
        [sys.executable, "scripts/file_integrity_check.py", "--check-fresh"],
        cwd=str(ROOT), env=env, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=60).returncode


def main() -> int:
    if not DOC.is_file():
        print("SKIP: file_integrity 记录不存在（fast_gate 应先刷新）")
        return 2
    backup = DOC.read_bytes()
    tmp = Path(tempfile.mkdtemp(prefix="sa_fresh_selftest_")) / "file_integrity_latest.json"
    try:
        data = json.loads(backup.decode("utf-8"))
        rows = data.get("files") or []
        if not rows:
            print("FAIL: 记录里没有文件")
            return 1
        rows[0]["sha256"] = "0" * 64
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        stale_rc = _run(tmp)
        if stale_rc != 1:
            print("FAIL: 过期记录未被判红 rc=%s" % stale_rc)
            return 1
        # 恢复成真实记录副本，应判绿；生产文件全程未写。
        tmp.write_bytes(backup)
        fresh_rc = _run(tmp)
        if fresh_rc != 0:
            print("FAIL: 恢复后仍不新鲜 rc=%s" % fresh_rc)
            return 1
    finally:
        for p in (tmp,):
            try:
                if p.is_file():
                    p.unlink()
            except Exception:  # noqa: BLE001
                pass
    print("PASS fresh_selftest: 过期判红 / 恢复判绿（临时副本隔离）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
