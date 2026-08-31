"""
test_mutations.py
=================
Programmatic Mutation Tests: Proves fail-closed hygiene gates.
Mutates known-good payloads and asserts exact failure taxonomy codes.
"""

import copy
import unittest
from src.otgw.decode.sparkplug import SparkplugDecoder
from src.otgw.decode.opcua_pubsub_mqtt import OpcUaPubSubDecoder
from src.otgw.decode.coap_senml import CoapSenmlDecoder
from src.otgw.gate import TagGate
from src.otgw.model import Tag, Source

class TestSparkplugMutations(unittest.TestCase):
    def setUp(self):
        self.good_birth = {
            "timestamp": 1788147000000,
            "bdSeq": 1,
            "seq": 0,
            "metrics": [
                {"name": "Flow", "value": 12.4, "datatype": "Float", "properties": {"engUnit": "kg/s"}},
                {"name": "Pressure", "value": 4.5, "datatype": "Float", "properties": {"engUnit": "bar"}}
            ]
        }
        self.good_data = {
            "timestamp": 1788147010000,
            "seq": 1,
            "metrics": [
                {"name": "Flow", "value": 12.6}
            ]
        }
        self.topic_birth = "spBv1.0/PlantA/NBIRTH/Edge01"
        self.topic_data = "spBv1.0/PlantA/NDATA/Edge01"
        self.topic_death = "spBv1.0/PlantA/NDEATH/Edge01"
        self.topic_cmd = "spBv1.0/PlantA/NCMD/Edge01"

    def test_mutation_delete_birth_keep_data(self):
        """Mutation 1: NDATA without prior NBIRTH must reject ndata_before_birth."""
        dec = SparkplugDecoder()
        ok, err, tags = dec.decode_message(self.topic_data, self.good_data)
        self.assertFalse(ok)
        self.assertEqual(err, "ndata_before_birth")
        self.assertEqual(len(tags), 0)

    def test_mutation_swap_order_data_then_birth(self):
        """Mutation 2: Swapping NDATA before NBIRTH in sequence must reject the first message."""
        dec = SparkplugDecoder()
        # Message 1 (NDATA) -> must reject
        ok1, err1, tags1 = dec.decode_message(self.topic_data, self.good_data)
        self.assertFalse(ok1)
        self.assertEqual(err1, "ndata_before_birth")

        # Message 2 (NBIRTH) -> must succeed and establish session
        ok2, err2, tags2 = dec.decode_message(self.topic_birth, self.good_birth)
        self.assertTrue(ok2)
        self.assertEqual(len(tags2), 2)

        # Message 3 (NDATA again) -> must now succeed
        ok3, err3, tags3 = dec.decode_message(self.topic_data, self.good_data)
        self.assertTrue(ok3)
        self.assertEqual(len(tags3), 1)
        self.assertEqual(tags3[0].value, 12.6)

    def test_mutation_birth_death_data(self):
        """Mutation 3: NDATA received after NDEATH must reject stale_status."""
        dec = SparkplugDecoder()
        dec.decode_message(self.topic_birth, self.good_birth)
        dec.decode_message(self.topic_death, {"timestamp": 1788147020000})

        ok, err, tags = dec.decode_message(self.topic_data, self.good_data)
        self.assertFalse(ok)
        self.assertEqual(err, "stale_status")

    def test_mutation_publish_ncmd(self):
        """Mutation 4: Commands (NCMD/DCMD) must be dropped with dropped_cmd."""
        dec = SparkplugDecoder()
        ok, err, tags = dec.decode_message(self.topic_cmd, {"metrics": [{"name": "Reboot", "value": True}]})
        self.assertFalse(ok)
        self.assertEqual(err, "dropped_cmd")
        self.assertEqual(len(tags), 0)

    def test_mutation_missing_timestamp_in_tag(self):
        """Mutation 5: Tag with missing timestamp must be dropped by TagGate."""
        tag = Tag(device_id="d1", metric="m1", value=10.0, unit="A", source_ts="", gateway_ts="2026-08-31T00:00:00Z", quality="good", source=Source(proto="sparkplug-b"))
        res = TagGate.validate(tag)
        self.assertFalse(res.is_valid)
        self.assertEqual(res.reject_reason, "invalid_timestamp")


class TestOpcUaMutations(unittest.TestCase):
    def setUp(self):
        self.good_meta = {
            "PublisherId": "Flow21",
            "DataSetMetaData": {
                "Fields": [
                    {"Name": "MassFlow", "EngineeringUnit": "kg/s", "DataType": "Float"}
                ]
            }
        }
        self.good_data = {
            "PublisherId": "Flow21",
            "Messages": [
                {
                    "SourceTimestamp": "2026-08-31T03:30:00Z",
                    "Payload": {"MassFlow": 12.4}
                }
            ]
        }
        self.topic_meta = "opcua/json/metadata/Flow21"
        self.topic_data = "opcua/json/data/Flow21"
        self.topic_status = "opcua/json/status/Flow21"
        self.topic_action = "opcua/json/action/Flow21"

    def test_mutation_strip_metadata(self):
        """Mutation 6: Data message without metadata must reject missing_metadata."""
        dec = OpcUaPubSubDecoder(require_metadata=True)
        ok, err, tags = dec.decode_message(self.topic_data, self.good_data)
        self.assertFalse(ok)
        self.assertEqual(err, "missing_metadata")

    def test_mutation_status_shutdown_then_data(self):
        """Mutation 7: Data message after status=Shutdown must reject stale_status."""
        dec = OpcUaPubSubDecoder(require_metadata=True)
        dec.decode_message(self.topic_meta, self.good_meta)
        dec.decode_message(self.topic_status, {"PublisherId": "Flow21", "Status": "Shutdown"})

        ok, err, tags = dec.decode_message(self.topic_data, self.good_data)
        self.assertFalse(ok)
        self.assertEqual(err, "stale_status")

    def test_mutation_action_topic_dropped(self):
        """Mutation 8: Action topic must drop with dropped_action."""
        dec = OpcUaPubSubDecoder()
        ok, err, tags = dec.decode_message(self.topic_action, {"Action": "SetPoint", "Value": 50})
        self.assertFalse(ok)
        self.assertEqual(err, "dropped_action")

    def test_mutation_bad_status_code(self):
        """Mutation 9: StatusCode with bad bit (0x80000000) must produce quality=bad and reject."""
        dec = OpcUaPubSubDecoder(require_metadata=True)
        dec.decode_message(self.topic_meta, self.good_meta)

        bad_payload = copy.deepcopy(self.good_data)
        bad_payload["Messages"][0]["StatusCode"] = 0x80000000
        ok, err, tags = dec.decode_message(self.topic_data, bad_payload)
        self.assertTrue(ok)
        self.assertEqual(len(tags), 1)
        self.assertEqual(tags[0].quality, "bad")

        gate_res = TagGate.validate(tags[0])
        self.assertFalse(gate_res.is_valid)
        self.assertEqual(gate_res.reject_reason, "bad_quality")


class TestCoapMutations(unittest.TestCase):
    def setUp(self):
        self.dec = CoapSenmlDecoder()

    def test_mutation_empty_array(self):
        """Mutation 10: Empty SenML array must reject empty_senml_array."""
        ok, err, tags = self.dec.decode_payload([])
        self.assertFalse(ok)
        self.assertEqual(err, "empty_senml_array")

    def test_mutation_missing_timestamp(self):
        """Mutation 11: Missing 't' with no base_time must reject missing_timestamp."""
        payload = [{"bn": "sensor1/", "n": "temp", "v": 20.0}]
        ok, err, tags = self.dec.decode_payload(payload)
        self.assertFalse(ok)
        self.assertEqual(err, "missing_timestamp")

    def test_mutation_missing_metric_name(self):
        """Mutation 12: Missing 'n' with no base_name must reject missing_metric."""
        payload = [{"v": 20.0, "t": 1788147000}]
        ok, err, tags = self.dec.decode_payload(payload)
        self.assertFalse(ok)
        self.assertEqual(err, "missing_metric")

if __name__ == "__main__":
    unittest.main()
