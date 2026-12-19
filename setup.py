"""Reads a GVRP instance file and builds the GVRP model."""

import math
import os

from model import Node, Cluster, GVRP

INSTANCE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "instance.txt")


def distance(a, b):
    """Euclidean distance rounded to the nearest integer."""
    return round(math.sqrt((a.x - b.x) ** 2 + (a.y - b.y) ** 2))


def load_instance(path=INSTANCE_FILE):
    """
    Parses the instance file. Nodes are numbered 0..n-1 with node 0 the depot,
    clusters are numbered 0..m-1 (see instructions.md for the file structure).
    """
    with open(path) as f:
        lines = [line.strip() for line in f if line.strip()]

    # Header: <KEY> : <value>
    header = {}
    i = 0
    while lines[i] != "NODE_COORD_SECTION":
        key, value = lines[i].split(":", 1)
        header[key.strip()] = value.strip()
        i += 1
    i += 1

    num_clusters = int(header["GVRP_SETS"])

    # NODE_COORD_SECTION: <node id> <x> <y>
    nodes = []
    while lines[i] != "GVRP_SET_SECTION":
        node_id, x, y = lines[i].split()
        nodes.append(Node(int(node_id), float(x), float(y)))
        i += 1
    i += 1

    # GVRP_SET_SECTION: <cluster id> <node ids ...> -1
    clusters = []
    for _ in range(num_clusters):
        parts = [int(p) for p in lines[i].split()]
        members = [nodes[p] for p in parts[1:-1]]
        cluster = Cluster(parts[0], members)
        for n in members:
            n.cluster = cluster
        clusters.append(cluster)
        i += 1

    # DEMAND_SECTION: <cluster id> <demand>
    assert lines[i] == "DEMAND_SECTION"
    i += 1
    for _ in range(num_clusters):
        cluster_id, demand = lines[i].split()
        clusters[int(cluster_id)].demand = int(demand)
        i += 1

    dist = [[0 if a is b else distance(a, b) for b in nodes] for a in nodes]

    name = os.path.splitext(os.path.basename(path))[0]
    return GVRP(name, int(header["CAPACITY"]), int(header["VEHICLES"]), nodes, clusters, dist)


if __name__ == "__main__":
    m = load_instance()
    print(m)
    print("Total demand:", sum(c.demand for c in m.clusters))
