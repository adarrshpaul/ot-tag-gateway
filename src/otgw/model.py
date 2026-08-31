"""
model.py
========
Canonical Tag and Source schemas for OT Tag Gateway.
Frozen contract across OPC UA PubSub JSON, Sparkplug B, and CoAP SenML.
"""

from typing import Optional, Literal, Union, Dict, Any
from datetime import datetime, timezone
from dataclasses import dataclass, asdict

QualityState = Literal["good", "uncertain", "bad"]
ProtocolType = Literal["opcua-pubsub-mqtt", "sparkplug-b", "coap-senml"]

@dataclass
class Source:
    proto: ProtocolType
    topic: Optional[str] = None
    publisher_id: Optional[str] = None
    node: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

@dataclass
class Tag:
    device_id: str
    metric: str
    value: Union[float, int, bool, str]
    unit: Optional[str]
    source_ts: str  # ISO-8601 UTC string from the edge node payload
    gateway_ts: str # ISO-8601 UTC string of when the gateway processed it
    quality: QualityState
    source: Source
    seq: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["source"] = self.source.to_dict()
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Tag":
        src_data = data["source"]
        src = Source(**src_data) if isinstance(src_data, dict) else src_data
        data_copy = dict(data)
        data_copy["source"] = src
        return cls(**data_copy)
