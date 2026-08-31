"""
decode/coap_senml.py
====================
CoAP SenML RFC 8428 JSON Decoder.
Unpacks SenML record arrays: bn, bt, bu, n, u, v, t into Tag objects.
Rejects missing timestamps, missing metric names, and empty arrays.
"""

from typing import Dict, Any, List, Union, Optional, Tuple
from datetime import datetime, timezone
from ..model import Tag, Source

class CoapSenmlDecoder:
    def decode_payload(
        self,
        payload: Union[List[Dict[str, Any]], Dict[str, Any]],
        uri_path: str = "/dev/flow-21/senml"
    ) -> Tuple[bool, Optional[str], List[Tag]]:
        """
        Decodes SenML JSON array.
        Returns: (success, reject_reason, list_of_tags)
        """
        records = payload if isinstance(payload, list) else [payload]
        if not records or len(records) == 0:
            return False, "empty_senml_array", []

        base_name = ""
        base_time = 0.0
        base_unit = None
        tags = []

        # Derive device_id from URI path if present (e.g. /dev/flow-21/senml -> flow-21)
        path_parts = uri_path.strip("/").split("/")
        uri_dev_id = path_parts[1] if len(path_parts) > 1 and path_parts[0] in ("dev", "sensors") else "coap-sensor"

        now_epoch = datetime.now(timezone.utc).timestamp()

        for r in records:
            if "bn" in r:
                base_name = r["bn"]
            if "bt" in r:
                base_time = float(r["bt"])
            if "bu" in r:
                base_unit = r["bu"]

            metric_name = r.get("n")
            if not metric_name and not base_name:
                return False, "missing_metric", []

            full_metric = f"{base_name}{metric_name or 'value'}".strip("/")

            # Check value
            val = None
            for vk in ("v", "bv", "sv", "ov"):
                if vk in r:
                    val = r[vk]
                    break

            if val is None:
                continue

            unit = r.get("u", base_unit)

            # Check timestamp
            if "t" not in r and base_time == 0.0:
                return False, "missing_timestamp", []

            rel_time = float(r.get("t", 0.0))
            resolved_epoch = (base_time + rel_time) if (base_time + rel_time) > 1000000000 else (now_epoch + rel_time)
            ts_iso = datetime.fromtimestamp(resolved_epoch, timezone.utc).isoformat().replace("+00:00", "Z")
            gateway_ts_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

            # Determine device_id
            if "/" in full_metric:
                dev_id, m_name = full_metric.split("/", 1)
            else:
                dev_id = uri_dev_id
                m_name = full_metric

            tags.append(Tag(
                device_id=dev_id.lower().replace("_", "-"),
                metric=m_name.lower().replace("/", "_"),
                value=val,
                unit=unit,
                source_ts=ts_iso,
                gateway_ts=gateway_ts_iso,
                quality="good",
                source=Source(
                    proto="coap-senml",
                    node=full_metric,
                    metadata={"uri_path": uri_path}
                )
            ))

        return True, None, tags
