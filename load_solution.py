"""
Loads solution.txt and the instance, and checks that the solution is valid:
  - the reported cost matches the cost computed from the distance matrix,
  - the number of routes equals the number of available vehicles,
  - every route starts and ends at the depot and does not pass through it in between,
  - no route exceeds the vehicle capacity,
  - no customer is visited more than once,
  - every cluster is visited exactly once.

Usage: python load_solution.py [solution file]
"""

import os
import sys

from model import Route, Solution
from setup import load_instance

SOLUTION_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sample_solution.txt")


def read_solution(path):
    """Returns (reported cost, list of routes as lists of node ids)."""
    with open(path) as f:
        lines = [line.strip() for line in f if line.strip()]

    if not lines or not lines[0].lower().startswith("cost:"):
        raise ValueError("First line must be 'Cost:<cost>'")
    reported_cost = float(lines[0].split(":", 1)[1])

    routes = []
    for line in lines[1:]:
        try:
            routes.append([int(p) for p in line.split("-")])
        except ValueError:
            raise ValueError(f"Cannot parse route '{line}'")
    return reported_cost, routes


def check_solution(model, reported_cost, route_ids):
    """Returns (list of errors, computed cost). An empty error list means the solution is valid."""
    errors = []
    n = len(model.nodes)
    depot = model.depot.id

    # Number of routes: all available vehicles must be utilized
    if len(route_ids) != model.vehicles:
        errors.append(f"The solution has {len(route_ids)} routes, but exactly {model.vehicles} "
                      f"are required (all available vehicles must be utilized)")

    # Route structure and node ids
    routes = []
    for k, ids in enumerate(route_ids, start=1):
        label = f"Route {k} ({'-'.join(map(str, ids))})"
        if len(ids) < 3:
            errors.append(f"{label}: a route must visit at least one customer")
            continue
        if ids[0] != depot or ids[-1] != depot:
            errors.append(f"{label}: does not start and end at the depot ({depot})")
        if depot in ids[1:-1]:
            errors.append(f"{label}: passes through the depot in the middle of the route")
        bad = [i for i in ids if not 0 <= i < n]
        if bad:
            errors.append(f"{label}: unknown node ids {bad}")
            continue
        routes.append((label, Route([model.nodes[i] for i in ids])))

    # Capacity
    for label, r in routes:
        if r.load > model.capacity:
            errors.append(f"{label}: load {r.load} exceeds capacity {model.capacity}")

    # Customers visited at most once
    visits = {}
    for _, r in routes:
        for c in r.customers:
            visits[c.id] = visits.get(c.id, 0) + 1
    for node_id, count in sorted(visits.items()):
        if count > 1:
            errors.append(f"Customer {node_id} is visited {count} times")

    # Clusters visited exactly once
    cluster_visits = {c.id: [] for c in model.clusters}
    for node_id in visits:
        cluster_visits[model.nodes[node_id].cluster.id].append(node_id)
    for cluster_id, visited in cluster_visits.items():
        if len(visited) == 0:
            errors.append(f"Cluster {cluster_id} is not visited")
        elif len(set(visited)) > 1:
            errors.append(f"Cluster {cluster_id} is visited more than once (customers {sorted(visited)})")

    # Cost
    computed_cost = Solution([r for _, r in routes]).cost(model.dist)
    if abs(computed_cost - reported_cost) > 1e-6:
        errors.append(f"Reported cost {reported_cost:g} does not match computed cost {computed_cost}")

    return errors, computed_cost


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else SOLUTION_FILE
    model = load_instance()
    try:
        reported_cost, route_ids = read_solution(path)
    except ValueError as e:
        print(f"INVALID solution file {path}: {e}")
        sys.exit(1)
    errors, computed_cost = check_solution(model, reported_cost, route_ids)

    print(model)
    print(f"Solution file:  {path}")
    print(f"Routes:         {len(route_ids)} (instance fleet size: {model.vehicles})")
    print(f"Reported cost:  {reported_cost:g}")
    print(f"Computed cost:  {computed_cost}")

    if errors:
        print(f"\nINVALID solution ({len(errors)} errors):")
        for e in errors:
            print("  -", e)
        sys.exit(1)
    print("\nVALID solution")


if __name__ == "__main__":
    main()
