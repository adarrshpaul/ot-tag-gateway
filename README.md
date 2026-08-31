# OT Tag Gateway (`ot-tag-gateway`)

> **Wireless reconnect can publish data before the node has a name. Historians keep the last mm/s. This drops that sample and says why. Compiler in front of SCL so a model cannot skip the type check.**

```bash
git clone https://github.com/adarrshpaul/ot-tag-gateway
cd ot-tag-gateway
pip install -e .
otgw replay fixtures/ --out eval/last_run.json
./scripts/demo.sh
```

[![CI](https://github.com/adarrshpaul/ot-tag-gateway/actions/workflows/gateway_ci.yml/badge.svg)](https://github.com/adarrshpaul/ot-tag-gateway/actions/workflows/gateway_ci.yml)
[![License](https://img.shields.io/badge/License-MIT-orange.svg)](LICENSE)

---

## 🎯 The Pain

After a wireless reconnect (BLE / Private 5G / sleepy node hop), a stateless translation gateway often drops its MQTT session without firing a Last Will `NDEATH`. It then resumes sending `NDATA` before a new `NBIRTH`. We catch the sequence mismatch, force the node `OFFLINE`, and drop the sample so historians don't ingest ghosts.

**The Spec & The Gap:**
* **Eclipse Sparkplug Spec (Part 3.4):** Explicitly lists receiving `NDATA`/`DDATA` before `NBIRTH` as a named anomalous condition a compliant Host Application must handle.
* **The Reality:** Eclipse's own `IOTechSystems/sparkplug-historian-examples` admits in its documentation: *"The Data Historian Service does NOT validate the order of messages arriving from Edge Nodes."*

Typical cases on a Siemens SITRANS MS200 or similar wireless vibration node:

- Radio comes back → publishes **data before birth** → last mm/s looks current
- Publisher is **down / bad quality** and IT still stores the number
- A **command** sits on the same broker as telemetry

That hurts historians and alarms, not the PLC scan. The skid can be fine
while the time-series store is wrong. Twins and "AI on OT data" then
train on ghosts.

See the 4-phase wireless reconnect fixture:
[`fixtures/plant/sitrans_ms200_reconnect.jsonl`](fixtures/plant/sitrans_ms200_reconnect.jsonl).

**Approach:** Deterministic normalizer. Zero LLMs. Zero writes to the
controller. Protocol decoders parse the wire; the schema gate rejects bad
quality bits, malformed timestamps, and out-of-order Sparkplug sessions.

---

## 🏗️ Architecture

```
OPC UA PubSub JSON ───┐
Sparkplug B MQTT ─────┼─► Decoders ─► CanonicalTag ─► Quality Gate ─► NDJSON stream
CoAP SenML ───────────┘                                    │
                                                     [FAIL / REJECT]
                                                           │
                                                           ▼
                                              Drop & Log Named Reason
```

**Live MQTT subscribe is a stub.** The allowlist (`NBIRTH/#`, `NDATA/#`,
`NDEATH/#`, `opcua/json/data/#`) and the topic filter are tested, but no
`paho-mqtt` client is wired. The tool runs on dumps, not on your broker.

---

## 📜 The Ingestion Contract (`otgw-plant-jsonl-v1`)

To fill the gap between the broker and the historian, we freeze the ingestion format. If your broker, Neuron, or Python script can emit this one-line JSON format, you can use the gate.

```json
{"topic": "spBv1.0/...", "payload": {"timestamp": 123, "metrics": []}, "ts": "2026-08-31T03:30:00Z"}
```

**The 8 Frozen Reason Codes (Reject Taxonomy):**
1. `ndata_before_birth` (Sparkplug data without active session)
2. `bad_quality` (OPC UA bad status bit or Sparkplug stale)
3. `dropped_cmd` (Hard fail: `NCMD`/`DCMD` detected)
4. `dropped_action` (Hard fail: `opcua/json/action/` detected)
5. `missing_metadata` (OPC UA data before DataSetMetaData)
6. `stale_status` (Publisher sent offline/shutdown status)
7. `invalid_timestamp` (Non-ISO-8601 or missing)
8. `missing_device_id` (Unmappable payload)

---

## 📋 Canonical Tag Output

Tags that pass the gate are emitted as clean, historian-ready JSONL:
```json
{
  "device_id": "flow-21",
  "metric": "mass_flow",
  "value": 12.4,
  "unit": "kg/s",
  "ts": "2026-08-31T03:30:00Z",
  "quality": "good",
  "source": {
    "proto": "opcua-pubsub-mqtt",
    "topic": "opcua/json/data/FlowMeter21"
  }
}
```

---

## 🛡️ Rejection Rules

| Violation | Protocol Condition | Behaviour |
|---|---|---|
| **Un-Birthed Session** | Sparkplug `NDATA` before active `NBIRTH` | **REJECT** `ndata_before_birth` |
| **Bad Quality** | OPC UA `StatusCode & 0x80000000` or Sparkplug `is_stale` | **REJECT** `bad_quality` |
| **Command Topic** | `NCMD` / `DCMD` | **DROP** `dropped_cmd` |
| **Action Topic** | `opcua/json/action/…` | **DROP** `dropped_action` |
| **Missing Metadata** | OPC UA data before metadata registration | **REJECT** `missing_metadata` |
| **Stale Status** | Publisher offline / shutdown | **REJECT** `stale_status` |
| **Bad Timestamp** | Missing or non-ISO-8601 | **DROP** |
| **Missing Identity** | Empty `device_id` or `metric` | **DROP** |

---

## 🔒 Constraints & Ecosystem Fit

See [DESIGN-CONSTRAINTS.md](DESIGN-CONSTRAINTS.md) and [docs/ECOSYSTEM-FIT.md](docs/ECOSYSTEM-FIT.md).
**This process decodes and validates tags. It does not write to a PLC, and it does not write fieldbus drivers. We sit after EMQ Neuron / PLC4X, and before ThingsBoard / the historian.**

---

## 🔄 Use Case: The Pipeline Gate

Nobody uninstalls their enterprise gateway. Instead, put this in front of your historian or data lake pipeline as a pre-flight check:

```text
MQTT dump → otgw replay-jsonl → fail the pipeline if rejects > N
```

You win when the historian is clean, and the enterprise vendor has to explain why they didn't drop the `ndata_before_birth` payload first.

---

## ⚡ Quickstart

### 1. Install and run tests (59 tests: 58 pass, 1 skipped without live broker)
```bash
git clone https://github.com/adarrshpaul/ot-tag-gateway.git
cd ot-tag-gateway
pip install -e .
PYTHONPATH=src python3 -m unittest discover -s tests -p 'test_*.py'
```

### 2. Replay fixtures
```bash
otgw replay fixtures/ \
  --out eval/last_run.json \
  --tags-out out/tags.jsonl \
  --rejects-out out/rejects.jsonl
```

### 3. Replay a plant JSONL capture
```bash
otgw replay-jsonl fixtures/conformance/plant_capture.jsonl \
  --out eval/conformance_run.json
```

### 4. Sanitize a raw dump before sharing
```bash
otgw sanitize raw_factory_dump.jsonl --out sanitized_dump.jsonl
```

### 5. Demo walkthrough
```bash
./scripts/demo.sh
```

### 6. Explain a reject reason
```bash
otgw explain ndata_before_birth
```

---

## 🧪 Conformance Pack

A vendor-neutral 7-line JSONL capture that any Sparkplug / OPC UA tool can
replay. Same dump, same reasons. See [`FIXTURE-PACK.md`](FIXTURE-PACK.md)
for the format, the eight stable reason codes, and the rules for other tools.

Expected: `decoded_ok: 3 | rejected: 5` — frozen in
[`eval/plant_expected.json`](eval/plant_expected.json).

---

## 📜 License

[MIT](LICENSE). Free checker for industrial MQTT dumps. Does not run your plant.
