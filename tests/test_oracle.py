from __future__ import annotations

import random
from math import factorial

import pytest

from pebble_motion.graph import Graph
from pebble_motion.moves import Rotate, Slide, apply_move, apply_moves
from pebble_motion.oracle import (
    ConfigurationGroup,
    OracleLimitExceeded,
    _simple_cycles,
    bfs_count,
    bfs_plan,
    bfs_reachable,
    count_reachable,
    group_classes,
    group_reachable,
)


def cycle(n):
    return Graph(n, [(i, (i + 1) % n) for i in range(n)])


def path(n):
    return Graph(n, [(i, i + 1) for i in range(n - 1)])


def grid(r, c):
    es = []
    for i in range(r):
        for j in range(c):
            v = i * c + j
            if j + 1 < c:
                es.append((v, v + 1))
            if i + 1 < r:
                es.append((v, v + c))
    return Graph(r * c, es)


def complete(n):
    return Graph(n, [(i, j) for i in range(n) for j in range(i + 1, n)])


THETA0 = Graph(7, [(i, (i + 1) % 6) for i in range(6)] + [(0, 6), (3, 6)])
K23 = Graph(5, [(a, b) for a in (0, 1) for b in (2, 3, 4)])
WHEEL5 = Graph(6, [(i, (i + 1) % 5) for i in range(5)] + [(5, i) for i in range(5)])
BOWTIE = Graph(5, [(0, 1), (1, 2), (0, 2), (2, 3), (3, 4), (2, 4)])
STAR3 = Graph(4, [(0, 1), (0, 2), (0, 3)])


def order(graph, p, rotations):
    return ConfigurationGroup(graph, range(p), rotations).order()


# --- simple cycles ---------------------------------------------------------------


def test_simple_cycles_counts():
    assert _simple_cycles(cycle(5)) == [(0, 1, 2, 3, 4)]
    assert len(_simple_cycles(complete(4))) == 7
    # K5: C(5,3)*1 + C(5,4)*3 + 12 = 37
    assert len(_simple_cycles(complete(5))) == 37
    assert _simple_cycles(path(5)) == []
    assert len(_simple_cycles(THETA0)) == 3
    for c in _simple_cycles(grid(3, 3)):
        assert c[0] == min(c) and c[1] < c[-1]


def test_simple_cycles_against_networkx():
    nx = pytest.importorskip("networkx")
    rng = random.Random(5)
    for _ in range(30):
        g = _random_connected_graph(rng, rng.randint(3, 7), rng.randint(0, 5))
        ours = {frozenset(_edges_of(c)) for c in _simple_cycles(g)}
        assert len(ours) == len(_simple_cycles(g))
        G = nx.Graph(list(g.edges))
        G.add_nodes_from(range(g.n))
        ref = {frozenset(_edges_of(tuple(c))) for c in nx.simple_cycles(G) if len(c) >= 3}
        assert ours == ref


def _edges_of(c):
    return [tuple(sorted((a, b))) for a, b in zip(c, c[1:] + c[:1])]


# --- known group orders ----------------------------------------------------------


@pytest.mark.parametrize("n", [3, 4, 5, 6, 7])
def test_cycle_one_hole(n):
    assert order(cycle(n), n - 1, False) == n - 1


def test_grid_2x3():
    assert order(grid(2, 3), 5, False) == 60


def test_grid_3x3_eight_puzzle():
    assert order(grid(3, 3), 8, False) == factorial(8) // 2


def test_bipartite_two_connected():
    assert order(K23, 4, False) == factorial(4) // 2


def test_theta0():
    assert order(THETA0, 6, False) == 120


@pytest.mark.parametrize("graph", [WHEEL5, Graph(4, [(0, 1), (1, 2), (2, 3), (3, 0), (0, 2)])])
def test_non_bipartite_two_connected(graph):
    assert order(graph, graph.n - 1, False) == factorial(graph.n - 1)


def test_rotations_full():
    assert order(cycle(3), 3, True) == 3
    assert order(complete(4), 4, True) == 24
    assert order(BOWTIE, 5, True) == 60
    assert order(cycle(6), 6, True) == 6
    # without rotations nothing moves on a full graph
    assert order(complete(4), 4, False) == 1


def test_trees():
    assert group_classes(STAR3, (1, 2), False) == [[0, 1]]
    assert group_classes(STAR3, (1, 2, 3), False) == [[0], [1], [2]]
    for p in range(1, 6):
        assert group_classes(path(7), tuple(range(p)), False) == [[i] for i in range(p)]
    # two junctions far apart on a tree: pebbles still exchangeable with enough room
    tree = Graph(8, [(0, 1), (1, 2), (2, 3), (1, 4), (2, 5), (3, 6), (3, 7)])
    assert group_classes(tree, (0, 4), False) == [[0, 1]]


def test_classes_mixed():
    # triangle with a pendant path: pebbles on the triangle side are interchangeable
    g = Graph(6, [(0, 1), (1, 2), (0, 2), (2, 3), (3, 4), (4, 5)])
    assert group_classes(g, (0, 1), False) == [[0, 1]]
    # bowtie full without rotations: frozen
    assert group_classes(BOWTIE, tuple(range(5)), False) == [[i] for i in range(5)]
    # with rotations the group is A_5: transitive, yet it contains no transposition
    assert group_classes(BOWTIE, tuple(range(5)), True) == [[i] for i in range(5)]
    assert group_classes(complete(4), tuple(range(4)), True) == [[0, 1, 2, 3]]


# --- degenerate inputs ------------------------------------------------------------


def test_degenerate():
    g = Graph(4, [])
    cg = ConfigurationGroup(g, (0, 2), True)
    assert cg.nodes == 1 and cg.order() == 1
    assert group_reachable(g, (0, 2), (0, 2), True)
    assert not group_reachable(g, (0, 2), (2, 0), True)
    assert not group_reachable(g, (0, 2), (1, 2), False)
    assert count_reachable(g, (), False) == 1
    assert group_reachable(g, (), (), True) and bfs_reachable(g, (), (), True)
    assert count_reachable(Graph(0), (), True) == 1
    # disconnected: only the component of the occupied set counts
    two = Graph(6, [(0, 1), (1, 2), (3, 4), (4, 5)])
    assert count_reachable(two, (0, 3), False) == bfs_count(two, (0, 3), False) == 9
    assert not group_reachable(two, (0,), (3,), False)
    assert ConfigurationGroup(two, (0,), False).transport({4}) is None
    assert ConfigurationGroup(two, (0,), False).transport({2}) == {0: 2}
    # p = n with and without rotations
    assert count_reachable(cycle(4), range(4), False) == 1
    assert count_reachable(cycle(4), range(4), True) == 4


def test_limits():
    with pytest.raises(OracleLimitExceeded):
        ConfigurationGroup(grid(3, 3), range(4), False, max_nodes=50)
    with pytest.raises(OracleLimitExceeded):
        bfs_count(grid(3, 3), range(4), False, max_states=100)


# --- plans ---------------------------------------------------------------------------


def test_bfs_plan_shortest_and_valid():
    g = path(4)
    plan = bfs_plan(g, (0,), (3,), False)
    assert plan == [Slide(0, 0, 1), Slide(0, 1, 2), Slide(0, 2, 3)]
    assert bfs_plan(g, (0, 1), (1, 0), False) is None
    assert bfs_plan(g, (0, 1), (0, 1), False) == []
    tri = cycle(3)
    plan = bfs_plan(tri, (0, 1, 2), (2, 0, 1), True)
    assert len(plan) == 1 and isinstance(plan[0], Rotate)
    assert apply_moves(tri, (0, 1, 2), plan, rotations=True) == (2, 0, 1)
    assert bfs_plan(tri, (0, 1, 2), (2, 0, 1), False) is None
    g = grid(2, 3)
    start = (0, 1, 2, 3, 4)
    goal = (1, 0, 2, 4, 3)
    assert group_reachable(g, start, goal, False)
    plan = bfs_plan(g, start, goal, False)
    assert apply_moves(g, start, plan, rotations=False) == goal


# --- random cross-check -------------------------------------------------------------


def _random_connected_graph(rng, n, extra):
    es = set()
    for v in range(1, n):
        u = rng.randrange(v)
        es.add((u, v))
    non = [(u, v) for u in range(n) for v in range(u + 1, n) if (u, v) not in es]
    rng.shuffle(non)
    es.update(non[:extra])
    perm = list(range(n))
    rng.shuffle(perm)
    return Graph(n, [(perm[u], perm[v]) for u, v in es])


def _random_walk(rng, graph, config, rotations, steps):
    cycles = _simple_cycles(graph) if rotations else []
    c = tuple(config)
    for _ in range(steps):
        moves = [Slide(i, u, v) for i, u in enumerate(c) for v in graph.adj[u] if v not in c]
        moves += [Rotate(cy) for cy in cycles if all(v in c for v in cy)]
        moves += [Rotate(cy[::-1]) for cy in cycles if all(v in c for v in cy)]
        if not moves:
            break
        c = apply_move(graph, c, rng.choice(moves), rotations)
    return c


def test_bfs_agrees_with_group_oracle():
    rng = random.Random(20240601)
    stats = {True: 0, False: 0}
    for k in range(1000):
        rotations = bool(k % 2)
        n = rng.randint(1, 7)
        g = _random_connected_graph(rng, n, rng.randint(0, 4))
        p = rng.randint(0, n) if rng.random() < 0.3 else max(0, n - rng.randint(0, 2))
        start = tuple(rng.sample(range(n), p))
        if rng.random() < 0.5:
            goal = tuple(rng.sample(range(n), p))
        else:
            goal = _random_walk(rng, g, start, rotations, rng.randint(0, 30))
            if rng.random() < 0.5 and p >= 2:
                goal = (goal[1], goal[0]) + goal[2:]
        expected = bfs_reachable(g, start, goal, rotations)
        assert group_reachable(g, start, goal, rotations) == expected, (g.edges, start, goal, rotations)
        stats[expected] += 1
        assert count_reachable(g, start, rotations) == bfs_count(g, start, rotations)
        if k % 6 == 0:
            plan = bfs_plan(g, start, goal, rotations)
            assert (plan is not None) == expected
            if plan is not None:
                assert apply_moves(g, start, plan, rotations) == goal
    assert stats[True] >= 150 and stats[False] >= 150, stats


def test_classes_agree_with_bfs():
    rng = random.Random(77)
    for k in range(80):
        rotations = bool(k % 2)
        n = rng.randint(2, 7)
        g = _random_connected_graph(rng, n, rng.randint(0, 2))
        p = rng.randint(2, n)
        start = tuple(rng.sample(range(n), p))
        classes = group_classes(g, start, rotations)
        assert sorted(i for cl in classes for i in cl) == list(range(p))
        for cl in classes:
            assert cl == sorted(cl)
        assert [cl[0] for cl in classes] == sorted(cl[0] for cl in classes)
        cls_of = {i: ci for ci, cl in enumerate(classes) for i in cl}
        for i in range(p):
            for j in range(i + 1, p):
                swapped = list(start)
                swapped[i], swapped[j] = swapped[j], swapped[i]
                assert bfs_reachable(g, start, tuple(swapped), rotations) == (cls_of[i] == cls_of[j])
