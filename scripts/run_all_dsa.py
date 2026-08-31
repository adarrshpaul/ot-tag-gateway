#!/usr/bin/env bash
# run_all_dsa.py — Executes all 7 daily SDE-2 DSA exercises in one shot
set -e

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )/dsa" >/dev/null 2>&1 && pwd )"

echo "========================================================================"
echo "🧠 RUNNING COMPLETE 7-DAY SDE-2 DSA PREPARATION BATTERY"
echo "========================================================================"

for script in "$DIR"/sde2_dsa_*.py; do
    python3 "$script"
done

echo "========================================================================"
echo "🎉 ALL 7 SDE-2 DSA PROBLEMS VERIFIED AND GREEN"
echo "========================================================================"
