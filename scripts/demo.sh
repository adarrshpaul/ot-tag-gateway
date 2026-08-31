#!/usr/bin/env bash
# demo.sh — 3-minute standalone terminal walkthrough of OT Tag Gateway
set -e

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )/.." >/dev/null 2>&1 && pwd )"
cd "$DIR"

echo "========================================================================"
echo "🏭 OT TAG GATEWAY — DETERMINISTIC MULTI-PROTOCOL INGESTION DEMO"
echo "========================================================================"
echo ""
echo "► [1] Running Automated Replay Across All Industrial Protocol Fixtures..."
mkdir -p out eval
PYTHONPATH=src python3 -m otgw.cli replay fixtures/ \
  --out eval/last_run.json \
  --tags-out out/tags.jsonl \
  --rejects-out out/rejects.jsonl

echo ""
echo "========================================================================"
echo "► [2] Sample Valid Emitted Canonical Tags (out/tags.jsonl):"
head -n 3 out/tags.jsonl

echo ""
echo "========================================================================"
echo "► [3] Sample Rejected Payloads with Named Failure Reason (out/rejects.jsonl):"
head -n 2 out/rejects.jsonl

echo ""
echo "========================================================================"
echo "► [4] Final Replay Metrics Summary (eval/last_run.json):"
cat eval/last_run.json

echo ""
echo "========================================================================"
echo "► [5] Generating Operator Handover Digest (out/digest.md):"
PYTHONPATH=src python3 -m otgw.cli digest \
  --rejects out/rejects.jsonl --eval eval/last_run.json --out out/digest.md
echo "---- digest ----"
cat out/digest.md

echo ""
echo "========================================================================"
echo "🎉 DEMO COMPLETE: Fail closed on un-birthed data and bad quality."
echo "========================================================================"
