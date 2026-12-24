"""
Βελτίωση λύσης GVRP με Ruin & Recreate (αφαίρεση "συμβολοσειρών" πελατών) και
κριτήριο αποδοχής Simulated Annealing. Στο τέλος: 2-opt και αλλαγή μέλους cluster.
"""
import math

AVG_REMOVED = 10      
MAX_STRING = 10      
BLINK_RATE = 0.01      
T_START = 10.0       
T_END = 1.0            
NEIGHBORS = 60        
CAND_NEIGHBORS = 30    


class RuinRecreate:
    def __init__(self, m, cluster_nodes, cluster_demand, node_to_cluster, rng):
        self.rng = rng
        self.D = m.dist
        self.Q = m.capacity
        self.V = m.vehicles
        self.n = len(m.nodes)
        self.members = cluster_nodes
        self.demand = cluster_demand
        self.cluster_of = node_to_cluster
        D = self.D
        self.neigh = []
        for i in range(self.n):
            order = sorted(range(1, self.n), key=lambda j: (D[i][j], j))
            self.neigh.append([j for j in order if j != i][:NEIGHBORS])

    def route_cost(self, r):
        D = self.D
        c, prev = 0, 0
        for v in r:
            c += D[prev][v]
            prev = v
        return c + D[prev][0]

    def total_cost(self, routes):
        return sum(self.route_cost(r) for r in routes)

    def insert_all(self, routes, loads, removed, cost, route_of):
        """Άπληστη εισαγωγή (με blinks) των clusters που αφαιρέθηκαν. Επιστρέφει νέο κόστος ή None."""
        rng, D, Q, dem = self.rng, self.D, self.Q, self.demand
        mode = rng.randrange(4)
        if mode == 0:
            rng.shuffle(removed)
        elif mode == 1:
            removed.sort(key=lambda k: (-dem[k], k))
        elif mode == 2:
            removed.sort(key=lambda k: (-min(D[0][u] for u in self.members[k]), k))
        else:
            removed.sort(key=lambda k: (min(D[0][u] for u in self.members[k]), k))

        for k in removed:
            d = dem[k]
            mem = self.members[k]
            rows = [D[u] for u in mem]
            best = math.inf
            best_r = best_pos = best_m = -1
            # υποψήφιες διαδρομές: όσες περνούν από κοντινούς κόμβους (αλλιώς όλες)
            flag = [False] * self.V
            for u in mem:
                for w in self.neigh[u][:CAND_NEIGHBORS]:
                    ri = route_of[w]
                    if ri >= 0 and loads[ri] + d <= Q:
                        flag[ri] = True
            candidates = [ri for ri in range(self.V) if flag[ri]] or range(self.V)
            for ri in candidates:
                if loads[ri] + d > Q:
                    continue
                r = routes[ri]
                Dp = D[0]
                L = len(r)
                for pos in range(L + 1):
                    q = r[pos] if pos < L else 0
                    if rng.random() >= BLINK_RATE:
                        dpq = Dp[q]
                        for mi in range(len(mem)):
                            c = Dp[mem[mi]] + rows[mi][q] - dpq
                            if c < best:
                                best = c
                                best_r, best_pos, best_m = ri, pos, mem[mi]
                    Dp = D[q]
            if best_r < 0:
                return None
            routes[best_r].insert(best_pos, best_m)
            loads[best_r] += d
            route_of[best_m] = best_r
            cost += best
        return cost

    def ruin(self, routes, loads, cost, route_of):
        rng, D = self.rng, self.D
        avg_len = sum(len(r) for r in routes) / len(routes)
        ls_max = min(MAX_STRING, avg_len)
        ks_max = 4.0 * AVG_REMOVED / (1.0 + ls_max) - 1.0
        ks = int(rng.uniform(1, ks_max + 1))

        visited = [v for r in routes for v in r]
        seed_node = visited[rng.randrange(len(visited))]
        removed, ruined = [], []
        for w in [seed_node] + self.neigh[seed_node]:
            if len(ruined) >= ks:
                break
            ri = route_of[w]
            if ri < 0 or ri in ruined:
                continue
            r = routes[ri]
            lmax = min(len(r), ls_max)
            l = int(rng.uniform(1, lmax + 1))
            idx = r.index(w)
            start = max(0, idx - rng.randrange(l))
            if start + l > len(r):
                start = len(r) - l
            seg = r[start:start + l]
            prev = r[start - 1] if start > 0 else 0
            nxt = r[start + l] if start + l < len(r) else 0
            delta = D[prev][nxt] - D[prev][seg[0]] - D[seg[-1]][nxt]
            for a, b in zip(seg, seg[1:]):
                delta -= D[a][b]
            cost += delta
            del r[start:start + l]
            for v in seg:
                route_of[v] = -1
                loads[ri] -= self.demand[self.cluster_of[v]]
                removed.append(self.cluster_of[v])
            ruined.append(ri)
        return removed, cost

    def two_opt(self, r):
        D = self.D
        improved = True
        while improved:
            improved = False
            t = [0] + r + [0]
            n = len(t)
            for i in range(n - 3):
                a, b = t[i], t[i + 1]
                for j in range(i + 2, n - 1):
                    c, d = t[j], t[j + 1]
                    if D[a][c] + D[b][d] < D[a][b] + D[c][d]:
                        t[i + 1:j + 1] = t[i + 1:j + 1][::-1]
                        improved = True
                        break
                if improved:
                    break
            r[:] = t[1:-1]

    def member_change(self, r):
        """Αντικαθιστά κάθε κόμβο με το καλύτερο μέλος του cluster του, στην ίδια θέση."""
        D = self.D
        for i in range(len(r)):
            p = r[i - 1] if i > 0 else 0
            q = r[i + 1] if i + 1 < len(r) else 0
            cur = r[i]
            best, best_m = D[p][cur] + D[cur][q], cur
            for u in self.members[self.cluster_of[cur]]:
                c = D[p][u] + D[u][q]
                if c < best:
                    best, best_m = c, u
            r[i] = best_m

    def polish(self, routes):
        for r in routes:
            while True:
                before = self.route_cost(r)
                self.two_opt(r)
                self.member_change(r)
                if self.route_cost(r) >= before:
                    break

    def run(self, routes, loads, iterations, log_every=0, ls_every=0, ls_func=None):
        """ls_every > 0: κάθε ls_every επαναλήψεις εφαρμόζεται η ls_func (Τοπική Έρευνα)
        στην τρέχουσα λύση. Η ls_func δέχεται (routes, loads) στη μορφή [0, ..., 0]."""
        rng = self.rng
        routes = [rt[1:-1] for rt in routes]          
        loads = list(loads)
        self.polish(routes)
        cost = self.total_cost(routes)
        best_routes, best_cost = [r[:] for r in routes], cost

        for it in range(iterations):
            T = T_START * (T_END / T_START) ** (it / iterations)
            new_routes = [r[:] for r in routes]
            new_loads = loads[:]
            route_of = [-1] * self.n
            for ri in range(self.V):
                for v in new_routes[ri]:
                    route_of[v] = ri
            removed, new_cost = self.ruin(new_routes, new_loads, cost, route_of)
            new_cost = self.insert_all(new_routes, new_loads, removed, new_cost, route_of)
            if new_cost is None or not all(new_routes): 
                continue
            if new_cost < cost - T * math.log(rng.random()):
                routes, loads, cost = new_routes, new_loads, new_cost
                if cost < best_cost:
                    best_routes, best_cost = [r[:] for r in routes], cost
            if ls_every and (it + 1) % ls_every == 0:
                full = [[0] + r + [0] for r in routes]
                ls_func(full, loads)
                routes = [rt[1:-1] for rt in full]
                cost = self.total_cost(routes)
                if cost < best_cost:
                    best_routes, best_cost = [r[:] for r in routes], cost
            if log_every and (it + 1) % log_every == 0:
                print(f"    iter {it + 1}: current {cost}, best {best_cost}")

        self.polish(best_routes)
        best_loads = [sum(self.demand[self.cluster_of[v]] for v in r) for r in best_routes]
        return [[0] + r + [0] for r in best_routes], best_loads


def improve(m, routes, loads, cluster_nodes, cluster_demand, node_to_cluster, rng, iterations,
            ls_every=0, ls_func=None):
    """Βελτιώνει τη λύση (routes, loads). Επιστρέφει (routes, loads)."""
    rr = RuinRecreate(m, cluster_nodes, cluster_demand, node_to_cluster, rng)
    return rr.run(routes, loads, iterations, ls_every=ls_every, ls_func=ls_func)


def improve(m, routes, loads, cluster_nodes, cluster_demand, node_to_cluster, rng, iterations,
            ls_every=0, ls_func=None):
    """Βελτιώνει τη λύση (routes, loads). Επιστρέφει (routes, loads)."""
    rr = RuinRecreate(m, cluster_nodes, cluster_demand, node_to_cluster, rng)
    return rr.run(routes, loads, iterations, ls_every=ls_every, ls_func=ls_func)
