import sys
from otgw.decode.sparkplug import SparkplugDecoder

def test_silent_reconnect_resets_sequence():
    decoder = SparkplugDecoder()

    # 1. Normal NBIRTH (seq=0)
    b_topic = "spBv1.0/GroupA/NBIRTH/Edge1"
    b_payload = {"timestamp": 1000, "seq": 0, "metrics": [{"name": "status", "value": "ok"}]}
    ok, err, tags = decoder.decode_message(b_topic, b_payload)
    assert ok

    # 2. Normal NDATA (seq=1)
    d_topic = "spBv1.0/GroupA/NDATA/Edge1"
    d_payload1 = {"timestamp": 2000, "seq": 1, "metrics": [{"name": "vib", "value": 2.8}]}
    ok, err, tags = decoder.decode_message(d_topic, d_payload1)
    assert ok
    assert len(tags) == 1

    # 3. SILENT RECONNECT: Edge1 drops and restarts. No NDEATH is sent.
    d_payload2 = {"timestamp": 3000, "seq": 0, "metrics": [{"name": "vib", "value": 2.9}]}
    ok, err, tags = decoder.decode_message(d_topic, d_payload2)
    assert not ok
    assert err == "ndata_before_birth"
    assert decoder.nodes[("GroupA", "Edge1")]["state"] == "OFFLINE"

    # 4. Valid rebirth restores the session
    b_payload2 = {"timestamp": 4000, "seq": 0, "metrics": [{"name": "status", "value": "ok"}]}
    ok, err, tags = decoder.decode_message(b_topic, b_payload2)
    assert ok
    assert decoder.nodes[("GroupA", "Edge1")]["state"] == "ONLINE"

    print("Test passed!")

if __name__ == "__main__":
    test_silent_reconnect_resets_sequence()
