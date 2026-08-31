# OSS Ecosystem Fit: Europe & China

The industrial open-source ecosystem has largely solved the **Connect** and **Visualize** layers. An OSS project that attempts to write a universal southbound driver or a new dashboard is competing in a crowded, well-funded graveyard.

`ot-tag-gateway` explicitly does not compete in those spaces. We fill the single remaining gap: **Hygiene (Dump → Fact).**

## The Competitive Map

| Layer | Dominant OSS Projects | The Gap |
| :--- | :--- | :--- |
| **Drivers / Connect** | EMQ Neuron (CN), Apache PLC4X (EU), IoT DC3 (CN) | Crowded. Do not write drivers. |
| **Standards / Stacks** | open62541 (DE), Eclipse Tahu (EU) | Libraries, not fail-closed ledgers. |
| **Brokers** | EMQX (CN), HiveMQ CE / Mosquitto (EU) | Transport only. They route ghosts. |
| **HMI / Dashboards** | ThingsBoard (UA/CN), FUXA (IT) | Ingestion assumes data is already clean. |
| **Edge Orchestration**| KubeEdge (CN/CNCF), ctrlX, OSIE | Orchestration, not data hygiene. |
| **Hygiene (Dump → Fact)** | **ot-tag-gateway** | **Almost empty.** |

## Our Positioning

We operate on the premise that **a sample is not an IT fact until it has identity and quality.** 

We do not out-driver Neuron. We do not out-stack open62541. We sit in between them and the historian.

### 1. After Neuron / PLC4X (The Ingestion Gate)
We pipe the northbound MQTT exports from EMQ Neuron or PLC4X through `otgw replay-jsonl` (or our live subscribe stub) **before** it hits ThingsBoard or the historian.

### 2. Beside open62541 (The Conformance Test)
Europe trusts `open62541` for OPC UA. We provide the public, testable hygiene corpus (the fixture packs) to ensure that when `open62541` PubSub JSON is emitted, the receiving IT architecture knows how to drop stale status bits and unregistered metadata.

### 3. CNCF / KubeEdge Alignment
Instead of acting as a massive IoT platform with AI agents and bidirectional control (like DC3), we are a tiny, container-ready filter. A stateless container that only allowlists topics and runs the fail-closed gate is a CNCF-friendly artifact.

### Summary Strategy
- **Europe:** Sit beside open62541 + Sparkplug as the **conformance/hygiene** piece.
- **China:** Sit **after** Neuron/EMQX, before the cloud dashboard.
- **Internal:** Keep zero drivers. Emit what dashboards already ingest.
