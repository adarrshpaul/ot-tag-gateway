# Mosquitto / Generic MQTT Adapter

We do not write a massive Python driver to subscribe to Mosquitto. Mosquitto already ships with a robust subscriber `mosquitto_sub`. 

To integrate standard MQTT dumps with `ot-tag-gateway`, you just use `mosquitto_sub`'s native JSON output format (`-F %j`) to map directly into our `otgw-plant-jsonl-v1` frozen ingest contract.

## The One-Line Adapter

Run this on your IT server to capture the OT DMZ broker:

```bash
mosquitto_sub -h 10.0.1.55 -t '#' -v \
  -F '{"topic":"%t","payload":%p,"ts":"%I"}' \
  > /tmp/mosquitto_capture.jsonl
```

## How It Works

- `%t`: Injects the MQTT topic (e.g., `spBv1.0/Plant/NDATA/Node`).
- `%p`: Injects the raw JSON payload natively (no escaping needed).
- `%I`: Injects the ISO-8601 timestamp of when the broker received the message.

## The Pipeline

Once the capture runs for an hour (or a shift), pass it through the gateway before pushing to your historian (like ThingsBoard or AWS Timestream).

```bash
# Sanitize it (if handing over to a third-party SI)
otgw sanitize /tmp/mosquitto_capture.jsonl --out /tmp/clean_capture.jsonl

# Run the quality gate
otgw replay-jsonl /tmp/clean_capture.jsonl \
  --tags-out /var/historian/inbox/valid_tags.jsonl \
  --rejects-out /var/historian/quarantine/rejects.jsonl
```

This tiny command perfectly bridges Mosquitto into a fail-closed data architecture without writing a single line of custom Python subscription logic.
