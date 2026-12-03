import os
import subprocess
import sys
from pathlib import Path

CASE = Path(__file__).resolve().parent
ROOT = CASE.parent
REPO = ROOT / "repo_pytest8906"
TARGET = CASE / "bug_target.py"


def test_skip_outside_test_error_message():
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO / "src")
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    r = subprocess.run([sys.executable, "-m", "pytest", str(TARGET), "-q"],
                       capture_output=True, text=True, env=env,
                       timeout=60, cwd=str(CASE))
    out = ((r.stdout or "") + (r.stderr or "")).replace("\n", " ")
    assert "will skip the entire module" in out, out[-1500:]
