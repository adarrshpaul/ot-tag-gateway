import unittest
from ot_tag_gateway.gateway import OTTagGateway

class TestGatewayE2E(unittest.TestCase):
    def test_multi_protocol_e2e(self):
        gw = OTTagGateway(allow_bad_quality=False)

        # 1. OPC UA Good & Bad
        opc_good = gw.ingest_opcua("ns=2;s=FT21.MassFlow", 12.4, 0, "2026-08-31T03:30:00Z", "kg/s")
        self.assertEqual(len(opc_good), 1)

        opc_bad = gw.ingest_opcua("ns=2;s=FT21.MassFlow", 0.0, 0x80000000, "2026-08-31T03:30:00Z", "kg/s")
        self.assertEqual(len(opc_bad), 0)

        # 2. Sparkplug B Good Birth + Data & Bad Premature Data
        sp_bad = gw.ingest_sparkplug("spBv1.0/G1/NDATA/N1", {"timestamp": 1788147000000, "metrics": [{"name": "M1", "value": 1.0}]})
        self.assertEqual(len(sp_bad), 0)

        sp_birth = gw.ingest_sparkplug("spBv1.0/G1/NBIRTH/N1", {"timestamp": 1788147000000, "metrics": [{"name": "M1", "value": 1.0}]})
        self.assertEqual(len(sp_birth), 1)

        sp_data = gw.ingest_sparkplug("spBv1.0/G1/NDATA/N1", {"timestamp": 1788147010000, "metrics": [{"name": "M1", "value": 2.0}]})
        self.assertEqual(len(sp_data), 1)

        # 3. CoAP
        coap_tags = gw.ingest_coap([{"bn": "coap-dev/", "n": "flow", "v": 5.5, "u": "L/min"}])
        self.assertEqual(len(coap_tags), 1)

        summary = gw.get_summary()
        self.assertEqual(summary["emitted_valid_tags"], 4)
        self.assertEqual(summary["dropped_invalid_tags"], 2)

if __name__ == "__main__":
    unittest.main()
