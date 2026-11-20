# -*- coding: utf-8 -*-
"""Guard-fix selftest: mutating a tracked app file must make integrity red."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SERVER = ROOT / "dgtf_app" / "server.py"
NEEDLE = "App 全方位检查"
MARKER = "REMOVED_GUARD_MARKER"


def _run() -> int:
    return subprocess.run(
        [sys.executable, "scripts/file_integrity_check.py"],
        cwd=str(ROOT), capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=120).returncode


def main() -> int:
    if not SERVER.is_file():
        print("FAIL: dgtf_app/server.py 不存在")
        return 1
    backup = SERVER.read_bytes()
    text = backup.decode("utf-8", "replace")
    if NEEDLE not in text:
        print("FAIL: 缺少测试锚点 %r" % NEEDLE)
        return 1
    try:
        SERVER.write_bytes(text.replace(NEEDLE, MARKER, 1).encode("utf-8"))
        bad_rc = _run()
        if bad_rc != 1:
            print("FAIL: 损坏文件未被判红 rc=%s" % bad_rc)
            return 1
    finally:
        # ★ 只回滚本测试改动的锚点，绝不整文件覆盖：
        #   验收运行期间并发的源码编辑（用户/其它 Agent）必须保留。
        try:
            cur = SERVER.read_bytes().decode("utf-8", "replace")
            if MARKER in cur:
                SERVER.write_bytes(cur.replace(MARKER, NEEDLE, 1).encode("utf-8"))
            elif NEEDLE not in cur:
                SERVER.write_bytes(backup)
        except Exception:
            SERVER.write_bytes(backup)
    good_rc = _run()
    if good_rc != 0:
        print("FAIL: 恢复后仍判红 rc=%s" % good_rc)
        return 1
    print("PASS guard_fix_selftest: 损坏判红 / 恢复判绿")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
