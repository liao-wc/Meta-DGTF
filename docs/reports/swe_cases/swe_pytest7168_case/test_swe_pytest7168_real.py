import os
import subprocess
import sys
from pathlib import Path

CASE = Path(__file__).resolve().parent
ROOT = CASE.parents[3]
PROBE = CASE / "probe_saferepr.py"


def test_broken_getattribute_saferepr():
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "dgtf_memory" / "evals" / "work" /
                            "repo_pytest7168" / "src")
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    r = subprocess.run([sys.executable, str(PROBE)], capture_output=True,
                       text=True, env=env, timeout=60, cwd=str(ROOT))
    out = (r.stdout or "") + (r.stderr or "")
    assert r.returncode == 0, out[-1500:]
    assert "<[RuntimeError() raised in repr()] SomeClass object at 0x" in out, out[-1500:]
