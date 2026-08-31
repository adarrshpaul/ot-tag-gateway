"""
test_sanitize.py
================
Tests the plant capture sanitizer to ensure private topology/hostnames are
pseudonymized while protocol message types, timing, and error flags are preserved.
"""

import json
import tempfile
import unittest
from pathlib import Path
from otgw.sanitize import sanitize_topic, sanitize_payload, sanitize_file

class TestSanitize(unittest.TestCase):
    def test_sanitize_sparkplug_topic(self):
        node_map = {}
        t1 = "spBv1.0/InternalFactoryPlant/NDATA/SITRANS_PUMP_01"
        san1 = sanitize_topic(t1, node_map)
        self.assertTrue(san1.startswith("spBv1.0/PlantArea-"))
        self.assertIn("/NDATA/EdgeNode-", san1)
        self.assertNotIn("InternalFactoryPlant", san1)
        self.assertNotIn("SITRANS_PUMP_01", san1)

        # Deterministic reuse of mapped name
        t2 = "spBv1.0/InternalFactoryPlant/NDATA/SITRANS_PUMP_01"
        san2 = sanitize_topic(t2, node_map)
        self.assertEqual(san1, san2)

    def test_sanitize_opcua_topic(self):
        node_map = {}
        t = "opcua/json/data/ProprietaryTurbine99"
        san = sanitize_topic(t, node_map)
        self.assertTrue(san.startswith("opcua/json/data/Publisher-"))
        self.assertNotIn("ProprietaryTurbine99", san)

    def test_sanitize_file_e2e(self):
        sample = [
            {"topic": "spBv1.0/SecretSite/NBIRTH/SecretNode", "payload": {"timestamp": 1788147000000, "metrics": [{"name": "Pressure", "value": 4.5}]}},
            {"topic": "spBv1.0/SecretSite/NDATA/SecretNode", "payload": {"timestamp": 1788147010000, "metrics": [{"name": "Pressure", "value": 4.6}]}}
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            in_file = tmp / "raw.jsonl"
            out_file = tmp / "clean.jsonl"

            with open(in_file, "w") as f:
                for s in sample:
                    f.write(json.dumps(s) + "\n")

            count = sanitize_file(in_file, out_file)
            self.assertEqual(count, 2)

            with open(out_file) as f:
                lines = [json.loads(line) for line in f]

            self.assertNotIn("SecretSite", lines[0]["topic"])
            self.assertNotIn("SecretNode", lines[0]["topic"])
            self.assertEqual(lines[0]["payload"]["metrics"][0]["name"], "Pressure")

if __name__ == "__main__":
    unittest.main()
