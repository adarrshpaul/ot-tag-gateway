import unittest
from src.otgw.decode.sparkplug import SparkplugDecoder

class TestSparkplug(unittest.TestCase):
    def setUp(self):
        self.dec = SparkplugDecoder()

    def test_ncmd_dropped(self):
        success, err, tags = self.dec.decode_message("spBv1.0/G1/NCMD/E1", {})
        self.assertFalse(success)
        self.assertEqual(err, "dropped_cmd")

    def test_ndata_before_nbirth_rejected(self):
        success, err, tags = self.dec.decode_message("spBv1.0/G1/NDATA/E1", {"timestamp": 1788147000000, "metrics": [{"name": "M1", "value": 1.0}]})
        self.assertFalse(success)
        self.assertEqual(err, "ndata_before_birth")

    def test_valid_birth_and_data(self):
        # 1. NBIRTH
        ok, err, b_tags = self.dec.decode_message("spBv1.0/G1/NBIRTH/E1", {"timestamp": 1788147000000, "metrics": [{"name": "M1", "value": 1.0, "properties": {"engUnit": "V"}}]})
        self.assertTrue(ok)
        self.assertEqual(len(b_tags), 1)
        self.assertEqual(b_tags[0].unit, "V")

        # 2. NDATA
        ok, err, d_tags = self.dec.decode_message("spBv1.0/G1/NDATA/E1", {"timestamp": 1788147010000, "metrics": [{"name": "M1", "value": 2.5}]})
        self.assertTrue(ok)
        self.assertEqual(len(d_tags), 1)
        self.assertEqual(d_tags[0].value, 2.5)

    def test_death_makes_node_stale(self):
        self.dec.decode_message("spBv1.0/G1/NBIRTH/E1", {"timestamp": 1788147000000, "metrics": [{"name": "M1", "value": 1.0}]})
        self.dec.decode_message("spBv1.0/G1/NDEATH/E1", {"timestamp": 1788147010000})
        ok, err, tags = self.dec.decode_message("spBv1.0/G1/NDATA/E1", {"timestamp": 1788147030000, "metrics": [{"name": "M1", "value": 2.0}]})
        self.assertFalse(ok)
        self.assertEqual(err, "stale_status")

if __name__ == "__main__":
    unittest.main()
