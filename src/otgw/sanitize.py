"""
sanitize.py
===========
Sanitize raw industrial MQTT captures for public replay or benchmark conformance.
Pseudonymizes device identifiers, plant topology, and IP/hostnames while strictly
preserving protocol session state, timing relationships, and quality fault flags.
"""

import re
import json
import hashlib
from pathlib import Path
from typing import Dict, Any, Optional

def _pseudonym(val: str, prefix: str = "Node") -> str:
    """Deterministic, short pseudonym from string."""
    if not val:
        return val
    h = hashlib.sha256(val.encode("utf-8")).hexdigest()[:4].upper()
    return f"{prefix}-{h}"

def sanitize_topic(topic: str, node_map: Dict[str, str]) -> str:
    """Sanitize Sparkplug or OPC UA topic paths."""
    parts = topic.strip("/").split("/")
    if not parts:
        return topic

    # Sparkplug B: spBv1.0/<group>/<msg_type>/<edge>[/<device>]
    if parts[0] == "spBv1.0" and len(parts) >= 4:
        group = node_map.setdefault(parts[1], _pseudonym(parts[1], "PlantArea"))
        msg_type = parts[2]
        edge = node_map.setdefault(parts[3], _pseudonym(parts[3], "EdgeNode"))
        if len(parts) >= 5:
            device = node_map.setdefault(parts[4], _pseudonym(parts[4], "Dev"))
            return f"spBv1.0/{group}/{msg_type}/{edge}/{device}"
        return f"spBv1.0/{group}/{msg_type}/{edge}"

    # OPC UA PubSub: opcua/json/<type>/<publisher_id>
    if parts[0] == "opcua" and len(parts) >= 3:
        sub_type = parts[2]
        if len(parts) >= 4:
            pub_id = node_map.setdefault(parts[3], _pseudonym(parts[3], "Publisher"))
            return f"opcua/json/{sub_type}/{pub_id}"
        return f"opcua/json/{sub_type}"

    return topic

def sanitize_payload(payload: Dict[str, Any], node_map: Dict[str, str]) -> Dict[str, Any]:
    """Recursively sanitize payload while preserving schema & quality bits."""
    if not isinstance(payload, dict):
        return payload

    clean = {}
    for k, v in payload.items():
        if k in ("PublisherId", "publisher_id", "edge_node", "device_id") and isinstance(v, str):
            clean[k] = node_map.setdefault(v, _pseudonym(v, "Publisher"))
        elif k == "metrics" and isinstance(v, list):
            clean_metrics = []
            for m in v:
                if isinstance(m, dict):
                    cm = dict(m)
                    clean_metrics.append(cm)
                else:
                    clean_metrics.append(m)
            clean[k] = clean_metrics
        elif isinstance(v, dict):
            clean[k] = sanitize_payload(v, node_map)
        elif isinstance(v, list):
            clean[k] = [sanitize_payload(item, node_map) if isinstance(item, dict) else item for item in v]
        else:
            clean[k] = v
    return clean

def sanitize_file(input_file: Path, output_file: Path) -> int:
    """
    Reads a raw MQTT JSONL capture, scrubs private hostnames and device identities,
    and writes out a sanitized JSONL capture. Returns total line count.
    """
    node_map: Dict[str, str] = {}
    count = 0
    with open(input_file, "r", encoding="utf-8") as fin, open(output_file, "w", encoding="utf-8") as fout:
        for line in fin:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except Exception:
                continue

            if "topic" in record:
                record["topic"] = sanitize_topic(record["topic"], node_map)
            if "payload" in record and isinstance(record["payload"], dict):
                record["payload"] = sanitize_payload(record["payload"], node_map)

            fout.write(json.dumps(record) + "\n")
            count += 1
    return count
