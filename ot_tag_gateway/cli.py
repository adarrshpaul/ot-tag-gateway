"""
cli.py
======
Command-Line Interface for OT Tag Gateway.
Usage:
  python -m ot_tag_gateway.cli run [--fixture <opcua|sparkplug|coap|all>] [--allow-bad-quality]
"""

import sys
import json
import argparse
from pathlib import Path
from .gateway import OTTagGateway

BOLD = "\033[1m"
GREEN = "\033[32m"
CYAN = "\033[36m"
YELLOW = "\033[33m"
RED = "\033[31m"
RESET = "\033[0m"

def run_fixtures(fixture_type: str = "all", allow_bad: bool = False):
    gw = OTTagGateway(allow_bad_quality=allow_bad)
    fixtures_dir = Path(__file__).parent.parent / "fixtures"

    print(f"\n{BOLD}{CYAN}========================================================================{RESET}")
    print(f"{BOLD}{CYAN}🏭 OT TAG GATEWAY — DETERMINISTIC MULTI-PROTOCOL INGESTION RUNNER{RESET}")
    print(f"{BOLD}{CYAN}========================================================================{RESET}\n")

    # 1. OPC UA Fixtures
    if fixture_type in ("all", "opcua"):
        print(f"{BOLD}► [1/3] Processing OPC UA TCP Fixtures...{RESET}")
        opc_good = fixtures_dir / "opcua" / "good_flow_meter.json"
        if opc_good.exists():
            data = json.loads(opc_good.read_text())
            tags = gw.ingest_opcua(
                node_id=data["node_id"],
                value=data["value"],
                status_code=data["status_code"],
                source_timestamp=data["source_timestamp"],
                unit=data.get("unit")
            )
            print(f"  {GREEN}✓ Ingested Good OPC UA DataValue:{RESET} Node: '{data['node_id']}' -> {len(tags)} tag emitted")

        opc_bad = fixtures_dir / "opcua" / "bad_quality_sensor.json"
        if opc_bad.exists():
            data = json.loads(opc_bad.read_text())
            tags = gw.ingest_opcua(
                node_id=data["node_id"],
                value=data["value"],
                status_code=data["status_code"],
                source_timestamp=data["source_timestamp"],
                unit=data.get("unit")
            )
            if not tags:
                print(f"  {YELLOW}⚠ Gate Dropped Bad Quality OPC UA DataValue:{RESET} Node: '{data['node_id']}' (StatusCode 0x80000000)")

    # 2. Sparkplug B Fixtures
    if fixture_type in ("all", "sparkplug"):
        print(f"\n{BOLD}► [2/3] Processing MQTT Sparkplug B Fixtures...{RESET}")
        sp_birth = fixtures_dir / "sparkplug" / "01_valid_nbirth.json"
        if sp_birth.exists():
            data = json.loads(sp_birth.read_text())
            tags = gw.ingest_sparkplug(data["topic"], data["payload"])
            print(f"  {GREEN}✓ Session Established (NBIRTH):{RESET} Topic: '{data['topic']}' -> {len(tags)} tags registered")

        sp_data = fixtures_dir / "sparkplug" / "02_valid_ndata.json"
        if sp_data.exists():
            data = json.loads(sp_data.read_text())
            tags = gw.ingest_sparkplug(data["topic"], data["payload"])
            print(f"  {GREEN}✓ Telemetry Ingested (NDATA):{RESET} Topic: '{data['topic']}' -> {len(tags)} tags emitted")

        sp_rejected = fixtures_dir / "sparkplug" / "03_rejected_ndata_no_birth.json"
        if sp_rejected.exists():
            data = json.loads(sp_rejected.read_text())
            tags = gw.ingest_sparkplug(data["topic"], data["payload"])
            if not tags:
                print(f"  {RED}✗ Gate REJECTED NDATA Before NBIRTH:{RESET} Topic: '{data['topic']}' (Session missing)")

    # 3. CoAP SenML Fixtures
    if fixture_type in ("all", "coap"):
        print(f"\n{BOLD}► [3/3] Processing CoAP SenML RFC 8428 Fixtures...{RESET}")
        coap_good = fixtures_dir / "coap" / "good_senml_temp_humidity.json"
        if coap_good.exists():
            data = json.loads(coap_good.read_text())
            tags = gw.ingest_coap(data, uri_path="/sensors/ambient")
            print(f"  {GREEN}✓ Unpacked SenML Record Array:{RESET} {len(tags)} channel tags emitted")

    print(f"\n{BOLD}{CYAN}------------------------------------------------------------------------{RESET}")
    print(f"{BOLD}📊 GATEWAY TELEMETRY SUMMARY:{RESET}")
    summary = gw.get_summary()
    print(f"  • Raw Messages Ingested : {summary['ingested_raw_messages']}")
    print(f"  • Valid Tags Emitted    : {summary['emitted_valid_tags']}")
    print(f"  • Invalid Tags Dropped  : {summary['dropped_invalid_tags']}")
    print(f"  • Quality Rejection Rate: {summary['drop_rate_pct']}%")
    print(f"{BOLD}{CYAN}------------------------------------------------------------------------{RESET}\n")

    print(f"{BOLD}📄 CANONICAL TELEMETRY STREAM SAMPLE (EMITTED NDJSON):{RESET}")
    for t in gw.emitted[:3]:
        print("  " + json.dumps(t.to_dict()))

    print(f"\n{BOLD}{GREEN}🎉 RUN COMPLETE: Single canonical tag schema enforced across all protocols.{RESET}\n")

def main():
    parser = argparse.ArgumentParser(prog="ot-tag-gateway", description="Deterministic OT Protocol Gateway")
    subparsers = parser.add_subparsers(dest="command", help="Available subcommands")

    run_parser = subparsers.add_parser("run", help="Run gateway ingestion on test fixtures")
    run_parser.add_argument("--fixture", choices=["opcua", "sparkplug", "coap", "all"], default="all", help="Target fixture set")
    run_parser.add_argument("--allow-bad-quality", action="store_true", help="Allow bad quality tags to pass through")

    args = parser.parse_args()
    if args.command == "run":
        run_fixtures(fixture_type=args.fixture, allow_bad=args.allow_bad_quality)
    else:
        run_fixtures(fixture_type="all")

if __name__ == "__main__":
    main()
