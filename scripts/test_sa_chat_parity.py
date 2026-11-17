# -*- coding: utf-8 -*-
"""Standalone M0 gate: pure-chat golden parity (no API, no App needed)."""
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_super_agent.tests import chat_golden_support as golden  # noqa: E402


def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="sa_golden_gate_"))
    failures = []
    cases = golden.load_cases()
    try:
        for case in cases:
            out = golden.run_case(case, root=root)
            failures.extend(golden.check_case(case, out))
    finally:
        shutil.rmtree(root, ignore_errors=True)
    if failures:
        print("CHAT GOLDEN FAIL %d/%d" % (len(failures), len(cases)))
        for row in failures[:20]:
            print(" - " + row)
        return 1
    print("CHAT GOLDEN PASS (%d cases, exact final/backend/stop_reason/11 layers)"
          % len(cases))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
