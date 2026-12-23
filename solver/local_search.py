"""
1. optimize_routes: βελτιστοποιεί τη ΣΕΙΡΑ και την ΚΑΤΑΝΟΜΗ των πελατών στις διαδρομές.
2. optimize_selection: βελτιστοποιεί την ΕΠΙΛΟΓΗ πελάτη από κάθε cluster.
   Για δεδομένη σειρά clusters σε μια διαδρομή, βρίσκει ΒΕΛΤΙΣΤΑ ποιο μέλος κάθε
   cluster να επισκεφθεί (συντομότερη διαδρομή σε γράφο επιπέδων, δυναμικός προγραμματισμός).

"""


def route_cost(rt, dist):
    return sum(dist[rt[i]][rt[i + 1]] for i in range(len(rt) - 1))

def best_members_for_route(rt, dist, cluster_nodes, node_to_cluster):
    """
    Δυναμικός προγραμματισμός (shortest path σε γράφο επιπέδων):
    επίπεδο k = τα μέλη του k-οστού cluster της διαδρομής.
    cost[v] = ελάχιστο κόστος από την αποθήκη μέχρι τον κόμβο v του τρέχοντος επιπέδου.
    Επιστρέφει τη βέλτιστη διαδρομή (ίδια σειρά clusters).
    """
    clusters = [node_to_cluster[v] for v in rt[1:-1]]
    if not clusters:
        return rt[:]
    layer = cluster_nodes[clusters[0]]
    cost = [dist[0][v] for v in layer]
    parents = []                       # parents[k][i] = δείκτης προκατόχου στο επίπεδο k-1
    for k in range(1, len(clusters)):
        nxt = cluster_nodes[clusters[k]]
        new_cost, par = [], []
        for v in nxt:
            best, best_i = None, -1
            for i, u in enumerate(layer):
                c = cost[i] + dist[u][v]
                if best is None or c < best:
                    best, best_i = c, i
            new_cost.append(best)
            par.append(best_i)
        parents.append(par)
        layer, cost = nxt, new_cost
    # κλείσιμο στην αποθήκη
    best, best_i = None, -1
    for i, u in enumerate(layer):
        c = cost[i] + dist[u][0]
        if best is None or c < best:
            best, best_i = c, i
    # ανακατασκευή
    chosen = [layer[best_i]]
    i = best_i
    for k in range(len(clusters) - 1, 0, -1):
        i = parents[k - 1][i]
        chosen.append(cluster_nodes[clusters[k - 1]][i])
    chosen.reverse()
    return [0] + chosen + [0]


def optimize_selection(routes, dist, cluster_nodes, node_to_cluster):
    """Εφαρμόζει το best_members_for_route σε κάθε διαδρομή. Επιστρέφει το κέρδος."""
    gain = 0
    for r in range(len(routes)):
        new_rt = best_members_for_route(routes[r], dist, cluster_nodes, node_to_cluster)
        diff = route_cost(routes[r], dist) - route_cost(new_rt, dist)
        if diff > 0:
            routes[r] = new_rt
            gain += diff
    return gain


def _two_opt(rt, dist):
    """2-opt μέσα σε μία διαδρομή (first improvement μέχρι τοπικό ελάχιστο)."""
    gain = 0
    improved = True
    while improved:
        improved = False
        n = len(rt)
        for i in range(n - 3):
            a, b = rt[i], rt[i + 1]
            da = dist[a]
            dab = da[b]
            for j in range(i + 2, n - 1):
                c, d = rt[j], rt[j + 1]
                delta = da[c] + dist[b][d] - dab - dist[c][d]
                if delta < 0:
                    rt[i + 1:j + 1] = rt[i + 1:j + 1][::-1]
                    gain -= delta
                    improved = True
                    break
            if improved:
                break
    return gain


def _or_opt(rt, dist):
    """Or-opt: μετακίνηση τμήματος 1-3 διαδοχικών κόμβων (και ανεστραμμένου) στην ίδια διαδρομή."""
    gain = 0
    improved = True
    while improved:
        improved = False
        n = len(rt)
        for L in (1, 2, 3):
            for s in range(1, n - L):               # τμήμα rt[s .. s+L-1]
                e = s + L - 1
                a, b = rt[s - 1], rt[e + 1]
                s1, sL = rt[s], rt[e]
                remove = dist[a][b] - dist[a][s1] - dist[sL][b]
                for p in range(n - 1):              # εισαγωγή ανάμεσα σε rt[p], rt[p+1]
                    if s - 1 <= p <= e:
                        continue
                    x, y = rt[p], rt[p + 1]
                    dxy = dist[x][y]
                    d1 = remove + dist[x][s1] + dist[sL][y] - dxy     # ίδια φορά
                    d2 = remove + dist[x][sL] + dist[s1][y] - dxy     # αντιστροφή
                    if d1 < 0 or d2 < 0:
                        seg = rt[s:e + 1]
                        if d2 < d1:
                            seg = seg[::-1]
                        rest = rt[:s] + rt[e + 1:]
                        ins = p + 1 if p < s else p + 1 - L
                        rt[:] = rest[:ins] + seg + rest[ins:]
                        gain -= min(d1, d2)
                        improved = True
                        break
                if improved:
                    break
            if improved:
                break
    return gain


def _best_inter_move(routes, loads, dist, cap, cluster_nodes, demand, node_to_cluster):
    """Βρίσκει την καλύτερη κίνηση Relocation / Swap / 2-opt* ανάμεσα σε διαδρομές."""
    best = (0, None)        # (delta, περιγραφή κίνησης); κρατάμε μόνο delta < 0
    V = len(routes)

    # ---------- Relocation (με επιλογή του καλύτερου μέλους στη νέα θέση)
    for r1 in range(V):
        rt1 = routes[r1]
        if len(rt1) <= 3:                           # η διαδρομή δεν πρέπει να αδειάσει
            continue
        for i in range(1, len(rt1) - 1):
            u = rt1[i]
            cl = node_to_cluster[u]
            dem = demand[cl]
            p, q = rt1[i - 1], rt1[i + 1]
            rem = dist[p][q] - dist[p][u] - dist[u][q]
            mem = cluster_nodes[cl]
            for r2 in range(V):
                if r2 == r1 or loads[r2] + dem > cap:
                    continue
                rt2 = routes[r2]
                for j in range(len(rt2) - 1):
                    x, y = rt2[j], rt2[j + 1]
                    dx, dy, dxy = dist[x], dist[y], dist[x][y]
                    for w in mem:
                        delta = rem + dx[w] + dy[w] - dxy
                        if delta < best[0]:
                            best = (delta, ("reloc", r1, i, r2, j, w))

    for r1 in range(V):
        rt1 = routes[r1]
        for r2 in range(r1 + 1, V):
            rt2 = routes[r2]
            for i in range(1, len(rt1) - 1):
                u = rt1[i]
                du_ = demand[node_to_cluster[u]]
                p1, n1 = rt1[i - 1], rt1[i + 1]
                out_u = dist[p1][u] + dist[u][n1]
                for j in range(1, len(rt2) - 1):
                    v = rt2[j]
                    dv_ = demand[node_to_cluster[v]]
                    if loads[r1] - du_ + dv_ > cap or loads[r2] - dv_ + du_ > cap:
                        continue
                    p2, n2 = rt2[j - 1], rt2[j + 1]
                    delta = (dist[p1][v] + dist[v][n1] - out_u
                             + dist[p2][u] + dist[u][n2] - dist[p2][v] - dist[v][n2])
                    if delta < best[0]:
                        best = (delta, ("swap", r1, i, r2, j))

    prefix = []
    for rt in routes:
        acc, pl = 0, []
        for v in rt:
            acc += demand[node_to_cluster[v]] if v != 0 else 0
            pl.append(acc)
        prefix.append(pl)
    for r1 in range(V):
        rt1, pl1 = routes[r1], prefix[r1]
        for r2 in range(r1 + 1, V):
            rt2, pl2 = routes[r2], prefix[r2]
            for i in range(len(rt1) - 1):
                a, b = rt1[i], rt1[i + 1]
                dab = dist[a][b]
                head1, tail1 = pl1[i], loads[r1] - pl1[i]
                for j in range(len(rt2) - 1):
                    head2, tail2 = pl2[j], loads[r2] - pl2[j]
                    if head1 + tail2 > cap or head2 + tail1 > cap:
                        continue
                    # καμία διαδρομή δεν πρέπει να μείνει χωρίς πελάτες
                    if (i == 0 and j == len(rt2) - 2) or (j == 0 and i == len(rt1) - 2):
                        continue
                    c, d = rt2[j], rt2[j + 1]
                    delta = dist[a][d] + dist[c][b] - dab - dist[c][d]
                    if delta < best[0]:
                        best = (delta, ("2opt*", r1, i, r2, j))
    return best


def _apply_inter(move, routes, loads, demand, node_to_cluster):
    kind = move[0]
    if kind == "reloc":
        _, r1, i, r2, j, w = move
        u = routes[r1].pop(i)
        dem = demand[node_to_cluster[u]]
        routes[r2].insert(j + 1, w)
        loads[r1] -= dem
        loads[r2] += dem
    elif kind == "swap":
        _, r1, i, r2, j = move
        u, v = routes[r1][i], routes[r2][j]
        du_, dv_ = demand[node_to_cluster[u]], demand[node_to_cluster[v]]
        routes[r1][i], routes[r2][j] = v, u
        loads[r1] += dv_ - du_
        loads[r2] += du_ - dv_
    else:
        _, r1, i, r2, j = move
        rt1, rt2 = routes[r1], routes[r2]
        routes[r1] = rt1[:i + 1] + rt2[j + 1:]
        routes[r2] = rt2[:j + 1] + rt1[i + 1:]
        for r in (r1, r2):
            loads[r] = sum(demand[node_to_cluster[v]] for v in routes[r][1:-1])


def optimize_routes(routes, loads, dist, cap, cluster_nodes, demand, node_to_cluster):
    """
    VND: πρώτα βελτιώνεται κάθε διαδρομή μόνη της (2-opt, Or-opt), μετά εφαρμόζεται
    η καλύτερη κίνηση ανάμεσα σε διαδρομές. Συνεχίζει μέχρι να μην υπάρχει βελτίωση.
    Επιστρέφει το συνολικό κέρδος.
    """
    gain = 0
    while True:
        for rt in routes:
            while True:
                g = _two_opt(rt, dist) + _or_opt(rt, dist)
                gain += g
                if g == 0:
                    break
        delta, move = _best_inter_move(routes, loads, dist, cap, cluster_nodes,
                                       demand, node_to_cluster)
        if move is None:
            return gain
        _apply_inter(move, routes, loads, demand, node_to_cluster)
        gain -= delta


def local_search(routes, loads, dist, cap, cluster_nodes, demand, node_to_cluster):
    """Εναλλάσσει τα δύο μέρη μέχρι κανένα να μη βελτιώνει τη λύση. Επιστρέφει το κέρδος."""
    total = 0
    while True:
        g = optimize_routes(routes, loads, dist, cap, cluster_nodes, demand, node_to_cluster)
        g += optimize_selection(routes, dist, cluster_nodes, node_to_cluster)
        total += g
        if g == 0:
            return total
