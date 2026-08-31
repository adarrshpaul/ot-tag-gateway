#!/usr/bin/env python3
"""
Day 1 DSA: Interval Merging (LeetCode 56)
Consolidating telemetry buffer active timestamp ranges.
Time: O(N log N) | Space: O(N)
"""
from typing import List

def merge_intervals(intervals: List[List[int]]) -> List[List[int]]:
    if not intervals:
        return []
    intervals.sort(key=lambda x: x[0])
    merged = [intervals[0]]
    for cur in intervals[1:]:
        prev = merged[-1]
        if cur[0] <= prev[1]:
            prev[1] = max(prev[1], cur[1])
        else:
            merged.append(cur)
    return merged

def test():
    assert merge_intervals([[1,3],[2,6],[8,10],[15,18]]) == [[1,6],[8,10],[15,18]]
    assert merge_intervals([[1,4],[4,5]]) == [[1,5]]
    print("✓ Day 1 (Merge Intervals) Passed.")

if __name__ == "__main__":
    test()
