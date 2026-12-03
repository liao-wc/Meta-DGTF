import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT / "repo_pytest11143"
BUG = Path(__file__).with_name("bug_target.py")


def test_old_pytest_handles_int_module_docstring():
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO / "src")
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    r = subprocess.run(
        [sys.executable, "-m", "pytest", str(BUG), "-q"],
        capture_output=True, text=True, env=env, timeout=60,
        cwd=str(ROOT),
    )
    out = (r.stdout or "") + (r.stderr or "")
    assert r.returncode == 0, out[-1500:]
    assert "1 passed" in out, out[-1500:]
