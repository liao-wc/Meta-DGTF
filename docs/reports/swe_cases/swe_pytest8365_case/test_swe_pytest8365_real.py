import os
import subprocess
import sys
from pathlib import Path

CASE = Path(__file__).resolve().parent
ROOT = CASE.parent
REPO = ROOT / "repo_pytest8365"
TARGET = CASE / "bug_target.py"


def test_tmpdir_with_illegal_username():
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO / "src")
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    env["USERNAME"] = "os/<:*?;>agnostic"
    env["USER"] = "os/<:*?;>agnostic"
    env["LOGNAME"] = "os/<:*?;>agnostic"
    r = subprocess.run([sys.executable, "-m", "pytest", str(TARGET), "-q", "--assert=plain"],
                       capture_output=True, text=True, env=env,
                       timeout=60, cwd=str(CASE))
    out = (r.stdout or "") + (r.stderr or "")
    assert r.returncode == 0, out[-1500:]
    assert "1 passed" in out, out[-1500:]
