import subprocess
import sys
from pathlib import Path

PROBE = Path(__file__).parent / "probe_2317.py"


def test_encoded_method_is_str():
    r = subprocess.run([sys.executable, str(PROBE)], capture_output=True,
                       text=True, timeout=60)
    out = (r.stdout or "") + (r.stderr or "")
    assert r.returncode == 0, out[-1000:]
    assert "METHOD str 'GET'" in out, out[-1000:]
