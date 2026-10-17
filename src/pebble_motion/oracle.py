"""Exact, independent reachability oracles used to check the fast algorithms.

Two oracles are provided:

* a labeled breadth-first search over configurations (tiny instances only), which also
  returns shortest plans;
* a group oracle over the *unlabeled* configuration graph (nodes are occupied vertex sets).
  Loops at the start set induce permutations of the pebbles; the group they generate,
  computed exactly by Schreier-Sims, decides reachability and counts reachable configurations.

This module depends only on :mod:`graph`, :mod:`moves` and :mod:`perm` on purpose.
"""

from __future__ import annotations

from collections import deque
from typing import Iterable, Optional, Sequence

from .graph import Graph
from .moves import Move, Rotate, Slide, check_config, check_instance
from .perm import PermGroup, transposition


class OracleLimitExceeded(RuntimeError):
    """The search space is larger than the configured limit."""


def _simple_cycles(graph: Graph) -> list[tuple]:
    """Every undirected simple cycle exactly once, as a vertex tuple.

    Each cycle starts at its smallest vertex ``s`` and is oriented so that
    ``cycle[1] < cycle[-1]``.
    """
    cycles = []
    adj = graph.adj
    for s in range(graph.n):
        path = [s]
        on_path = {s}
        ptr = [0]
        while path:
            v = path[-1]
            nbrs = adj[v]
            if ptr[-1] < len(nbrs):
                w = nbrs[ptr[-1]]
                ptr[-1] += 1
                if w == s:
                    if len(path) >= 3 and path[1] < path[-1]:
                        cycles.append(tuple(path))
                elif w > s and w not in on_path:
                    path.append(w)
                    on_path.add(w)
                    ptr.append(0)
            else:
                on_path.discard(path.pop())
                ptr.pop()
    return cycles


def _cycle_data(graph: Graph) -> list[tuple]:
    """``(cycle, mask, successor map, predecessor map)`` for every simple cycle."""
    out = []
    for c in _simple_cycles(graph):
        out.append((c, _mask(c), dict(zip(c, c[1:] + c[:1])), dict(zip(c, c[-1:] + c[:-1]))))
    return out


def _mask(vertices: Iterable[int]) -> int:
    m = 0
    for v in vertices:
        m |= 1 << v
    return m


# ---------------------------------------------------------------------------
# Labeled BFS
# ---------------------------------------------------------------------------


def _labeled_successors(graph: Graph, cycles: list, rotations: bool):
    """Return a function yielding ``(move, next_config)`` in a fixed order."""
    adj = graph.adj

    def succ(c: tuple):
        occ = _mask(c)
        for i, u in enumerate(c):
            for v in adj[u]:
                if not occ >> v & 1:
                    nc = list(c)
                    nc[i] = v
                    yield Slide(i, u, v), tuple(nc)
        if rotations:
            for cyc, cm, nxt, prv in cycles:
                if occ & cm == cm:
                    yield Rotate(cyc), tuple(nxt.get(v, v) for v in c)
                    yield Rotate(cyc[::-1]), tuple(prv.get(v, v) for v in c)

    return succ


def _bfs(graph: Graph, start: tuple, goal: Optional[tuple], rotations: bool, max_states: int):
    cycles = _cycle_data(graph) if rotations else []
    succ = _labeled_successors(graph, cycles, rotations)
    parent: dict = {start: None}
    queue = deque([start])
    if start == goal:
        return parent
    while queue:
        c = queue.popleft()
        for mv, nc in succ(c):
            if nc in parent:
                continue
            parent[nc] = (c, mv)
            if nc == goal:
                return parent
            if len(parent) > max_states:
                raise OracleLimitExceeded(f"labeled BFS exceeded max_states={max_states}")
            queue.append(nc)
    return parent


def bfs_plan(
    graph: Graph, start: Sequence[int], goal: Sequence[int], rotations: bool, max_states: int = 2_000_000
) -> Optional[list]:
    """A shortest list of moves from ``start`` to ``goal``, or ``None`` if unreachable."""
    s, g = check_instance(graph, start, goal)
    parent = _bfs(graph, s, g, rotations, max_states)
    if g not in parent:
        return None
    plan: list[Move] = []
    c = g
    while parent[c] is not None:
        c, mv = parent[c]
        plan.append(mv)
    plan.reverse()
    return plan


def bfs_reachable(
    graph: Graph, start: Sequence[int], goal: Sequence[int], rotations: bool, max_states: int = 2_000_000
) -> bool:
    s, g = check_instance(graph, start, goal)
    return g in _bfs(graph, s, g, rotations, max_states)


def bfs_count(graph: Graph, config: Sequence[int], rotations: bool, max_states: int = 2_000_000) -> int:
    """Number of labeled configurations reachable from ``config`` (including itself)."""
    c = check_config(graph, config)
    return len(_bfs(graph, c, None, rotations, max_states))


# ---------------------------------------------------------------------------
# Group oracle over the unlabeled configuration graph
# ---------------------------------------------------------------------------


class ConfigurationGroup:
    """Unlabeled component of an occupied set ``X0`` and its pebble-permutation group.

    Points of ``X0`` are relabelled ``0..p-1`` in sorted order (``self.base_set``). A group
    element ``g`` means: the pebble starting on ``base_set[a]`` ends on ``base_set[g[a]]``.
    The group is exactly the set of such maps realised by move sequences that start and
    end with occupied set ``X0``.
    """

    def __init__(self, graph: Graph, occupied: Iterable[int], rotations: bool, max_nodes: int = 300_000):
        x0 = tuple(sorted(set(int(v) for v in occupied)))
        check_config(graph, x0, "occupied")
        self.graph = graph
        self.rotations = bool(rotations)
        self.base_set = x0
        p = len(x0)
        self.p = p
        group = PermGroup(p)
        adj = graph.adj
        cycles = _cycle_data(graph) if rotations else []

        # phi[mask][a] = vertex reached by the pebble that started on x0[a] along the tree path.
        phi: dict[int, tuple] = {_mask(x0): x0}
        done: set[int] = set()
        queue = deque([_mask(x0)])
        where = [-1] * graph.n  # scratch: vertex -> label, for the current target node

        def label_map(f: tuple) -> list:
            for a, v in enumerate(f):
                where[v] = a
            return where

        while queue:
            X = queue.popleft()
            fx = phi[X]
            if cycles and not group.is_symmetric():
                inv_x = label_map(fx)
                for _c, cm, nxt, _p in cycles:
                    if X & cm == cm:
                        group.add_generator(tuple(inv_x[nxt.get(v, v)] for v in fx))
            for a, u in enumerate(fx):
                for v in adj[u]:
                    if X >> v & 1:
                        continue
                    Y = X ^ (1 << u) ^ (1 << v)
                    if Y in done:
                        continue  # edge already handled from Y's side
                    fy = phi.get(Y)
                    if fy is None:
                        nf = list(fx)
                        nf[a] = v
                        phi[Y] = tuple(nf)
                        if len(phi) > max_nodes:
                            raise OracleLimitExceeded(f"unlabeled configuration graph exceeds max_nodes={max_nodes}")
                        queue.append(Y)
                    elif not group.is_symmetric():
                        # Non-tree edge: phi_Y^{-1} o slide o phi_X.
                        inv_y = label_map(fy)
                        g = [inv_y[w] for w in fx]
                        g[a] = inv_y[v]
                        group.add_generator(tuple(g))
            done.add(X)

        self._phi = phi
        self.group = group
        self.nodes = len(phi)

    def order(self) -> int:
        return self.group.order()

    def count_reachable(self) -> int:
        """Labeled configurations reachable from any configuration on ``X0``."""
        return self.nodes * self.group.order()

    def transport(self, target_set: Iterable[int]) -> Optional[dict]:
        """``{x: vertex}`` for each ``x`` in ``X0`` along the tree path to ``target_set``."""
        f = self._phi.get(_mask(set(int(v) for v in target_set)))
        if f is None:
            return None
        return dict(zip(self.base_set, f))

    def contains_set(self, target_set: Iterable[int]) -> bool:
        return _mask(set(int(v) for v in target_set)) in self._phi

    def required_permutation(self, start: Sequence[int], goal: Sequence[int]) -> Optional[tuple]:
        """Group element needed to go from ``start`` to ``goal`` (``None`` if the set is unreachable)."""
        s, g = check_instance(self.graph, start, goal)
        if tuple(sorted(s)) != self.base_set:
            raise ValueError("start does not occupy the base set of this ConfigurationGroup")
        f = self._phi.get(_mask(g))
        if f is None:
            return None
        label = {x: a for a, x in enumerate(self.base_set)}
        inv_f = {v: a for a, v in enumerate(f)}
        req = [0] * self.p
        for i in range(self.p):
            # pebble i: loop must take label(start[i]) to the label whose tree path ends at goal[i]
            req[label[s[i]]] = inv_f[g[i]]
        return tuple(req)

    def reachable(self, start: Sequence[int], goal: Sequence[int]) -> bool:
        req = self.required_permutation(start, goal)
        return req is not None and self.group.contains(req)


def group_reachable(
    graph: Graph, start: Sequence[int], goal: Sequence[int], rotations: bool, max_nodes: int = 300_000
) -> bool:
    s, g = check_instance(graph, start, goal)
    return ConfigurationGroup(graph, s, rotations, max_nodes).reachable(s, g)


def group_classes(graph: Graph, config: Sequence[int], rotations: bool, max_nodes: int = 300_000) -> list:
    """Partition of pebble labels: ``i ~ j`` iff the pebbles of ``config`` at ``i`` and ``j``
    can exchange positions with all other pebbles returning to their places."""
    c = check_config(graph, config)
    cg = ConfigurationGroup(graph, c, rotations, max_nodes)
    label = {x: a for a, x in enumerate(cg.base_set)}
    p = len(c)
    classes: list = []
    # Equivalence is transitive, so comparing with one member of each class suffices.
    for j in range(p):
        for cl in classes:
            if cg.group.contains(transposition(p, label[c[cl[0]]], label[c[j]])):
                cl.append(j)
                break
        else:
            classes.append([j])
    return classes


def count_reachable(graph: Graph, config: Sequence[int], rotations: bool, max_nodes: int = 300_000) -> int:
    """Number of labeled configurations reachable from ``config`` (including itself)."""
    c = check_config(graph, config)
    return ConfigurationGroup(graph, c, rotations, max_nodes).count_reachable()
