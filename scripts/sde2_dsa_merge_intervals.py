#!/usr/bin/env python3
"""
sde2_dsa_merge_intervals.py
===========================
Daily SDE-2 Core DSA Exercise (Problem 1: Interval Merging & Event Stream Deduplication).
Target: LeetCode 56 / Industrial Telemetry Buffered Timestamp Range Consolidation.
Time Complexity: O(N log N) | Space Complexity: O(N)
"""

from typing import List

def merge_intervals(intervals: List[List[int]]) -> List[List[int]]:
    """
    Merges overlapping sensor active windows / telemetry buffer ranges.
    Example: [[1,3],[2,6],[8,10],[15,18]] -> [[1,6],[8,10],[15,18]]
    """
    if not intervals:
        return []

    # 1. Sort by start timestamp
    intervals.sort(key=lambda x: x[0])
    merged = [intervals[0]]

    for current in intervals[1:]:
        prev = merged[-1]
        if current[0] <= prev[1]:
            # Overlapping intervals -> merge end bounds
            prev[1] = max(prev[1], current[1])
        else:
            merged.append(current)

    return merged

def test_merge_intervals():
    # Test 1: Standard overlapping windows
    assert merge_intervals([[1,3],[2,6],[8,10],[15,18]]) == [[1,6],[8,10],[15,18]]
    
    # Test 2: Adjacent touching windows
    assert merge_intervals([[1,4],[4,5]]) == [[1,5]]
    
    # Test 3: Fully contained window
    assert merge_intervals([[1,10],[2,5],[6,8]]) == [[1,10]]
    
    # Test 4: Disjoint windows
    assert merge_intervals([[1,2],[3,4],[5,6]]) == [[1,2],[3,4],[5,6]]

    print("✓ All DSA Merge Interval test cases passed successfully.")

if __name__ == "__main__":
    test_merge_intervals()
