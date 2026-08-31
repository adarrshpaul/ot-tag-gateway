"""
gate.py
=======
Validation & Safety Quality Gate for Canonical Tags.
Rejects missing timestamps, empty identifiers, bad quality bits, and type errors.
"""

from typing import Optional
from dataclasses import dataclass
from datetime import datetime
from .model import Tag

@dataclass
class GateResult:
    is_valid: bool
    tag: Optional[Tag]
    reject_reason: Optional[str] = None
    dropped: bool = False

class TagGate:
    """
    Deterministic validation gate for incoming Tag records.
    """
    @classmethod
    def validate(cls, tag: Tag, allow_bad_quality: bool = False) -> GateResult:
        if not tag.device_id or not isinstance(tag.device_id, str) or not tag.device_id.strip():
            return GateResult(is_valid=False, tag=tag, reject_reason="missing_device_id", dropped=True)

        if not tag.metric or not isinstance(tag.metric, str) or not tag.metric.strip():
            return GateResult(is_valid=False, tag=tag, reject_reason="missing_metric", dropped=True)

        if tag.value is None:
            return GateResult(is_valid=False, tag=tag, reject_reason="null_value", dropped=True)

        if not isinstance(tag.value, (float, int, bool, str)):
            return GateResult(is_valid=False, tag=tag, reject_reason="unsupported_type", dropped=True)

        # Validate timestamp
        if not tag.source_ts or not isinstance(tag.source_ts, str):
            return GateResult(is_valid=False, tag=tag, reject_reason="invalid_timestamp", dropped=True)

        try:
            clean_ts = tag.source_ts.replace("Z", "+00:00")
            _ = datetime.fromisoformat(clean_ts)
        except Exception:
            return GateResult(is_valid=False, tag=tag, reject_reason="invalid_timestamp", dropped=True)

        # Validate quality
        if tag.quality not in ("good", "uncertain", "bad"):
            return GateResult(is_valid=False, tag=tag, reject_reason="invalid_quality_state", dropped=True)

        if tag.quality == "bad" and not allow_bad_quality:
            return GateResult(is_valid=False, tag=tag, reject_reason="bad_quality", dropped=True)

        return GateResult(is_valid=True, tag=tag, reject_reason=None, dropped=False)
