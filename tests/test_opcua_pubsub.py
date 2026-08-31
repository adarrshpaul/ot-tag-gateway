import unittest
from src.otgw.decode.opcua_pubsub_mqtt import OpcUaPubSubDecoder

class TestOpcUaPubSub(unittest.TestCase):
    def setUp(self):
        self.dec = OpcUaPubSubDecoder(require_metadata=True)

    def test_action_topic_dropped(self):
        ok, err, tags = self.dec.decode_message("opcua/json/action/P1", {})
        self.assertFalse(ok)
        self.assertEqual(err, "dropped_action")

    def test_data_before_metadata_rejected(self):
        payload = {"PublisherId": "P1", "Messages": [{"SourceTimestamp": "2026-08-31T03:30:00Z", "Payload": {"Flow": 10.0}}]}
        ok, err, tags = self.dec.decode_message("opcua/json/data/P1", payload)
        self.assertFalse(ok)
        self.assertEqual(err, "missing_metadata")

    def test_metadata_then_data_accepted(self):
        # 1. Metadata
        meta_payload = {"PublisherId": "P1", "DataSetMetaData": {"Fields": [{"Name": "Flow", "EngineeringUnit": "m3/h"}]}}
        ok, err, tags = self.dec.decode_message("opcua/json/metadata/P1", meta_payload)
        self.assertTrue(ok)

        # 2. Data
        data_payload = {"PublisherId": "P1", "Messages": [{"SourceTimestamp": "2026-08-31T03:30:00Z", "Payload": {"Flow": 15.2}}]}
        ok, err, tags = self.dec.decode_message("opcua/json/data/P1", data_payload)
        self.assertTrue(ok)
        self.assertEqual(len(tags), 1)
        self.assertEqual(tags[0].metric, "flow")
        self.assertEqual(tags[0].value, 15.2)
        self.assertEqual(tags[0].unit, "m3/h")

    def test_shutdown_status_rejects_further_data(self):
        self.dec.decode_message("opcua/json/metadata/P1", {"PublisherId": "P1"})
        self.dec.decode_message("opcua/json/status/P1", {"PublisherId": "P1", "Status": "Shutdown"})
        ok, err, tags = self.dec.decode_message("opcua/json/data/P1", {"PublisherId": "P1", "Messages": [{"SourceTimestamp": "2026-08-31T03:30:00Z", "Payload": {"Flow": 1.0}}]})
        self.assertFalse(ok)
        self.assertEqual(err, "stale_status")

if __name__ == "__main__":
    unittest.main()
