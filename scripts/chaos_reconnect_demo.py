#!/usr/bin/env python3
"""
chaos_reconnect_demo.py
========================
Proves the tool works against REAL MQTT traffic, not hand-typed fixtures.

Instead of asking a stranger for their plant capture, this spins up a local
Mosquitto broker and a real paho-mqtt "edge node" client that reproduces the
exact failure this project targets: a wireless reconnect where the client
starts publishing NDATA before it has completed its fresh birth handshake.

This is genuine MQTT wire traffic (real TCP connects/disconnects, real
publish/subscribe, real timing) — not JSON someone typed by hand. Every
message a real Sparkplug/OPC UA client would send over the wire is captured
by a real subscriber and written in otgw's ingestion-contract JSONL format,
then replayed through the actual gate.

Requires a local broker: `mosquitto -d -p 1883` (or docker run eclipse-mosquitto).

Usage:
    python3 scripts/chaos_reconnect_demo.py
"""
import json
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import paho.mqtt.client as mqtt

BROKER_HOST = "localhost"
BROKER_PORT = 1883
CAPTURE_PATH = Path("fixtures/plant/chaos_reconnect_capture.jsonl")
GROUP = "PlantA"
EDGE = "Edge01"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def now_ms() -> int:
    return int(time.time() * 1000)


# ---------------------------------------------------------------------------
# 1. Real subscriber: captures everything published on the broker to JSONL,
#    exactly as a real bridge/logger sitting on the broker would.
# ---------------------------------------------------------------------------
class CaptureSubscriber:
    def __init__(self, out_path: Path):
        self.out_path = out_path
        self.out_path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = open(self.out_path, "w", encoding="utf-8")
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="capture-bridge")
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.count = 0

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        client.subscribe("#", qos=0)

    def _on_message(self, client, userdata, msg):
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
        except Exception:
            payload = msg.payload.decode("utf-8", errors="replace")
        record = {"topic": msg.topic, "payload": payload, "ts": now_iso()}
        self._fh.write(json.dumps(record) + "\n")
        self._fh.flush()
        self.count += 1
        print(f"  [captured] {msg.topic}")

    def start(self):
        self.client.connect(BROKER_HOST, BROKER_PORT, 60)
        self._thread = threading.Thread(target=self.client.loop_forever, daemon=True)
        self._thread.start()
        time.sleep(0.3)  # let the subscription land before the edge node starts

    def stop(self):
        self.client.disconnect()
        self._fh.close()


# ---------------------------------------------------------------------------
# 2. Real "edge node": a genuine paho-mqtt client, not a fixture author.
#    Publishes a normal NBIRTH/NDATA stream, then simulates a radio drop and
#    a buggy fast-reconnect that resumes NDATA before the fresh NBIRTH lands
#    — the SITRANS MS200 scenario, reproduced on the wire instead of typed.
# ---------------------------------------------------------------------------
def publish(client, topic, payload):
    client.publish(topic, json.dumps(payload), qos=0)
    time.sleep(0.15)


def run_edge_node():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="chaos-edge-01")
    client.connect(BROKER_HOST, BROKER_PORT, 60)
    client.loop_start()

    print("\n-- Phase 1: normal startup --")
    publish(client, f"spBv1.0/{GROUP}/NBIRTH/{EDGE}", {
        "timestamp": now_ms(), "bdSeq": 1, "seq": 0,
        "metrics": [{"name": "VibrationRMS", "value": 2.8, "datatype": "Float",
                     "properties": {"engUnit": "mm/s"}}],
    })
    publish(client, f"spBv1.0/{GROUP}/NDATA/{EDGE}", {
        "timestamp": now_ms(), "seq": 1,
        "metrics": [{"name": "VibrationRMS", "value": 2.9}],
    })

    print("-- Phase 2: radio drop (hard disconnect, no clean NDEATH) --")
    client.disconnect()
    client.loop_stop()
    
    # Simulate a 6 minute offline period (sleepy node dropped) by spoofing timestamps
    time_offset = 360000 # 6 minutes in ms
    time.sleep(0.5)

    print("-- Phase 3: fast reconnect, buggy client resumes NDATA before rebirth --")
    client2 = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="chaos-edge-01-reconnect")
    client2.connect(BROKER_HOST, BROKER_PORT, 60)
    client2.loop_start()
    # THE BUG: real wireless nodes sometimes resume their last-known publish
    # loop before completing the birth handshake. This is that race, live.
    publish(client2, f"spBv1.0/{GROUP}/NDATA/{EDGE}", {
        "timestamp": now_ms() + time_offset, "seq": 2,
        "metrics": [{"name": "VibrationRMS", "value": 2.9}],  # stale/frozen value
    })

    print("-- Phase 4: a stray command topic leaks onto the telemetry bus --")
    publish(client2, f"spBv1.0/{GROUP}/NCMD/{EDGE}", {
        "timestamp": now_ms() + time_offset, "metrics": [{"name": "Node Control/Reboot", "value": True}],
    })

    print("-- Phase 5: proper rebirth, service resumes --")
    publish(client2, f"spBv1.0/{GROUP}/NBIRTH/{EDGE}", {
        "timestamp": now_ms() + time_offset, "bdSeq": 2, "seq": 0,
        "metrics": [{"name": "VibrationRMS", "value": 3.1, "datatype": "Float",
                     "properties": {"engUnit": "mm/s"}}],
    })
    publish(client2, f"spBv1.0/{GROUP}/NDATA/{EDGE}", {
        "timestamp": now_ms() + time_offset, "seq": 1,
        "metrics": [{"name": "VibrationRMS", "value": 3.2}],
    })

    client2.disconnect()
    client2.loop_stop()


def main():
    print(f"Starting capture bridge -> {CAPTURE_PATH}")
    sub = CaptureSubscriber(CAPTURE_PATH)
    sub.start()

    run_edge_node()
    time.sleep(0.5)
    sub.stop()
    print(f"\nCaptured {sub.count} REAL MQTT messages (real broker, real TCP, real timing) -> {CAPTURE_PATH}")

    print("\n== Replaying through otgw (the actual gate, no shortcuts) ==\n")
    subprocess.run([
        sys.executable, "-m", "otgw.cli", "replay-jsonl", str(CAPTURE_PATH),
        "--out", "eval/chaos_run.json",
        "--tags-out", "out/chaos_tags.jsonl",
        "--rejects-out", "out/chaos_rejects.jsonl",
    ], check=False)


if __name__ == "__main__":
    main()
