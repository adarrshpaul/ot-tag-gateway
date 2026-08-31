#!/usr/bin/env python3
"""
Day 2 DSA: Sliding Window Rate Limiter (LeetCode 3 / Token Bucket)
Tracks burst telemetry within a sliding time window.
Time: O(1) per check | Space: O(K) where K is max events
"""
from collections import deque

class SlidingWindowRateLimiter:
    def __init__(self, max_requests: int, window_sec: float):
        self.max_requests = max_requests
        self.window_sec = window_sec
        self.timestamps = deque()

    def allow_request(self, current_time: float) -> bool:
        # Evict timestamps older than window
        while self.timestamps and self.timestamps[0] <= current_time - self.window_sec:
            self.timestamps.popleft()

        if len(self.timestamps) < self.max_requests:
            self.timestamps.append(current_time)
            return True
        return False

def test():
    limiter = SlidingWindowRateLimiter(max_requests=3, window_sec=10.0)
    assert limiter.allow_request(1.0) is True
    assert limiter.allow_request(2.0) is True
    assert limiter.allow_request(3.0) is True
    assert limiter.allow_request(4.0) is False  # Exceeded 3 in 10s
    assert limiter.allow_request(11.5) is True  # 1.0 evicted
    print("✓ Day 2 (Sliding Window Rate Limiter) Passed.")

if __name__ == "__main__":
    test()
