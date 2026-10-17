"""Unlabeled reconfiguration along a spanning tree (Theorem 3 of Yu 2013).

Given a configuration ``S`` and a target vertex set ``A`` with the same number of
vertices as ``S`` in every connected component, :func:`reconfigure` computes in
``O(n + m)`` time a configuration ``S2`` with ``set(S2) == A`` that is reachable
from ``S`` by slides along a fixed BFS spanning forest; :func:`realize` produces
such slides explicitly.

The construction processes the rooted forest bottom-up.  Every processed subtree
reports one of: *balanced*; a *surplus* -- pebbles in the order they leave the
subtree through its root; or a *deficit* -- vertices of ``A`` in the order they
are filled from outside (deeper vertices first).  At a vertex ``v`` the *stream*
is ``v``'s own pebble (if any) followed by the children's surpluses, the *demand*
is the concatenation of the children's deficits, and ``stream[k]`` is sent to
``demand[k]``.  The pebble on ``v`` must leave ``v`` before any pebble from a
child can pass through ``v``, hence it heads the stream.
"""

from __future__ import annotations

from collections import deque
from typing import Iterable, Sequence

from .graph import Graph
from .moves import Config, Slide, check_config, check_instance


def _bfs_forest(graph: Graph) -> tuple[list[int], list[int]]:
    """BFS spanning forest; returns ``(parent, order)`` with ``parent[root] == root``."""
    n = graph.n
    parent = [-1] * n
    order: list[int] = []
    for s in range(n):
        if parent[s] != -1:
            continue
        parent[s] = s
        order.append(s)
        q = deque([s])
        while q:
            u = q.popleft()
            for w in graph.adj[u]:
                if parent[w] == -1:
                    parent[w] = u
                    order.append(w)
                    q.append(w)
    return parent, order


def spanning_forest_parents(graph: Graph) -> list[int]:
    """Parents of the BFS spanning forest used here (roots are their own parent).

    Each component is searched from its smallest vertex, neighbours in increasing order.
    """
    return _bfs_forest(graph)[0]


def _check_targets(graph: Graph, S: Config, A: Iterable[int]) -> list[int]:
    a = [int(v) for v in A]
    for v in a:
        if not 0 <= v < graph.n:
            raise ValueError(f"target vertex {v} is outside 0..{graph.n - 1}")
    if len(set(a)) != len(a):
        raise ValueError("target set contains a repeated vertex")
    if len(a) != len(S):
        raise ValueError(f"{len(S)} pebbles but {len(a)} target vertices")
    return a


def reconfigure(graph: Graph, S: Sequence[int], A: Iterable[int]) -> Config:
    """Return ``S2`` with ``set(S2) == set(A)``, reachable from ``S`` by tree slides.

    ``S2[i]`` is the final vertex of pebble ``i``.  Raises ``ValueError`` if some
    connected component holds a different number of vertices of ``S`` and ``A``.
    If ``set(S) == set(A)`` the result is ``S`` itself.
    """
    S = check_config(graph, S, "S")
    a = _check_targets(graph, S, A)
    n, p = graph.n, len(S)
    parent, order = _bfs_forest(graph)
    children: list[list[int]] = [[] for _ in range(n)]
    for v in range(n):  # increasing v, so children lists are sorted
        if parent[v] != v:
            children[parent[v]].append(v)

    in_a = [False] * n
    for v in a:
        in_a[v] = True
    owner = [-1] * n
    for i, v in enumerate(S):
        owner[v] = i

    # Surplus lists are doubly linked over pebble ids, deficit lists over vertex
    # ids; each id is in at most one list at a time, so concatenation, popping
    # from either end and appending are all O(1).
    pn, pp = [-1] * p, [-1] * p
    vn, vp = [-1] * n, [-1] * n
    sur = [(-1, -1)] * n  # (head, tail) of the surplus reported by each subtree
    dfc = [(-1, -1)] * n  # (head, tail) of the deficit reported by each subtree
    final = [-1] * p

    for v in reversed(order):  # reverse BFS order: children before parents
        sh = st = -1
        if owner[v] != -1:
            sh = st = owner[v]
        dh = dt = -1
        for c in children[v]:
            h, t = sur[c]
            if h != -1:
                if sh == -1:
                    sh, st = h, t
                else:
                    pn[st], pp[h] = h, st
                    st = t
            h, t = dfc[c]
            if h != -1:
                if dh == -1:
                    dh, dt = h, t
                else:
                    vn[dt], vp[h] = h, dt
                    dt = t
        while sh != -1 and dh != -1:
            final[sh] = dh
            sh, dh = pn[sh], vn[dh]
        if sh != -1:
            pp[sh] = -1
        else:
            st = -1
        if dh != -1:
            vp[dh] = -1
        else:
            dt = -1

        if dh == -1:  # stream covered the demand; (sh, st) is the remainder r
            if in_a[v]:
                if sh != -1:
                    final[st] = v  # the last pebble of r stays on v
                    st = pp[st]
                    if st == -1:
                        sh = -1
                    else:
                        pn[st] = -1
                else:
                    dh = dt = v
                    vn[v] = vp[v] = -1
        elif in_a[v]:
            vn[dt], vp[v], vn[v] = v, dt, -1
            dt = v
        sur[v] = (sh, st)
        dfc[v] = (dh, dt)
        if parent[v] == v and (sh != -1 or dh != -1):
            raise ValueError(
                f"the component of vertex {v} holds a different number of pebbles and targets"
            )
    return tuple(final)


def _tree_path(parent: list[int], depth: list[int], u: int, v: int) -> list[int]:
    """Vertices of the tree path from ``u`` to ``v`` (both included)."""
    left, right = [u], [v]
    while depth[u] > depth[v]:
        u = parent[u]
        left.append(u)
    while depth[v] > depth[u]:
        v = parent[v]
        right.append(v)
    while u != v:
        u, v = parent[u], parent[v]
        left.append(u)
        right.append(v)
    right.pop()  # the common ancestor is already the last entry of ``left``
    return left + right[::-1]


def realize(graph: Graph, S: Sequence[int], S2: Sequence[int]) -> list[Slide]:
    """Slides along the spanning forest of :func:`spanning_forest_parents` taking ``S`` to ``S2``.

    Repeatedly moves the smallest-index unfinished pebble whose whole tree path to its
    target is empty and whose target is not on the path of another unfinished pebble
    (parking there would block it for good); raises ``RuntimeError`` if no pebble
    qualifies.  ``O(p^2 n)`` time.
    """
    S, S2 = check_instance(graph, S, S2)
    parent, order = _bfs_forest(graph)
    depth = [0] * graph.n
    for v in order:
        if parent[v] != v:
            depth[v] = depth[parent[v]] + 1
    for i in range(len(S)):
        if _root(parent, S[i]) != _root(parent, S2[i]):
            raise ValueError(f"pebble {i}: {S[i]} and {S2[i]} lie in different components")
    occupied = [False] * graph.n
    for v in S:
        occupied[v] = True
    cur = list(S)
    pending = [i for i in range(len(S)) if cur[i] != S2[i]]
    moves: list[Slide] = []
    crossings = [0] * graph.n  # number of pending paths through each vertex
    while pending:
        paths = [_tree_path(parent, depth, cur[i], S2[i]) for i in pending]
        for path in paths:
            for w in path:
                crossings[w] += 1
        chosen = -1
        for idx, path in enumerate(paths):
            if crossings[path[-1]] == 1 and not any(occupied[w] for w in path[1:]):
                chosen = idx
                break
        for path in paths:
            for w in path:
                crossings[w] -= 1
        if chosen == -1:
            raise RuntimeError(f"stuck: no pebble among {pending} can reach its target")
        i, path = pending.pop(chosen), paths[chosen]
        for a_, b_ in zip(path, path[1:]):
            moves.append(Slide(i, a_, b_))
        occupied[cur[i]], occupied[S2[i]] = False, True
        cur[i] = S2[i]
    return moves


def _root(parent: list[int], v: int) -> int:
    while parent[v] != v:
        v = parent[v]
    return v
