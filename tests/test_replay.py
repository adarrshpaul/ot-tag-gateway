import unittest
from pathlib import Path
from src.otgw.cli import run_replay

class TestReplay(unittest.TestCase):
    def test_replay_runs_and_populates_stats(self):
        fixtures_dir = Path(__file__).parent.parent / "fixtures"
        stats = run_replay(fixtures_dir)
        self.assertGreater(stats["decoded_ok"], 0)
        self.assertGreater(stats["rejected"], 0)
        self.assertGreater(stats["by_proto"]["sparkplug-b"]["ok"], 0)
        self.assertGreater(stats["by_proto"]["opcua-pubsub-mqtt"]["ok"], 0)
        self.assertGreater(stats["by_proto"]["coap-senml"]["ok"], 0)

if __name__ == "__main__":
    unittest.main()
