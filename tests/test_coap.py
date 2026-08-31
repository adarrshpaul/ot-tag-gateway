import unittest
from src.otgw.decode.coap_senml import CoapSenmlDecoder

class TestCoap(unittest.TestCase):
    def setUp(self):
        self.dec = CoapSenmlDecoder()

    def test_empty_array_rejected(self):
        ok, err, tags = self.dec.decode_payload([])
        self.assertFalse(ok)
        self.assertEqual(err, "empty_senml_array")

    def test_missing_timestamp_rejected(self):
        ok, err, tags = self.dec.decode_payload([{"bn": "s1/", "n": "flow", "v": 1.0}])
        self.assertFalse(ok)
        self.assertEqual(err, "missing_timestamp")

    def test_valid_senml_pack(self):
        payload = [
            {"bn": "dev-01/", "bt": 1788147000, "bu": "Cel", "n": "temp", "v": 24.0},
            {"n": "humidity", "u": "%RH", "v": 55.0}
        ]
        ok, err, tags = self.dec.decode_payload(payload)
        self.assertTrue(ok)
        self.assertEqual(len(tags), 2)
        self.assertEqual(tags[0].device_id, "dev-01")
        self.assertEqual(tags[0].metric, "temp")
        self.assertEqual(tags[0].unit, "Cel")
        self.assertEqual(tags[1].metric, "humidity")
        self.assertEqual(tags[1].unit, "%RH")

if __name__ == "__main__":
    unittest.main()
