# -*- coding: utf-8 -*-
import importlib.util
import sys
import time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('run_v2_tests', ROOT / 'scripts' / 'run_v2_tests.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def test_capture_timeout_does_not_hang():
    t0 = time.time()
    cp, out, timed_out = mod._run_capture(
        [sys.executable, '-c', 'import time; time.sleep(10)'],
        ROOT, {}, 0.8)
    assert timed_out is True
    assert time.time() - t0 < 6


def test_capture_output():
    cp, out, timed_out = mod._run_capture(
        [sys.executable, '-c', 'print("hello-v2")'], ROOT, {}, 10)
    assert timed_out is False
    assert cp is not None and cp.returncode == 0
    assert 'hello-v2' in out
