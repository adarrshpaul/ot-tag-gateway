"""
decoders/sparkplug.py
=====================
MQTT Sparkplug B (ISO/IEC 20237) Session Manager & Payload Decoder.
Enforces strict Sparkplug B state machine:
  - Tracks active NBIRTH / DBIRTH certificates.
  - REJECTS NDATA / DDATA payloads received prior to NBIRTH.
  - Decodes Protobuf metric definitions into CanonicalTag records.
"""

import re
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timezone
from ..schema import CanonicalTag

SPARKPLUG_TOPIC_REGEX = re.compile(
    r"^spBv1\.0/(?P<group_id>[^/]+)/(?P<msg_type>NBIRTH|NDATA|NDEATH|DBIRTH|DDATA|DDEATH|NCMD|DCMD)/(?P<edge_node_id>[^/]+)(?:/(?P<device_id>[^/]+))?$"
)

class SparkplugSessionTracker:
    """
    Tracks state of edge nodes and devices across Sparkplug B sessions.
    Guarantees that no telemetry (NDATA/DDATA) is ingested without an active NBIRTH/DBIRTH.
    """
    def __init__(self):
        # Maps (group_id, edge_node_id) -> {'state': 'ONLINE', 'bdSeq': int, 'metrics': dict, 'seq': int}
        self.node_sessions: Dict[Tuple[str, str], Dict[str, Any]] = {}
        # Maps (group_id, edge_node_id, device_id) -> {'state': 'ONLINE', 'metrics': dict}
        self.device_sessions: Dict[Tuple[str, str, str], Dict[str, Any]] = {}

    def is_node_online(self, group_id: str, edge_node_id: str) -> bool:
        return self.node_sessions.get((group_id, edge_node_id), {}).get("state") == "ONLINE"

    def is_device_online(self, group_id: str, edge_node_id: str, device_id: str) -> bool:
        if not self.is_node_online(group_id, edge_node_id):
            return False
        return self.device_sessions.get((group_id, edge_node_id, device_id), {}).get("state") == "ONLINE"

    def handle_message(self, topic: str, payload_dict: Dict[str, Any]) -> Tuple[bool, Optional[str], List[CanonicalTag]]:
        """
        Validates message against session state and decodes metrics into CanonicalTag records.
        Returns: (success, error_reason_if_any, list_of_canonical_tags)
        """
        match = SPARKPLUG_TOPIC_REGEX.match(topic)
        if not match:
            return False, f"Malformed Sparkplug B topic: '{topic}'", []

        info = match.groupdict()
        group_id = info["group_id"]
        msg_type = info["msg_type"]
        edge_node_id = info["edge_node_id"]
        device_id = info.get("device_id")

        metrics_raw = payload_dict.get("metrics", [])
        seq = payload_dict.get("seq", 0)
        timestamp_ms = payload_dict.get("timestamp")

        # Derive ISO timestamp
        if timestamp_ms:
            ts_iso = datetime.fromtimestamp(timestamp_ms / 1000.0, timezone.utc).isoformat().replace("+00:00", "Z")
        else:
            ts_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

        # 1. State Transitions & Session Enforcement
        node_key = (group_id, edge_node_id)
        if msg_type == "NBIRTH":
            # Node Birth: initializes node session
            self.node_sessions[node_key] = {
                "state": "ONLINE",
                "bdSeq": payload_dict.get("bdSeq", 0),
                "metrics": {m.get("name"): m for m in metrics_raw if "name" in m},
                "last_seq": seq
            }
        elif msg_type == "NDEATH":
            # Node Death: invalidates node and all associated devices
            if node_key in self.node_sessions:
                self.node_sessions[node_key]["state"] = "OFFLINE"
            for k in list(self.device_sessions.keys()):
                if k[0] == group_id and k[1] == edge_node_id:
                    self.device_sessions[k]["state"] = "OFFLINE"
            return True, None, []

        elif msg_type == "DBIRTH":
            # Device Birth: requires node to be online
            if not self.is_node_online(group_id, edge_node_id):
                return False, f"DBIRTH rejected: Edge Node '{edge_node_id}' is not online (missing NBIRTH)", []
            dev_key = (group_id, edge_node_id, device_id)
            self.device_sessions[dev_key] = {
                "state": "ONLINE",
                "metrics": {m.get("name"): m for m in metrics_raw if "name" in m}
            }

        elif msg_type == "DDEATH":
            dev_key = (group_id, edge_node_id, device_id)
            if dev_key in self.device_sessions:
                self.device_sessions[dev_key]["state"] = "OFFLINE"
            return True, None, []

        elif msg_type == "NDATA":
            # Node Data: Strictly requires active NBIRTH
            if not self.is_node_online(group_id, edge_node_id):
                return False, f"Session Error: NDATA received before NBIRTH for Node '{edge_node_id}' (rejected)", []

        elif msg_type == "DDATA":
            # Device Data: Strictly requires active DBIRTH
            if not self.is_device_online(group_id, edge_node_id, device_id):
                return False, f"Session Error: DDATA received before DBIRTH for Device '{device_id}' (rejected)", []

        # 2. Decode Metrics into CanonicalTag list
        target_device = device_id or edge_node_id
        tags = []
        for m in metrics_raw:
            name = m.get("name")
            if not name:
                continue

            # Extract primitive value across Sparkplug datatypes
            val = m.get("value")
            if val is None:
                # Check for explicit typed values if dictionary structure
                for type_key in ("float_value", "double_value", "int_value", "long_value", "boolean_value", "string_value"):
                    if type_key in m:
                        val = m[type_key]
                        break

            if val is None:
                continue

            # Sparkplug metric properties / unit
            unit = None
            properties = m.get("properties", {})
            if isinstance(properties, dict):
                unit = properties.get("engUnit") or properties.get("unit")

            # Determine quality: Sparkplug metrics with is_null or error status
            quality = "bad" if m.get("is_null", False) or m.get("is_stale", False) else "good"

            tag = CanonicalTag(
                device_id=target_device.lower().replace("_", "-"),
                metric=name.lower().replace(" ", "_").replace("/", "_"),
                value=val,
                unit=unit,
                ts=ts_iso,
                quality=quality,
                source={
                    "proto": "sparkplug_b",
                    "topic": topic,
                    "msg_type": msg_type,
                    "datatype": m.get("datatype", "unknown")
                }
            )
            tags.append(tag)

        return True, None, tags
