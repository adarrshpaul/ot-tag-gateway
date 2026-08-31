"""
decode/opcua_pubsub_mqtt.py
===========================
OPC UA PubSub JSON over MQTT Decoder (IEC 62541-14).
Handles topic trees: opcua/json/{data,status,metadata}/...
Drops action topics (opcua/json/action/...) and enforces metadata-before-data.
"""

from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timezone
from ..model import Tag, Source

class OpcUaPubSubDecoder:
    def __init__(self, require_metadata: bool = True):
        self.require_metadata = require_metadata
        # publisher_id -> DataSetMetaData dict
        self.metadata_store: Dict[str, Dict[str, Any]] = {}
        # publisher_id -> status ('Operational', 'Error', 'Shutdown')
        self.publisher_status: Dict[str, str] = {}

    def decode_message(self, topic: str, payload: Dict[str, Any]) -> Tuple[bool, Optional[str], List[Tag]]:
        """
        Decodes OPC UA JSON NetworkMessage.
        Returns: (success, reject_reason, list_of_tags)
        """
        parts = topic.strip("/").split("/")
        if len(parts) < 3 or parts[0] != "opcua" or parts[1] != "json":
            return False, "malformed_topic", []

        sub_tree = parts[2]  # data, status, metadata, action

        # 1. Drop action topics (write / RPC path)
        if sub_tree == "action":
            return False, "dropped_action", []

        # 2. Metadata topic
        if sub_tree == "metadata":
            pub_id = payload.get("PublisherId") or (parts[3] if len(parts) > 3 else "default_pub")
            meta = payload.get("DataSetMetaData") or payload
            self.metadata_store[pub_id] = meta
            self.publisher_status[pub_id] = "Operational"
            return True, None, []

        # 3. Status topic
        if sub_tree == "status":
            pub_id = payload.get("PublisherId") or (parts[3] if len(parts) > 3 else "default_pub")
            status_val = payload.get("Status", "Operational")
            self.publisher_status[pub_id] = status_val
            return True, None, []

        # 4. Data topic
        if sub_tree == "data":
            pub_id = payload.get("PublisherId") or (parts[3] if len(parts) > 3 else "default_pub")

            # Check status
            if self.publisher_status.get(pub_id) in ("Error", "Shutdown", "Offline"):
                return False, "stale_status", []

            # Enforce metadata-before-data if required
            if self.require_metadata and pub_id not in self.metadata_store:
                return False, "missing_metadata", []

            meta = self.metadata_store.get(pub_id, {})
            field_meta_map = {f.get("Name"): f for f in meta.get("Fields", []) if "Name" in f}

            # Extract DataSetMessages (single or array)
            ds_messages = payload.get("Messages") or payload.get("DataSetMessages")
            if not ds_messages:
                # Single message format
                ds_messages = [payload]

            tags = []
            for ds in ds_messages:
                payload_fields = ds.get("Payload") or ds.get("Fields") or ds
                ts_str = ds.get("SourceTimestamp") or payload.get("Timestamp")
                
                if not ts_str:
                    return False, "missing_timestamp", []

                # Clean timestamp to ISO UTC
                try:
                    _ = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
                    ts_iso = ts_str
                except Exception:
                    return False, "invalid_timestamp", []

                gateway_ts_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

                # DataSet status check
                status_code = ds.get("StatusCode", 0)
                if isinstance(status_code, int):
                    if status_code & 0x80000000:
                        ds_quality = "bad"
                    elif status_code & 0x40000000:
                        ds_quality = "uncertain"
                    else:
                        ds_quality = "good"
                else:
                    ds_quality = "good"

                # Parse individual fields
                if isinstance(payload_fields, dict):
                    for field_name, field_val in payload_fields.items():
                        if field_name in ("PublisherId", "DataSetWriterId", "SourceTimestamp", "StatusCode", "Messages", "Payload"):
                            continue

                        # Extract value and status if nested
                        raw_val = field_val
                        field_quality = ds_quality
                        unit = None

                        if isinstance(field_val, dict):
                            raw_val = field_val.get("Value", field_val.get("value"))
                            if "StatusCode" in field_val:
                                f_sc = field_val["StatusCode"]
                                if isinstance(f_sc, int):
                                    if f_sc & 0x80000000:
                                        field_quality = "bad"
                                    elif f_sc & 0x40000000:
                                        field_quality = "uncertain"

                        # Check metadata for unit
                        if field_name in field_meta_map:
                            f_info = field_meta_map[field_name]
                            unit = f_info.get("EngineeringUnit") or f_info.get("Unit")

                        if raw_val is None:
                            continue

                        dev_id = pub_id.lower().replace("_", "-")
                        metric = field_name.lower().replace(" ", "_")

                        tags.append(Tag(
                            device_id=dev_id,
                            metric=metric,
                            value=raw_val,
                            unit=unit,
                            source_ts=ts_iso,
                            gateway_ts=gateway_ts_iso,
                            quality=field_quality,
                            source=Source(
                                proto="opcua-pubsub-mqtt",
                                topic=topic,
                                publisher_id=pub_id,
                                node=field_name
                            )
                        ))

            return True, None, tags

        return False, "unknown_subtree", []
