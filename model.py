"""Classes that describe a Generalized Vehicle Routing Problem (GVRP) instance and its solutions."""


class Node:
    """A location: the depot (id 0) or a customer (ids 1 .. n-1)."""

    def __init__(self, node_id, x, y):
        self.id = node_id
        self.x = x
        self.y = y
        self.cluster = None  # the Cluster this customer belongs to (None for the depot)

    @property
    def is_depot(self):
        return self.id == 0

    @property
    def demand(self):
        # In the GVRP the demand belongs to the cluster: whichever member is visited delivers it.
        return 0 if self.cluster is None else self.cluster.demand

    def __repr__(self):
        cluster_id = None if self.cluster is None else self.cluster.id
        return f"Node(id={self.id}, x={self.x}, y={self.y}, cluster={cluster_id})"


class Cluster:
    """A group of customers. Exactly one of its nodes must be visited."""

    def __init__(self, cluster_id, nodes, demand=0):
        self.id = cluster_id
        self.nodes = nodes
        self.demand = demand

    def __repr__(self):
        return f"Cluster(id={self.id}, demand={self.demand}, nodes={[n.id for n in self.nodes]})"


class Route:
    """A vehicle tour: a sequence of nodes that starts and ends at the depot."""

    def __init__(self, nodes):
        self.nodes = nodes

    @property
    def customers(self):
        return [n for n in self.nodes if not n.is_depot]

    @property
    def load(self):
        return sum(n.demand for n in self.customers)

    def cost(self, dist):
        return sum(dist[a.id][b.id] for a, b in zip(self.nodes, self.nodes[1:]))

    def __str__(self):
        return "-".join(str(n.id) for n in self.nodes)

    def __repr__(self):
        return f"Route({self})"


class Solution:
    """A set of routes."""

    def __init__(self, routes=None):
        self.routes = routes if routes is not None else []

    def cost(self, dist):
        return sum(r.cost(dist) for r in self.routes)

    def write(self, path, dist):
        with open(path, "w") as f:
            f.write(f"Cost:{self.cost(dist)}\n")
            for r in self.routes:
                f.write(f"{r}\n")


class GVRP:
    """A GVRP instance: depot, customers, clusters, vehicle capacity and distance matrix."""

    def __init__(self, name, capacity, vehicles, nodes, clusters, dist):
        self.name = name
        self.capacity = capacity
        self.vehicles = vehicles      # fleet size reported in the instance file
        self.nodes = nodes            # nodes[i].id == i, nodes[0] is the depot
        self.clusters = clusters      # clusters[k].id == k
        self.dist = dist              # dist[i][j] = rounded Euclidean distance between nodes i and j

    @property
    def depot(self):
        return self.nodes[0]

    @property
    def customers(self):
        return self.nodes[1:]

    def __repr__(self):
        return (f"GVRP({self.name}: {len(self.nodes)} nodes, {len(self.clusters)} clusters, "
                f"capacity {self.capacity}, {self.vehicles} vehicles)")
