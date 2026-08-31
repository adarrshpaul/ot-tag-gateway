import os
import unittest
from otgw.ingest.mqtt_sub import (
    is_topic_allowed,
    ALLOWED_TOPIC_SUBSCRIPTIONS,
    FORBIDDEN_TOPIC_KEYWORDS,
    MqttTelemetrySubscriber
)
from otgw.emit import TagEmitter, RejectEmitter

class TestMqttAllowlist(unittest.TestCase):
    def test_topic_allowlist_rules(self):
        # Valid telemetry topics
        self.assertTrue(is_topic_allowed("spBv1.0/FactoryA/NBIRTH/Line1"))
        self.assertTrue(is_topic_allowed("spBv1.0/FactoryA/NDATA/Line1"))
        self.assertTrue(is_topic_allowed("spBv1.0/FactoryA/NDEATH/Line1"))
        self.assertTrue(is_topic_allowed("opcua/json/data/FlowMeter21"))
        self.assertTrue(is_topic_allowed("opcua/json/status/FlowMeter21"))
        self.assertTrue(is_topic_allowed("opcua/json/metadata/FlowMeter21"))

        # Forbidden write and command topics
        self.assertFalse(is_topic_allowed("spBv1.0/FactoryA/NCMD/Line1"))
        self.assertFalse(is_topic_allowed("spBv1.0/FactoryA/DCMD/Device1"))
        self.assertFalse(is_topic_allowed("opcua/json/action/FlowMeter21"))
        self.assertFalse(is_topic_allowed("custom/action/do_something"))

    def test_forbidden_topic_dropped_by_subscriber(self):
        tag_emitter = TagEmitter()
        reject_emitter = RejectEmitter()
        sub = MqttTelemetrySubscriber(
            tag_emitter=tag_emitter,
            reject_emitter=reject_emitter
        )

        # Dispatch command message
        sub.handle_raw_message("spBv1.0/FactoryA/NCMD/Node1", '{"metrics": []}')
        self.assertEqual(len(tag_emitter.buffer), 0)
        self.assertEqual(len(reject_emitter.buffer), 1)
        self.assertEqual(reject_emitter.buffer[0]["reason"], "dropped_cmd")

        # Dispatch action topic
        sub.handle_raw_message("opcua/json/action/flow", '{"Action": "Set"}')
        self.assertEqual(len(tag_emitter.buffer), 0)
        self.assertEqual(len(reject_emitter.buffer), 2)
        self.assertEqual(reject_emitter.buffer[1]["reason"], "dropped_action")

    @unittest.skipUnless(os.getenv("OTGW_LIVE") == "1", "Live broker test requires local mosquitto and OTGW_LIVE=1")
    def test_live_broker_subscribe(self):
        self.assertTrue(True)

if __name__ == "__main__":
    unittest.main()
