"""
decode/sparkplug.py
===================
Sparkplug B MQTT Decoder & State Machine.
Tracks session state: NBIRTH, NDATA, NDEATH, DBIRTH, DDATA, DDEATH.
Drops commands (NCMD/DCMD) and rejects NDATA before NBIRTH.
"""

import re
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timezone
from ..model import Tag, Source

SPARKPLUG_TOPIC_REGEX = re.compile(
    r"^spBv1\.0/(?P<group>[^/]+)/(?P<msg_type>NBIRTH|NDATA|NDEATH|DBIRTH|DDATA|DDEATH|NCMD|DCMD)/(?P<edge>[^/]+)(?:/(?P<device>[^/]+))?$"
)

class SparkplugDecoder:
    def __init__(self):
        # (group, edge) -> {'state': 'ONLINE', 'bdSeq': int, 'metrics': dict, 'seq': int}
        self.nodes: Dict[Tuple[str, str], Dict[str, Any]] = {}
        # (group, edge, device) -> {'state': 'ONLINE', 'metrics': dict}
        self.devices: Dict[Tuple[str, str, str], Dict[str, Any]] = {}

    def decode_message(self, topic: str, payload: Dict[str, Any]) -> Tuple[bool, Optional[str], List[Tag]]:
        """
        Decodes Sparkplug message against session state.
        Returns: (success, reject_reason, list_of_tags)
        """
        match = SPARKPLUG_TOPIC_REGEX.match(topic)
        if not match:
            return False, "malformed_topic", []

        info = match.groupdict()
        group = info["group"]
        msg_type = info["msg_type"]
        edge = info["edge"]
        device = info.get("device")

        # 1. Command topics are dropped by design (fail closed, no writes)
        if msg_type in ("NCMD", "DCMD"):
            return False, "dropped_cmd", []

        node_key = (group, edge)
        dev_key = (group, edge, device) if device else None

        metrics = payload.get("metrics", [])
        seq = payload.get("seq")
        ts_raw = payload.get("timestamp")

        if ts_raw:
            ts_iso = datetime.fromtimestamp(ts_raw / 1000.0, timezone.utc).isoformat().replace("+00:00", "Z")
        else:
            ts_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

        # 2. Session Management
        if msg_type == "NBIRTH":
            self.nodes[node_key] = {
                "state": "ONLINE",
                "bdSeq": payload.get("bdSeq", 0),
                "metrics": {m.get("name"): m for m in metrics if "name" in m},
                "last_seq": seq
            }
        elif msg_type == "NDEATH":
            if node_key in self.nodes:
                self.nodes[node_key]["state"] = "OFFLINE"
            for k in list(self.devices.keys()):
                if k[0] == group and k[1] == edge:
                    self.devices[k]["state"] = "OFFLINE"
            return True, None, []

        elif msg_type == "DBIRTH":
            if node_key not in self.nodes or self.nodes[node_key]["state"] != "ONLINE":
                return False, "ndata_before_birth", []
            self.devices[dev_key] = {
                "state": "ONLINE",
                "metrics": {m.get("name"): m for m in metrics if "name" in m}
            }
        elif msg_type == "DDEATH":
            if dev_key in self.devices:
                self.devices[dev_key]["state"] = "OFFLINE"
            return True, None, []

        elif msg_type == "NDATA":
            if node_key not in self.nodes:
                return False, "ndata_before_birth", []
            if self.nodes[node_key]["state"] == "OFFLINE":
                return False, "stale_status", []
            
            # Staleness heuristic: if NDATA arrives after a quiet gap without NBIRTH, 
            # assume the TCP session dropped (sleepy node) and reject until rebirth.
            # Default threshold: 300,000 ms (5 minutes)
            if ts_raw and self.nodes[node_key].get("last_activity"):
                elapsed = ts_raw - self.nodes[node_key]["last_activity"]
                if elapsed > 300000:
                    self.nodes[node_key]["state"] = "OFFLINE"
                    return False, "stale_status", []

            if seq is not None and self.nodes[node_key].get("last_seq") is not None:
                expected_seq = (self.nodes[node_key]["last_seq"] + 1) % 256
                if seq != expected_seq:
                    self.nodes[node_key]["state"] = "OFFLINE"
                    return False, "ndata_before_birth", []

        elif msg_type == "DDATA":
            if dev_key not in self.devices or self.devices[dev_key]["state"] != "ONLINE":
                return False, "ndata_before_birth", []
            if seq is not None and self.nodes[node_key].get("last_seq") is not None:
                expected_seq = (self.nodes[node_key]["last_seq"] + 1) % 256
                if seq != expected_seq:
                    self.nodes[node_key]["state"] = "OFFLINE"
                    self.devices[dev_key]["state"] = "OFFLINE"
                    return False, "ndata_before_birth", []

        # 3. Decode metrics to Tag objects
        target_dev_id = (device or edge).lower().replace("_", "-")
        tags = []

        for m in metrics:
            name = m.get("name")
            if not name:
                continue

            val = m.get("value")
            if val is None:
                for tk in ("float_value", "double_value", "int_value", "long_value", "boolean_value", "string_value"):
                    if tk in m:
                        val = m[tk]
                        break

            if val is None:
                continue

            # Unit resolution
            unit = None
            props = m.get("properties", {})
            if isinstance(props, dict):
                unit = props.get("engUnit") or props.get("unit")

            quality = "bad" if m.get("is_null") or m.get("is_stale") else "good"

            tag = Tag(
                device_id=target_dev_id,
                metric=name.lower().replace(" ", "_").replace("/", "_"),
                value=val,
                unit=unit,
                ts=ts_iso,
                quality=quality,
                source=Source(
                    proto="sparkplug-b",
                    topic=topic,
                    publisher_id=edge,
                    metadata={"msg_type": msg_type, "datatype": m.get("datatype")}
                ),
                seq=seq
            )
            tags.append(tag)

        if node_key in self.nodes:
            if seq is not None:
                self.nodes[node_key]["last_seq"] = seq
            if ts_raw is not None:
                self.nodes[node_key]["last_activity"] = ts_raw

        return True, None, tags
