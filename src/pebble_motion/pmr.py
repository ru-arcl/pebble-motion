"""Feasibility of pebble motion with rotations (Yu and Rus 2014).

Besides slides, the pebbles on a fully occupied simple cycle may all advance one
step along it. Entry point :func:`pmr_connected` handles a connected graph.
"""

from __future__ import annotations

from collections import deque

from .graph import Graph
from .perm import parity
from .reconfigure import reconfigure
from .structure import has_even_cycle, is_cycle_graph
from .verdict import Verdict
from .pmg import _infeasible_reason, cycle_case, tree_case
from ._shared import (bfs_path, check_classes, choose_fill, contracted_classes, cycle_order,
                      cyclic_shift, explain, one_class, tecc_info)


def full_case(graph: Graph, S: tuple, D: tuple, lab: list, teccs: list) -> Verdict:
    """``p = n`` (Proposition 2): only rotations are possible."""
    at_s = {v: i for i, v in enumerate(S)}
    at_d = {v: i for i, v in enumerate(D)}
    witness, groups, classes = None, [], []
    for v in range(graph.n):
        if lab[v] < 0 and at_s[v] != at_d[v] and witness is None:
            witness = {"pebble": at_s[v], "fixed": True}
    for C in teccs:
        pebs = sorted(at_s[v] for v in C)
        if pebs != sorted(at_d[v] for v in C):
            groups.append({"kind": "component", "vertices": C, "ok": False})
            if witness is None:
                moved = next(i for i in pebs if lab[D[i]] != lab[C[0]])
                witness = {"pebble": moved, "leaves_component": C}
            continue
        if is_cycle_graph(graph, C):
            kind = "cycle"
            ok, _ = cyclic_shift(cycle_order(graph, C), [S[i] for i in pebs], [D[i] for i in pebs])
        elif not has_even_cycle(graph, C):
            kind = "alternating"
            idx = {v: k for k, v in enumerate(C)}
            ok = parity([idx[D[at_s[v]]] for v in C]) == 0
        else:
            kind, ok = "symmetric", True
            classes.append(pebs)
        groups.append({"kind": kind, "vertices": C, "ok": ok})
        if not ok and witness is None:
            witness = {"block": C, "kind": kind}
    ok = witness is None
    seen = {q for c in classes for q in c}
    classes = sorted(classes + [[q] for q in range(len(S)) if q not in seen], key=lambda c: c[0])
    reason = ("every 2-edge-connected component can realize its permutation by rotations" if ok
              else explain(True, "full", witness))
    return Verdict(ok, "full", reason, classes=classes, groups=groups, witness=witness)


def one_hole_case(graph: Graph, Sp: tuple, D: tuple, lab: list, teccs: list, red: dict) -> Verdict:
    """``p = n - 1`` (Proposition 3).

    Move the hole into a TECC; classes then grow from the hole outward: a TECC claims
    itself and its neighbours (TECCs joined by a bridge merge), and a vertex reached
    before any TECC claims it is a class of its own.
    """
    n = graph.n
    occupied = set(D)
    hole = next(v for v in range(n) if v not in occupied)
    red = dict(red, hole=hole)
    if lab[hole] < 0:
        path = bfs_path(graph, hole, [v for v in range(n) if lab[v] >= 0])
        f = {path[j]: path[j - 1] for j in range(1, len(path))}
        Sp = tuple(f.get(v, v) for v in Sp)
        D = tuple(f.get(v, v) for v in D)
        hole = path[-1]
        red.update(hole_path=path, start_shifted=list(Sp), goal_shifted=list(D))
    # TECCs joined by a bridge merge.
    k = len(teccs)
    grp = list(range(k))

    def find(a):
        while grp[a] != a:
            grp[a] = grp[grp[a]]
            a = grp[a]
        return a
    for u, v in graph.edges:
        if lab[u] >= 0 and lab[v] >= 0 and lab[u] != lab[v]:
            a, b = find(lab[u]), find(lab[v])
            grp[max(a, b)] = min(a, b)
    region = {}
    for t, C in enumerate(teccs):
        r = region.setdefault(find(t), set())
        for v in C:
            r.add(v)
            r.update(graph.adj[v])
    claim = [-1] * n
    claimed_groups = set()
    pos_classes = []
    seen = [False] * n
    seen[hole] = True
    dq = deque([hole])
    while dq:
        v = dq.popleft()
        if lab[v] >= 0 and find(lab[v]) not in claimed_groups:
            g = find(lab[v])
            claimed_groups.add(g)
            cls = sorted(u for u in region[g] if claim[u] < 0 and u != hole)
            for u in cls:
                claim[u] = len(pos_classes)
            pos_classes.append(cls)
        elif claim[v] < 0 and v != hole:
            claim[v] = len(pos_classes)
            pos_classes.append([v])
        for w in graph.adj[v]:
            if not seen[w]:
                seen[w] = True
                dq.append(w)
    at_s = {v: i for i, v in enumerate(Sp)}
    at_d = {v: i for i, v in enumerate(D)}
    witness = None
    classes = []
    for P in pos_classes:
        ps, pd = sorted(at_s[v] for v in P), sorted(at_d[v] for v in P)
        classes.append(ps)
        if ps != pd and witness is None:
            i = next(q for q in ps if q not in set(pd))
            witness = {"pebble": i, "class": ps}
    classes = sorted((c for c in classes if c), key=lambda c: c[0])
    ok = witness is None
    reason = ("every pebble stays inside its class, where all permutations are reachable" if ok
              else explain(True, "one-hole", witness))
    red["position_classes"] = pos_classes
    return Verdict(ok, "one-hole", reason, classes=classes, witness=witness, reduction=red)


def skeleton_case(graph: Graph, S: tuple, D: tuple, lab: list, teccs: list) -> Verdict:
    """``N(TECCs) <= p <= n - 2`` (Section 4.4): fill all TECCs, collapse each to a
    composite vertex, and compute classes on the skeleton tree."""
    n, p = graph.n, len(S)
    A = choose_fill(n, p, teccs, D, holes_allowed=False)
    SA, DA = reconfigure(graph, S, A), reconfigure(graph, D, A)
    Aset = set(A)
    at = {v: i for i, v in enumerate(SA)}
    node, kind, origin = [-1] * n, [], []
    cnode = {}
    for v in range(n):
        t = lab[v]
        if t < 0:
            node[v] = len(kind)
            kind.append("vertex")
            origin.append(v)
        elif t not in cnode:
            cnode[t] = len(kind)
            kind.append("composite")
            origin.append(teccs[t])
    nd = lambda x: node[x] if lab[x] < 0 else cnode[lab[x]]
    edges = [(nd(u), nd(v)) for u, v in graph.edges if lab[u] < 0 or lab[v] < 0 or lab[u] != lab[v]]
    occupant = [-1] * len(kind)
    composite = [k == "composite" for k in kind]
    members = {}
    for v in range(n):
        if lab[v] < 0 and v in Aset:
            occupant[node[v]] = at[v]
    for t, C in enumerate(teccs):
        members[p + t] = sorted(at[v] for v in C)
        occupant[cnode[t]] = p + t
    classes = contracted_classes(len(kind), edges, occupant, composite, members, p)
    ok, wit = check_classes(classes, SA, DA)
    red = {"target_set": A, "start_reduced": list(SA), "goal_reduced": list(DA),
           "tree": {"n": len(kind), "edges": sorted(edges), "kind": kind, "origin": origin,
                    "occupant": occupant, "tokens": {str(t): m for t, m in members.items()}}}
    reason = ("every pebble can be exchanged with the pebble on its goal" if ok
              else _infeasible_reason(wit))
    return Verdict(ok, "skeleton", reason, classes=classes, witness=wit, reduction=red)


def pmr_connected(graph: Graph, S: tuple, D: tuple) -> Verdict:
    """Decide a PMR instance on a connected graph in O(|V| + |E|)."""
    n, p = graph.n, len(S)
    if p == 0:
        return Verdict(True, "trivial", "there are no pebbles", classes=[])
    if graph.m == n - 1:
        if p == n:
            ok = S == D
            return Verdict(ok, "full", explain(True, "full", {}),
                           classes=[[i] for i in range(p)],
                           witness=None if ok else {"pebble": next(i for i in range(p) if S[i] != D[i])})
        Sp = reconfigure(graph, S, D)
        return tree_case(graph, Sp, D, {"start_reduced": list(Sp), "goal_reduced": list(D)})
    if is_cycle_graph(graph):
        if p == n:
            return cycle_case(graph, S, D, None)
        Sp = reconfigure(graph, S, D)
        return cycle_case(graph, Sp, D, {"start_reduced": list(Sp), "goal_reduced": list(D)})
    lab, teccs = tecc_info(graph)
    if p == n:
        return full_case(graph, S, D, lab, teccs)
    Sp = reconfigure(graph, S, D)
    red = {"start_reduced": list(Sp), "goal_reduced": list(D)}
    if p == n - 1:
        return one_hole_case(graph, Sp, D, lab, teccs, red)
    N = sum(len(c) for c in teccs)
    if p < N:
        return Verdict(True, "sparse",
                       f"p = {p} < N(TECCs) = {N}: every permutation is reachable (Theorem 5)",
                       classes=one_class(p), reduction=red)
    return skeleton_case(graph, S, D, lab, teccs)
