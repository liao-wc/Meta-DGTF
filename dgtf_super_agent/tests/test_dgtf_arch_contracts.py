# -*- coding: utf-8 -*-
import unittest

from dgtf_engine.sa.arch import contracts, philosophy, symbolic, view


class TestContracts(unittest.TestCase):
    def test_layers_exactly_11_in_order(self):
        self.assertEqual(contracts.LAYER_IDS, tuple(str(i) for i in range(11)))
        self.assertEqual(len(contracts.LAYERS), 11)
        self.assertEqual([x["id"] for x in contracts.LAYERS], list(contracts.LAYER_IDS))

    def test_architecture_model_is_single_truth(self):
        m = view.architecture_model()
        self.assertEqual(len(m["layers"]), 11)
        self.assertEqual(len(m["pipeline"]), 11)
        self.assertEqual(m["policy"]["publication"], "staging_to_publish")

    def test_run_id_sanitized(self):
        self.assertEqual(contracts.sanitize_run_id("../../etc/passwd"), "etc_passwd")
        rid = contracts.sanitize_run_id("")
        self.assertTrue(rid.startswith("sa-"))

    def test_audit_report_status(self):
        ok = contracts.audit_report("pre_input", [{"id": "a", "status": "pass"}])
        self.assertEqual(ok["status"], "pass")
        warn = contracts.audit_report("pre_input", [{"id": "a", "status": "warn"}])
        self.assertEqual(warn["status"], "warn")
        fail = contracts.audit_report("pre_input", [{"id": "a", "status": "fail"}])
        self.assertEqual(fail["status"], "fail")

    def test_symbolic_route_normalization(self):
        self.assertEqual(symbolic.normalize_route("1,all"), ("1", "all"))
        self.assertEqual(symbolic.normalize_route(["both", "0"]), ("0", "both"))
        self.assertEqual(symbolic.normalize_route("wat"), ("1", "all"))

    def test_philosophy_allows_unknown(self):
        self.assertTrue(philosophy.has_uncertainty("这一项未生/待证"))
        self.assertFalse(philosophy.honesty_ok("确定就是这样", 0, True))


if __name__ == "__main__":
    unittest.main()
