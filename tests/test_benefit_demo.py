#!/usr/bin/env python3
import tempfile
import unittest

from examples.benefit_demo import WRONG_MARKER, run_benefit_demo


class TestBenefitDemo(unittest.TestCase):
    def test_flattening_and_rollback_on_real_store(self):
        with tempfile.TemporaryDirectory() as data_dir:
            results = run_benefit_demo(data_dir=data_dir, steps=20)

        self.assertEqual(results["max_harness_messages"], 2)
        self.assertGreater(results["final_traditional_messages"], 20)
        self.assertLess(results["harness_growth_ratio"], 1.3)
        self.assertGreater(results["traditional_growth_ratio"], 4.0)
        self.assertGreater(results["traditional_tokens_last"], results["harness_tokens_last"])
        self.assertGreater(results["traditional_cumulative_tokens"], results["harness_cumulative_tokens"])
        self.assertTrue(results["illegal_mutation_rejected"])
        self.assertFalse(results["wrong_marker_in_harness_after_rollback"])
        self.assertTrue(results["wrong_marker_in_traditional_after_rollback"])
        self.assertNotEqual(results["final_wrong_path_note"], WRONG_MARKER)
        self.assertEqual(results["final_status"], "HEALTHY")
        later = [row for row in results["series"] if row["step"] > 14]
        self.assertTrue(later)
        self.assertFalse(any(row["harness_has_prior_dump"] for row in later))


if __name__ == "__main__":
    unittest.main()
