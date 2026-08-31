"""
schema.py
=========
Canonical Industrial IoT Tag Data Model & Validation Gate.
Frozen contract for OT telemetry normalization across OPC UA, Sparkplug B, and CoAP.
"""

from typing import Any, Optional, Dict, Literal, Union
from dataclasses import dataclass, asdict
from datetime import datetime

QualityState = Literal["good", "bad", "uncertain"]
ProtocolType = Literal["opcua", "sparkplug_b", "coap_senml"]

@dataclass
class CanonicalTag:
    """
    Canonical Industrial Tag.
    Universal representation for all field sensor metrics.
    """
    device_id: str
    metric: str
    value: Union[float, int, bool, str]
    unit: Optional[str]
    ts: str
    quality: QualityState
    source: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CanonicalTag":
        return cls(**data)


@dataclass
class TagValidationResult:
    is_valid: bool
    tag: Optional[CanonicalTag]
    error_reason: Optional[str] = None
    dropped: bool = False


class CanonicalSchemaGate:
    """
    Deterministic validation gate for incoming CanonicalTag objects.
    Rejects malformed timestamps, bad quality states, empty IDs, and type errors.
    """

    @classmethod
    def validate(cls, tag: CanonicalTag, allow_bad_quality: bool = False) -> TagValidationResult:
        if not tag.device_id or not isinstance(tag.device_id, str) or not tag.device_id.strip():
            return TagValidationResult(is_valid=False, tag=tag, error_reason="Missing or empty 'device_id'", dropped=True)

        if not tag.metric or not isinstance(tag.metric, str) or not tag.metric.strip():
            return TagValidationResult(is_valid=False, tag=tag, error_reason="Missing or empty 'metric'", dropped=True)

        if tag.value is None:
            return TagValidationResult(is_valid=False, tag=tag, error_reason="Value cannot be None", dropped=True)

        if not isinstance(tag.value, (float, int, bool, str)):
            return TagValidationResult(is_valid=False, tag=tag, error_reason=f"Unsupported value type: {type(tag.value).__name__}", dropped=True)

        # Validate timestamp format (ISO-8601 UTC)
        if not tag.ts or not isinstance(tag.ts, str):
            return TagValidationResult(is_valid=False, tag=tag, error_reason="Missing or invalid timestamp string", dropped=True)

        try:
            # Parse ISO 8601 format (supports Z or +00:00)
            clean_ts = tag.ts.replace("Z", "+00:00")
            _ = datetime.fromisoformat(clean_ts)
        except Exception as e:
            return TagValidationResult(is_valid=False, tag=tag, error_reason=f"Timestamp '{tag.ts}' is not valid ISO-8601: {e}", dropped=True)

        # Validate quality
        if tag.quality not in ("good", "bad", "uncertain"):
            return TagValidationResult(is_valid=False, tag=tag, error_reason=f"Invalid quality state: '{tag.quality}'", dropped=True)

        if tag.quality != "good" and not allow_bad_quality:
            return TagValidationResult(is_valid=False, tag=tag, error_reason=f"Quality is '{tag.quality}' (rejected from clean telemetry stream)", dropped=True)

        # Validate source
        if not isinstance(tag.source, dict) or "proto" not in tag.source:
            return TagValidationResult(is_valid=False, tag=tag, error_reason="Missing 'source' or 'source.proto' dictionary", dropped=True)

        if tag.source["proto"] not in ("opcua", "sparkplug_b", "coap_senml"):
            return TagValidationResult(is_valid=False, tag=tag, error_reason=f"Unknown source protocol: {tag.source.get('proto')}", dropped=True)

        return TagValidationResult(is_valid=True, tag=tag, error_reason=None, dropped=False)
