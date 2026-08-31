import unittest
import tempfile
import json
from pathlib import Path
from src.otgw.model import Tag, Source
from src.otgw.emit import TagEmitter, RejectEmitter

class TestEmitter(unittest.TestCase):
    def test_tag_emitter_file_and_buffer(self):
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
            tmp_path = Path(f.name)

        emitter = TagEmitter(output_file=tmp_path)
        tag = Tag(device_id="d1", metric="m1", value=10.5, unit="V", source_ts="2026-08-31T03:30:00Z", gateway_ts="2026-08-31T00:00:00Z", quality="good", source=Source(proto="sparkplug-b"))
        emitter.emit(tag)
        emitter.close()

        lines = tmp_path.read_text().strip().split("\n")
        self.assertEqual(len(lines), 1)
        data = json.loads(lines[0])
        self.assertEqual(data["device_id"], "d1")
        self.assertEqual(data["value"], 10.5)

    def test_reject_emitter(self):
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
            tmp_path = Path(f.name)

        r_emitter = RejectEmitter(rejects_file=tmp_path)
        r_emitter.emit_reject(proto="sparkplug-b", reason="ndata_before_birth", payload={"val": 1}, identifier="spB/topic")
        r_emitter.close()

        lines = tmp_path.read_text().strip().split("\n")
        self.assertEqual(len(lines), 1)
        data = json.loads(lines[0])
        self.assertEqual(data["reason"], "ndata_before_birth")

if __name__ == "__main__":
    unittest.main()
