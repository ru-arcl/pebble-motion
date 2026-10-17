"""A heuristic planner for small instances (used for the demo animations).

The papers' planning bounds (O(n^3) moves) come from constructive proofs; here we only
need short, natural-looking plans for instances with a few dozen vertices, so we run a
weighted A* over labeled configurations. The search is exponential in the worst case
and gives up after ``max_expansions`` states; it first rejects infeasible instances
with the linear-time test.
"""

from __future__ import annotations

import heapq
from collections import deque
from typing import Optional, Sequence

from .feasibility import feasible
from .graph import Graph
from .moves import Move, Rotate, Slide, apply_moves, check_instance
from .structure import CycleLimitExceeded, simple_cycles


def _all_pairs(graph: Graph) -> list:
    out = []
    for s in range(graph.n):
        d = [-1] * graph.n
        d[s] = 0
        dq = deque([s])
        while dq:
            v = dq.popleft()
            for w in graph.adj[v]:
                if d[w] < 0:
                    d[w] = d[v] + 1
                    dq.append(w)
        out.append(d)
    return out


def plan(graph: Graph, start: Sequence[int], goal: Sequence[int], rotations: bool = False,
         weight: float = 1.5, max_expansions: int = 300_000, max_cycles: int = 20_000) -> Optional[list]:
    """Return a list of moves taking ``start`` to ``goal``, or ``None``.

    ``None`` means the instance is infeasible or the search gave up. Every returned plan
    is validated with :func:`pebble_motion.apply_moves`.
    """
    S, D = check_instance(graph, start, goal)
    if not feasible(graph, S, D, rotations):
        return None
    if S == D:
        return []
    dist = _all_pairs(graph)
    cycles = []
    if rotations:
        try:
            found = simple_cycles(graph, limit=max_cycles)
        except CycleLimitExceeded:
            return None
        for c in found:
            cycles.append(c)
            cycles.append((c[0],) + tuple(reversed(c[1:])))

    def h(c):
        return sum(dist[c[i]][D[i]] for i in range(len(c)))

    parent = {S: None}
    g = {S: 0}
    heap = [(weight * h(S), 0, 0, S)]
    tick = 0
    expanded = 0
    while heap:
        _, gc, _, c = heapq.heappop(heap)
        if gc > g[c]:
            continue
        if c == D:
            moves = []
            while parent[c] is not None:
                c, mv = parent[c]
                moves.append(mv)
            moves.reverse()
            apply_moves(graph, S, moves, rotations)  # validation
            return moves
        expanded += 1
        if expanded > max_expansions:
            return None
        where = {v: i for i, v in enumerate(c)}
        succ = []
        for i, u in enumerate(c):
            for v in graph.adj[u]:
                if v not in where:
                    nc = c[:i] + (v,) + c[i + 1:]
                    succ.append((nc, Slide(i, u, v)))
        for cyc in cycles:
            if all(v in where for v in cyc):
                nxt = {a: b for a, b in zip(cyc, cyc[1:] + cyc[:1])}
                nc = tuple(nxt.get(v, v) for v in c)
                succ.append((nc, Rotate(cyc)))
        for nc, mv in succ:
            ng = gc + 1
            if ng < g.get(nc, 1 << 60):
                g[nc] = ng
                parent[nc] = (c, mv)
                tick += 1
                heapq.heappush(heap, (ng + weight * h(nc), ng, tick, nc))
    return None


def simplify(graph: Graph, start: Sequence[int], moves: Sequence[Move], rotations: bool = False) -> list:
    """Remove detours: whenever a configuration repeats, cut the loop between visits."""
    c = tuple(start)
    seen = {c: 0}
    out: list = []
    for mv in moves:
        c = apply_moves(graph, c, [mv], rotations)
        out.append(mv)
        if c in seen:
            k = seen[c]
            for cc in [x for x, j in seen.items() if j > k]:
                del seen[cc]
            del out[k:]
        else:
            seen[c] = len(out)
    return out
