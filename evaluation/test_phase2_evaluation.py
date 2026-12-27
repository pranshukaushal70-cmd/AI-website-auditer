"""Check that held-out evaluation labels remain separate and abstentions are visible."""

import unittest

from run_phase2_evaluation import CASES, evaluate


class TestPhase2Evaluation(unittest.TestCase):
    def test_splits_and_metrics(self):
        self.assertEqual({case["split"] for case in CASES}, {"development", "held_out"})
        result = evaluate()
        self.assertGreater(result["splits"]["held_out"]["tp"], 0)
        self.assertGreater(result["splits"]["held_out"]["tn"], 0)
        self.assertEqual(result["splits"]["held_out"]["abstained"], 2)

    def test_score_does_not_count_unavailable_as_negative(self):
        subset = [case for case in CASES if case["id"] == "holdout-missing-llms"]
        result = evaluate(subset)["splits"]["held_out"]
        self.assertEqual(result["abstained"], 1)
        self.assertEqual(result["tn"], 0)


if __name__ == "__main__":
    unittest.main()
