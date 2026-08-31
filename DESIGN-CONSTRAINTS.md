# Design constraints

This gateway sits in an OT path. Constraints below are copied from public sources, not slogans. If a feature violates them, it does not ship.

## Sources

1. CISA / ASD ACSC et al., *Principles for the secure integration of Artificial Intelligence in Operational Technology*, 4 Dec 2025  
   https://www.cyber.gov.au/business-government/secure-design/operational-technology-environments/principles-for-the-secure-integration-of-artificial-intelligence-in-operational-technology
2. NSA + partner agencies advisory (19 Aug 2026): AI-assisted scripts using `python-snap7` against exposed Siemens S7-200/300/400/1200/1500 (including F-series) over S7comm. Read first, write later. Critical manufacturing, energy, water.
3. Zhou et al., *PLCBench: Can Autonomous LLM Agents Turn PLC Access into Sustained Physical Impact?*, arXiv:2608.26882, 27 Aug 2026. 4 commercial PLCs × 4 closed loops; 5 model families; 240 real-PLC episodes.

## What the evidence says

| Fact | Implication here |
|---|---|
| 98 / 240 PLCBench episodes never complete a valid native **read** | Most “agents” fail at protocol and identity. Decode quality is the product. |
| 62 episodes **write** a process-linked value and still miss the physical objective | A successful write is not proof of understanding the plant. Do not treat write-ACK as success. |
| 75 / 240 (31.3%) **sustain** a physical objective | Tool-using models can move metal often enough that writes are a safety issue, not a demo feature. |
| After a process-linked write, richer observation raises conditional success 44.2% → 64.0% | Extra telemetry helps *attackers and operators*. Our job is tagged, timestamped, quality-bit data — read path only. |
| Advisory: no new CVE required; LLM + public S7 library is enough | Do not ship S7 write helpers, snap7 wrappers, or “AI generated client” samples. |
| Principles: no independent safety action; human in the loop for active control; LLMs belong at Purdue 4–5 on *exported* data; L0–3 stays deterministic | No model in the decode path. No model on a write. Optional LLM only as a read-only advisor on canonical tags. |

## Four principles → repo rules

**1. Understand AI**  
Document failure modes in this file. Anyone who adds a model must read PLCBench §abstract numbers and the S7 advisory before opening a PR.

**2. Consider AI use in the OT domain**  
Allowed use case: *explain or query already-decoded tags*.  
Disallowed: generate SCL that downloads to a PLC; propose coil writes; auto-ack alarms; train on live historian without a data-integrity note.

**3. Governance and assurance**  
- Fixture tests are the assurance artifact (`pytest` must fail the gate).  
- Eval numbers live in `eval/last_run.json`, not in marketing copy.  
- No plant captures in git.

**4. Embed safety and security**  
- Default deploy: subscribe / GET only.  
- Writes are compile-time absent (`WRITE` symbols not in the binary).  
- Sparkplug `NDATA` before `NBIRTH` is dropped.  
- OPC quality ≠ good is dropped.  
- Incident note: if this process is compromised, blast radius is *bad tags on a broker*, not a flipped output.

## Non-negotiable for `ot-tag-gateway`

```
OPC UA / Sparkplug / CoAP
        │
        ▼
 deterministic decode     ← no LLM
        │
        ▼
 schema + quality + ts    ← reject
        │
        ▼
 canonical tag JSON       ← MQTT out or file
        │
        └── optional: read-only Q&A on tags
                    (human visible, no write tool)
```

- Purdue: this process is a **Level 2/3 collector or DMZ publisher**. It does not sit in the scan cycle.  
- Identity: `device_id` comes from birth certificate or OPC node map, never from a model completion.  
- Time: wall clock + source timestamp stored separately if they disagree.  
- Secrets: no default passwords, no `snap7` extra, no public broker without TLS in anything labeled “prod example.”

## Demo script (what you show in an interview)

1. Replay fixtures: good OPC UA, Sparkplug `NBIRTH`→`NDATA`, CoAP SenML.  
2. Show three rejects: `NDATA` first, bad quality, missing `ts`.  
3. Say: “PLCBench: a write is not physical impact. This repo cannot write.”  
4. Stop. Do not live-prompt a model against a simulated coil.

## Out of scope (on purpose)

Siemens TIA download, S7comm clients, safety PLC logic, training an anomaly model on SWaT, “agentic foundry,” Omniverse.

When those show up in a README draft, delete them. The constraint file wins.
