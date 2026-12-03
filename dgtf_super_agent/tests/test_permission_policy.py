# -*- coding: utf-8 -*-
import unittest

from dgtf_engine.sa.permission_policy import (
    all_presets, from_dsh, get, normalize, preset_for_permission,
    requires_allow_write, sa_permission)


class TestPermissionPresets(unittest.TestCase):
    def test_mapping(self):
        self.assertEqual(get("read-only")["sandbox"], "read-only")
        self.assertEqual(get("workspace-write")["approval"], "ask")
        self.assertEqual(get("danger-full-access")["approval"], "never")
        self.assertFalse(requires_allow_write("read-only"))
        self.assertTrue(requires_allow_write("workspace-write"))

    def test_normalize_and_permission(self):
        self.assertEqual(normalize("read-only"), "read-only")
        self.assertEqual(normalize("nope"), "workspace-write")
        self.assertEqual(normalize("approval"), "workspace-write")
        self.assertEqual(sa_permission("read-only"), "read-only")
        self.assertEqual(preset_for_permission("approval"), "workspace-write")
        self.assertEqual(preset_for_permission("danger-full-access"),
                         "danger-full-access")

    def test_all_presets_and_dsh_compare(self):
        self.assertEqual([x["name"] for x in all_presets()],
                         ["read-only", "workspace-write", "danger-full-access"])
        rows = from_dsh()
        names = {x["name"] for x in rows}
        self.assertIn("workspace-write", names)
        for x in rows:
            if "dsh_sandbox" in x:
                self.assertEqual(x["dsh_sandbox"], x["sandbox"])
                self.assertEqual(x["dsh_approval"], x["approval"])


if __name__ == "__main__":
    unittest.main()
