# OT Tag Gateway — Fixture Conformance Pack

> **Purpose:** A frozen, vendor-neutral JSONL capture that any Sparkplug / OPC UA
> tool can replay. Same dump, same reasons. If your tool disagrees on a line,
> that is the conversation.

## Format

Each line is one MQTT frame:

```json
{"topic": "spBv1.0/<group>/<msg_type>/<edge>", "payload": {…}, "ts": "<ISO-8601>"}
```

- `topic` — the MQTT topic the message arrived on.
- `payload` — the JSON body (Sparkplug metric array or OPC UA PubSub NetworkMessage).
- `ts` — broker receive timestamp (informational; the gateway uses `payload.timestamp`).

## The Eight Stable Reason Codes

| Code | Meaning | Protocol | Line(s) |
|---|---|---|---|
| `ndata_before_birth` | NDATA/DDATA received with no active NBIRTH/DBIRTH session | Sparkplug B | 3 |
| `missing_metadata` | OPC UA data message with no prior metadata registration | OPC UA PubSub | — |
| `stale_status` | Publisher marked Offline/Shutdown/Error, or node NDEATH received | Both | — |
| `dropped_action` | Write/RPC topic (`opcua/json/action/…`) dropped on sight | OPC UA PubSub | 4 |
| `dropped_cmd` | NCMD/DCMD command topic dropped on sight | Sparkplug B | 7 |
| `bad_quality` | StatusCode bad bit set (OPC UA `0x80000000`) or Sparkplug `is_stale` | Both | 6 |
| `missing_timestamp` | Payload omitted source timestamp entirely | Both | — |
| `empty_senml_array` | CoAP SenML pack contained zero records | CoAP | — |

Not every code fires in this 7-line capture. The pack covers the five most
important plant scenarios: birth lifecycle, ghost reconnect, action drop,
bad quality, and command drop.

## Lines

| Line | Topic | Expected Verdict | Reason (if reject) |
|---|---|---|---|
| 1 | `spBv1.0/Plant1/NBIRTH/EdgeNode01` | **accept** (tags emitted, session opened) | — |
| 2 | `spBv1.0/Plant1/NDATA/EdgeNode01` | **accept** (born node, good quality) | — |
| 3 | `spBv1.0/Plant1/NDATA/GhostRadio99` | **reject** | `ndata_before_birth` |
| 4 | `opcua/json/action/Valve01` | **reject** | `dropped_action` |
| 5 | `opcua/json/data/FlowMeter21` | **reject** (no metadata registered) | `missing_metadata` |
| 6 | `spBv1.0/Plant1/NDATA/EdgeNode01` | **reject** (bad quality bit) | `bad_quality` |
| 7 | `spBv1.0/Plant1/NCMD/EdgeNode01` | **reject** | `dropped_cmd` |

## Rules for Other Tools

1. **Line 1** must register a session. Whether the birth metrics themselves
   emit tags is implementation-defined (some tools treat NBIRTH as metadata
   only). The conformance requirement is: after line 1, NDATA from
   `EdgeNode01` must be accepted.
2. **Line 3** must be rejected. The node `GhostRadio99` has never sent NBIRTH.
3. **Lines 4 and 7** must be rejected. A read-only tool must never process
   command or action topics.
4. **Line 6** must be rejected or flagged. The `is_stale: true` bit means
   the sensor value is not current.
5. **Line 5** is OPC UA PubSub data without prior metadata. Tools that
   require metadata-before-data must reject. Tools that do not may accept.
   State your policy.

## Running Against ot-tag-gateway

```bash
git clone https://github.com/adarrshpaul/ot-tag-gateway
cd ot-tag-gateway
PYTHONPATH=src python3 -m otgw.cli replay-jsonl \
  fixtures/conformance/plant_capture.jsonl \
  --out eval/conformance_run.json
diff <(python3 -c "import json; d=json.load(open('eval/conformance_run.json')); print(json.dumps(d['by_reason'], sort_keys=True, indent=2))") \
     <(python3 -c "import json; d=json.load(open('eval/plant_expected.json')); print(json.dumps(d['expected_by_reason'], sort_keys=True, indent=2))")
```

If diff is empty, conformance passes.
