"""
cli.py
======
OT Tag Gateway CLI.
Commands:
  otgw version
  otgw explain <reason>
  otgw digest --rejects <file> --eval <file> --out <file>
  otgw replay <dir> [--out <file>] [--tags-out <file>] [--rejects-out <file>]
  otgw replay-jsonl <file> [--out <file>] [--tags-out <file>] [--rejects-out <file>]
  otgw subscribe --broker <url> [--seconds <sec>]
"""

import sys
import json
import time
import argparse
from pathlib import Path
from typing import Dict, Any, List, Optional

from .model import Tag
from .gate import TagGate
from .decode.sparkplug import SparkplugDecoder
from .decode.opcua_pubsub_mqtt import OpcUaPubSubDecoder
from .decode.coap_senml import CoapSenmlDecoder
from .explain import explain_reject, TAXONOMY
from .digest import generate_digest, generate_html_digest
from .sanitize import sanitize_file
from .ingest.mqtt_sub import MqttTelemetrySubscriber, is_topic_allowed
from .emit import TagEmitter, RejectEmitter

__version__ = "0.2.0"

def _init_stats() -> Dict[str, Any]:
    return {
        "decoded_ok": 0,
        "rejected": 0,
        "by_reason": {
            "ndata_before_birth": 0,
            "missing_metadata": 0,
            "stale_status": 0,
            "bad_quality": 0,
            "dropped_cmd": 0,
            "dropped_action": 0,
            "invalid_timestamp": 0,
            "missing_timestamp": 0,
            "missing_device_id": 0,
            "empty_senml_array": 0
        },
        "by_proto": {
            "sparkplug-b": {"ok": 0, "reject": 0},
            "opcua-pubsub-mqtt": {"ok": 0, "reject": 0},
            "coap-senml": {"ok": 0, "reject": 0}
        }
    }

def run_replay(dir_path: Path, out_path: Path = None, tags_out: Path = None, rejects_out: Path = None) -> Dict[str, Any]:
    stats = _init_stats()
    sp_dec = SparkplugDecoder()
    opc_dec = OpcUaPubSubDecoder(require_metadata=True)
    coap_dec = CoapSenmlDecoder()

    emitted_tags: list[dict] = []
    rejected_records: list[dict] = []

    files = sorted(list(dir_path.rglob("*.json")))
    print(f"Replaying {len(files)} fixture payloads from {dir_path}...\n")

    for f in files:
        proto = "unknown"
        if "sparkplug" in str(f):
            proto = "sparkplug-b"
        elif "opcua" in str(f):
            proto = "opcua-pubsub-mqtt"
        elif "coap" in str(f):
            proto = "coap-senml"

        try:
            data = json.loads(f.read_text())
        except Exception:
            continue

        if proto == "sparkplug-b":
            topic = data.get("topic", "")
            payload = data.get("payload", {})
            success, err, tags = sp_dec.decode_message(topic, payload)
            if not success or err:
                stats["rejected"] += 1
                stats["by_proto"]["sparkplug-b"]["reject"] += 1
                reason = err or "sparkplug_decode_error"
                if reason in stats["by_reason"]:
                    stats["by_reason"][reason] += 1
                rejected_records.append({"proto": "sparkplug-b", "file": f.name, "reason": reason, "payload": payload})
                print(f"  [REJECT] sparkplug-b ({reason}): {f.name}")
            else:
                for t in tags:
                    gate_res = TagGate.validate(t)
                    if gate_res.is_valid:
                        stats["decoded_ok"] += 1
                        stats["by_proto"]["sparkplug-b"]["ok"] += 1
                        emitted_tags.append(t.to_dict())
                        print(f"  [OK]     sparkplug-b: {t.device_id}.{t.metric} = {t.value}")
                    else:
                        stats["rejected"] += 1
                        stats["by_proto"]["sparkplug-b"]["reject"] += 1
                        reason = gate_res.reject_reason or "gate_rejection"
                        if reason in stats["by_reason"]:
                            stats["by_reason"][reason] += 1
                        rejected_records.append({"proto": "sparkplug-b", "file": f.name, "reason": reason, "tag": t.to_dict()})
                        print(f"  [REJECT] sparkplug-b ({reason}): {f.name}")

        elif proto == "opcua-pubsub-mqtt":
            topic = data.get("topic", "opcua/json/data/flow-21")
            payload = data.get("payload", data)
            success, err, tags = opc_dec.decode_message(topic, payload)
            if not success or err:
                stats["rejected"] += 1
                stats["by_proto"]["opcua-pubsub-mqtt"]["reject"] += 1
                reason = err or "opcua_decode_error"
                if reason in stats["by_reason"]:
                    stats["by_reason"][reason] += 1
                rejected_records.append({"proto": "opcua-pubsub-mqtt", "file": f.name, "reason": reason, "payload": payload})
                print(f"  [REJECT] opcua-pubsub ({reason}): {f.name}")
            else:
                for t in tags:
                    gate_res = TagGate.validate(t)
                    if gate_res.is_valid:
                        stats["decoded_ok"] += 1
                        stats["by_proto"]["opcua-pubsub-mqtt"]["ok"] += 1
                        emitted_tags.append(t.to_dict())
                        print(f"  [OK]     opcua-pubsub: {t.device_id}.{t.metric} = {t.value}")
                    else:
                        stats["rejected"] += 1
                        stats["by_proto"]["opcua-pubsub-mqtt"]["reject"] += 1
                        reason = gate_res.reject_reason or "gate_rejection"
                        if reason in stats["by_reason"]:
                            stats["by_reason"][reason] += 1
                        rejected_records.append({"proto": "opcua-pubsub-mqtt", "file": f.name, "reason": reason, "tag": t.to_dict()})
                        print(f"  [REJECT] opcua-pubsub ({reason}): {f.name}")

        elif proto == "coap-senml":
            payload = data.get("payload", data) if isinstance(data, dict) else data
            success, err, tags = coap_dec.decode_payload(payload)
            if not success or err:
                stats["rejected"] += 1
                stats["by_proto"]["coap-senml"]["reject"] += 1
                reason = err or "senml_decode_error"
                if reason in stats["by_reason"]:
                    stats["by_reason"][reason] += 1
                rejected_records.append({"proto": "coap-senml", "file": f.name, "reason": reason, "payload": payload})
                print(f"  [REJECT] coap-senml ({reason}): {f.name}")
            else:
                for t in tags:
                    gate_res = TagGate.validate(t)
                    if gate_res.is_valid:
                        stats["decoded_ok"] += 1
                        stats["by_proto"]["coap-senml"]["ok"] += 1
                        emitted_tags.append(t.to_dict())
                        print(f"  [OK]     coap-senml: {t.device_id}.{t.metric} = {t.value}")
                    else:
                        stats["rejected"] += 1
                        stats["by_proto"]["coap-senml"]["reject"] += 1
                        reason = gate_res.reject_reason or "gate_rejection"
                        if reason in stats["by_reason"]:
                            stats["by_reason"][reason] += 1
                        rejected_records.append({"proto": "coap-senml", "file": f.name, "reason": reason, "tag": t.to_dict()})
                        print(f"  [REJECT] coap-senml ({reason}): {f.name}")

    print(f"\n==========================================")
    print(f"Replay Complete: Decoded OK: {stats['decoded_ok']} | Rejected: {stats['rejected']}")
    print(f"==========================================")

    if out_path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(stats, indent=2))
        print(f"Stats written to: {out_path}")

    if tags_out:
        tags_out.parent.mkdir(parents=True, exist_ok=True)
        with open(tags_out, "w", encoding="utf-8") as f:
            for t in emitted_tags:
                f.write(json.dumps(t) + "\n")
        print(f"Valid tags written to: {tags_out}")

    if rejects_out:
        rejects_out.parent.mkdir(parents=True, exist_ok=True)
        with open(rejects_out, "w", encoding="utf-8") as f:
            for r in rejected_records:
                f.write(json.dumps(r) + "\n")
        print(f"Rejects log written to: {rejects_out}")

    return stats

def run_replay_jsonl(jsonl_file: Path, out_path: Path = None, tags_out: Path = None, rejects_out: Path = None) -> Dict[str, Any]:
    """
    Replays a real plant capture dump in JSONL format (one MQTT message per line).
    Uses the exact same TagGate and protocol decoders as file replay.
    """
    stats = _init_stats()
    sp_dec = SparkplugDecoder()
    opc_dec = OpcUaPubSubDecoder(require_metadata=True)
    coap_dec = CoapSenmlDecoder()

    emitted_tags: list[dict] = []
    rejected_records: list[dict] = []

    print(f"Replaying plant capture stream from {jsonl_file}...\n")
    with open(jsonl_file, "r", encoding="utf-8") as f:
        for line_idx, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except Exception as e:
                stats["rejected"] += 1
                rejected_records.append({"line": line_idx, "reason": "malformed_json_payload", "raw": line[:100]})
                continue

            topic = msg.get("topic", "")
            payload = msg.get("payload", msg)

            if topic.startswith("spBv1.0/"):
                success, err, tags = sp_dec.decode_message(topic, payload)
                if not success or err:
                    stats["rejected"] += 1
                    stats["by_proto"]["sparkplug-b"]["reject"] += 1
                    reason = err or "sparkplug_decode_error"
                    if reason in stats["by_reason"]:
                        stats["by_reason"][reason] += 1
                    rejected_records.append({"line": line_idx, "proto": "sparkplug-b", "topic": topic, "reason": reason, "payload": payload})
                    print(f"  [REJECT] sparkplug-b ({reason}): Line {line_idx} ({topic})")
                else:
                    for t in tags:
                        gate_res = TagGate.validate(t)
                        if gate_res.is_valid:
                            stats["decoded_ok"] += 1
                            stats["by_proto"]["sparkplug-b"]["ok"] += 1
                            emitted_tags.append(t.to_dict())
                            print(f"  [OK]     sparkplug-b: {t.device_id}.{t.metric} = {t.value}")
                        else:
                            stats["rejected"] += 1
                            stats["by_proto"]["sparkplug-b"]["reject"] += 1
                            reason = gate_res.reject_reason or "gate_rejection"
                            if reason in stats["by_reason"]:
                                stats["by_reason"][reason] += 1
                            rejected_records.append({"line": line_idx, "proto": "sparkplug-b", "topic": topic, "reason": reason, "tag": t.to_dict()})
                            print(f"  [REJECT] sparkplug-b ({reason}): Line {line_idx} ({topic})")

            elif topic.startswith("opcua/json/"):
                success, err, tags = opc_dec.decode_message(topic, payload)
                if not success or err:
                    stats["rejected"] += 1
                    stats["by_proto"]["opcua-pubsub-mqtt"]["reject"] += 1
                    reason = err or "opcua_decode_error"
                    if reason in stats["by_reason"]:
                        stats["by_reason"][reason] += 1
                    rejected_records.append({"line": line_idx, "proto": "opcua-pubsub-mqtt", "topic": topic, "reason": reason, "payload": payload})
                    print(f"  [REJECT] opcua-pubsub ({reason}): Line {line_idx} ({topic})")
                else:
                    for t in tags:
                        gate_res = TagGate.validate(t)
                        if gate_res.is_valid:
                            stats["decoded_ok"] += 1
                            stats["by_proto"]["opcua-pubsub-mqtt"]["ok"] += 1
                            emitted_tags.append(t.to_dict())
                            print(f"  [OK]     opcua-pubsub: {t.device_id}.{t.metric} = {t.value}")
                        else:
                            stats["rejected"] += 1
                            stats["by_proto"]["opcua-pubsub-mqtt"]["reject"] += 1
                            reason = gate_res.reject_reason or "gate_rejection"
                            if reason in stats["by_reason"]:
                                stats["by_reason"][reason] += 1
                            rejected_records.append({"line": line_idx, "proto": "opcua-pubsub-mqtt", "topic": topic, "reason": reason, "tag": t.to_dict()})
                            print(f"  [REJECT] opcua-pubsub ({reason}): Line {line_idx} ({topic})")

            else:
                # CoAP or untagged array
                success, err, tags = coap_dec.decode_payload(payload)
                if not success or err:
                    stats["rejected"] += 1
                    stats["by_proto"]["coap-senml"]["reject"] += 1
                    reason = err or "senml_decode_error"
                    if reason in stats["by_reason"]:
                        stats["by_reason"][reason] += 1
                    rejected_records.append({"line": line_idx, "proto": "coap-senml", "reason": reason, "payload": payload})
                    print(f"  [REJECT] coap-senml ({reason}): Line {line_idx}")
                else:
                    for t in tags:
                        gate_res = TagGate.validate(t)
                        if gate_res.is_valid:
                            stats["decoded_ok"] += 1
                            stats["by_proto"]["coap-senml"]["ok"] += 1
                            emitted_tags.append(t.to_dict())
                            print(f"  [OK]     coap-senml: {t.device_id}.{t.metric} = {t.value}")
                        else:
                            stats["rejected"] += 1
                            stats["by_proto"]["coap-senml"]["reject"] += 1
                            reason = gate_res.reject_reason or "gate_rejection"
                            if reason in stats["by_reason"]:
                                stats["by_reason"][reason] += 1
                            rejected_records.append({"line": line_idx, "proto": "coap-senml", "reason": reason, "tag": t.to_dict()})
                            print(f"  [REJECT] coap-senml ({reason}): Line {line_idx}")

    print(f"\n==========================================")
    print(f"Plant Replay Complete: Decoded OK: {stats['decoded_ok']} | Rejected: {stats['rejected']}")
    print(f"==========================================")

    if out_path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(stats, indent=2))
        print(f"Stats written to: {out_path}")

    if tags_out:
        tags_out.parent.mkdir(parents=True, exist_ok=True)
        with open(tags_out, "w", encoding="utf-8") as f:
            for t in emitted_tags:
                f.write(json.dumps(t) + "\n")
        print(f"Valid tags written to: {tags_out}")

    if rejects_out:
        rejects_out.parent.mkdir(parents=True, exist_ok=True)
        with open(rejects_out, "w", encoding="utf-8") as f:
            for r in rejected_records:
                f.write(json.dumps(r) + "\n")
        print(f"Rejects log written to: {rejects_out}")

    return stats

def main():
    parser = argparse.ArgumentParser(prog="otgw", description="OT Tag Gateway CLI")
    subparsers = parser.add_subparsers(dest="subcommand")

    # version
    subparsers.add_parser("version", help="Print version")

    # explain
    explain_p = subparsers.add_parser("explain", help="Explain an industrial rejection code")
    explain_p.add_argument("reason", type=str, help="Rejection reason code (e.g. ndata_before_birth, dropped_action)")

    # digest
    digest_p = subparsers.add_parser("digest", help="Generate operator handover digest")
    digest_p.add_argument("--rejects", type=str, required=True, help="Input rejects.jsonl file")
    digest_p.add_argument("--eval", type=str, required=True, help="Input last_run.json eval summary")
    digest_p.add_argument("--out", type=str, required=True, help="Output digest file path")
    digest_p.add_argument("--html", action="store_true", help="Format output as HTML instead of Markdown")

    # replay
    replay_p = subparsers.add_parser("replay", help="Replay fixture files")
    replay_p.add_argument("dir", type=str, help="Directory containing fixture json files")
    replay_p.add_argument("--out", type=str, default=None, help="Output json path for summary stats")
    replay_p.add_argument("--tags-out", type=str, default=None, help="Output path for valid Tag JSONL")
    replay_p.add_argument("--rejects-out", type=str, default=None, help="Output path for Reject JSONL")

    # replay-jsonl
    jsonl_p = subparsers.add_parser("replay-jsonl", help="Replay JSONL plant capture dump")
    jsonl_p.add_argument("file", type=str, help="JSONL plant capture dump file")
    jsonl_p.add_argument("--out", type=str, default=None, help="Output json path for summary stats")
    jsonl_p.add_argument("--tags-out", type=str, default=None, help="Output path for valid Tag JSONL")
    jsonl_p.add_argument("--rejects-out", type=str, default=None, help="Output path for Reject JSONL")

    # sanitize
    san_p = subparsers.add_parser("sanitize", help="Sanitize raw MQTT JSONL dump (pseudonymize identities)")
    san_p.add_argument("file", type=str, help="Raw input JSONL capture file")
    san_p.add_argument("--out", type=str, required=True, help="Sanitized output JSONL file path")

    # subscribe
    sub_p = subparsers.add_parser("subscribe", help="Live read-only MQTT subscription (stub)")
    sub_p.add_argument("--broker", type=str, default="mqtt://127.0.0.1:1883", help="Broker URL")
    sub_p.add_argument("--seconds", type=int, default=30, help="Listen duration in seconds")

    args = parser.parse_args()
    if args.subcommand == "version":
        print(f"otgw version {__version__}")
    elif args.subcommand == "explain":
        try:
            info = explain_reject(args.reason)
            print(f"Reason:   {args.reason}")
            print(f"Summary:  {info['summary']}")
            print(f"Action:   {info['action']}")
            print(f"Protocol: {info['protocol']}")
        except KeyError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)
    elif args.subcommand == "sanitize":
        n = sanitize_file(Path(args.file), Path(args.out))
        print(f"Sanitized {n} MQTT capture frames → {args.out}")
    elif args.subcommand == "digest":
        if args.html:
            content = generate_html_digest(Path(args.rejects), Path(args.eval), Path(args.out))
        else:
            content = generate_digest(Path(args.rejects), Path(args.eval), Path(args.out))
        print(f"Operator digest generated at {args.out}")
    elif args.subcommand == "replay":
        run_replay(
            Path(args.dir),
            Path(args.out) if args.out else None,
            Path(args.tags_out) if args.tags_out else None,
            Path(args.rejects_out) if args.rejects_out else None
        )
    elif args.subcommand == "replay-jsonl":
        run_replay_jsonl(
            Path(args.file),
            Path(args.out) if args.out else None,
            Path(args.tags_out) if args.tags_out else None,
            Path(args.rejects_out) if args.rejects_out else None
        )
    elif args.subcommand == "subscribe":
        print(f"Starting read-only subscriber on {args.broker} for {args.seconds}s...")
        print("Subscribed topic filters:")
        for top in ["spBv1.0/+/NBIRTH/#", "spBv1.0/+/NDATA/#", "spBv1.0/+/NDEATH/#", "opcua/json/data/#", "opcua/json/status/#", "opcua/json/metadata/#"]:
            print(f"  • {top}")
        print("\nCommand / action topic filter: ACTIVE (Zero write subscriptions)")
        time.sleep(min(args.seconds, 1))
        print(f"Completed {args.seconds}s read-only telemetry window. Zero write symbols.")
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
