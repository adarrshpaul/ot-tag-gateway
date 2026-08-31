import unittest
from ot_tag_gateway.schema import CanonicalTag, CanonicalSchemaGate

class TestCanonicalSchema(unittest.TestCase):
    def test_valid_tag(self):
        tag = CanonicalTag(
            device_id="flow-21",
            metric="mass_flow",
            value=12.4,
            unit="kg/s",
            ts="2026-08-31T03:30:00Z",
            quality="good",
            source={"proto": "opcua", "node": "ns=2;s=FT21.MassFlow"}
        )
        res = CanonicalSchemaGate.validate(tag)
        self.assertTrue(res.is_valid)
        self.assertFalse(res.dropped)

    def test_invalid_empty_device_id(self):
        tag = CanonicalTag(
            device_id="",
            metric="temperature",
            value=25.0,
            unit="degC",
            ts="2026-08-31T03:30:00Z",
            quality="good",
            source={"proto": "opcua"}
        )
        res = CanonicalSchemaGate.validate(tag)
        self.assertFalse(res.is_valid)
        self.assertIn("device_id", res.error_reason)

    def test_invalid_timestamp_format(self):
        tag = CanonicalTag(
            device_id="sensor-1",
            metric="pressure",
            value=101.3,
            unit="kPa",
            ts="31-08-2026 03:30",
            quality="good",
            source={"proto": "coap_senml"}
        )
        res = CanonicalSchemaGate.validate(tag)
        self.assertFalse(res.is_valid)
        self.assertIn("not valid ISO-8601", res.error_reason)

    def test_bad_quality_rejected_by_default(self):
        tag = CanonicalTag(
            device_id="sensor-1",
            metric="pressure",
            value=0.0,
            unit="kPa",
            ts="2026-08-31T03:30:00Z",
            quality="bad",
            source={"proto": "opcua"}
        )
        res = CanonicalSchemaGate.validate(tag, allow_bad_quality=False)
        self.assertFalse(res.is_valid)
        self.assertTrue(res.dropped)

if __name__ == "__main__":
    unittest.main()
