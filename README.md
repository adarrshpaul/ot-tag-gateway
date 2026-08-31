# OT Tag Gateway (`ot-tag-gateway`)

> **Deterministic Multi-Protocol OT Telemetry Gateway.**  
> *Decodes OPC UA TCP, MQTT Sparkplug B, and CoAP SenML into a single canonical tag model; drops anything that fails schema, timestamps, or session state.*

[![Protocols](https://img.shields.io/badge/Protocols-OPC%20UA%20%7C%20Sparkplug%20B%20%7C%20CoAP-blue.svg)](#)
[![Validation](https://img.shields.io/badge/Gate-Deterministic%20Quality%20Gate-green.svg)](#)
[![Tests](https://img.shields.io/badge/Tests-12%2F12%20Passing-brightgreen.svg)](#)
[![License](https://img.shields.io/badge/License-MIT-orange.svg)](LICENSE)

---

## 🎯 The Problem

Industrial plant sensors and transmitters speak fragmented, incompatible wire protocols:
* A flow meter speaks **OPC UA TCP**.
* A vibration transmitter speaks **MQTT Sparkplug B**.
* A battery-powered ambient sensor speaks **CoAP / SenML** (RFC 8428).

Downstream alarm, time-series, and digital twin services need **one clean, validated JSON tag schema**. When glue scripts (e.g. Node-RED) attempt ad-hoc parsing, implicit type errors, missing timestamps, and unbirthed MQTT messages cause corrupted alarms.

**Our Approach**: A 100% deterministic gateway with **zero LLMs in the decode path**. Protocol decoders parse the wire; the schema gate rejects bad quality bits, malformed timestamps, and out-of-order Sparkplug sessions.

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

### 1. Run the Multi-Protocol Fixture Ingestion
```bash
# Ingest OPC UA, Sparkplug B, and CoAP SenML fixture payloads
python3 -m ot_tag_gateway.cli run --fixture all
```

*Output:*
```text
========================================================================
🏭 OT TAG GATEWAY — DETERMINISTIC MULTI-PROTOCOL INGESTION RUNNER
========================================================================

► [1/3] Processing OPC UA TCP Fixtures...
  ✓ Ingested Good OPC UA DataValue: Node: 'ns=2;s=FT21.MassFlow' -> 1 tag emitted
  ⚠ Gate Dropped Bad Quality OPC UA DataValue: Node: 'ns=2;s=FT21.MassFlow' (StatusCode 0x80000000)

► [2/3] Processing MQTT Sparkplug B Fixtures...
  ✓ Session Established (NBIRTH): Topic: 'spBv1.0/FactoryA/NBIRTH/Line1_EdgeNode' -> 2 tags registered
  ✓ Telemetry Ingested (NDATA): Topic: 'spBv1.0/FactoryA/NDATA/Line1_EdgeNode' -> 1 tags emitted
  ✗ Gate REJECTED NDATA Before NBIRTH: Topic: 'spBv1.0/FactoryA/NDATA/Unregistered_Node_99' (Session missing)

► [3/3] Processing CoAP SenML RFC 8428 Fixtures...
  ✓ Unpacked SenML Record Array: 2 channel tags emitted

------------------------------------------------------------------------
📊 GATEWAY TELEMETRY SUMMARY:
  • Raw Messages Ingested : 6
  • Valid Tags Emitted    : 6
  • Invalid Tags Dropped  : 2
  • Quality Rejection Rate: 25.0%
------------------------------------------------------------------------
```

### 2. Run Automated Test Suite
```bash
python3 -m unittest discover -s tests -p "test_*.py"
```
*Result: `Ran 12 tests in 0.001s — OK`*

---

## 📜 License
MIT License. Built for deterministic, reliable industrial IoT telemetry normalization.
