import unittest
from src.otgw.emit import TagEmitter, RejectEmitter
from src.otgw.ingest.mqtt_sub import MqttTelemetrySubscriber
from src.otgw.ingest.coap_server import CoapSenmlReceiver

class TestLiveIngest(unittest.TestCase):
    def setUp(self):
        self.tag_emitter = TagEmitter()
        self.reject_emitter = RejectEmitter()
        self.subscriber = MqttTelemetrySubscriber(self.tag_emitter, self.reject_emitter)
        self.coap_receiver = CoapSenmlReceiver(self.tag_emitter, self.reject_emitter)

    def test_live_mqtt_sparkplug_flow(self):
        # 1. Un-birthed NDATA -> rejected
        self.subscriber.handle_raw_message("spBv1.0/PlantA/NDATA/Node01", '{"timestamp": 1788147000000, "metrics": [{"name": "Flow", "value": 1.0}]}')
        self.assertEqual(self.tag_emitter.emitted_count, 0)
        self.assertEqual(self.reject_emitter.rejected_count, 1)

        # 2. NBIRTH -> accepted
        self.subscriber.handle_raw_message("spBv1.0/PlantA/NBIRTH/Node01", '{"timestamp": 1788147000000, "metrics": [{"name": "Flow", "value": 1.0, "properties": {"engUnit": "L/s"}}]}')
        self.assertEqual(self.tag_emitter.emitted_count, 1)

        # 3. Valid NDATA -> accepted
        self.subscriber.handle_raw_message("spBv1.0/PlantA/NDATA/Node01", '{"timestamp": 1788147010000, "metrics": [{"name": "Flow", "value": 2.5}]}')
        self.assertEqual(self.tag_emitter.emitted_count, 2)

    def test_live_mqtt_opcua_pubsub_flow(self):
        # 1. Action topic -> dropped
        self.subscriber.handle_raw_message("opcua/json/action/Pump01", '{"Action": "Stop"}')
        self.assertEqual(self.reject_emitter.rejected_count, 1)

        # 2. Metadata -> accepted
        self.subscriber.handle_raw_message("opcua/json/metadata/Pump01", '{"PublisherId": "Pump01", "DataSetMetaData": {"Fields": [{"Name": "Current", "EngineeringUnit": "A"}]}}')
        
        # 3. Data -> accepted
        self.subscriber.handle_raw_message("opcua/json/data/Pump01", '{"PublisherId": "Pump01", "Messages": [{"SourceTimestamp": "2026-08-31T03:30:00Z", "Payload": {"Current": 14.8}}]}')
        self.assertEqual(self.tag_emitter.emitted_count, 1)

    def test_coap_senml_receiver(self):
        payload = [{"bn": "urn:dev:sensor-01/", "bt": 1788147000, "bu": "Cel", "n": "temp", "v": 22.8}]
        self.coap_receiver.handle_senml_pack(payload, uri_path="/sensors/ambient")
        self.assertEqual(self.tag_emitter.emitted_count, 1)
        self.assertEqual(self.tag_emitter.buffer[0]["metric"], "temp")
        self.assertEqual(self.tag_emitter.buffer[0]["value"], 22.8)

if __name__ == "__main__":
    unittest.main()
