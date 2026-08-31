"""
cli.py
======
OT Tag Gateway CLI.
Commands:
  otgw version
  otgw replay <directory> [--out <file>]
"""

import sys
import json
import argparse
from pathlib import Path
from typing import Dict, Any

from .model import Tag
from .gate import TagGate
from .decode.sparkplug import SparkplugDecoder
from .decode.opcua_pubsub_mqtt import OpcUaPubSubDecoder
from .decode.coap_senml import CoapSenmlDecoder

__version__ = "0.1.0"

def run_replay(dir_path: Path, out_path: Path = None, tags_out: Path = None, rejects_out: Path = None) -> Dict[str, Any]:
    stats = {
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

    sp_dec = SparkplugDecoder()
    opc_dec = OpcUaPubSubDecoder(require_metadata=True)
    coap_dec = CoapSenmlDecoder()

    emitted_tags: list[dict] = []
    rejected_records: list[dict] = []

    # Discover and process fixture files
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
                rejected_records.append({
                    "proto": "sparkplug-b",
                    "file": f.name,
                    "reason": reason,
                    "payload": payload
                })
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
                        rejected_records.append({
                            "proto": "sparkplug-b",
                            "file": f.name,
                            "reason": reason,
                            "tag": t.to_dict()
                        })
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
                rejected_records.append({
                    "proto": "opcua-pubsub-mqtt",
                    "file": f.name,
                    "reason": reason,
                    "payload": payload
                })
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
                        rejected_records.append({
                            "proto": "opcua-pubsub-mqtt",
                            "file": f.name,
                            "reason": reason,
                            "tag": t.to_dict()
                        })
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
                rejected_records.append({
                    "proto": "coap-senml",
                    "file": f.name,
                    "reason": reason,
                    "payload": payload
                })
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
                        rejected_records.append({
                            "proto": "coap-senml",
                            "file": f.name,
                            "reason": reason,
                            "tag": t.to_dict()
                        })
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

from .explain import explain_reject, TAXONOMY

def main():
    parser = argparse.ArgumentParser(prog="otgw", description="OT Tag Gateway")
    subparsers = parser.add_subparsers(dest="subcommand")

    # version
    subparsers.add_parser("version", help="Print version")

    # explain
    explain_p = subparsers.add_parser("explain", help="Explain an industrial rejection code")
    explain_p.add_argument("reason", type=str, help="Rejection reason code (e.g. ndata_before_birth, dropped_action)")

    # replay
    replay_p = subparsers.add_parser("replay", help="Replay fixture files")
    replay_p.add_argument("dir", type=str, help="Directory containing fixture json files")
    replay_p.add_argument("--out", type=str, default=None, help="Output json path for summary stats")
    replay_p.add_argument("--tags-out", type=str, default=None, help="Output path for valid Tag JSONL")
    replay_p.add_argument("--rejects-out", type=str, default=None, help="Output path for Reject JSONL")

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
    elif args.subcommand == "replay":
        run_replay(
            Path(args.dir),
            Path(args.out) if args.out else None,
            Path(args.tags_out) if args.tags_out else None,
            Path(args.rejects_out) if args.rejects_out else None
        )
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
