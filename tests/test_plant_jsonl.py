import json
import unittest
import tempfile
from pathlib import Path
from otgw.cli import run_replay_jsonl

class TestPlantJsonl(unittest.TestCase):
    def test_plant_sample_capture(self):
        fixture_path = Path(__file__).parent.parent / "fixtures" / "plant" / "sample_capture.jsonl"
        self.assertTrue(fixture_path.exists(), "sample_capture.jsonl must exist")

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            out_json = tmp / "plant_run.json"
            tags_out = tmp / "tags.jsonl"
            rejects_out = tmp / "rejects.jsonl"

            stats = run_replay_jsonl(
                fixture_path,
                out_path=out_json,
                tags_out=tags_out,
                rejects_out=rejects_out
            )

            # Assertions per requirements:
            # Line 1 (NBIRTH) -> 1 tag emitted
            # Line 2 (NDATA for Line1) -> 1 tag emitted
            # Line 3 (GhostNode99) -> ndata_before_birth reject
            # Line 4 (action topic) -> dropped_action reject
            # Line 5 (bad StatusCode) -> bad_quality reject
            self.assertGreaterEqual(stats["decoded_ok"], 1, "Must decode valid tags")
            self.assertEqual(stats["by_reason"].get("ndata_before_birth", 0), 1, "Must catch unbirthed GhostNode99")
            self.assertEqual(stats["by_reason"].get("dropped_action", 0), 1, "Must drop opcua action topic")
            self.assertTrue(out_json.exists())
            self.assertTrue(tags_out.exists())
            self.assertTrue(rejects_out.exists())

    def test_sitrans_ms200_wireless_reconnect(self):
        fixture_path = Path(__file__).parent.parent / "fixtures" / "plant" / "sitrans_ms200_reconnect.jsonl"
        self.assertTrue(fixture_path.exists())

        stats = run_replay_jsonl(fixture_path)
        self.assertEqual(stats["decoded_ok"], 4, "Must emit 4 valid sensor tags (vibration & temp)")
        self.assertEqual(stats["rejected"], 2, "Must reject unbirthed reconnect and bad quality frame")
        self.assertEqual(stats["by_reason"]["ndata_before_birth"], 1)
        self.assertEqual(stats["by_reason"]["bad_quality"], 1)

if __name__ == "__main__":
    unittest.main()
