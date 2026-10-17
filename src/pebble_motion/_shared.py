"""Helpers shared by the PMG and PMR tests."""

from __future__ import annotations

from collections import deque
from typing import Sequence

from .graph import Graph
from .structure import two_edge_connected_components
from .trees import tree_classes


def cycle_order(graph: Graph, vertices: Sequence[int] | None = None, start: int | None = None) -> list:
    """Vertices of a cycle (the graph, or the induced cycle on ``vertices``) in order.

    Starts at ``start`` (default: smallest vertex) and continues to its smaller
    neighbour on the cycle.
    """
    vs = set(range(graph.n)) if vertices is None else set(vertices)
    s = min(vs) if start is None else start
    nbrs = sorted(w for w in graph.adj[s] if w in vs)
    order, prev, cur = [s], s, nbrs[0]
    while cur != s:
        order.append(cur)
        nxt = [w for w in graph.adj[cur] if w in vs and w != prev]
        prev, cur = cur, nxt[0]
    return order


def cyclic_shift(order: Sequence[int], start: Sequence[int], goal: Sequence[int]):
    """Whether ``goal`` keeps the cyclic order of ``start`` along ``order``.

    Both configurations occupy the same vertices. Returns ``(ok, shift)``.
    """
    occupied = set(start)
    slots = [v for v in order if v in occupied]
    at_s = {v: i for i, v in enumerate(start)}
    at_g = {v: i for i, v in enumerate(goal)}
    a = [at_s[v] for v in slots]
    b = [at_g[v] for v in slots]
    m = len(a)
    if m == 0:
        return True, 0
    k = a.index(b[0])
    return all(b[t] == a[(t + k) % m] for t in range(m)), k


def check_classes(classes: list, start: Sequence[int], goal: Sequence[int]):
    """Theorem 15 / Theorem 6: feasible iff every pebble ``i`` is equivalent to the
    pebble that sits on ``i``'s goal (both configurations occupy the same vertices).

    Returns ``(ok, witness)``.
    """
    cls = {}
    for k, c in enumerate(classes):
        for i in c:
            cls[i] = k
    at = {v: i for i, v in enumerate(start)}
    for i, g in enumerate(goal):
        j = at[g]
        if cls[i] != cls[j]:
            return False, {"pebble": i, "occupant": j}
    return True, None


def one_class(p: int) -> list:
    return [list(range(p))] if p else []


def tecc_info(graph: Graph):
    """Label per vertex of its nontrivial 2-edge-connected component (or -1), and the
    list of those components (sorted vertex lists, ordered by smallest vertex)."""
    label, comps = two_edge_connected_components(graph)
    big = [c for c in comps if len(c) >= 3]
    lab = [-1] * graph.n
    for k, c in enumerate(big):
        for v in c:
            lab[v] = k
    return lab, big


def choose_fill(n: int, p: int, comps: list, goal: Sequence[int], holes_allowed: bool):
    """Target vertex set that fills the given components (Corollary 5 / Section 4.4).

    If ``p`` is at least the number of component vertices, every component vertex is
    filled and the remaining pebbles go to non-component vertices (goal vertices
    first, then smallest ids). Otherwise (only if ``holes_allowed``) the first
    ``deficit`` components (by smallest vertex) each keep one hole, at their smallest
    vertex that is not a goal vertex if any.
    """
    in_comp = set(v for c in comps for v in c)
    goal_set = set(goal)
    nc = len(in_comp)
    if p >= nc:
        extra = p - nc
        others = [v for v in sorted(goal_set) if v not in in_comp]
        others += [v for v in range(n) if v not in in_comp and v not in goal_set]
        return sorted(in_comp | set(others[:extra]))
    if not holes_allowed or nc - p > len(comps):
        raise ValueError("cannot fill the components")
    holes = set()
    for c in comps[: nc - p]:
        free = [v for v in c if v not in goal_set]
        holes.add(free[0] if free else c[0])
    return sorted(in_comp - holes)


def contracted_classes(n_nodes: int, edges: list, occupant: list, composite: list, members: dict, p: int):
    """Run :func:`tree_classes` on a contracted tree and expand composite tokens.

    ``members[token]`` lists the pebbles a token stands for (ordinary pebbles stand for
    themselves). Returns pebble classes sorted by smallest pebble.
    """
    adj = [[] for _ in range(n_nodes)]
    for a, b in edges:
        adj[a].append(b)
        adj[b].append(a)
    adj = [sorted(x) for x in adj]
    tok_classes = tree_classes(adj, occupant, composite)
    out = []
    for tc in tok_classes:
        pebs = sorted(q for t in tc for q in members.get(t, [t]))
        if pebs:
            out.append(pebs)
    seen = {q for c in out for q in c}
    out += [[q] for q in range(p) if q not in seen]
    return sorted(out, key=lambda c: c[0])


def bfs_dist(graph: Graph, src: int) -> list:
    dist = [-1] * graph.n
    dist[src] = 0
    dq = deque([src])
    while dq:
        v = dq.popleft()
        for w in graph.adj[v]:
            if dist[w] < 0:
                dist[w] = dist[v] + 1
                dq.append(w)
    return dist


def bfs_path(graph: Graph, src: int, targets) -> list:
    """Shortest path from ``src`` to the nearest vertex in ``targets`` (inclusive)."""
    targets = set(targets)
    par = {src: src}
    dq = deque([src])
    while dq:
        v = dq.popleft()
        if v in targets:
            path = [v]
            while path[-1] != src:
                path.append(par[path[-1]])
            return path[::-1]
        for w in graph.adj[v]:
            if w not in par:
                par[w] = v
                dq.append(w)
    raise ValueError("no target reachable")


def puzzle_group_one_hole(graph: Graph, vertices: Sequence[int], root: int) -> set:
    """Wilson's puzzle group of a (small) block: all permutations of the positions
    ``vertices - {root}`` reachable by moving the single hole from ``root`` back to
    ``root`` inside the induced subgraph. Brute force; used only for theta-0 (7 vertices).

    Returns a set of tuples ``t`` with ``t[k]`` = final position of the pebble that
    started on ``P[k]``, where ``P`` is the sorted list of positions.
    """
    vs = sorted(vertices)
    P = [v for v in vs if v != root]
    inside = set(vs)
    start = tuple(P)  # pebble k sits on P[k]
    seen = {(start, root)}
    dq = deque([(start, root)])
    out = set()
    while dq:
        conf, hole = dq.popleft()
        if hole == root:
            out.add(conf)
        where = {v: k for k, v in enumerate(conf)}
        for w in graph.adj[hole]:
            if w in inside:
                k = where[w]
                nc = conf[:k] + (hole,) + conf[k + 1:]
                st = (nc, w)
                if st not in seen:
                    seen.add(st)
                    dq.append(st)
    return out


_BLOCK = {False: {"cycle": "is not a cyclic shift", "theta0": "is not in the order-120 group of theta-0",
                  "alternating": "is odd, but the block is bipartite",
                  "leaves": "moves a pebble out of the block"},
          True: {"cycle": "is not a rotation of the cycle",
                 "alternating": "is odd, but every cycle of the component is odd"}}


def explain(rotations: bool, case: str, w: dict) -> str:
    """The reason sentence of an infeasible verdict, built from its witness only (so it can be
    rebuilt after pebble and vertex ids are mapped back from a connected component)."""
    if "occupant" in w:
        return (f"pebble {w['pebble']} is not equivalent to pebble {w['occupant']}, "
                f"which sits on its goal vertex after the reduction")
    if "class" in w:
        return f"pebble {w['pebble']} would have to leave its equivalence class"
    if "cyclic_order" in w:
        return "on a cycle the cyclic order of the pebbles never changes, and the goal changes it"
    if "leaves_component" in w:
        if case == "components":
            return f"pebble {w['pebble']} would have to change connected component"
        return f"pebble {w['pebble']} would have to leave its 2-edge-connected component"
    if "block" in w:
        where = "component" if rotations else "block"
        return f"the permutation required on {where} {w['block']} {_BLOCK[rotations][w['kind']]}"
    if "fixed" in w:
        if case == "one-hole":
            return (f"pebble {w['pebble']} sits on a vertex that no block can permute "
                    f"with a single hole, but its goal is elsewhere")
        return f"pebble {w['pebble']} is on no cycle, so it can never move"
    if rotations:
        return "a tree has no cycles, so a full tree is frozen"
    return "every vertex is occupied, so no pebble can move"
