import os
import subprocess
import sys
from pathlib import Path

CASE = Path(__file__).resolve().parent
ROOT = CASE.parent
REPO = ROOT / "repo_pytest11148"
PROJECT = CASE / "project"


def test_doctest_and_importlib_no_double_import():
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO / "src")
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    r = subprocess.run([sys.executable, "-m", "pytest", "-q"],
                       capture_output=True, text=True, env=env,
                       timeout=120, cwd=str(PROJECT))
    out = (r.stdout or "") + (r.stderr or "")
    assert r.returncode == 0, out[-2000:]
    assert "1 passed" in out, out[-2000:]
