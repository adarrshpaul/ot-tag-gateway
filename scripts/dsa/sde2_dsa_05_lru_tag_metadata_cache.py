#!/usr/bin/env python3
"""
Day 5 DSA: LRU Tag Metadata Cache (LeetCode 146)
Fast O(1) lookup and eviction for OPC UA NodeId / DataSetMetaData mappings.
Time: O(1) get/put | Space: O(Capacity)
"""
from collections import OrderedDict
from typing import Any, Optional

class LRUTagCache:
    def __init__(self, capacity: int):
        self.capacity = capacity
        self.cache = OrderedDict()

    def get(self, key: str) -> Optional[Any]:
        if key not in self.cache:
            return None
        self.cache.move_to_end(key)
        return self.cache[key]

    def put(self, key: str, value: Any) -> None:
        if key in self.cache:
            self.cache.move_to_end(key)
        self.cache[key] = value
        if len(self.cache) > self.capacity:
            self.cache.popitem(last=False)

def test():
    cache = LRUTagCache(2)
    cache.put("FT21", {"unit": "kg/s"})
    cache.put("TT01", {"unit": "degC"})
    assert cache.get("FT21") == {"unit": "kg/s"}
    cache.put("PT05", {"unit": "bar"}) # evicts TT01
    assert cache.get("TT01") is None
    assert cache.get("FT21") == {"unit": "kg/s"}
    print("✓ Day 5 (LRU Tag Metadata Cache) Passed.")

if __name__ == "__main__":
    test()
