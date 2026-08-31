"""
explain.py
==========
Deterministic Operator Explanation Layer for Rejected Industrial Telemetry.
Maps strict failure taxonomy codes to concrete operator diagnostic actions.
No hallucinated text, no speculative narratives.
"""

from typing import Dict, Any

TAXONOMY: Dict[str, Dict[str, str]] = {
    "ndata_before_birth": {
        "summary": "Sparkplug NDATA received before active NBIRTH session.",
        "action": "Sensor/radio reconnected without publishing a birth certificate. Do not forward this sample to historian until NBIRTH arrives.",
        "protocol": "sparkplug-b"
    },
    "invalid_sequence": {
        "summary": "Sparkplug sequence number reset or skipped.",
        "action": "Session state compromised due to broken TCP connection or dropped frame. Reject until edge rebirths.",
        "protocol": "sparkplug-b"
    },
    "missing_metadata": {
        "summary": "OPC UA PubSub DataSetMessage received without prior DataSetMetaData.",
        "action": "Publisher omitted field metadata. Anonymous field mappings are rejected per Part 14 strict typing.",
        "protocol": "opcua-pubsub-mqtt"
    },
    "stale_status": {
        "summary": "Telemetry received from an edge node in Shutdown/Error/Offline status.",
        "action": "Publisher marked inactive or node death received. Discard samples until node reports operational.",
        "protocol": "all"
    },
    "dropped_cmd": {
        "summary": "NCMD / DCMD write payload detected on telemetry ingestion path.",
        "action": "Write command dropped immediately. Gateway is compile-time read-only to prevent bidirectional control paths.",
        "protocol": "Sparkplug B (Spec Part 3.4)"
    },
    "dropped_action": {
        "summary": "Action message (opcua/json/action/#) received on telemetry broker.",
        "action": "Write/RPC topic dropped immediately. Gateway contains zero write symbols.",
        "protocol": "opcua-pubsub-mqtt"
    },
    "bad_quality": {
        "summary": "Sensor hardware quality bit is bad (e.g. StatusCode 0x80000000 or is_stale: true).",
        "action": "Field instrument flagged measurement as degraded or bad. Do not forward this sample to alarm services.",
        "protocol": "all"
    },
    "missing_timestamp": {
        "summary": "Source timestamp missing or unparseable.",
        "action": "Payload omitted source timestamp. Gateway refuses to synthesize artificial timestamps on read path.",
        "protocol": "all"
    },
    "invalid_timestamp": {
        "summary": "Timestamp string is not valid ISO-8601 UTC.",
        "action": "Correct publisher clock format to RFC 3339 / ISO-8601 UTC.",
        "protocol": "all"
    },
    "missing_device_id": {
        "summary": "Device ID or Publisher ID is empty or whitespace.",
        "action": "Verify publisher naming convention. Gateway requires explicit device identity.",
        "protocol": "all"
    },
    "empty_senml_array": {
        "summary": "CoAP SenML payload contains an empty record array [].",
        "action": "Constrained sensor emitted zero measurement channels. Discard empty frame.",
        "protocol": "coap-senml"
    },
    "missing_metric": {
        "summary": "Record omitted both metric name (n) and base name (bn).",
        "action": "SenML record must specify 'n' or 'bn'.",
        "protocol": "coap-senml"
    },
    "unsupported_type": {
        "summary": "Metric value type is not a valid primitive (float, int, bool, str).",
        "action": "Verify sensor data type encoding.",
        "protocol": "all"
    }
}

def explain_reject(reason: str) -> Dict[str, str]:
    """
    Returns operator diagnostic explanation for a given reject reason code.
    Raises KeyError if reason is not in registered taxonomy.
    """
    if reason not in TAXONOMY:
        raise KeyError(f"Unknown reject reason code: '{reason}'. Must be one of {list(TAXONOMY.keys())}")
    return TAXONOMY[reason]
