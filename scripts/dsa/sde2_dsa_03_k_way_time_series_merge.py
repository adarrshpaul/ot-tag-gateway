#!/usr/bin/env python3
"""
Day 3 DSA: K-Way Sorted Stream Merge (LeetCode 23)
Merges K sorted sensor telemetry streams into a unified chronological stream using Min-Heap.
Time: O(N log K) | Space: O(K)
"""
import heapq
from typing import List, Tuple, Any

def merge_k_sensor_streams(streams: List[List[Tuple[float, str, Any]]]) -> List[Tuple[float, str, Any]]:
    # heap elements: (timestamp, stream_idx, element_idx, metric, value)
    heap = []
    for i, s in enumerate(streams):
        if s:
            heapq.heappush(heap, (s[0][0], i, 0, s[0][1], s[0][2]))

    result = []
    while heap:
        ts, stream_idx, elem_idx, metric, val = heapq.heappop(heap)
        result.append((ts, metric, val))

        next_idx = elem_idx + 1
        if next_idx < len(streams[stream_idx]):
            next_elem = streams[stream_idx][next_idx]
            heapq.heappush(heap, (next_elem[0], stream_idx, next_idx, next_elem[1], next_elem[2]))

    return result

def test():
    s1 = [(1.0, "temp", 20.0), (3.0, "temp", 21.0)]
    s2 = [(2.0, "press", 100.0), (4.0, "press", 102.0)]
    s3 = [(0.5, "flow", 12.0), (2.5, "flow", 13.0)]

    merged = merge_k_sensor_streams([s1, s2, s3])
    timestamps = [m[0] for m in merged]
    assert timestamps == [0.5, 1.0, 2.0, 2.5, 3.0, 4.0]
    print("✓ Day 3 (K-Way Stream Merge) Passed.")

if __name__ == "__main__":
    test()
