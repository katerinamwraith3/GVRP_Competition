"""
Σημείο εκκίνησης για την επίλυση του GVRP.

Εκτέλεση:   python main.py            (τρέχει τα seeds 1-5 και κρατά την καλύτερη λύση)
            python main.py 3          (μόνο το seed 3, για δοκιμές)

"""

import os
import random
import sys
import time

from solver.construction import build_initial_solution
from solver.local_search import local_search
from solver.ruin_recreate import improve

from load_solution import check_solution, read_solution
from model import Route, Solution
from setup import load_instance

# Επιτρεπόμενα seeds από την εκφώνηση
SEEDS = [1, 2, 3, 4, 5]
OUTPUT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "solution.txt")


def solution_cost(routes, dist):
    return sum(dist[rt[i]][rt[i + 1]] for rt in routes for i in range(len(rt) - 1))


def build_helpers(m):
    """Βοηθητικοί πίνακες με ακέραια IDs (κοινό interface για όλους τους solvers)."""
    num_clusters = len(m.clusters)
    cluster_nodes = [sorted(n.id for n in c.nodes) for c in m.clusters]
    cluster_demand = [c.demand for c in m.clusters] + [0]
    node_to_cluster = [num_clusters] * len(m.nodes)
    for c in m.clusters:
        for n in c.nodes:
            node_to_cluster[n.id] = c.id
    return cluster_nodes, cluster_demand, node_to_cluster


def solve(m, seed, cluster_nodes, cluster_demand, node_to_cluster):

    rng = random.Random(seed)

    # 1. Construction Heuristic
    routes, loads = build_initial_solution(
        m, cluster_nodes, cluster_demand,
        node_to_cluster, rng
    )

    # 2. Local Search & Cluster Optimization
    local_search(
        routes, loads, m.dist, m.capacity,
        cluster_nodes, cluster_demand, node_to_cluster
    )

    # Local Search callback
    def ls_func(routes, loads):
        return local_search(
            routes, loads, m.dist, m.capacity,
            cluster_nodes, cluster_demand, node_to_cluster
        )

    # 3. Ruin & Recreate + Simulated Annealing
    routes, loads = improve(
        m, routes, loads,
        cluster_nodes, cluster_demand,
        node_to_cluster, rng,
        iterations=40000,
        ls_every=1000,
        ls_func=ls_func
    )

    return routes, loads, solution_cost(routes, m.dist)


def main():
    t0 = time.perf_counter()
    seeds = [int(sys.argv[1])] if len(sys.argv) > 1 else SEEDS
    for s in seeds:
        if s not in (1, 2, 3, 4, 5):
            raise ValueError("Το seed πρέπει να είναι ένας από τους αριθμούς 1, 2, 3, 4, 5.")

    m = load_instance()
    cluster_nodes, cluster_demand, node_to_cluster = build_helpers(m)
    print(m)
    print(f"{'Seed':>4} | {'Κόστος':>7} | {'Χρόνος':>7}")

    best = None
    for seed in seeds:
        ts = time.perf_counter()
        routes, loads, cost = solve(m, seed, cluster_nodes, cluster_demand, node_to_cluster)
        print(f"{seed:>4} | {cost:>7} | {time.perf_counter() - ts:>6.2f}s")
        # ισοπαλία: κρατάμε το μικρότερο seed
        if best is None or cost < best[0]:
            best = (cost, seed, routes)

    cost, seed, routes = best
    Solution([Route([m.nodes[v] for v in rt]) for rt in routes]).write(OUTPUT_FILE, m.dist)

    # Έλεγχος του αρχείου που γράφτηκε
    reported, route_ids = read_solution(OUTPUT_FILE)
    errors, computed = check_solution(m, reported, route_ids)

    print(f"\nΚαλύτερη λύση: seed {seed}, κόστος {computed}")
    print(f"Αρχείο:        {OUTPUT_FILE}")
    print(f"Συνολικός χρόνος: {time.perf_counter() - t0:.1f}s")
    print(f"Validation:    {'VALID' if not errors else f'INVALID ({len(errors)} errors)'}")
    for e in errors:
        print("  -", e)


if __name__ == "__main__":
    main()
