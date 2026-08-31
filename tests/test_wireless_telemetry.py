import json
import unittest
from pathlib import Path
from ot_tag_gateway.gateway import OTTagGateway

class TestWirelessTelemetry(unittest.TestCase):
    def test_sitrans_ms200_burst_telemetry(self):
        gw = OTTagGateway(allow_bad_quality=False)
        fixture_path = Path(__file__).parent.parent / "fixtures" / "wireless_sitrans_ms200.json"
        data = json.loads(fixture_path.read_text())

        topic = f"spBv1.0/FactoryA/DBIRTH/{data['gateway']}/{data['device_id']}"
        
        # First ensure Edge Gateway Node is online
        gw.ingest_sparkplug(f"spBv1.0/FactoryA/NBIRTH/{data['gateway']}", {"timestamp": 1788147000000, "metrics": [{"name": "Gateway_Health", "value": 100.0}]})
        
        # 1. Device Birth for SITRANS MS200
        birth_tags = gw.ingest_sparkplug(topic, data["payload"])
        self.assertEqual(len(birth_tags), 5)
        
        metrics_emitted = {t.metric for t in birth_tags}
        self.assertIn("vibration_x_rms", metrics_emitted)
        self.assertIn("surface_temperature", metrics_emitted)
        self.assertIn("battery_state_pct", metrics_emitted)

        # 2. Telemetry burst (DDATA)
        data_topic = f"spBv1.0/FactoryA/DDATA/{data['gateway']}/{data['device_id']}"
        data_payload = {
            "timestamp": 1788147010000,
            "metrics": [
                { "name": "Vibration_Z_RMS", "value": 3.85 }, # spike
                { "name": "Surface_Temperature", "value": 72.4 }
            ]
        }
        data_tags = gw.ingest_sparkplug(data_topic, data_payload)
        self.assertEqual(len(data_tags), 2)
        self.assertEqual(data_tags[0].device_id, "sitrans-ms200-pump04")
        self.assertEqual(data_tags[0].value, 3.85)

if __name__ == "__main__":
    unittest.main()
