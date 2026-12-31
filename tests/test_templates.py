#!/usr/bin/env python3
import unittest

from zerorot.jsonutil import flatten_dict
from zerorot.templates import ZeroRotTemplateGenerator


WORKLOADS = (
    "generic_loop",
    "devops",
    "data_pipeline",
    "customer_support",
    "financial_risk",
)


class TestTemplates(unittest.TestCase):
    def test_all_workloads_expose_real_immutable_paths(self):
        for workload in WORKLOADS:
            schema, paths = ZeroRotTemplateGenerator.generate(workload, f"id-{workload}")
            flat = flatten_dict(schema)
            self.assertGreater(len(paths), 0, workload)
            for path in paths:
                self.assertIn(path, flat, f"{workload} missing {path}")
            self.assertEqual(schema["meta"]["session_id"], f"id-{workload}")

    def test_unknown_workload_falls_back_to_generic(self):
        schema, paths = ZeroRotTemplateGenerator.generate("not-a-real-profile", "x")
        self.assertEqual(schema["meta"]["workflow_type"], "GENERIC_LOOP")
        self.assertIn("meta.session_id", paths)


if __name__ == "__main__":
    unittest.main()
