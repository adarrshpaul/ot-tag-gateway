import unittest
from ot_tag_gateway.decoders.opcua import decode_opcua_datavalue, parse_node_id, OPCUA_STATUS_GOOD, OPCUA_STATUS_BAD_MASK

class TestOpcUaDecoder(unittest.TestCase):
    def test_parse_node_id(self):
        parsed = parse_node_id("ns=2;s=FT21.MassFlow")
        self.assertEqual(parsed["ns"], "2")
        self.assertEqual(parsed["s"], "FT21.MassFlow")

    def test_good_datavalue(self):
        tag = decode_opcua_datavalue(
            node_id="ns=2;s=FT21.MassFlow",
            value=12.4,
            status_code=OPCUA_STATUS_GOOD,
            source_timestamp="2026-08-31T03:30:00Z",
            unit="kg/s"
        )
        self.assertEqual(tag.device_id, "ft21")
        self.assertEqual(tag.metric, "massflow")
        self.assertEqual(tag.quality, "good")
        self.assertEqual(tag.value, 12.4)

    def test_bad_status_code(self):
        tag = decode_opcua_datavalue(
            node_id="ns=2;s=FT21.MassFlow",
            value=0.0,
            status_code=0x80010000, # BadCommunicationError
            source_timestamp="2026-08-31T03:30:00Z"
        )
        self.assertEqual(tag.quality, "bad")

if __name__ == "__main__":
    unittest.main()
