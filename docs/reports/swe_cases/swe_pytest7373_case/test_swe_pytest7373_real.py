import os
import subprocess
import sys
from pathlib import Path

CASE = Path(__file__).resolve().parent
ROOT = CASE.parent
REPO = ROOT / "repo_pytest7373"
F1 = CASE / "test_skip1.py"
F2 = CASE / "test_skip2.py"


def test_dynamic_skipif_reevaluated():
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO / "src")
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    r = subprocess.run(
        [sys.executable, "-m", "pytest", str(F1), str(F2), "-q",
         "--assert=plain", "-p", "no:warnings"],
        capture_output=True, text=True, env=env, timeout=60, cwd=str(CASE))
    out = (r.stdout or "") + (r.stderr or "")
    assert "1 passed" in out, out[-1500:]
    assert "1 skipped" in out, out[-1500:]
