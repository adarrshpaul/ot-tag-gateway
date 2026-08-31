"""
test_explain.py
===============
Operator Explanation Layer Unit Tests.
Asserts that every emitted rejection reason maps to a valid operator action.
"""

import json
import unittest
from pathlib import Path
from src.otgw.explain import explain_reject, TAXONOMY

class TestExplain(unittest.TestCase):
    def test_explain_ndata_before_birth(self):
        info = explain_reject("ndata_before_birth")
        self.assertIn("birth", info["summary"].lower())
        self.assertIn("historian", info["action"].lower())

    def test_explain_dropped_action(self):
        info = explain_reject("dropped_action")
        self.assertTrue("write" in info["action"].lower() or "command" in info["action"].lower())

    def test_explain_unknown_reason_raises(self):
        with self.assertRaises(KeyError):
            explain_reject("non_existent_reason_code")

    def test_all_baseline_reasons_covered_in_taxonomy(self):
        baseline_file = Path(__file__).parent.parent / "eval" / "baseline.json"
        baseline = json.loads(baseline_file.read_text())
        for reason in baseline["by_reason"].keys():
            self.assertIn(
                reason, TAXONOMY,
                f"Emitted reject reason '{reason}' in baseline is missing an operator explanation in TAXONOMY"
            )

if __name__ == "__main__":
    unittest.main()
