import unittest
from src.otgw.model import Tag, Source

class TestModel(unittest.TestCase):
    def test_create_tag(self):
        src = Source(proto="sparkplug-b", topic="spBv1.0/G1/NDATA/E1")
        tag = Tag(device_id="flow-21", metric="mass_flow", value=12.4, unit="kg/s", source_ts="2026-08-31T03:30:00Z", gateway_ts="2026-08-31T00:00:00Z", quality="good", source=src)
        self.assertEqual(tag.device_id, "flow-21")
        self.assertEqual(tag.value, 12.4)

    def test_to_dict_and_from_dict(self):
        src = Source(proto="opcua-pubsub-mqtt", publisher_id="P1")
        tag = Tag(device_id="p1", metric="temp", value=24.5, unit="degC", source_ts="2026-08-31T03:30:00Z", gateway_ts="2026-08-31T00:00:00Z", quality="good", source=src)
        d = tag.to_dict()
        self.assertEqual(d["source"]["proto"], "opcua-pubsub-mqtt")
        restored = Tag.from_dict(d)
        self.assertEqual(restored.device_id, "p1")
        self.assertEqual(restored.source.proto, "opcua-pubsub-mqtt")

if __name__ == "__main__":
    unittest.main()
