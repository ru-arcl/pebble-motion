"""Linear-time graph-structure algorithms used by the feasibility tests.

Everything here is iterative (no recursion limit issues on long paths) and
deterministic: adjacency lists are visited in increasing order, and every returned
collection has a documented canonical order.
"""

from __future__ import annotations

from collections import deque
from typing import Iterable, Optional

from .graph import Graph

Edge = tuple


class CycleLimitExceeded(ValueError):
    """Raised by :func:`simple_cycles` when the graph has more cycles than ``limit``."""


def _induced(graph: Graph, vertices: Optional[Iterable[int]]) -> tuple[Graph, list[int]]:
    if vertices is None:
        return graph, list(range(graph.n))
    return graph.subgraph(vertices)


# ---------------------------------------------------------------------------
# Components, BFS trees
# ---------------------------------------------------------------------------


def bfs_tree(graph: Graph, root: int) -> tuple[list[int], list[int]]:
    """BFS from ``root``; returns ``(parent, order)``.

    ``parent[root] == root``, ``parent[v] == -1`` for vertices not reachable from
    ``root``; ``order`` lists the visited vertices in BFS order.
    """
    parent = [-1] * graph.n
    parent[root] = root
    order = [root]
    q = deque([root])
    while q:
        v = q.popleft()
        for w in graph.adj[v]:
            if parent[w] == -1:
                parent[w] = v
                order.append(w)
                q.append(w)
    return parent, order


def spanning_forest(graph: Graph) -> tuple[list[int], list[int]]:
    """BFS spanning forest; returns ``(parent, roots)``.

    Each component is rooted at its smallest vertex (``parent[r] == r``).
    """
    parent = [-1] * graph.n
    roots = []
    for r in range(graph.n):
        if parent[r] != -1:
            continue
        roots.append(r)
        parent[r] = r
        q = deque([r])
        while q:
            v = q.popleft()
            for w in graph.adj[v]:
                if parent[w] == -1:
                    parent[w] = v
                    q.append(w)
    return parent, roots


def _label_components(n: int, adj) -> tuple[list[int], list[list[int]]]:
    comp = [-1] * n
    groups: list[list[int]] = []
    for r in range(n):
        if comp[r] != -1:
            continue
        cid = len(groups)
        comp[r] = cid
        members = [r]
        stack = [r]
        while stack:
            v = stack.pop()
            for w in adj[v]:
                if comp[w] == -1:
                    comp[w] = cid
                    members.append(w)
                    stack.append(w)
        members.sort()
        groups.append(members)
    return comp, groups


def components(graph: Graph) -> tuple[list[int], list[list[int]]]:
    """Connected components: ``(comp_id per vertex, sorted vertex lists)``.

    Components are numbered in order of their smallest vertex.
    """
    return _label_components(graph.n, graph.adj)


# ---------------------------------------------------------------------------
# DFS lowpoint machinery (Hopcroft-Tarjan)
# ---------------------------------------------------------------------------


def _lowpoint_dfs(graph: Graph):
    """One iterative DFS computing blocks, bridges and articulation points.

    Returns ``(blocks, bridges, cut)`` where ``blocks`` is a list of edge lists
    (unsorted), ``bridges`` a list of ``(u, v)`` with ``u < v`` and ``cut`` a
    boolean list marking articulation points.
    """
    n, adj = graph.n, graph.adj
    disc = [-1] * n
    low = [0] * n
    parent = [-1] * n
    it = [0] * n
    cut = [False] * n
    blocks: list[list[Edge]] = []
    bridges: list[Edge] = []
    t = 0
    for r in range(n):
        if disc[r] != -1:
            continue
        disc[r] = low[r] = t
        t += 1
        root_children = 0
        stack = [r]
        estack: list[Edge] = []
        while stack:
            v = stack[-1]
            nbrs = adj[v]
            if it[v] < len(nbrs):
                w = nbrs[it[v]]
                it[v] += 1
                if w == parent[v]:
                    continue  # simple graph: the only edge to the parent
                if disc[w] == -1:
                    parent[w] = v
                    disc[w] = low[w] = t
                    t += 1
                    estack.append((v, w))
                    stack.append(w)
                    if v == r:
                        root_children += 1
                elif disc[w] < disc[v]:
                    # back edge to an ancestor (each back edge is seen once this way)
                    if disc[w] < low[v]:
                        low[v] = disc[w]
                    estack.append((v, w))
                continue
            stack.pop()
            p = parent[v]
            if p == -1:
                continue
            if low[v] < low[p]:
                low[p] = low[v]
            if low[v] >= disc[p]:
                if p != r:
                    cut[p] = True
                block = []
                while True:
                    e = estack.pop()
                    block.append(e)
                    if e == (p, v):
                        break
                blocks.append(block)
                if low[v] > disc[p]:
                    bridges.append((p, v) if p < v else (v, p))
        if root_children > 1:
            cut[r] = True
    return blocks, bridges, cut


def bridges(graph: Graph) -> list[Edge]:
    """Sorted list of bridges ``(u, v)``, ``u < v``."""
    return sorted(_lowpoint_dfs(graph)[1])


def articulation_points(graph: Graph) -> list[int]:
    """Sorted list of cut vertices."""
    cut = _lowpoint_dfs(graph)[2]
    return [v for v in range(graph.n) if cut[v]]


def biconnected_components(graph: Graph) -> list[dict]:
    """Blocks of the graph as ``{"vertices": [...], "edges": [(u, v), ...]}``.

    Bridges are 2-vertex blocks; isolated vertices give no block. Vertex and edge
    lists are sorted; blocks are ordered by their smallest edge.
    """
    out = []
    for block in _lowpoint_dfs(graph)[0]:
        es = sorted((u, v) if u < v else (v, u) for u, v in block)
        vs = sorted({x for e in es for x in e})
        out.append({"vertices": vs, "edges": es})
    out.sort(key=lambda b: b["edges"][0])
    return out


def two_edge_connected_components(graph: Graph) -> tuple[list[int], list[list[int]]]:
    """2-edge-connected components: ``(label per vertex, sorted vertex lists)``.

    These are the connected components after deleting all bridges; every vertex
    belongs to exactly one (singletons included). Numbered by smallest vertex.
    """
    br = set(_lowpoint_dfs(graph)[1])
    adj = [
        [w for w in graph.adj[v] if ((v, w) if v < w else (w, v)) not in br]
        for v in range(graph.n)
    ]
    return _label_components(graph.n, adj)


# ---------------------------------------------------------------------------
# Predicates
# ---------------------------------------------------------------------------


def is_bipartite(graph: Graph, vertices: Optional[Iterable[int]] = None) -> bool:
    """Whether the (induced) graph is 2-colourable."""
    g, _ = _induced(graph, vertices)
    color = [-1] * g.n
    for r in range(g.n):
        if color[r] != -1:
            continue
        color[r] = 0
        q = deque([r])
        while q:
            v = q.popleft()
            for w in g.adj[v]:
                if color[w] == -1:
                    color[w] = 1 - color[v]
                    q.append(w)
                elif color[w] == color[v]:
                    return False
    return True


def is_cycle_graph(graph: Graph, vertices: Optional[Iterable[int]] = None) -> bool:
    """Whether the (induced) graph is a single simple cycle on >= 3 vertices."""
    g, _ = _induced(graph, vertices)
    if g.n < 3 or any(len(a) != 2 for a in g.adj):
        return False
    return len(components(g)[1]) == 1


def is_theta0(graph: Graph, vertices: Optional[Iterable[int]] = None) -> bool:
    """Whether the (induced) graph is Wilson's theta-0 graph.

    theta-0 is a hexagon plus a vertex joined to two opposite hexagon vertices:
    two degree-3 vertices joined by internally disjoint paths of lengths 2, 3, 3.
    """
    g, _ = _induced(graph, vertices)
    if g.n != 7 or g.m != 8:
        return False
    degs = [len(a) for a in g.adj]
    hubs = [v for v in range(7) if degs[v] == 3]
    if len(hubs) != 2 or sorted(degs) != [2, 2, 2, 2, 2, 3, 3]:
        return False
    a, b = hubs
    lengths = []
    for first in g.adj[a]:
        prev, cur, length = a, first, 1
        while degs[cur] == 2:
            x, y = g.adj[cur]
            prev, cur = cur, (y if x == prev else x)
            length += 1
        if cur != b:
            return False
        lengths.append(length)
    # With 7 vertices and 8 edges, three a-b paths covering 8 edges are disjoint.
    return sorted(lengths) == [2, 3, 3]


def has_even_cycle(graph: Graph, vertices: Optional[Iterable[int]] = None) -> bool:
    """Whether the (induced) graph contains a simple cycle of even length.

    Every cycle lies in one block. A cycle block contributes its own length; a
    2-connected block with more edges than vertices contains a theta subgraph,
    two of whose three paths have equal parity and form an even cycle.
    """
    g, _ = _induced(graph, vertices)
    for block in _lowpoint_dfs(g)[0]:
        ne = len(block)
        if ne < 3:
            continue
        nv = len({x for e in block for x in e})
        if ne > nv or nv % 2 == 0:
            return True
    return False


# ---------------------------------------------------------------------------
# Cycle enumeration
# ---------------------------------------------------------------------------


def simple_cycles(
    graph: Graph, vertices: Optional[Iterable[int]] = None, limit: Optional[int] = None
) -> list[tuple]:
    """All simple cycles (length >= 3) of the (induced) graph, each exactly once.

    A cycle ``(c0, c1, ..., ck)`` is canonical: ``c0`` is its minimum vertex and
    ``c1 < ck``. The output is sorted. Raises :class:`CycleLimitExceeded` when more
    than ``limit`` cycles exist. Runs in polynomial time per cycle: every branch
    of the search is pruned unless it can still close a cycle.
    """
    g, old = _induced(graph, vertices)
    n, adj = g.n, g.adj
    out: list[tuple] = []
    mark = [0] * n  # scratch for reachability checks
    stamp = 0

    def can_reach(src: int, targets: set, blocked: list, lo: int) -> bool:
        nonlocal stamp
        stamp += 1
        mark[src] = stamp
        stack = [src]
        while stack:
            v = stack.pop()
            if v in targets:
                return True
            for w in adj[v]:
                if w > lo and not blocked[w] and mark[w] != stamp:
                    mark[w] = stamp
                    stack.append(w)
        return False

    on_path = [False] * n
    for s in range(n):
        on_path[s] = True
        for v1 in adj[s]:
            if v1 <= s:
                continue
            # Close only through a neighbour of s larger than v1 (canonical direction).
            targets = {u for u in adj[s] if u > v1}
            if not targets or not can_reach(v1, targets, on_path, s):
                continue
            path = [s, v1]
            on_path[v1] = True
            pos = [0]  # next adjacency index for each path vertex after s
            while pos:
                x = path[-1]
                i = pos[-1]
                nbrs = adj[x]
                advanced = False
                while i < len(nbrs):
                    w = nbrs[i]
                    i += 1
                    if w > s and not on_path[w] and can_reach(w, targets, on_path, s):
                        pos[-1] = i
                        path.append(w)
                        on_path[w] = True
                        pos.append(0)
                        if w in targets:
                            out.append(tuple(old[u] for u in path))
                            if limit is not None and len(out) > limit:
                                raise CycleLimitExceeded(f"more than {limit} simple cycles")
                        advanced = True
                        break
                if not advanced:
                    pos.pop()
                    on_path[path.pop()] = False
        on_path[s] = False
    out.sort()
    return out
