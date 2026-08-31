# Industrial Telemetry Rejection Digest

**Shift Handover Summary**

| Reason Code | Occurrences | Affected Devices / Sources | Operator Action Directive |
| :--- | :--- | :--- | :--- |
| **`missing_timestamp`** | 1 | `04_bad_missing_time.json` | Payload omitted source timestamp. Gateway refuses to synthesize artificial timestamps on read path. |
| **`empty_senml_array`** | 1 | `05_bad_empty_array.json` | Constrained sensor emitted zero measurement channels. Discard empty frame. |
| **`missing_metadata`** | 3 | `UnregisteredFlow99`, `bad_quality_sensor.json`, `good_flow_meter.json` | Publisher omitted field metadata. Anonymous field mappings are rejected per Part 14 strict typing. |
| **`stale_status`** | 4 | `FlowMeter21`, `08_bad_quality_metric.json` | Publisher marked inactive or node death received. Discard samples until node reports operational. |
| **`dropped_action`** | 1 | `07_action_topic.json` | Write/RPC topic dropped immediately. Gateway contains zero write symbols. |
| **`ndata_before_birth`** | 4 | `03_ndata_before_birth.json`, `03_rejected_ndata_no_birth.json`, `05_dbirth_valid.json`, `06_ddata_unborn_dev.json` | Sensor/radio reconnected without publishing a birth certificate. Do not forward this sample to historian until NBIRTH arrives. |
| **`dropped_cmd`** | 1 | `07_ncmd_drop.json` | Write command dropped immediately. Gateway is compile-time read-only to prevent bidirectional control paths. |

---
### 📊 Final Telemetry Quality Metrics
- **Accepted & Emitted Tags (`decoded_ok`):** `14`
- **Dropped & Rejected Messages (`rejected`):** `15`
- **Fail-Closed Safety Policy:** `Active (Zero Write Symbols)`
