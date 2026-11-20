# -*- coding: utf-8 -*-
"""Guard-fix selftest: freshness check must turn red on a stale record."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DOC = ROOT / "docs" / "file_integrity_latest.json"


def _run() -> int:
    return subprocess.run(
        [sys.executable, "scripts/file_integrity_check.py", "--check-fresh"],
        cwd=str(ROOT), capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=60).returncode


def main() -> int:
    if not DOC.is_file():
        print("SKIP: file_integrity 记录不存在（fast_gate 应先刷新）")
        return 2
    backup = DOC.read_bytes()
    mutated = None
    try:
        data = json.loads(backup.decode("utf-8"))
        rows = data.get("files") or []
        if not rows:
            print("FAIL: 记录里没有文件")
            return 1
        rows[0]["sha256"] = "0" * 64
        mutated = json.dumps(data, ensure_ascii=False, indent=1).encode("utf-8")
        DOC.write_bytes(mutated)
        stale_rc = _run()
        if stale_rc != 1:
            print("FAIL: 过期记录未被判红 rc=%s" % stale_rc)
            return 1
    finally:
        # ★ 只在记录仍是本测试写入的内容时恢复，避免覆盖并发刷新的记录。
        try:
            if mutated is None or DOC.read_bytes() == mutated:
                DOC.write_bytes(backup)
        except Exception:
            DOC.write_bytes(backup)
    fresh_rc = _run()
    if fresh_rc != 0:
        print("FAIL: 恢复后仍不新鲜 rc=%s" % fresh_rc)
        return 1
    print("PASS fresh_selftest: 过期判红 / 恢复判绿")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
