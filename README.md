# OT Tag Gateway (`ot-tag-gateway`)

> **Problem:** After a wireless reconnect, Sparkplug `NDATA` can show up with no `NBIRTH`. Historians store the last kg/s as live. Alarms lie.  
> **What this does:** Replay the dump. Keep a tag only if identity, time, and quality check out. Print why the rest died.  
> **Proof:** `14` accepted / `15` rejected on frozen fixtures. `ndata_before_birth` is a first-class reason.  
> **Try:** `git clone https://github.com/adarrshpaul/ot-tag-gateway && cd ot-tag-gateway && PYTHONPATH=. python3 -m unittest discover -s tests -p "test_*.py" && ./scripts/demo.sh`

[![Protocols](https://img.shields.io/badge/Protocols-OPC%20UA%20%7C%20Sparkplug%20B%20%7C%20CoAP-blue.svg)](#)
[![Validation](https://img.shields.io/badge/Gate-Fail--Closed%20Quality%20Gate-green.svg)](#)
[![Tests](https://img.shields.io/badge/Tests-46%20Passing-brightgreen.svg)](#)
[![License](https://img.shields.io/badge/License-MIT-orange.svg)](LICENSE)

---

## 🎯 The Industrial Gap

In plant telemetry, sensor hops and radio reconnects cause corrupted time-series data:
* A flow meter speaks **OPC UA TCP / PubSub JSON**.
* A vibration transmitter speaks **MQTT Sparkplug B**.
* A wireless sensor speaks **CoAP / SenML** (RFC 8428).

When glue scripts attempt ad-hoc normalization, un-birthed MQTT messages, stale status codes, and implicit type coercions cause ghost alarms in downstream SCADA and cloud historians.

**Our Approach**: A 100% deterministic normalizer with **zero LLMs and zero writes to the controller**. Protocol decoders parse the wire; the schema gate rejects bad quality bits, malformed timestamps, and out-of-order Sparkplug sessions.

---

## 🏗️ Architecture

```
OPC UA TCP  ──────┐
Sparkplug B ──────┼─► Deterministic Decoders ─► CanonicalTag ─► Schema & Quality Gate ─► NDJSON / Telemetry Stream
CoAP SenML  ──────┘                                                    │
                                                                 [FAIL / REJECT]
                                                                       │
                                                                       ▼
                                                          Drop & Log Rejection Reason
```

---

## 📋 Canonical Tag Specification

Every field telemetry reading is normalized to this frozen contract:

```json
{
  "device_id": "flow-21",
  "metric": "mass_flow",
  "value": 12.4,
  "unit": "kg/s",
  "ts": "2026-08-31T03:30:00Z",
  "quality": "good",
  "source": {
    "proto": "opcua",
    "node": "ns=2;s=FT21.MassFlow",
    "status_code": "0x0"
  }
}
```

---

## 🛡️ Deterministic Rejection Rules

| Violation Category | Protocol Condition | Gateway Behavior |
| :--- | :--- | :--- |
| **Bad Quality Bit** | OPC UA StatusCode `0x80000000` (Bad) or Sparkplug `is_stale: true` | **DROPPED** (Filtered from clean stream) |
| **Un-Birthed Session** | Sparkplug B `NDATA` received prior to active `NBIRTH` | **REJECTED** (`Session Error: NDATA before NBIRTH`) |
| **Malformed Timestamp** | Non-ISO-8601 string or invalid UTC offset | **DROPPED** (`Invalid timestamp format`) |
| **Missing Identity** | Empty or whitespace-only `device_id` / `metric` | **DROPPED** (`Missing device_id`) |
---

## 🔒 Constraints

OT + AI rules (CISA/ASD principles, Aug 2026 S7 advisory, PLCBench): see [DESIGN-CONSTRAINTS.md](DESIGN-CONSTRAINTS.md).  
**This process decodes and validates tags. It does not write to a PLC.**

---

## ⚡ 10-Second Quickstart

### 1. Clone and Run the Test Suite (46 Tests Passing)
```bash
git clone https://github.com/adarrshpaul/ot-tag-gateway.git
cd ot-tag-gateway
PYTHONPATH=. python3 -m unittest discover -s tests -p "test_*.py"
```

### 2. Run Fixture Replay & Generate Telemetry Logs
```bash
PYTHONPATH=src python3 -m otgw.cli replay fixtures/ \
  --out eval/last_run.json \
  --tags-out out/tags.jsonl \
  --rejects-out out/rejects.jsonl
```

### 3. Run the 3-Minute Interview Demo Walkthrough
```bash
./scripts/demo.sh
```

### 4. Query the Operator Explanation Layer
```bash
PYTHONPATH=src python3 -m otgw.cli explain ndata_before_birth
```
*Output:*
```text
Reason:   ndata_before_birth
Summary:  Sparkplug NDATA received before active NBIRTH session.
Action:   Sensor/radio reconnected without publishing a birth certificate. Do not forward this sample to historian until NBIRTH arrives.
Protocol: sparkplug-b
```

---

## 📜 License
MIT License. Built for deterministic, fail-closed industrial IoT telemetry normalization.
