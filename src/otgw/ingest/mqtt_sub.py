"""
ingest/mqtt_sub.py
==================
Live MQTT Telemetry Ingestion Subscriber (Read-Only).
Subscribes to Sparkplug B (spBv1.0/#) and OPC UA PubSub (opcua/json/#).
Enforces fail-closed validation, never subscribes to command/action topics, and emits canonical tags.
"""

import json
from typing import Optional, Dict, Any, Callable
from ..model import Tag
from ..gate import TagGate
from ..emit import TagEmitter, RejectEmitter
from ..decode.sparkplug import SparkplugDecoder
from ..decode.opcua_pubsub_mqtt import OpcUaPubSubDecoder

class MqttTelemetrySubscriber:
    """
    Subscribes to read-only industrial telemetry topic trees.
    """
    def __init__(
        self,
        tag_emitter: TagEmitter,
        reject_emitter: RejectEmitter,
        require_opcua_metadata: bool = True
    ):
        self.tag_emitter = tag_emitter
        self.reject_emitter = reject_emitter
        self.sp_decoder = SparkplugDecoder()
        self.opc_decoder = OpcUaPubSubDecoder(require_metadata=require_opcua_metadata)

    def handle_raw_message(self, topic: str, payload_bytes_or_str: Any) -> None:
        """
        Core dispatch handler for incoming MQTT frames.
        """
        # 1. Parse JSON payload
        try:
            if isinstance(payload_bytes_or_str, (bytes, bytearray)):
                text = payload_bytes_or_str.decode("utf-8")
            else:
                text = str(payload_bytes_or_str)
            payload = json.loads(text)
        except Exception:
            self.reject_emitter.emit_reject(
                proto="mqtt",
                reason="malformed_json_payload",
                payload=str(payload_bytes_or_str)[:200],
                identifier=topic
            )
            return

        # 2. Route Sparkplug B
        if topic.startswith("spBv1.0/"):
            success, err, tags = self.sp_decoder.decode_message(topic, payload)
            if not success or err:
                self.reject_emitter.emit_reject(
                    proto="sparkplug-b",
                    reason=err or "sparkplug_decode_error",
                    payload=payload,
                    identifier=topic
                )
                return

            for t in tags:
                gate_res = TagGate.validate(t)
                if gate_res.is_valid:
                    self.tag_emitter.emit(t)
                else:
                    self.reject_emitter.emit_reject(
                        proto="sparkplug-b",
                        reason=gate_res.reject_reason or "gate_rejection",
                        payload=t.to_dict(),
                        identifier=f"{t.device_id}.{t.metric}"
                    )

        # 3. Route OPC UA PubSub JSON
        elif topic.startswith("opcua/json/"):
            success, err, tags = self.opc_decoder.decode_message(topic, payload)
            if not success or err:
                self.reject_emitter.emit_reject(
                    proto="opcua-pubsub-mqtt",
                    reason=err or "opcua_decode_error",
                    payload=payload,
                    identifier=topic
                )
                return

            for t in tags:
                gate_res = TagGate.validate(t)
                if gate_res.is_valid:
                    self.tag_emitter.emit(t)
                else:
                    self.reject_emitter.emit_reject(
                        proto="opcua-pubsub-mqtt",
                        reason=gate_res.reject_reason or "gate_rejection",
                        payload=t.to_dict(),
                        identifier=f"{t.device_id}.{t.metric}"
                    )

        else:
            self.reject_emitter.emit_reject(
                proto="unknown_topic_tree",
                reason="unsupported_protocol_topic",
                payload=payload,
                identifier=topic
            )
