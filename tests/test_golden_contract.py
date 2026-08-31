"""
test_golden_contract.py
========================
Golden Baseline Contract Test.
Guarantees that no parser modification silently accepts invalid telemetry or drops reject taxonomy counts.
"""

import json
import unittest
from pathlib import Path
from src.otgw.cli import run_replay

class TestGoldenContract(unittest.TestCase):
    def test_replay_matches_golden_baseline(self):
        fixtures_dir = Path(__file__).parent.parent / "fixtures"
        baseline_file = Path(__file__).parent.parent / "eval" / "baseline.json"
        
        self.assertTrue(baseline_file.exists(), "eval/baseline.json must exist as golden standard")
        baseline = json.loads(baseline_file.read_text())

        current_stats = run_replay(fixtures_dir)

        # 1. Total counts must strictly match
        self.assertEqual(
            current_stats["decoded_ok"],
            baseline["decoded_ok"],
            f"Decoded OK count changed from baseline {baseline['decoded_ok']} to {current_stats['decoded_ok']}"
        )
        self.assertEqual(
            current_stats["rejected"],
            baseline["rejected"],
            f"Rejected count changed from baseline {baseline['rejected']} to {current_stats['rejected']}"
        )

        # 2. Rejection taxonomy breakdown must strictly match
        for reason, count in baseline["by_reason"].items():
            self.assertEqual(
                current_stats["by_reason"].get(reason, 0),
                count,
                f"Reject count for reason '{reason}' drifted: expected {count}, got {current_stats['by_reason'].get(reason, 0)}"
            )

        # 3. Protocol breakdown must match
        for proto, p_stats in baseline["by_proto"].items():
            self.assertEqual(current_stats["by_proto"][proto]["ok"], p_stats["ok"])
            self.assertEqual(current_stats["by_proto"][proto]["reject"], p_stats["reject"])

if __name__ == "__main__":
    unittest.main()
