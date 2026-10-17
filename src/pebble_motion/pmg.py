"""Feasibility of pebble motion on graphs with simple moves only (Yu 2013).

Entry point :func:`pmg_connected` handles a connected graph; the public wrapper
:func:`pebble_motion.feasible` splits disconnected graphs into components.
"""

from __future__ import annotations

from .graph import Graph
from .perm import parity
from .reconfigure import reconfigure
from .structure import (biconnected_components, is_bipartite, is_cycle_graph, is_theta0,
                        two_edge_connected_components)
from .trees import tree_classes
from .verdict import Verdict
from ._shared import (bfs_dist, check_classes, choose_fill, contracted_classes, cycle_order,
                      cyclic_shift, explain, one_class, puzzle_group_one_hole, tecc_info)


def _occupancy(n: int, config) -> list:
    occ = [-1] * n
    for i, v in enumerate(config):
        occ[v] = i
    return occ


def _infeasible_reason(witness: dict) -> str:
    return explain(False, "tree", witness)


def tree_case(graph: Graph, Sp: tuple, D: tuple, red: dict) -> Verdict:
    """``G`` is a tree and ``set(Sp) == set(D)`` (Auletta et al.)."""
    classes = tree_classes(graph.adj, _occupancy(graph.n, Sp))
    ok, wit = check_classes(classes, Sp, D)
    reason = ("every pebble can be exchanged with the pebble on its goal" if ok
              else _infeasible_reason(wit))
    return Verdict(ok, "tree", reason, classes=classes, witness=wit, reduction=red)


def cycle_case(graph: Graph, Sp: tuple, D: tuple, red: dict | None) -> Verdict:
    """``G`` is a cycle: pebbles keep their cyclic order (rotation when ``p = n``)."""
    order = cycle_order(graph)
    ok, _ = cyclic_shift(order, Sp, D)
    p = len(D)
    classes = one_class(p) if p <= 2 else [[i] for i in range(p)]
    reason = "the goal keeps the cyclic order of the pebbles" if ok else explain(False, "cycle", {"cyclic_order": True})
    return Verdict(ok, "cycle", reason, classes=classes,
                   groups=[{"kind": "cycle", "vertices": order, "ok": ok}],
                   witness=None if ok else {"cyclic_order": True}, reduction=red)


def _block_kind(graph: Graph, vs=None) -> str:
    if is_cycle_graph(graph, vs):
        return "cycle"
    if is_theta0(graph, vs):
        return "theta0"
    if is_bipartite(graph, vs):
        return "alternating"
    return "symmetric"


def one_hole_case(graph: Graph, Sp: tuple, D: tuple, red: dict) -> Verdict:
    """``p = n - 1`` (Theorems 8 and 10, made precise).

    With the hole on ``h``, the reachable position permutations form the direct product
    over blocks ``B`` with >= 3 vertices of Wilson's group of ``B`` acting on
    ``B - {r_B}``, ``r_B`` being the vertex of ``B`` closest to ``h``; all other
    positions are fixed.
    """
    n = graph.n
    occupied = set(D)
    hole = next(v for v in range(n) if v not in occupied)
    dist = bfs_dist(graph, hole)
    tau = {Sp[i]: D[i] for i in range(len(D))}
    at = {v: i for i, v in enumerate(Sp)}
    groups, classes, covered = [], [], set()
    witness = None
    for b in biconnected_components(graph):
        vs = b["vertices"]
        if len(vs) < 3:
            continue
        # Work on the block's own edges: a cut vertex may lie in many blocks.
        loc = {v: i for i, v in enumerate(vs)}
        B = Graph(len(vs), [(loc[u], loc[v]) for u, v in b["edges"]])
        root = min(vs, key=lambda v: (dist[v], v))
        P = [v for v in vs if v != root]
        Pset = set(P)
        covered |= Pset
        kind = _block_kind(B, None)
        ok = all(tau[v] in Pset for v in P)
        if ok and kind == "cycle":
            order = [vs[i] for i in cycle_order(B, start=loc[root])[1:]]
            m = len(order)
            k = order.index(tau[order[0]])
            ok = all(tau[order[t]] == order[(t + k) % m] for t in range(m))
        elif ok and kind == "theta0":
            ok = tuple(loc[tau[v]] for v in sorted(P)) in puzzle_group_one_hole(B, range(len(vs)), loc[root])
        elif ok and kind == "alternating":
            idx = {v: k for k, v in enumerate(P)}
            ok = parity([idx[tau[v]] for v in P]) == 0
        groups.append({"kind": kind, "vertices": vs, "root": root, "ok": ok})
        if kind == "symmetric" or (kind == "cycle" and len(P) == 2):
            classes.append(sorted(at[v] for v in P))
        if not ok and witness is None:
            witness = {"block": vs, "kind": kind if all(tau[v] in Pset for v in P) else "leaves"}
    for v in sorted(occupied - covered):
        if tau[v] != v and witness is None:
            witness = {"pebble": at[v], "fixed": True}
    ok = witness is None
    seen = {q for c in classes for q in c}
    classes = sorted(classes + [[q] for q in range(len(D)) if q not in seen], key=lambda c: c[0])
    reason = ("the required permutation lies in the puzzle group of every block" if ok
              else explain(False, "one-hole", witness))
    red = dict(red, hole=hole)
    return Verdict(ok, "one-hole", reason, classes=classes, groups=groups, witness=witness, reduction=red)


def contraction_case(graph: Graph, S: tuple, D: tuple, lab: list, mtecs: list) -> Verdict:
    """``n_M - 2 <= p <= n - 2`` (Lemmas 16 and 17): contract every MTEC to an edge."""
    n, p = graph.n, len(S)
    A = choose_fill(n, p, mtecs, D, holes_allowed=True)
    SA, DA = reconfigure(graph, S, A), reconfigure(graph, D, A)
    Aset = set(A)
    at = {v: i for i, v in enumerate(SA)}

    # Holes per branch around each MTEC, on the bridge tree (2-edge-connected comps).
    clab, comps = two_edge_connected_components(graph)
    nc = len(comps)
    cadj = [[] for _ in range(nc)]
    for u, v in graph.edges:
        if clab[u] != clab[v]:
            cadj[clab[u]].append((clab[v], u, v))
            cadj[clab[v]].append((clab[u], v, u))
    holes_c = [sum(1 for v in c if v not in Aset) for c in comps]
    par = [-1] * nc
    order = [0]
    par[0] = 0
    for c in order:
        for d, _, _ in sorted(cadj[c]):
            if par[d] < 0:
                par[d] = c
                order.append(d)
    sub = holes_c[:]
    for c in reversed(order[1:]):
        sub[par[c]] += sub[c]
    total = sub[0]

    def beyond(c, d):
        return sub[d] if par[d] == c and d != c else total - sub[c]

    # Contracted tree: non-MTEC vertices keep a node; MTEC k becomes v1 - v2.
    node, v1, v2, kind, origin = [-1] * n, {}, {}, [], []
    for v in range(n):
        k = lab[v]
        if k < 0:
            node[v] = len(kind)
            kind.append("vertex")
            origin.append(v)
        elif k not in v1:
            v1[k], v2[k] = len(kind), len(kind) + 1
            kind += ["v1", "v2"]
            origin += [mtecs[k], mtecs[k]]
    nd = lambda x: node[x] if lab[x] < 0 else v1[lab[x]]
    edges = [(v1[k], v2[k]) for k in range(len(mtecs))]
    edges += [(nd(u), nd(v)) for u, v in graph.edges if lab[u] < 0 or lab[v] < 0 or lab[u] != lab[v]]
    occupant = [-1] * len(kind)
    members = {}
    for v in range(n):
        if lab[v] < 0 and v in Aset:
            occupant[node[v]] = at[v]
    boundary = {}
    for k, H in enumerate(mtecs):
        on_H = [v for v in H if v in Aset]
        if len(on_H) == len(H):  # full MTEC: one pebble goes on v1
            c = clab[H[0]]
            holey = sorted((h, u) for d, h, u in cadj[c] if beyond(c, d) > 0)
            b = H[0] if len(holey) >= 2 else holey[0][0]
            boundary[k] = b
            occupant[v1[k]] = at[b]
            on_H = [v for v in on_H if v != b]
        members[p + k] = sorted(at[v] for v in on_H)
        occupant[v2[k]] = p + k
    classes = contracted_classes(len(kind), edges, occupant, [False] * len(kind), members, p)
    ok, wit = check_classes(classes, SA, DA)
    red = {"target_set": A, "start_reduced": list(SA), "goal_reduced": list(DA),
           "tree": {"n": len(kind), "edges": sorted(edges), "kind": kind, "origin": origin,
                    "occupant": occupant, "tokens": {str(t): m for t, m in members.items()},
                    "boundary": {str(k): b for k, b in boundary.items()}}}
    reason = ("every pebble can be exchanged with the pebble on its goal" if ok
              else _infeasible_reason(wit))
    return Verdict(ok, "contraction", reason, classes=classes, witness=wit, reduction=red)


def pmg_connected(graph: Graph, S: tuple, D: tuple) -> Verdict:
    """Decide a PMG instance on a connected graph in O(|V| + |E|)."""
    n, p = graph.n, len(S)
    if p == 0:
        return Verdict(True, "trivial", "there are no pebbles", classes=[])
    if p == n:
        ok = S == D
        wit = None if ok else {"pebble": next(i for i in range(p) if S[i] != D[i])}
        return Verdict(ok, "full", explain(False, "full", {}),
                       classes=[[i] for i in range(p)], witness=wit)
    Sp = reconfigure(graph, S, D)
    red = {"start_reduced": list(Sp), "goal_reduced": list(D)}
    if graph.m == n - 1:
        return tree_case(graph, Sp, D, red)
    if is_cycle_graph(graph):
        return cycle_case(graph, Sp, D, red)
    if p == n - 1:
        return one_hole_case(graph, Sp, D, red)
    lab, mtecs = tecc_info(graph)
    nM = sum(len(c) for c in mtecs)
    if len(mtecs) == 1 and nM == n:
        return Verdict(True, "two-edge-connected",
                       "a 2-edge-connected graph that is not a cycle, with at least two holes, "
                       "allows every permutation (Theorem 8)", classes=one_class(p), reduction=red)
    if p <= nM - 3 or (len(mtecs) == 1 and p == nM - 2):
        return Verdict(True, "sparse",
                       f"p = {p} <= n_M - 3 = {nM - 3} (or a single MTEC with two holes): "
                       "every permutation is reachable (Theorem 11, Lemma 17)",
                       classes=one_class(p), reduction=red)
    return contraction_case(graph, S, D, lab, mtecs)
