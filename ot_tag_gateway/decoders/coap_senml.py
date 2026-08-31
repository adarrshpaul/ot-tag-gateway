"""
decoders/coap_senml.py
======================
CoAP RFC 8428 Sensor Measurement Lists (SenML) JSON/CBOR Decoder.
Unpacks multi-channel constrained sensor frames into individual CanonicalTag records.
Resolves Base Name (bn), Base Time (bt), Base Unit (bu), and relative timestamps.
"""

from typing import Dict, Any, List, Union
from datetime import datetime, timezone
from ..schema import CanonicalTag

def decode_senml_records(
    payload: Union[List[Dict[str, Any]], Dict[str, Any]],
    uri_path: str = "/telemetry"
) -> List[CanonicalTag]:
    """
    Decodes an RFC 8428 SenML record pack into a list of CanonicalTag objects.
    """
    records = payload if isinstance(payload, list) else [payload]
    
    base_name = ""
    base_time = 0.0
    base_unit = None
    
    tags = []
    now_epoch = datetime.now(timezone.utc).timestamp()

    for r in records:
        # 1. Update Base Parameters if present
        if "bn" in r:
            base_name = r["bn"]
        if "bt" in r:
            base_time = float(r["bt"])
        if "bu" in r:
            base_unit = r["bu"]

        # 2. Extract relative attributes
        metric_name = r.get("n", "value")
        full_name = f"{base_name}{metric_name}".strip("/")

        # Value resolution: v (numeric), bv (boolean), sv (string), ov (opaque)
        val = None
        for v_key in ("v", "bv", "sv", "ov"):
            if v_key in r:
                val = r[v_key]
                break

        if val is None:
            continue

        unit = r.get("u", base_unit)

        # Time resolution: relative t + bt
        rel_time = float(r.get("t", 0.0))
        resolved_epoch = (base_time + rel_time) if (base_time + rel_time) > 1000000000 else (now_epoch + rel_time)
        ts_iso = datetime.fromtimestamp(resolved_epoch, timezone.utc).isoformat().replace("+00:00", "Z")

        # Derive device_id and metric from full_name (e.g. "flow-21/mass_flow" -> device_id: "flow-21", metric: "mass_flow")
        if "/" in full_name:
            dev_id, metric = full_name.split("/", 1)
        elif ":" in full_name:
            dev_id, metric = full_name.rsplit(":", 1)
        else:
            dev_id = full_name
            metric = "reading"

        tag = CanonicalTag(
            device_id=dev_id.lower().replace("_", "-"),
            metric=metric.lower().replace("/", "_"),
            value=val,
            unit=unit,
            ts=ts_iso,
            quality="good",
            source={
                "proto": "coap_senml",
                "uri_path": uri_path,
                "senml_name": full_name
            }
        )
        tags.append(tag)

    return tags
