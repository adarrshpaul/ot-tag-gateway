#!/usr/bin/env python3
"""
Day 6 DSA: Monotonic Stack Threshold Detector (LeetCode 739)
Finds next time-step exceeding alarm deadband threshold using monotonic stack.
Time: O(N) | Space: O(N)
"""
from typing import List

def next_exceeding_threshold_steps(temperatures: List[float]) -> List[int]:
    """
    Returns array where res[i] is number of steps until a higher temperature occurs.
    """
    n = len(temperatures)
    res = [0] * n
    stack = [] # stores indices

    for i in range(n):
        while stack and temperatures[i] > temperatures[stack[-1]]:
            prev_idx = stack.pop()
            res[prev_idx] = i - prev_idx
        stack.append(i)

    return res

def test():
    temps = [65.0, 70.0, 68.0, 75.0, 60.0]
    # 65 -> 70 (1 step), 70 -> 75 (2 steps), 68 -> 75 (1 step), 75 -> none (0), 60 -> none (0)
    assert next_exceeding_threshold_steps(temps) == [1, 2, 1, 0, 0]
    print("✓ Day 6 (Monotonic Stack Deadband) Passed.")

if __name__ == "__main__":
    test()
