"""
test_replay_determinism.py
==========================
Replay Determinism Test.
Asserts that consecutive runs over fixtures produce the same output, apart from gateway_ts,
which records when the gateway processed each message.
"""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from src.otgw.cli import run_replay

def without_gateway_ts(path):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    for row in rows:
        row.pop("gateway_ts", None)
    return rows

class TestReplayDeterminism(unittest.TestCase):
    def test_consecutive_replays_match(self):
        fixtures_dir = Path(__file__).parent.parent / "fixtures"

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            tags1 = tmp / "tags1.jsonl"
            rejects1 = tmp / "rejects1.jsonl"
            eval1 = tmp / "eval1.json"

            tags2 = tmp / "tags2.jsonl"
            rejects2 = tmp / "rejects2.jsonl"
            eval2 = tmp / "eval2.json"

            # Run 1
            run_replay(fixtures_dir, out_path=eval1, tags_out=tags1, rejects_out=rejects1)
            
            # Run 2
            run_replay(fixtures_dir, out_path=eval2, tags_out=tags2, rejects_out=rejects2)

            # Compare SHA-256 Hashes
            rows = without_gateway_ts(tags1)
            self.assertTrue(rows)
            self.assertEqual(rows, without_gateway_ts(tags2), "tags.jsonl must match across replays, apart from gateway_ts")

            h_rej1 = hashlib.sha256(rejects1.read_bytes()).hexdigest()
            h_rej2 = hashlib.sha256(rejects2.read_bytes()).hexdigest()
            self.assertEqual(h_rej1, h_rej2, "rejects.jsonl output must be 100% deterministic across replays")

            h_ev1 = hashlib.sha256(eval1.read_bytes()).hexdigest()
            h_ev2 = hashlib.sha256(eval2.read_bytes()).hexdigest()
            self.assertEqual(h_ev1, h_ev2, "eval.json summary must be 100% deterministic across replays")

if __name__ == "__main__":
    unittest.main()
