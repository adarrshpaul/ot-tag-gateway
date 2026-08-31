"""
gateway.py
==========
OT Tag Gateway — Core Ingestion Engine & Quality Gate Pipeline.
Coordinates decoders for OPC UA, Sparkplug B, and CoAP into a single stream of validated CanonicalTag objects.
"""

import json
from typing import Dict, Any, List, Optional
from .schema import CanonicalTag, CanonicalSchemaGate, TagValidationResult
from .decoders.opcua import decode_opcua_datavalue, OPCUA_STATUS_GOOD
from .decoders.sparkplug import SparkplugSessionTracker
from .decoders.coap_senml import decode_senml_records

class OTTagGateway:
    """
    Deterministic Industrial OT Protocol Gateway.
    Decodes multi-protocol payloads and enforces strict schema validation.
    """
    def __init__(self, allow_bad_quality: bool = False):
        self.allow_bad_quality = allow_bad_quality
        self.sparkplug_tracker = SparkplugSessionTracker()
        
        # Telemetry metrics
        self.total_ingested_raw = 0
        self.total_emitted_tags = 0
        self.total_dropped_tags = 0
        
        self.emitted: List[CanonicalTag] = []
        self.dropped: List[Dict[str, Any]] = []

    def ingest_opcua(
        self,
        node_id: str,
        value: Any,
        status_code: int = OPCUA_STATUS_GOOD,
        source_timestamp: Optional[str] = None,
        unit: Optional[str] = None,
        device_id: Optional[str] = None,
        metric: Optional[str] = None
    ) -> List[CanonicalTag]:
        """Ingests an OPC UA DataValue reading."""
        self.total_ingested_raw += 1
        raw_tag = decode_opcua_datavalue(
            node_id=node_id,
            value=value,
            status_code=status_code,
            source_timestamp=source_timestamp,
            unit=unit,
            device_id_override=device_id,
            metric_override=metric
        )
        return self._process_tag(raw_tag)

    def ingest_sparkplug(self, topic: str, payload_dict: Dict[str, Any]) -> List[CanonicalTag]:
        """Ingests an MQTT Sparkplug B message."""
        self.total_ingested_raw += 1
        success, err, tags = self.sparkplug_tracker.handle_message(topic, payload_dict)
        if not success:
            self.total_dropped_tags += 1
            self.dropped.append({
                "proto": "sparkplug_b",
                "topic": topic,
                "reason": err,
                "raw_payload": payload_dict
            })
            return []

        accepted = []
        for t in tags:
            accepted.extend(self._process_tag(t))
        return accepted

    def ingest_coap(self, payload: Any, uri_path: str = "/telemetry") -> List[CanonicalTag]:
        """Ingests a CoAP SenML reading."""
        self.total_ingested_raw += 1
        tags = decode_senml_records(payload, uri_path=uri_path)
        accepted = []
        for t in tags:
            accepted.extend(self._process_tag(t))
        return accepted

    def _process_tag(self, tag: CanonicalTag) -> List[CanonicalTag]:
        """Validates tag through CanonicalSchemaGate."""
        val_res = CanonicalSchemaGate.validate(tag, allow_bad_quality=self.allow_bad_quality)
        if val_res.is_valid and not val_res.dropped:
            self.total_emitted_tags += 1
            self.emitted.append(tag)
            return [tag]
        else:
            self.total_dropped_tags += 1
            self.dropped.append({
                "proto": tag.source.get("proto", "unknown"),
                "tag": tag.to_dict(),
                "reason": val_res.error_reason
            })
            return []

    def export_emitted_ndjson(self) -> str:
        """Exports all accepted tags as line-delimited JSON."""
        return "\n".join(json.dumps(t.to_dict()) for t in self.emitted)

    def get_summary(self) -> Dict[str, Any]:
        return {
            "ingested_raw_messages": self.total_ingested_raw,
            "emitted_valid_tags": self.total_emitted_tags,
            "dropped_invalid_tags": self.total_dropped_tags,
            "drop_rate_pct": round((self.total_dropped_tags / max(1, self.total_emitted_tags + self.total_dropped_tags)) * 100.0, 2)
        }
