# -*- coding: utf-8 -*-
import threading
import time
import unittest

from dgtf_super_agent.src.dgtf_native.gate import NativeGate


class TestNativeGate(unittest.TestCase):
    def test_bounded_concurrency(self):
        gate = NativeGate(max_concurrent=2, timeout_s=5.0)
        active = [0]
        peak = [0]
        lock = threading.Lock()

        def work():
            self.assertTrue(gate.acquire())
            with lock:
                active[0] += 1
                peak[0] = max(peak[0], active[0])
            time.sleep(0.05)
            with lock:
                active[0] -= 1
            gate.release()

        threads = [threading.Thread(target=work) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertLessEqual(peak[0], 2)
        self.assertEqual(gate.snapshot()["total"], 5)
        self.assertEqual(gate.snapshot()["active"], 0)

    def test_adaptive_shrink_and_grow(self):
        gate = NativeGate(max_concurrent=3, min_concurrent=1,
                          timeout_s=2.0, high_ms=1000, low_ms=200,
                          initial_concurrent=3)
        gate.record_result(False, 50)
        self.assertEqual(gate.snapshot()["limit"], 2)
        gate.record_result(False, 50)
        self.assertEqual(gate.snapshot()["limit"], 1)
        gate.record_result(True, 50)
        self.assertGreaterEqual(gate.snapshot()["limit"], 1)
        gate.record_result(True, 50)
        self.assertGreaterEqual(gate.snapshot()["limit"], 2)

    def test_audit_failure_shrinks(self):
        gate = NativeGate(max_concurrent=3, min_concurrent=1, timeout_s=2.0,
                          initial_concurrent=3)
        self.assertEqual(gate.snapshot()["limit"], 3)
        gate.record_audit(False)
        self.assertEqual(gate.snapshot()["limit"], 2)
        gate.record_audit(False)
        self.assertEqual(gate.snapshot()["limit"], 1)
        before = gate.snapshot()["limit"]
        gate.record_audit(True)
        self.assertEqual(gate.snapshot()["limit"], before)
        self.assertEqual(gate.snapshot()["audit_fail_n"], 2)

    def test_timeout_rejected(self):
        gate = NativeGate(max_concurrent=1, timeout_s=0.2)
        self.assertTrue(gate.acquire())
        self.assertFalse(gate.acquire())
        gate.release()
        self.assertEqual(gate.snapshot()["rejected"], 1)


if __name__ == "__main__":
    unittest.main()