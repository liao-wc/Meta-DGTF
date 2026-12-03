import subprocess
import sys
from pathlib import Path

PROBE = Path(__file__).parent / "probe_3362.py"


def test_response_decode_unicode_str():
    r = subprocess.run([sys.executable, str(PROBE)], capture_output=True,
                       text=True, timeout=60)
    out = (r.stdout or "") + (r.stderr or "")
    assert r.returncode == 0, out[-1000:]
    assert ("OUT str '" + "caf" + chr(0xE9) + "'") in out, out[-1000:]
