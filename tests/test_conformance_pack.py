"""
test_conformance_pack.py
========================
Verifies that replay-jsonl on the conformance fixture pack produces
exactly the expected by_reason counts frozen in eval/plant_expected.json.
"""

import json
import unittest
import tempfile
from pathlib import Path
from otgw.cli import run_replay_jsonl

class TestConformancePack(unittest.TestCase):
    def test_conformance_by_reason_matches_expected(self):
        root = Path(__file__).parent.parent
        fixture = root / "fixtures" / "conformance" / "plant_capture.jsonl"
        expected_file = root / "eval" / "plant_expected.json"

        self.assertTrue(fixture.exists(), "conformance JSONL must exist")
        self.assertTrue(expected_file.exists(), "plant_expected.json must exist")

        expected = json.loads(expected_file.read_text())

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            stats = run_replay_jsonl(
                fixture,
                out_path=tmp / "run.json",
                tags_out=tmp / "tags.jsonl",
                rejects_out=tmp / "rejects.jsonl"
            )

        # Total counts
        self.assertEqual(
            stats["decoded_ok"], expected["decoded_ok"],
            f"decoded_ok: got {stats['decoded_ok']}, expected {expected['decoded_ok']}"
        )
        self.assertEqual(
            stats["rejected"], expected["rejected"],
            f"rejected: got {stats['rejected']}, expected {expected['rejected']}"
        )

        # Per-reason counts must match exactly
        for reason, count in expected["expected_by_reason"].items():
            actual = stats["by_reason"].get(reason, 0)
            self.assertEqual(
                actual, count,
                f"by_reason['{reason}']: got {actual}, expected {count}"
            )

    def test_conformance_line3_is_ndata_before_birth(self):
        """Line 3 (GhostRadio99) must always be ndata_before_birth."""
        root = Path(__file__).parent.parent
        fixture = root / "fixtures" / "conformance" / "plant_capture.jsonl"

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            run_replay_jsonl(
                fixture,
                rejects_out=tmp / "rejects.jsonl"
            )

            rejects = []
            with open(tmp / "rejects.jsonl") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        rejects.append(json.loads(line))

        ghost_rejects = [r for r in rejects if "GhostRadio99" in r.get("topic", "")]
        self.assertEqual(len(ghost_rejects), 1)
        self.assertEqual(ghost_rejects[0]["reason"], "ndata_before_birth")

    def test_conformance_lines_4_and_7_no_command_plane(self):
        """Lines 4 (action) and 7 (NCMD) prove zero write symbols."""
        root = Path(__file__).parent.parent
        fixture = root / "fixtures" / "conformance" / "plant_capture.jsonl"

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            stats = run_replay_jsonl(fixture, rejects_out=tmp / "rejects.jsonl")

        self.assertEqual(stats["by_reason"]["dropped_action"], 1)
        self.assertEqual(stats["by_reason"]["dropped_cmd"], 1)

if __name__ == "__main__":
    unittest.main()
