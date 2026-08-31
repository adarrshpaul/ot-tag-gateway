import unittest
from src.otgw.model import Tag, Source
from src.otgw.gate import TagGate

class TestGate(unittest.TestCase):
    def setUp(self):
        self.src = Source(proto="sparkplug-b")

    def test_valid_tag_passes(self):
        tag = Tag(device_id="d1", metric="m1", value=1.0, unit="A", source_ts="2026-08-31T03:30:00Z", gateway_ts="2026-08-31T00:00:00Z", quality="good", source=self.src)
        res = TagGate.validate(tag)
        self.assertTrue(res.is_valid)

    def test_missing_device_id_rejected(self):
        tag = Tag(device_id="", metric="m1", value=1.0, unit="A", source_ts="2026-08-31T03:30:00Z", gateway_ts="2026-08-31T00:00:00Z", quality="good", source=self.src)
        res = TagGate.validate(tag)
        self.assertFalse(res.is_valid)
        self.assertEqual(res.reject_reason, "missing_device_id")

    def test_missing_metric_rejected(self):
        tag = Tag(device_id="d1", metric="", value=1.0, unit="A", source_ts="2026-08-31T03:30:00Z", gateway_ts="2026-08-31T00:00:00Z", quality="good", source=self.src)
        res = TagGate.validate(tag)
        self.assertFalse(res.is_valid)
        self.assertEqual(res.reject_reason, "missing_metric")

    def test_null_value_rejected(self):
        tag = Tag(device_id="d1", metric="m1", value=None, unit="A", source_ts="2026-08-31T03:30:00Z", gateway_ts="2026-08-31T00:00:00Z", quality="good", source=self.src)
        res = TagGate.validate(tag)
        self.assertFalse(res.is_valid)
        self.assertEqual(res.reject_reason, "null_value")

    def test_invalid_timestamp_rejected(self):
        tag = Tag(device_id="d1", metric="m1", value=1.0, unit="A", source_ts="not_a_time", gateway_ts="2026-08-31T00:00:00Z", quality="good", source=self.src)
        res = TagGate.validate(tag)
        self.assertFalse(res.is_valid)
        self.assertEqual(res.reject_reason, "invalid_timestamp")

    def test_bad_quality_rejected_by_default(self):
        tag = Tag(device_id="d1", metric="m1", value=1.0, unit="A", source_ts="2026-08-31T03:30:00Z", gateway_ts="2026-08-31T00:00:00Z", quality="bad", source=self.src)
        res = TagGate.validate(tag)
        self.assertFalse(res.is_valid)
        self.assertEqual(res.reject_reason, "bad_quality")

if __name__ == "__main__":
    unittest.main()
