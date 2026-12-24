import unittest
from src.otgw.emit import TagEmitter, RejectEmitter
from src.otgw.ingest.coap_server import CoapSenmlReceiver

class TestLiveIngest(unittest.TestCase):
    def setUp(self):
        self.tag_emitter = TagEmitter()
        self.reject_emitter = RejectEmitter()
        self.coap_receiver = CoapSenmlReceiver(self.tag_emitter, self.reject_emitter)

    def test_coap_senml_receiver(self):
        payload = [{"bn": "urn:dev:sensor-01/", "bt": 1788147000, "bu": "Cel", "n": "temp", "v": 22.8}]
        self.coap_receiver.handle_senml_pack(payload, uri_path="/sensors/ambient")
        self.assertEqual(self.tag_emitter.emitted_count, 1)
        self.assertEqual(self.tag_emitter.buffer[0]["metric"], "temp")
        self.assertEqual(self.tag_emitter.buffer[0]["value"], 22.8)

if __name__ == "__main__":
    unittest.main()
