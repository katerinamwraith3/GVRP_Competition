"""
Κατασκευή αρχικής εφικτής λύσης GVRP (ντετερμινιστική για δεδομένο rng):
  1. 33 άγκυρες με μέγιστη απόσταση μεταξύ τους (0-x-0).
  2. Regret insertion για τα υπόλοιπα clusters (με fallback ejection).
"""
INF = float("inf")




def best_insertion(route, c_nodes, dist):
    """Επιστρέφει την καλύτερη θέση εισαγωγής για ένα cluster c (με κόμβους c_nodes)"""
    best = (INF, -1, -1)
    for i in range(len(route) - 1):
        u, v = route[i], route[i + 1]
        duv = dist[u][v]
        du, dv = dist[u], dist[v]
        for c in c_nodes:
            inc = du[c] + dv[c] - duv
            if inc < best[0]:
                best = (inc, i, c)
    return best


def cluster_distance_matrix(cluster_nodes, dist):
    """cd[c1][c2] = η μικρότερη απόσταση ανάμεσα σε κόμβους των c1 και c2."""
    n = len(cluster_nodes)
    cd = [[0] * n for _ in range(n)]
    for c1 in range(n):
        for c2 in range(c1 + 1, n):
            d = min(dist[u][v] for u in cluster_nodes[c1] for v in cluster_nodes[c2])
            cd[c1][c2] = cd[c2][c1] = d
    return cd


def _choose_anchors(num_vehicles, cluster_nodes, dist, rng, rcl_k):
    """Επιλέγει απομακρυσμένες μεταξύ τους άγκυρες με RCL μεγέθους rcl_k."""
    n = len(cluster_nodes)
    cd = cluster_distance_matrix(cluster_nodes, dist)
    # Πόσο απέχει κάθε cluster από την "κοντινότερη άγκυρα". Στην αρχή: από την αποθήκη.
    closest = [min(dist[0][u] for u in cluster_nodes[c]) for c in range(n)]
    chosen = [False] * n
    anchors = []
    for _ in range(num_vehicles):
        cand = sorted((c for c in range(n) if not chosen[c]), key=lambda c: (-closest[c], c))
        a = rng.choice(cand[:min(rcl_k, len(cand))])
        anchors.append(a)
        chosen[a] = True
        for c in range(n):
            if not chosen[c] and cd[a][c] < closest[c]:
                closest[c] = cd[a][c]
    return anchors



# ejection
def _eject_and_insert(cid, routes, loads, dist, cap, cluster_nodes, demand, node_to_cluster):
    

    """Αντικαθιστά ένα cluster x με το cid και μεταφέρει το x αλλού. Επιστρέφει τις 2 διαδρομές ή None."""
    dem = demand[cid]
    best = None
    for r_from, rt in enumerate(routes):
        for idx in range(1, len(rt) - 1):
            x = rt[idx]
            cx = node_to_cluster[x]
            dx = demand[cx]
            if loads[r_from] - dx + dem > cap:
                continue
            a, b = rt[idx - 1], rt[idx + 1]
            rem_x = dist[a][b] - dist[a][x] - dist[x][b]
            inc_c, cand_c = min((dist[a][u] + dist[u][b] - dist[a][b], u) for u in cluster_nodes[cid])
            for r_to in range(len(routes)):
                if r_to == r_from or loads[r_to] + dx > cap:
                    continue
                inc_x, pos_x, cand_x = best_insertion(routes[r_to], cluster_nodes[cx], dist)
                total = rem_x + inc_c + inc_x
                if best is None or total < best[0]:
                    best = (total, r_from, idx, cand_c, r_to, pos_x, cand_x, dx)
    if best is None:
        return None
    _, r_from, idx, cand_c, r_to, pos_x, cand_x, dx = best
    routes[r_from][idx] = cand_c
    loads[r_from] += dem - dx
    routes[r_to].insert(pos_x + 1, cand_x)
    loads[r_to] += dx
    return (r_from, r_to)



# Regret insertion 


def regret_insert(routes, loads, remaining, dist, cap, cluster_nodes, demand,
                  node_to_cluster, regret_k=3, demand_weight=0.0, allow_eject=True):
    """"Εισάγει το remaining επί τόπου με regret-k. Επιστρέφει False αν δεν χωρέσει κάποιο cluster."""
    
    V = len(routes)
    remaining = list(remaining)
    # cache[c][r] = (αύξηση κόστους, θέση, κόμβος) για το cluster c στη διαδρομή r
    cache = {}
    for c in remaining:
        cache[c] = [best_insertion(routes[r], cluster_nodes[c], dist) for r in range(V)]

    while remaining:
        best_c, best_score, best_opt = None, -INF, None
        stuck = None
        for c in remaining:
            dem = demand[c]
            # Εφικτές επιλογές, ταξινομημένες κατά κόστος
            opts = sorted((cache[c][r][0], r) for r in range(V) if loads[r] + dem <= cap)
            if not opts:
                stuck = c
                break
            # Regret: πόσο χειρότερες είναι οι επόμενες k-1 επιλογές από την καλύτερη
            regret = 0.0
            for j in range(1, regret_k):
                nxt = opts[j][0] if j < len(opts) else opts[0][0] + 1000.0
                regret += nxt - opts[0][0]
            score = regret + demand_weight * dem
            if score > best_score:  # ισοπαλία: κρατάμε το πρώτο της λίστας
                best_c, best_score, best_opt = c, score, opts[0]

        if stuck is not None:
            if not allow_eject:
                return False
            changed = _eject_and_insert(stuck, routes, loads, dist, cap,
                                        cluster_nodes, demand, node_to_cluster)
            if changed is None:
                return False
            remaining.remove(stuck)
            del cache[stuck]
            
            for c in remaining:
                for r in changed:
                    cache[c][r] = best_insertion(routes[r], cluster_nodes[c], dist)
            continue

        c = best_c
        _, r = best_opt
        _, pos, node = cache[c][r]
        routes[r].insert(pos + 1, node)
        loads[r] += demand[c]
        remaining.remove(c)
        del cache[c]

        # Άλλαξε μόνο η διαδρομή r, άρα ξαναϋπολογίζουμε μόνο αυτή τη στήλη του cache
        rt = routes[r]
        for c2 in remaining:
            cache[c2][r] = best_insertion(rt, cluster_nodes[c2], dist)
    return True



# Κύρια συνάρτηση

def build_initial_solution(m, cluster_nodes, cluster_demand, node_to_cluster, rng,
                           regret_k=3, demand_weight=0.0, rcl_k=2):
    
    """Κατασκευάζει εφικτή λύση (m.vehicles διαδρομές, load <= m.capacity). Επιστρέφει (routes, loads)."""
    dist = m.dist
    cap = m.capacity
    V = m.vehicles
    n_cl = len(cluster_nodes)
    demand = cluster_demand

    # Μία άγκυρα ανά όχημα
    routes, loads = [], []
    routed = [False] * n_cl
    for cid in _choose_anchors(V, cluster_nodes, dist, rng, rcl_k):
        node = min(cluster_nodes[cid], key=lambda u: (dist[0][u], u))
        routes.append([0, node, 0])
        loads.append(demand[cid])
        routed[cid] = True

    # Ρegret insertion 
    remaining = [c for c in range(n_cl) if not routed[c]]
    if not regret_insert(routes, loads, remaining, dist, cap, cluster_nodes, demand,
                         node_to_cluster, regret_k, demand_weight, allow_eject=True):
        raise RuntimeError("Αδυναμία κατασκευής εφικτής λύσης.")

    return routes, loads
