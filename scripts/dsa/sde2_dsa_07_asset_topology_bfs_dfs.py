#!/usr/bin/env python3
"""
Day 7 DSA: Plant Equipment Asset Topology Traversal (LeetCode 200 / Graph BFS/DFS)
Finds connected equipment failure zones and propagation dependencies.
Time: O(V + E) | Space: O(V)
"""
from collections import deque
from typing import Dict, List, Set

def find_subsystem_assets(adjacency: Dict[str, List[str]], root_asset: str) -> Set[str]:
    """
    BFS traversal of plant equipment connected to root asset.
    """
    visited = set()
    queue = deque([root_asset])
    visited.add(root_asset)

    while queue:
        node = queue.popleft()
        for neighbor in adjacency.get(node, []):
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append(neighbor)

    return visited

def test():
    plant_graph = {
        "Tank_01": ["Pump_01", "Sensor_Level_01"],
        "Pump_01": ["Valve_Out_01"],
        "Valve_Out_01": ["Header_02"],
        "Header_02": [],
        "Sensor_Level_01": [],
        "Isolated_Generator": []
    }
    connected = find_subsystem_assets(plant_graph, "Tank_01")
    assert connected == {"Tank_01", "Pump_01", "Sensor_Level_01", "Valve_Out_01", "Header_02"}
    assert "Isolated_Generator" not in connected
    print("✓ Day 7 (Asset Topology Graph Traversal) Passed.")

if __name__ == "__main__":
    test()
