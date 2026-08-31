import os
import json
import unittest
import tempfile
from pathlib import Path
from otgw.digest import generate_digest

class TestDigest(unittest.TestCase):
    def test_digest_grouping_and_directive(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            rejects_file = tmp / "rejects.jsonl"
            eval_file = tmp / "last_run.json"
            out_file = tmp / "digest.md"

            # 2 rejects with ndata_before_birth
            rejects = [
                {"proto": "sparkplug-b", "file": "f1.json", "reason": "ndata_before_birth", "payload": {"topic": "spBv1.0/FactoryA/NDATA/Node1"}},
                {"proto": "sparkplug-b", "file": "f2.json", "reason": "ndata_before_birth", "payload": {"topic": "spBv1.0/FactoryA/NDATA/Node2"}},
            ]
            with open(rejects_file, "w") as f:
                for r in rejects:
                    f.write(json.dumps(r) + "\n")

            eval_data = {
                "decoded_ok": 14,
                "rejected": 2,
                "by_reason": {"ndata_before_birth": 2}
            }
            eval_file.write_text(json.dumps(eval_data))

            content = generate_digest(rejects_file, eval_file, out_file)
            self.assertTrue(out_file.exists())
            self.assertIn("ndata_before_birth", content)
            self.assertIn("birth", content.lower())
            self.assertNotIn("emergency stop", content.lower())
            self.assertIn("14", content)
            self.assertIn("2", content)

    def test_empty_rejects_prints_counts(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            rejects_file = tmp / "empty_rejects.jsonl"
            eval_file = tmp / "last_run.json"
            out_file = tmp / "digest.md"

            rejects_file.write_text("")
            eval_data = {"decoded_ok": 10, "rejected": 0, "by_reason": {}}
            eval_file.write_text(json.dumps(eval_data))

            content = generate_digest(rejects_file, eval_file, out_file)
            self.assertIn("Accepted & Emitted Tags (`decoded_ok`):** `10`", content)
            self.assertIn("Dropped & Rejected Messages (`rejected`):** `0`", content)

if __name__ == "__main__":
    unittest.main()
