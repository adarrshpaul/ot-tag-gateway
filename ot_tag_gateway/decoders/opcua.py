"""
decoders/opcua.py
=================
OPC UA TCP DataValue Decoder & NodeId Parser.
Normalizes OPC UA MonitoredItem / Read responses into CanonicalTag objects.
Handles StatusCode quality bits (Good, Bad, Uncertain) and SourceTimestamps.
"""

from typing import Dict, Any, Optional
from datetime import datetime, timezone
from ..schema import CanonicalTag

# OPC UA Standard Status Codes (Common subsets)
OPCUA_STATUS_GOOD = 0x00000000
OPCUA_STATUS_UNCERTAIN = 0x40000000
OPCUA_STATUS_BAD_MASK = 0x80000000

def parse_node_id(node_id: str) -> Dict[str, str]:
    """
    Parses standard OPC UA NodeId format:
    e.g. 'ns=2;s=FT21.MassFlow' -> {'ns': '2', 's': 'FT21.MassFlow'}
         'ns=1;i=1001'           -> {'ns': '1', 'i': '1001'}
    """
    parts = node_id.split(";")
    res = {}
    for p in parts:
        if "=" in p:
            k, v = p.split("=", 1)
            res[k.strip()] = v.strip()
    return res

def decode_opcua_datavalue(
    node_id: str,
    value: Any,
    status_code: int = OPCUA_STATUS_GOOD,
    source_timestamp: Optional[str] = None,
    unit: Optional[str] = None,
    device_id_override: Optional[str] = None,
    metric_override: Optional[str] = None
) -> CanonicalTag:
    """
    Decodes an OPC UA DataValue reading into a CanonicalTag.
    """
    parsed_id = parse_node_id(node_id)
    raw_identifier = parsed_id.get("s") or parsed_id.get("i") or node_id

    # Derive device_id and metric from standard hierarchical NodeIds (e.g. "FT21.MassFlow")
    if "." in raw_identifier:
        dev_part, metric_part = raw_identifier.split(".", 1)
    else:
        dev_part = raw_identifier
        metric_part = "value"

    device_id = device_id_override or dev_part.lower().replace("_", "-")
    metric = metric_override or metric_part.lower()

    # Determine Quality from Status Code
    if status_code == OPCUA_STATUS_GOOD:
        quality = "good"
    elif status_code & OPCUA_STATUS_BAD_MASK:
        quality = "bad"
    elif status_code & OPCUA_STATUS_UNCERTAIN:
        quality = "uncertain"
    else:
        quality = "good"

    # Timestamp handling: Use SourceTimestamp if present, fallback to UTC now
    if source_timestamp:
        ts = source_timestamp
    else:
        ts = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

    return CanonicalTag(
        device_id=device_id,
        metric=metric,
        value=value,
        unit=unit,
        ts=ts,
        quality=quality,
        source={
            "proto": "opcua",
            "node": node_id,
            "status_code": hex(status_code)
        }
    )
