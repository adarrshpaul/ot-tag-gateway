"""
ingest/coap_server.py
=====================
CoAP SenML Ingestion Receiver.
Processes incoming SenML payload packs from constrained sensor endpoints.
"""

from typing import Any, Union, List, Dict
from ..model import Tag
from ..gate import TagGate
from ..emit import TagEmitter, RejectEmitter
from ..decode.coap_senml import CoapSenmlDecoder

class CoapSenmlReceiver:
    def __init__(self, tag_emitter: TagEmitter, reject_emitter: RejectEmitter):
        self.tag_emitter = tag_emitter
        self.reject_emitter = reject_emitter
        self.decoder = CoapSenmlDecoder()

    def handle_senml_pack(
        self,
        payload: Union[List[Dict[str, Any]], Dict[str, Any]],
        uri_path: str = "/dev/flow-21/senml"
    ) -> None:
        """
        Receives and processes SenML record pack.
        """
        success, err, tags = self.decoder.decode_payload(payload, uri_path=uri_path)
        if not success or err:
            self.reject_emitter.emit_reject(
                proto="coap-senml",
                reason=err or "senml_decode_error",
                payload=payload,
                identifier=uri_path
            )
            return

        for t in tags:
            gate_res = TagGate.validate(t)
            if gate_res.is_valid:
                self.tag_emitter.emit(t)
            else:
                self.reject_emitter.emit_reject(
                    proto="coap-senml",
                    reason=gate_res.reject_reason or "gate_rejection",
                    payload=t.to_dict(),
                    identifier=f"{t.device_id}.{t.metric}"
                )
