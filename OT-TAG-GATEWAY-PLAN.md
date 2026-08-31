# OT tag gateway — detailed plan

Goal: one public repo a stranger can clone. Three industrial transports become one tag. No PLC write. No 5G core. No seventh product.

```
OPC UA PubSub MQTT JSON  ─┐
Sparkplug B MQTT          ─┼─► decode ─► schema gate ─► canonical tag ─► file / MQTT out
CoAP SenML                ─┘
```

Interview sentence when done:

> Field devices do not share a payload. I decode OPC UA PubSub JSON, Sparkplug B, and CoAP into one tag and drop NDATA-before-birth, bad OPC quality, and stale status.

---

## 0. Repo layout (create on day 1, do not grow)

```
ot-tag-gateway/
  README.md
  DESIGN-CONSTRAINTS.md          # already drafted
  pyproject.toml
  src/otgw/
    model.py                     # Tag dataclass + schema
    gate.py                      # rejects
    decode/
      opcua_pubsub_mqtt.py
      sparkplug.py
      coap_senml.py
    ingest/
      mqtt_sub.py                # read-only
      coap_server.py             # fixture mode
    emit.py                      # stdout / file / optional mqtt pub of tags
    cli.py
  fixtures/
    opcua/                       # raw MQTT payloads + expected tags
    sparkplug/
    coap/
  tests/
    test_model.py
    test_gate.py
    test_opcua_pubsub.py
    test_sparkplug.py
    test_coap.py
    test_replay.py               # fixture directory → tag list
  eval/
    baseline.json
    last_run.json
  scripts/
    replay.py
    demo.sh
```

Python 3.12. Dependencies to allow: `pydantic`, `paho-mqtt`, `protobuf` (Sparkplug), `aiocoap` (optional week 2), `pytest`.  
Do **not** add: snap7, asyncua write, langchain, FastAPI dashboard, Angular.

Copy `DESIGN-CONSTRAINTS.md` from artifacts into the repo root on day 1.

---

## Canonical tag (freeze, do not bikeshed)

```python
class Tag(BaseModel):
    device_id: str
    metric: str
    value: float | int | bool | str
    unit: str | None
    ts: datetime            # source timestamp, UTC
    quality: Literal["good", "uncertain", "bad"]
    source: Source
    seq: int | None = None

class Source(BaseModel):
    proto: Literal["opcua-pubsub-mqtt", "sparkplug-b", "coap-senml"]
    topic: str | None = None
    publisher_id: str | None = None
    node: str | None = None
```

Gate rejects if any required field missing, `quality==bad` (configurable), `ts` older than `max_skew`, or proto-specific rules below.

---

## Phase A — days 1–3: model + gate + empty CLI

**Done when:** `pytest` green on synthetic tags; `otgw replay fixtures/` prints `0 decoded, 0 rejected` without crashing.

- [ ] `Tag` + JSON schema dump in README
- [ ] Reject: no ts, empty device_id, unknown proto
- [ ] CLI: `otgw replay DIR` and `otgw version`
- [ ] README skeleton (problem, run, constraints link, empty eval table)
- [ ] GitHub public, one-line description, no pricing

---

## Phase B — days 4–7: Sparkplug B (you already sketched this)

Sparkplug is the easiest stateful protocol. Do it first so “birth before data” is real.

**Topic (Eclipse):** `spBv1.0/<group>/<msg>/<edge>/<device?>`  
Handle: `NBIRTH`, `NDATA`, `NDEATH`, `DBIRTH`, `DDATA`, `DDEATH`.  
Ignore `NCMD` / `DCMD` (write path). Log and drop.

Rules:

| Event | Action |
|---|---|
| NBIRTH | register `device_id`, metric list, types |
| NDATA before birth | **reject**, count `reject_ndata_before_birth` |
| NDATA after birth | emit tags, update seq |
| NDEATH | mark device offline; further NDATA → reject `stale_after_death` |
| NCMD/DCMD | drop, increment `dropped_cmd` |

**Fixtures (minimum 8):**

1. birth then two metrics → 2 tags good  
2. NDATA only → reject  
3. death then data → reject  
4. type mismatch vs birth → reject  
5. DDATA for unborn device → reject  
6. seq rewind → reject or warn (pick one, document)  
7. command topic → drop  
8. valid birth + data + death

**Done when:** `pytest tests/test_sparkplug.py` and replay those 8 files.

---

## Phase C — days 8–11: OPC UA PubSub over MQTT JSON

This is the Siemens-native path. JSON only in v1. UADP is a later stretch.

Subscribe conceptually to:

```
opcua/json/data/#
opcua/json/status/#
opcua/json/metadata/#
```

Do **not** subscribe to `opcua/json/action/#`.

Parse a JSON NetworkMessage:

- `MessageId`
- one or more DataSetMessages
- field values + source timestamp
- map `PublisherId` → `device_id`
- field name from payload or from last metadata for that writer

Rules:

| Event | Action |
|---|---|
| metadata for writer | store DataSetMetaData (names, types, units if present) |
| data without metadata | reject `missing_metadata` unless fixture marks “anonymous fields allowed” — default **reject** |
| status = shutdown / error | device offline; later data → reject `stale_status` |
| field status bad | tag quality bad → gate drop |
| action topic | drop `dropped_action` |

**Fixtures (minimum 8):**

1. metadata + data with unit and ts → 1+ good tags  
2. data before metadata → reject  
3. gzip not used (plain JSON)  
4. status down + data → reject  
5. missing timestamp → reject  
6. two DataSetMessages in one NetworkMessage  
7. wildcard-shaped topic `opcua/json/data/flow-21/pamc/mass_flow`  
8. action payload present → drop

MQTT 5 `ContentType=application/json` is documentation only in fixtures; you are replaying files, not a live broker, until Phase E.

**Done when:** Sparkplug + OPC UA tests all green. README shows both topic trees.

---

## Phase D — days 12–13: CoAP / SenML

Keep tiny. One resource, SenML JSON array.

```json
[{"n":"mass_flow","u":"kg/s","v":12.4,"t":1756610000}]
```

Map `n` → metric, `u` → unit, `v` → value, `t` → ts. `device_id` from URL path `/dev/{id}/senml` or fixture header.

Reject: no `t`, no `n`, empty array.

**Fixtures:** 3 good, 2 bad.

CoAP server only in `--fixture-coap` later. File replay is enough for the demo.

---

## Phase E — day 14: replay CLI + eval table + demo

```bash
otgw replay fixtures/ --out eval/last_run.json
```

`last_run.json`:

```json
{
  "decoded_ok": 0,
  "rejected": 0,
  "by_reason": {
    "ndata_before_birth": 0,
    "missing_metadata": 0,
    "stale_status": 0,
    "bad_quality": 0,
    "dropped_cmd": 0,
    "dropped_action": 0
  },
  "by_proto": {
    "sparkplug-b": {"ok": 0, "reject": 0},
    "opcua-pubsub-mqtt": {"ok": 0, "reject": 0},
    "coap-senml": {"ok": 0, "reject": 0}
  }
}
```

`demo.sh`: print three rejects then one good tag per proto. Under 3 minutes. No music, no browser.

Optional same day: `otgw mqtt --url mqtts://... --subscribe-only` with a local Mosquitto and published fixture files. Only if replay is done.

---

## Phase F — after the repo exists (hiring, not features)

**Resume bullet**

```
OT tag gateway — OPC UA PubSub MQTT, Sparkplug B, CoAP
• One tag schema (id, metric, value, unit, ts, quality).
• Rejects NDATA before NBIRTH, PubSub data without metadata, and command/action topics.
• Fixture eval: ok a / reject b (see last_run.json).
```

**LinkedIn:** Software Engineer, Siemens PAMC. Featured: PDF + this repo.

**Talk track (90 s)**

> Process sensors leave the cell as OPC UA or MQTT. Cloud wants one row. I replay official-shaped PubSub JSON and Sparkplug births, and I fail closed. PLCBench and the S7 advisory are why there is no write path.

**Applications:** Siemens DI / PA / industrial IoT GCC, plus normal SDE-2. Attach PDF. Repo in the project line only.

**DSA:** do not pause the 14-problem list. Gateway evenings, DSA mornings.

---

## Explicit non-goals (if it appears, delete)

- snap7 / S7comm / TIA download  
- UADP binary parser v1  
- OPC UA client/server session to a live PLC  
- FastAPI + Three.js dashboard  
- Private 5G / RedCap module  
- Training an anomaly model on tags  
- LLM “explain this payload”  
- Sparkplug commands  
- PubSub Actions  

UADP and live `asyncua` subscribe are **v1.1** only after eval numbers are published.

---

## Test counts (target, not vanity)

| File | Tests |
|---|---|
| test_model / test_gate | 8 |
| test_sparkplug | 8 |
| test_opcua_pubsub | 8 |
| test_coap | 5 |
| test_replay | 3 |
| **Total** | **~32** |

CI: GitHub Actions `pytest` on push. Fail if `last_run.json` reject reasons disappear from the suite.

---

## Calendar (if you start today, 31 Aug 2026)

| Day | Date | Output |
|---|---|---|
| 1 | Mon 31 Aug | repo + Tag + gate + empty replay |
| 2 | Tue 1 Sep | Sparkplug birth/data/death |
| 3 | Wed 2 Sep | Sparkplug reject fixtures + tests |
| 4–5 | Thu–Fri | OPC UA JSON NetworkMessage parse |
| 6 | Sat | metadata + status rules |
| 7 | Sun | CoAP SenML + replay eval |
| 8 | Mon 7 Sep | demo.sh + README table + PDF bullet |
| 9+ | | apply + DSA; freeze features |

Slip rule: if Friday has no Sparkplug rejects, drop CoAP from v1. Two protocols + gates beat three half-parsers.

---

## Daily 90-minute split

- 45 min gateway  
- 45 min SDE-2 problem (see SDE2-PREP.md)  

Do not open SteerGuard, quant, or music.

---

## Definition of done

1. `pytest` green on a clean clone.  
2. `demo.sh` shows one reject per rule that is in the resume bullet.  
3. `DESIGN-CONSTRAINTS.md` in the repo.  
4. PDF updated with the bullet and real `ok/reject` counts.  
5. Three applications sent that week.

That is the plan. Next physical step: `git init` and `model.py`.
