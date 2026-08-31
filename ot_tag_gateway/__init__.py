"""
ot_tag_gateway
==============
Deterministic Multi-Protocol OT Telemetry Gateway.
Decodes OPC UA, MQTT Sparkplug B, and CoAP SenML into a single Canonical Tag schema.
"""

__version__ = "0.1.0"
__author__ = "Adarrsh Paul"

from .schema import CanonicalTag, CanonicalSchemaGate, TagValidationResult
from .gateway import OTTagGateway
from .decoders.opcua import decode_opcua_datavalue
from .decoders.sparkplug import SparkplugSessionTracker
from .decoders.coap_senml import decode_senml_records

__all__ = [
    "CanonicalTag",
    "CanonicalSchemaGate",
    "TagValidationResult",
    "OTTagGateway",
    "decode_opcua_datavalue",
    "SparkplugSessionTracker",
    "decode_senml_records"
]
