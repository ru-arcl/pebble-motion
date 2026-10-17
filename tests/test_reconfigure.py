from __future__ import annotations

import random
from collections import deque

import pytest

from pebble_motion.graph import Graph
from pebble_motion.moves import Slide, apply_moves
from pebble_motion.reconfigure import realize, reconfigure, spanning_forest_parents


def random_tree(rng: random.Random, n: int) -> Graph:
    perm = list(range(n))
    rng.shuffle(perm)
    edges = [(perm[i], perm[rng.randrange(i)]) for i in range(1, n)]
    return Graph(n, edges)


def random_connected(rng: random.Random, n: int) -> Graph:
    edges = {tuple(sorted(e)) for e in random_tree(rng, n).edges}
    for _ in range(rng.randrange(n + 1)):
        u, v = rng.sample(range(n), 2) if n > 1 else (0, 0)
        if u != v:
            edges.add((min(u, v), max(u, v)))
    return Graph(n, sorted(edges))


def random_instance(rng: random.Random, n: int):
    p = rng.randint(0, n)
    S = tuple(rng.sample(range(n), p))
    A = rng.sample(range(n), p)
    return S, A


def tree_of(g: Graph) -> Graph:
    par = spanning_forest_parents(g)
    return Graph(g.n, [(v, par[v]) for v in range(g.n) if par[v] != v])


def reachable(tree: Graph, S) -> set:
    """Independent labeled BFS over slide moves on ``tree``."""
    seen = {tuple(S)}
    q = deque(seen)
    while q:
        c = q.popleft()
        occ = set(c)
        for i, u in enumerate(c):
            for w in tree.adj[u]:
                if w not in occ:
                    d = c[:i] + (w,) + c[i + 1:]
                    if d not in seen:
                        seen.add(d)
                        q.append(d)
    return seen


def check(g: Graph, S, A):
    S2 = reconfigure(g, S, A)
    assert len(S2) == len(S)
    assert set(S2) == set(A)
    moves = realize(g, S, S2)
    tree = tree_of(g)
    for mv in moves:
        assert isinstance(mv, Slide) and tree.has_edge(mv.src, mv.dst)
    assert apply_moves(g, S, moves, rotations=False) == S2
    return S2


def test_spanning_forest_parents():
    g = Graph(7, [(0, 3), (0, 2), (2, 3), (3, 1), (5, 6)])
    assert spanning_forest_parents(g) == [0, 3, 0, 0, 4, 5, 5]
    t = tree_of(random_connected(random.Random(1), 25))
    assert t.m == 24


@pytest.mark.parametrize("maker", [random_tree, random_connected])
def test_random_connected(maker):
    rng = random.Random(12345 if maker is random_tree else 54321)
    for _ in range(300):
        g = maker(rng, rng.randint(1, 30))
        S, A = random_instance(rng, g.n)
        check(g, S, A)


def test_identity_when_targets_equal_start():
    rng = random.Random(7)
    for _ in range(200):
        g = random_connected(rng, rng.randint(1, 30))
        S, _ = random_instance(rng, g.n)
        assert check(g, S, list(S)) == S


def test_disconnected_and_mismatch():
    rng = random.Random(99)
    for _ in range(200):
        g1 = random_connected(rng, rng.randint(1, 12))
        g2 = random_tree(rng, rng.randint(1, 12))
        g = Graph(g1.n + g2.n, list(g1.edges) + [(u + g1.n, v + g1.n) for u, v in g2.edges])
        S1, A1 = random_instance(rng, g1.n)
        S2_, A2 = random_instance(rng, g2.n)
        S = S1 + tuple(v + g1.n for v in S2_)
        A = A1 + [v + g1.n for v in A2]
        check(g, S, A)
        # Move one target across components (keeping |A| == |S|) -> mismatch.
        free2 = [v + g1.n for v in range(g2.n) if v + g1.n not in A]
        if A1 and free2:
            bad = A[1:] + [free2[0]] if A[0] < g1.n else None
            if bad is not None:
                with pytest.raises(ValueError):
                    reconfigure(g, S, bad)


def test_bad_input():
    g = Graph(3, [(0, 1), (1, 2)])
    with pytest.raises(ValueError):
        reconfigure(g, (0,), [1, 2])
    with pytest.raises(ValueError):
        reconfigure(g, (0, 1), [2, 2])
    with pytest.raises(ValueError):
        reconfigure(g, (0,), [3])
    with pytest.raises(ValueError):
        reconfigure(Graph(2), (0,), [1])


def test_tiny_trees_reachable_by_bfs():
    rng = random.Random(2024)
    for _ in range(250):
        g = random_tree(rng, rng.randint(1, 7))
        S, A = random_instance(rng, g.n)
        S2 = check(g, S, A)
        assert S2 in reachable(g, S)


def test_tiny_graphs_reachable_along_spanning_tree():
    rng = random.Random(4242)
    for _ in range(100):
        g = random_connected(rng, rng.randint(1, 7))
        S, A = random_instance(rng, g.n)
        assert check(g, S, A) in reachable(tree_of(g), S)


# Regression: v=0, j1=1, i1=2, i2=3, w=4, x=5 with edges j1-v, v-i1, i1-i2, v-w, w-x.
REG = Graph(6, [(1, 0), (0, 2), (2, 3), (0, 4), (4, 5)])
REG_S = (1, 0, 4, 5)  # pebble0: j1, pebble1: v, pebble2: w, pebble3: x
REG_A = [2, 3, 4, 5]


def test_regression_own_pebble_goes_deeper():
    S2 = check(REG, REG_S, REG_A)
    assert S2 == (2, 3, 4, 5)  # pebble1 ends on i2, deeper than pebble0 on i1
    assert S2 in reachable(REG, REG_S)


def test_regression_alternative_order_unreachable():
    # "Children surpluses fill children deficits first, then v's own pebble":
    # child j1 surplus [p0] meets child i1 deficit [i2, i1] -> p0 -> i2, then p1 -> i1.
    alternative = (3, 2, 4, 5)
    assert set(alternative) == set(REG_A)
    assert alternative not in reachable(REG, REG_S)
