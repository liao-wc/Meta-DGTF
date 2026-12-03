import subprocess
import sys
from pathlib import Path

PROBE = Path(__file__).parent / "probe_1963.py"


def test_redirect_updates_response_request():
    r = subprocess.run([sys.executable, str(PROBE)], capture_output=True,
                       text=True, timeout=60)
    out = (r.stdout or "") + (r.stderr or "")
    assert r.returncode == 0, out[-1200:]
    assert "CALLS ['POST', 'GET']" in out, out[-1200:]
    assert "RESP_REQUEST_METHOD GET" in out, out[-1200:]
