"""
ingest/mqtt_sub.py
==================
Live MQTT Telemetry Ingestion Subscriber (Read-Only).
Subscribes strictly to allowed telemetry trees (spBv1.0/+/NBIRTH/#, NDATA, NDEATH, opcua/json/data/#, etc.).
Enforces read-only policy by rejecting and never subscribing to command/action topics (NCMD, DCMD, action/#).
"""

import json
import time
import signal
import sys
from typing import Optional, Dict, Any, List, Callable
from pathlib import Path

from ..model import Tag
from ..gate import TagGate
from ..emit import TagEmitter, RejectEmitter
from ..decode.sparkplug import SparkplugDecoder
from ..decode.opcua_pubsub_mqtt import OpcUaPubSubDecoder

ALLOWED_TOPIC_SUBSCRIPTIONS = [
    "spBv1.0/+/NBIRTH/#",
    "spBv1.0/+/NDATA/#",
    "spBv1.0/+/NDEATH/#",
    "opcua/json/data/#",
    "opcua/json/status/#",
    "opcua/json/metadata/#",
]

FORBIDDEN_TOPIC_KEYWORDS = [
    "/NCMD/",
    "/DCMD/",
    "/action/",
]

def is_topic_allowed(topic: str) -> bool:
    """
    Asserts topic conforms to read-only telemetry policy and contains zero write/action symbols.
    """
    for forbidden in FORBIDDEN_TOPIC_KEYWORDS:
        if forbidden in topic:
            return False

    if topic.startswith("spBv1.0/"):
        parts = topic.split("/")
        if len(parts) >= 3 and parts[2] in ["NBIRTH", "NDATA", "NDEATH", "DBIRTH", "DDATA"]:
            return True
        return False

    if topic.startswith("opcua/json/"):
        parts = topic.split("/")
        if len(parts) >= 3 and parts[2] in ["data", "status", "metadata"]:
            return True
        return False

    return False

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
        self.stats = {"received": 0, "emitted": 0, "rejected": 0}

    def handle_raw_message(self, topic: str, payload_bytes_or_str: Any) -> None:
        """
        Core dispatch handler for incoming MQTT frames.
        """
        self.stats["received"] += 1

        # Check topic safety allowlist
        if not is_topic_allowed(topic):
            reason = "dropped_cmd" if ("/NCMD/" in topic or "/DCMD/" in topic) else "dropped_action"
            self.stats["rejected"] += 1
            self.reject_emitter.emit_reject(
                proto="mqtt",
                reason=reason,
                payload=str(payload_bytes_or_str)[:200],
                identifier=topic
            )
            return

        # 1. Parse JSON payload
        try:
            if isinstance(payload_bytes_or_str, (bytes, bytearray)):
                text = payload_bytes_or_str.decode("utf-8")
            else:
                text = str(payload_bytes_or_str)
            payload = json.loads(text)
        except Exception:
            self.stats["rejected"] += 1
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
                self.stats["rejected"] += 1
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
                    self.stats["emitted"] += 1
                    self.tag_emitter.emit(t)
                else:
                    self.stats["rejected"] += 1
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
                self.stats["rejected"] += 1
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
                    self.stats["emitted"] += 1
                    self.tag_emitter.emit(t)
                else:
                    self.stats["rejected"] += 1
                    self.reject_emitter.emit_reject(
                        proto="opcua-pubsub-mqtt",
                        reason=gate_res.reject_reason or "gate_rejection",
                        payload=t.to_dict(),
                        identifier=f"{t.device_id}.{t.metric}"
                    )
