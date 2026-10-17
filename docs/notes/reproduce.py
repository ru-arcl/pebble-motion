"""Reproduce every issue documented in docs/notes/ against the exact oracle.

Run from the repository root:  python docs/notes/reproduce.py
Each block prints the instance, what the paper's statement (read literally) gives, and
the truth according to exhaustive search.
"""

from __future__ import annotations

import itertools
from collections import deque

from pebble_motion import Graph, equivalence_classes, feasible
from pebble_motion.oracle import bfs_reachable, group_classes, group_reachable
from pebble_motion.reconfigure import reconfigure


def header(title):
    print("\n" + "=" * 78 + "\n" + title + "\n" + "=" * 78)


# ---------------------------------------------------------------------------
# 1. Theorem 3 (arXiv:1301.2342): order of queue operations
# ---------------------------------------------------------------------------
def reconfigure_merge_first(n, edges, root, S, A):
    """Theorem 3's queues with the order "merge the children's queues (surplus into
    deficit) first, then process v's own pebble" -- one literal reading of the proof."""
    adj = [[] for _ in range(n)]
    for a, b in edges:
        adj[a].append(b)
        adj[b].append(a)
    parent, order = {root: root}, [root]
    for v in order:
        for w in sorted(adj[v]):
            if w not in parent:
                parent[w] = v
                order.append(w)
    at = {v: i for i, v in enumerate(S)}
    Aset, result, out = set(A), {}, list(S)
    for v in reversed(order):
        surplus, deficit = [], []          # surplus: pebbles, front leaves first; deficit: vertices, front = nearest root
        for c in sorted(w for w in adj[v] if parent.get(w) == v and w != v):
            kind, q = result[c]
            (surplus if kind == "+" else deficit).extend(q if kind != "0" else [])
        while surplus and deficit:          # fill deficit from the back with surplus from the front
            out[surplus.pop(0)] = deficit.pop()
        if v in at and v not in Aset:       # own pebble: front of surplus, or fills the deepest deficit
            if deficit:
                out[at[v]] = deficit.pop()
            else:
                surplus.insert(0, at[v])
        elif v in Aset and v not in at:     # v needs a pebble: last surplus pebble, or v joins the deficit
            if surplus:
                out[surplus.pop()] = v
            else:
                deficit.insert(0, v)
        elif v in Aset and v in at and surplus:   # removal followed by insertion
            out[surplus.pop()] = v
            surplus.insert(0, at[v])
        result[v] = ("+", surplus) if surplus else (("-", deficit) if deficit else ("0", []))
    return tuple(out)


def issue_theorem3():
    header("1. Theorem 3: merging queues before handling v's own pebble")
    # tree: j1 - v - i1 - i2 and v - w - x ; ids: v=0 j1=1 i1=2 i2=3 w=4 x=5
    edges = [(0, 1), (0, 2), (2, 3), (0, 4), (4, 5)]
    G = Graph(6, edges)
    S = (1, 0, 4, 5)           # pebble 0 on j1, pebble 1 on v, pebbles 2, 3 on w, x
    A = {2, 3, 4, 5}
    lit = reconfigure_merge_first(6, edges, 0, S, A)
    ours = reconfigure(G, S, A)
    print("S =", S, " target vertex set =", sorted(A))
    print("merge-first S' =", lit, " reachable from S:", bfs_reachable(G, S, lit, False))
    print("stream     S' =", ours, " reachable from S:", bfs_reachable(G, S, ours, False))
    D = lit
    print(f"goal D = {D}: merge-first reduction gives S' == D, i.e. 'feasible';"
          f" truth: {group_reachable(G, S, D, False)}; our test: {feasible(G, S, D).feasible}")


# ---------------------------------------------------------------------------
# 2. Lemma 6, item 2 (arXiv): bipartite graphs with one hole
# ---------------------------------------------------------------------------
def issue_lemma6():
    header("2. Lemma 6 item 2: 'not a cycle, not theta-0, p <= n-1 => always feasible'")
    # 2 x 3 grid (2-connected, bipartite, not a cycle, not theta-0), 5 pebbles
    G = Graph(6, [(0, 1), (1, 2), (3, 4), (4, 5), (0, 3), (1, 4), (2, 5)])
    S = (0, 1, 2, 3, 4)
    D = (1, 0, 2, 3, 4)        # swap two pebbles
    print("2x3 grid, S =", S, " D =", D)
    print("Lemma 6 item 2 says: feasible;  truth:", group_reachable(G, S, D, False),
          "; our test:", feasible(G, S, D).feasible, f"({feasible(G, S, D).reason})")


# ---------------------------------------------------------------------------
# 3. Cycle criterion "s_i = d_(i+k) mod k" (arXiv) / "mod p" (Lemma 4, WAFR)
# ---------------------------------------------------------------------------
def issue_cycle_formula():
    header("3. Cycle criterion: s_i = d_((i+k) mod p) compares pebble labels, not cyclic order")
    G = Graph(5, [(i, (i + 1) % 5) for i in range(5)])
    found = 0
    for S in itertools.permutations(range(5), 4):
        for D in itertools.permutations(sorted(S)):
            literal = any(all(S[i] == D[(i + k) % 4] for i in range(4)) for k in range(4))
            truth = group_reachable(G, S, D, False)
            if literal != truth:
                print(f"5-cycle, S = {S}, D = {D}: formula says {literal}, truth {truth},"
                      f" our test {feasible(G, S, D).feasible}")
                found += 1
                break
        if found >= 2:
            break


# ---------------------------------------------------------------------------
# 4. Lemma 9 conditions 6/7 (WAFR): "or" instead of "and"
# ---------------------------------------------------------------------------
def issue_lemma9_condition6():
    header("4. Lemma 9, condition 6: 'two trees of F(u) have empty vertices OR >= 2 empty vertices outside T(u,v)'")
    # spider: u=0 with leaves b=1 (empty), c=2 (pebble), and leg 0 - x=3 - v=4
    G = Graph(5, [(0, 1), (0, 2), (0, 3), (3, 4)])
    S = (0, 4, 2)              # pebble 0 on the fork u, pebble 1 on v, pebble 2 on c
    print("tree edges", G.edges, " S =", S, "(holes: b=1, x=3)")
    print("pebbles 0 (on fork u) and 1 (on v) are adjacent; T(u,v) = {x, v} and {b} both have holes,"
          " so condition 6 as printed says they are equivalent")
    print("truth (oracle classes):", group_classes(G, S, False), "; ours:", equivalence_classes(G, S))


# ---------------------------------------------------------------------------
# 5. Adjacent pairs are not enough: classes are not path-convex
# ---------------------------------------------------------------------------
def issue_adjacent_pairs():
    header("Implementer note: merging only adjacent pairs misses equivalences (a pebble steps aside)")
    G = Graph(5, [(0, 1), (1, 2), (0, 3), (0, 4)])
    S = (0, 3, 4)              # pebble 0 on the fork, pebbles 1, 2 on leaves; holes 1, 2
    print("tree edges", G.edges, " S =", S)
    print("pebbles 1 and 2 are not adjacent (pebble 0 sits between them), and pebble 0 is"
          " equivalent to neither, so no chain of adjacent equivalent pairs joins them")
    print("truth (oracle classes):", group_classes(G, S, False), "; ours:", equivalence_classes(G, S))
    from pebble_motion.trees import mark_classes
    adj = [list(a) for a in G.adj]
    print("Mark of Auletta et al. (Observation 3 covers this):", mark_classes(adj, [0, -1, -1, 1, 2]))


# ---------------------------------------------------------------------------
# Exhaustive counts for items 4 and 5 (python docs/notes/reproduce.py --exhaustive)
# ---------------------------------------------------------------------------
def _tree_info(adj, occupant):
    from pebble_motion.trees import _TreeInfo
    return _TreeInfo(adj, occupant, [False] * len(adj))


def lemma9_pairs(adj, occupant, cond6):
    """Adjacent pairs that Lemma 9 (ordinary forks: conditions 1, 4-7) declares equivalent.
    ``cond6`` is "or" (as printed) or "and" (corrected)."""
    T = _tree_info(adj, occupant)
    n = len(adj)

    def fork_endpoint(u, a):           # conditions 6/7 for the pebble on u, partner through a
        if len(adj[u]) < 3:
            return False
        trees_with_holes = T.cnt_nz[u]
        outside = T.total_holes - T.H(u, a)
        return (trees_with_holes >= 2 or outside >= 2) if cond6 == "or" else (trees_with_holes >= 2 and outside >= 2)

    def beyond(u, a):                  # conditions 4/5: nearest fork beyond u, d + 2 holes
        return any(T.near[(u, x)] is not None and T.H(u, x) >= T.near[(u, x)][1] + 2
                   for x in adj[u] if x != a)

    pairs = set()
    occ = [v for v in range(n) if occupant[v] >= 0]
    for i, u in enumerate(occ):
        par, dq = {u: u}, deque([u])
        while dq:
            x = dq.popleft()
            for y in adj[x]:
                if y not in par:
                    par[y] = x
                    dq.append(y)
        for v in occ[i + 1:]:
            path = [v]
            while path[-1] != u:
                path.append(par[path[-1]])
            path.reverse()
            if any(occupant[x] >= 0 for x in path[1:-1]):
                continue
            ok = (fork_endpoint(u, path[1]) or fork_endpoint(v, path[-2])
                  or beyond(u, path[1]) or beyond(v, path[-2]))
            for k in range(1, len(path) - 1):          # condition 1: an interior fork
                w = path[k]
                if not ok and len(adj[w]) >= 3:
                    ha, hb = T.H(w, path[k - 1]), T.H(w, path[k + 1])
                    ok = T.total_holes - 1 - ha - hb >= 1 or (ha >= 1 and hb >= 1)
            if ok:
                pairs.add((occupant[u], occupant[v]))
    return pairs


def _closure(p, pairs):
    cls = list(range(p))
    for a, b in pairs:
        x, y = cls[a], cls[b]
        cls = [x if c == y else c for c in cls]
    return cls


def exhaustive_counts(max_n=8):
    header(f"Exhaustive counts on every tree with n <= {max_n} (labeled BFS ground truth)")
    import networkx as nx
    sys_path_validate()
    from validate import _bfs_classes
    from pebble_motion.trees import mark_classes
    wrong_or = wrong_and = missed_adjacent = missed_closure = configs = 0
    mark_wrong = fig5_gap = 0
    for n in range(2, max_n + 1):
        for T in nx.nonisomorphic_trees(n):
            adj = [sorted(T.neighbors(v)) for v in range(n)]
            for p in range(2, n - 1):
                for occ in itertools.combinations(range(n), p):
                    occupant = [-1] * n
                    for i, v in enumerate(occ):
                        occupant[v] = i
                    truth = {i: k for k, c in enumerate(_bfs_classes(adj, occ)) for i in c}
                    same = lambda a, b: truth[a] == truth[b]
                    configs += 1
                    wrong_or += sum(not same(a, b) for a, b in lemma9_pairs(adj, occupant, "or"))
                    good = lemma9_pairs(adj, occupant, "and")
                    wrong_and += sum(not same(a, b) for a, b in good)
                    adjacent = {(occupant[u], occupant[v]) for u in range(n) for v in range(n)
                                if u < v and occupant[u] >= 0 and occupant[v] >= 0 and _adjacent(adj, occupant, u, v)}
                    missed_adjacent += sum(same(a, b) and (a, b) not in good for a, b in adjacent)
                    cl = _closure(p, good)
                    missed_closure += sum(same(a, b) and cl[a] != cl[b] for a in range(p) for b in range(a + 1, p))
                    mk = {i: k for k, c in enumerate(mark_classes(adj, occupant)) for i in c}
                    mark_wrong += any((mk[a] == mk[b]) != same(a, b) for a in range(p) for b in range(a + 1, p))
                    try:
                        mark_classes(adj, occupant, _text_case3=False)
                    except LookupError:
                        fig5_gap += 1
    print(f"{configs} configurations with at least two pebbles and two holes")
    print(f"condition 6 with 'or':  {wrong_or} pairs declared equivalent that are not")
    print(f"condition 6 with 'and': {wrong_and} such pairs; {missed_adjacent} equivalent adjacent pairs missed")
    print(f"transitive closure over adjacent pairs ('and'): {missed_closure} equivalent pairs missed")
    print(f"Mark of Auletta et al. (with the Case III subcase from its text): wrong on {mark_wrong} configurations")
    print(f"Fig. 5 pseudocode alone leaves a bad pebble unlabelled on {fig5_gap} configurations")


def _adjacent(adj, occupant, u, v):
    par, dq = {u: u}, deque([u])
    while dq:
        x = dq.popleft()
        for y in adj[x]:
            if y not in par:
                par[y] = x
                dq.append(y)
    x = par[v]
    while x != u:
        if occupant[x] >= 0:
            return False
        x = par[x]
    return True


def sys_path_validate():
    import os
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))


if __name__ == "__main__":
    import sys
    issue_theorem3()
    issue_lemma6()
    issue_cycle_formula()
    issue_lemma9_condition6()
    issue_adjacent_pairs()
    if "--exhaustive" in sys.argv:
        exhaustive_counts()
