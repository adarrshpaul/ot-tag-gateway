# Contributing & The "Free Digest" Funnel

The fastest way to contribute to this project isn't writing code—it's providing **real-world MQTT captures** to test the gate against non-synthetic edge cases.

## The Offer: Audit Your Own Broker

If you are an SI or Reliability Engineer, you can use this repo to audit your own plant broker in 10 minutes, entirely on your own hardware. 

If your wireless gateways (like a BLE-to-MQTT bridge) ever drop and reconnect without firing a Last Will `NDEATH`, they will stream un-birthed ghost tags. Eclipse's own reference historian explicitly *does not check for this*, meaning those ghosts are currently sitting in your Time-Series database.

### How to audit safely (Zero Friction)
You do not need to share your IPs, plant names, or proprietary setpoints with anyone.

1. Capture 15-30 minutes of traffic from a test/lab broker (pick one specific device topic, avoid `#` on prod):
```bash
mosquitto_sub -t 'spBv1.0/Lab/+' -v -F '{"topic":"%t","payload":%p,"ts":"%I"}' > capture.jsonl
```

2. Run the gate locally:
```bash
otgw digest --rejects out/rejects.jsonl --eval eval/last_run.json --out out/report.html --html
```

### Share the Results
If the gate catches `ndata_before_birth` or sequence resets that your historian missed, **I want to hear about it**. 
Open an issue with the anonymized reject counts. It builds the public conformance pack, and you get a free audit of your broker hygiene.
