#!/usr/bin/env python3
"""
Day 4 DSA: Protocol Grammar Finite State Machine (LeetCode 65)
Validates standard Sparkplug B topic grammar via deterministic FSM.
Grammar: spBv1.0/<group_id>/<msg_type>/<edge_node_id>[/<device_id>]
Time: O(N) | Space: O(1)
"""
def is_valid_sparkplug_topic(topic: str) -> bool:
    tokens = topic.split("/")
    if len(tokens) not in (4, 5):
        return False
    if tokens[0] != "spBv1.0":
        return False
    if not tokens[1]: # group_id
        return False
    valid_msgs = {"NBIRTH", "NDATA", "NDEATH", "DBIRTH", "DDATA", "DDEATH", "NCMD", "DCMD"}
    if tokens[2] not in valid_msgs:
        return False
    if not tokens[3]: # edge_node_id
        return False
    if len(tokens) == 5 and not tokens[4]: # device_id if present
        return False
    return True

def test():
    assert is_valid_sparkplug_topic("spBv1.0/PlantA/NBIRTH/Edge01") is True
    assert is_valid_sparkplug_topic("spBv1.0/PlantA/DBIRTH/Edge01/Pump01") is True
    assert is_valid_sparkplug_topic("spBv1.0/PlantA/INVALID_MSG/Edge01") is False
    assert is_valid_sparkplug_topic("bad_prefix/PlantA/NBIRTH/Edge01") is False
    print("✓ Day 4 (Protocol Grammar FSM) Passed.")

if __name__ == "__main__":
    test()
