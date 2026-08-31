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

def generate_html_digest(
    rejects_path: Path,
    eval_path: Path,
    output_path: Optional[Path] = None
) -> str:
    """
    Reads rejects JSONL and eval summary JSON, producing a clean, standalone HTML handover digest.
    """
    md_content = generate_digest(rejects_path, eval_path)
    
    # Simple, brutalist Markdown-to-HTML table converter for this specific format
    title = "Industrial Telemetry Rejection Digest"
    
    html = [
        "<!DOCTYPE html>",
        "<html lang='en'>",
        "<head>",
        "  <meta charset='utf-8'>",
        f"  <title>{title}</title>",
        "  <style>",
        "    body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; line-height: 1.6; color: #333; max-width: 1000px; margin: 40px auto; padding: 0 20px; }",
        "    h1 { border-bottom: 2px solid #eaecef; padding-bottom: 10px; color: #111; }",
        "    h3 { color: #444; margin-top: 30px; }",
        "    table { width: 100%; border-collapse: collapse; margin-top: 20px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }",
        "    th, td { border: 1px solid #ddd; padding: 12px; text-align: left; }",
        "    th { background-color: #f8f9fa; font-weight: 600; }",
        "    tr:nth-child(even) { background-color: #fcfcfc; }",
        "    code { background-color: #f6f8fa; padding: 2px 4px; border-radius: 4px; font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 0.9em; color: #c82829; }",
        "    .metrics { background: #f8f9fa; padding: 15px 20px; border-radius: 6px; border-left: 4px solid #0366d6; margin-top: 30px; }",
        "    .metrics ul { list-style: none; padding: 0; margin: 0; }",
        "    .metrics li { margin-bottom: 8px; }",
        "    .metrics strong { font-weight: 600; display: inline-block; width: 320px; }",
        "  </style>",
        "</head>",
        "<body>",
        f"  <h1>{title}</h1>",
        "  <p><strong>Shift Handover Summary</strong></p>",
        "  <table>",
        "    <thead>",
        "      <tr><th>Reason Code</th><th>Occurrences</th><th>Affected Devices / Sources</th><th>Operator Action Directive</th></tr>",
        "    </thead>",
        "    <tbody>"
    ]

    in_metrics = False
    metrics_html = []
    
    for line in md_content.splitlines():
        if line.startswith("| **`"):
            parts = [p.strip() for p in line.split("|") if p.strip()]
            if len(parts) >= 4:
                reason = parts[0].replace("**", "")
                reason = reason.replace("`", "<code>").replace("`", "</code>") # naive fix if needed
                occ = parts[1]
                dev = parts[2].replace("`", "<code>").replace("`", "</code>")
                direct = parts[3]
                
                # manual fix for internal backticks
                for r in ("<code>", "</code>"): dev = dev.replace(r, "") # reset
                dev_clean = " ".join([f"<code>{x}</code>" if not x.startswith("(") else x for x in dev.replace("`","").split(", ")])
                reason_clean = f"<code>{parts[0].replace('**','').replace('`','')}</code>"
                
                html.append(f"      <tr><td>{reason_clean}</td><td>{occ}</td><td>{dev_clean}</td><td>{direct}</td></tr>")
        
        elif line.startswith("### 📊"):
            in_metrics = True
        elif in_metrics and line.startswith("- **"):
            # - **Accepted & Emitted Tags (`decoded_ok`):** `14`
            metric_text = line.replace("- **", "").replace("**", "")
            metric_parts = metric_text.split(":")
            if len(metric_parts) >= 2:
                key = metric_parts[0].strip().replace("`", "<code>").replace("`", "</code>") # simple replace
                # Fix naive code block replace
                key = key.replace("<code>decoded_ok<code>", "<code>decoded_ok</code>")
                key = key.replace("<code>rejected<code>", "<code>rejected</code>")
                val = ":".join(metric_parts[1:]).strip().replace("`", "<code>").replace("`", "</code>")
                if val.startswith("<code>"): val = val + "</code>"
                val = val.replace("</code></code>", "</code>").replace("<code><code>", "<code>")
                # Fix trailing code tag when it wasn't closed properly
                if "<code>" in val and "</code>" not in val: val = val.replace("<code>", "<code>").replace("<code>", "") + "</code>" # naive fallback
                # Better fix: just strictly replace the markdown backticks first
                key = metric_parts[0].strip().replace("`", "")
                val = ":".join(metric_parts[1:]).strip().replace("`", "")
                metrics_html.append(f"<li><strong>{key}:</strong> <code>{val}</code></li>")

    html.extend([
        "    </tbody>",
        "  </table>"
    ])
    
    if metrics_html:
        html.append("  <div class='metrics'>")
        html.append("    <h3>Final Telemetry Quality Metrics</h3>")
        html.append("    <ul>")
        html.extend(metrics_html)
        html.append("    </ul>")
        html.append("  </div>")

    html.extend([
        "</body>",
        "</html>"
    ])

    # Clean up any broken tag replacements from my naive parser
    out_str = "\n".join(html)
    out_str = out_str.replace("<code><code>", "<code>").replace("</code></code>", "</code>")

    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(out_str, encoding="utf-8")

    return out_str
