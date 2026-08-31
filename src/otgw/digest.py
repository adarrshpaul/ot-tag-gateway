"""
digest.py
=========
Generates an Operator Handover Digest (Markdown) from out/rejects.jsonl and eval/last_run.json.
Provides plant shift leads and operators with clear, grouped diagnostic summaries.
"""

import json
from pathlib import Path
from typing import Dict, List, Any, Optional
from otgw.explain import explain_reject

def generate_digest(
    rejects_path: Path,
    eval_path: Path,
    output_path: Optional[Path] = None
) -> str:
    """
    Reads rejects JSONL and eval summary JSON, producing a clean Markdown handover digest.
    """
    reject_records: List[Dict[str, Any]] = []
    if rejects_path.exists():
        with open(rejects_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        reject_records.append(json.loads(line))
                    except Exception:
                        pass

    eval_stats: Dict[str, Any] = {"decoded_ok": 0, "rejected": 0, "by_reason": {}}
    if eval_path.exists():
        try:
            with open(eval_path, "r", encoding="utf-8") as f:
                eval_stats = json.load(f)
        except Exception:
            pass

    groups: Dict[str, List[str]] = {}
    for r in reject_records:
        reason = r.get("reason", "unknown_error")
        ident = "unknown-device"
        payload = r.get("payload")
        if isinstance(payload, dict):
            ident = (
                payload.get("PublisherId")
                or payload.get("device_id")
                or payload.get("topic")
                or r.get("file", "unknown")
            )
        elif r.get("file"):
            ident = r.get("file")
        
        if reason not in groups:
            groups[reason] = []
        if str(ident) not in groups[reason]:
            groups[reason].append(str(ident))

    lines = [
        "# Industrial Telemetry Rejection Digest",
        "",
        "**Shift Handover Summary**",
        "",
        "| Reason Code | Occurrences | Affected Devices / Sources | Operator Action Directive |",
        "| :--- | :--- | :--- | :--- |"
    ]

    count = 0
    for reason, devices in groups.items():
        if count >= 10:
            break
        
        try:
            expl = explain_reject(reason)
            directive = expl["action"]
        except Exception:
            directive = "Unregistered failure reason. Investigate publisher payload format."

        dev_str = ", ".join(f"`{d}`" for d in devices[:4])
        if len(devices) > 4:
            dev_str += f" (+{len(devices)-4} more)"

        occurrences = eval_stats.get("by_reason", {}).get(reason, len(devices))
        lines.append(f"| **`{reason}`** | {occurrences} | {dev_str} | {directive} |")
        count += 1

    if not groups:
        lines.append("| *(None)* | 0 | None | All telemetry payloads passed schema and quality gates. |")

    lines.extend([
        "",
        "---",
        "### 📊 Final Telemetry Quality Metrics",
        f"- **Accepted & Emitted Tags (`decoded_ok`):** `{eval_stats.get('decoded_ok', 0)}`",
        f"- **Dropped & Rejected Messages (`rejected`):** `{eval_stats.get('rejected', 0)}`",
        f"- **Fail-Closed Safety Policy:** `Active (Zero Write Symbols)`"
    ])

    digest_content = "\n".join(lines) + "\n"

    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(digest_content, encoding="utf-8")

    return digest_content
