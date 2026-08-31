# Vendor Export Packs

**We do not write fieldbus drivers.** Kepware, Bosch Rexroth (ctrlX DeviceBridge), and Honeywell (Experion) have already solved southbound connectivity (Profinet, EtherCAT, Modbus). An open-source project attempting to replace them dies in a graveyard of unsupported PLCs.

Instead, `ot-tag-gateway` operates on the **layer after they publish**. 

We consume the northbound contracts (Sparkplug B, OPC UA PubSub JSON, CoAP SenML) exported by these enterprise gateways, enforcing a single hygiene standard before the data reaches the IT historian.

## The Disruption: Ending the "Snowflake Dump"
If three different OEMs push MQTT, IT traditionally writes three different ETL jobs. 
By running OEM exports through `otgw replay-jsonl`, IT gets **one standard Tag format** and **one standard reject taxonomy**. 

These packs prove that the same fail-closed gate applies identically to a Honeywell DCS and a Regal Rexnord wireless sensor, without changing a line of Python.

### 1. Honeywell Experion / ControlEdge
**Format:** OPC UA PubSub JSON (`opcua/json/data/#`)
**Proof:** [`experion_pubsub.jsonl`](experion_pubsub.jsonl)
- Accepts standard metadata/data registration.
- Drops action topics (`opcua/json/action/...`).

### 2. Regal Rexnord Perceptiv (Wireless Vibration)
**Format:** Sparkplug B / MQTT
**Proof:** [`perceptiv_vibration.jsonl`](perceptiv_vibration.jsonl)
- Accepts healthy vibration metrics (`Vibration_Z_RMS`).
- Rejects ghost values after sleepy-node reconnects (`ndata_before_birth`).
