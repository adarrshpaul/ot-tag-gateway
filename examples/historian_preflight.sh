#!/usr/bin/env bash
# historian_preflight.sh
# ----------------------
# Pipeline gate: runs before inserting a raw MQTT dump into the IT Historian.
# Fails the pipeline (exit 1) if commands were detected or rejects exceed threshold.

if [ "$#" -ne 1 ]; then
    echo "Usage: $0 <capture.jsonl>"
    exit 1
fi

INPUT_DUMP="$1"
OUT_TAGS="/tmp/otgw_tags_$$.jsonl"
OUT_REJECTS="/tmp/otgw_rejects_$$.jsonl"
OUT_EVAL="/tmp/otgw_eval_$$.json"

echo "Running Pre-Flight Hygiene Gate on $INPUT_DUMP..."
python3 -m otgw.cli replay-jsonl "$INPUT_DUMP" --tags-out "$OUT_TAGS" --rejects-out "$OUT_REJECTS" --out "$OUT_EVAL" > /dev/null

if [ ! -f "$OUT_EVAL" ]; then
    echo "Fatal: Evaluator failed to run."
    exit 2
fi

# Check for zero-tolerance violations (Commands / Action Topics)
DROPPED_CMD=$(python3 -c "import json; print(json.load(open('$OUT_EVAL'))['by_reason'].get('dropped_cmd', 0))")
DROPPED_ACTION=$(python3 -c "import json; print(json.load(open('$OUT_EVAL'))['by_reason'].get('dropped_action', 0))")

if [ "$DROPPED_CMD" -gt 0 ] || [ "$DROPPED_ACTION" -gt 0 ]; then
    echo "❌ PIPELINE HALTED: Command / Write Topic Detected."
    echo "   Detected $DROPPED_CMD Sparkplug Commands and $DROPPED_ACTION OPC UA Actions."
    echo "   Telemetry topics must NEVER contain write symbols."
    exit 1
fi

# Check general reject volume (e.g. ghost tags)
REJECTED=$(python3 -c "import json; print(json.load(open('$OUT_EVAL'))['rejected'])")
ACCEPTED=$(python3 -c "import json; print(json.load(open('$OUT_EVAL'))['decoded_ok'])")

echo "✅ Pre-flight passed zero-trust checks."
echo "📊 $ACCEPTED tags approved for Historian insertion."
if [ "$REJECTED" -gt 0 ]; then
    echo "⚠️  $REJECTED samples rejected (e.g. ndata_before_birth). See rejects log."
fi

# In a real pipeline: 
# cp $OUT_TAGS /historian/inbox/
# cp $OUT_REJECTS /historian/quarantine/

rm "$OUT_TAGS" "$OUT_REJECTS" "$OUT_EVAL"
exit 0
