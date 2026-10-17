from __future__ import annotations

import random

import pytest

from pebble_motion.graph import Graph
from pebble_motion.structure import (
    CycleLimitExceeded,
    articulation_points,
    bfs_tree,
    biconnected_components,
    bridges,
    components,
    has_even_cycle,
    is_bipartite,
    is_cycle_graph,
    is_theta0,
    simple_cycles,
    spanning_forest,
    two_edge_connected_components,
)

nx = pytest.importorskip("networkx")


def to_graph(G) -> Graph:
    G = nx.convert_node_labels_to_integers(G)
    return Graph(G.number_of_nodes(), G.edges())


def to_nx(g: Graph):
    G = nx.Graph()
    G.add_nodes_from(range(g.n))
    G.add_edges_from(g.edges)
    return G


def random_graphs(count=240, seed=12345):
    rng = random.Random(seed)
    out = []
    for _ in range(count):
        n = rng.randint(1, 40)
        kind = rng.random()
        if kind < 0.4:
            # sparse: tree-like plus a few extra edges (many bridges / cut vertices)
            es = {(rng.randrange(v), v) for v in range(1, n) if rng.random() < 0.9}
            for _ in range(rng.randint(0, 4)):
                u, v = rng.sample(range(n), 2) if n > 1 else (0, 0)
                if u != v:
                    es.add((min(u, v), max(u, v)))
        else:
            p = rng.choice([0.03, 0.06, 0.1, 0.2])
            es = {(u, v) for u in range(n) for v in range(u + 1, n) if rng.random() < p}
        out.append(Graph(n, es))
    return out


ATLAS = [to_graph(G) for G in nx.graph_atlas_g()]
RANDOM = random_graphs()
ALL = ATLAS + RANDOM


def canon_cycle(c):
    c = list(c)
    i = c.index(min(c))
    c = c[i:] + c[:i]
    if c[1] > c[-1]:
        c = [c[0]] + c[1:][::-1]
    return tuple(c)


def nx_canon_groups(groups):
    return sorted(sorted(s) for s in groups)


def check_structure(g: Graph):
    G = to_nx(g)
    comp, groups = components(g)
    assert groups == nx_canon_groups(nx.connected_components(G))
    assert [comp[v] for v in range(g.n)] == [
        next(i for i, s in enumerate(groups) if v in s) for v in range(g.n)
    ]

    assert bridges(g) == sorted(tuple(sorted(e)) for e in nx.bridges(G))
    assert articulation_points(g) == sorted(nx.articulation_points(G))

    lab, tecc = two_edge_connected_components(g)
    assert tecc == nx_canon_groups(nx.k_edge_components(G, 2))
    for i, s in enumerate(tecc):
        assert all(lab[v] == i for v in s)
    assert [s[0] for s in tecc] == sorted(s[0] for s in tecc)

    blocks = biconnected_components(g)
    exp = sorted(
        sorted(tuple(sorted(e)) for e in es) for es in nx.biconnected_component_edges(G)
    )
    assert [b["edges"] for b in blocks] == exp
    for b in blocks:
        assert b["vertices"] == sorted({x for e in b["edges"] for x in e})

    assert is_bipartite(g) == nx.is_bipartite(G)


def test_atlas_structure():
    for g in ATLAS:
        check_structure(g)


def test_random_structure():
    for g in RANDOM:
        check_structure(g)


def test_atlas_cycles_and_predicates():
    for g in ATLAS:
        G = to_nx(g)
        cyc = simple_cycles(g)
        exp = sorted(canon_cycle(c) for c in nx.simple_cycles(G) if len(c) >= 3)
        assert cyc == exp
        assert all(c == canon_cycle(c) for c in cyc)
        assert has_even_cycle(g) == any(len(c) % 2 == 0 for c in cyc)
        is_cyc = g.n >= 3 and nx.is_connected(G) and all(d == 2 for _, d in G.degree())
        assert is_cycle_graph(g) == is_cyc


def test_random_cycles():
    checked = 0
    for g in RANDOM:
        G = to_nx(g)
        rank = g.m - g.n + nx.number_connected_components(G)
        if rank > 10:
            if nx.is_bipartite(G):  # every cycle of a bipartite graph is even
                assert has_even_cycle(g)
            continue
        cyc = simple_cycles(g)
        exp = sorted(canon_cycle(c) for c in nx.simple_cycles(G) if len(c) >= 3)
        assert cyc == exp
        assert has_even_cycle(g) == any(len(c) % 2 == 0 for c in cyc)
        checked += 1
    assert checked >= 100


def test_cycles_limit_and_vertices():
    k5 = to_graph(nx.complete_graph(5))
    assert len(simple_cycles(k5)) == 37
    assert len(simple_cycles(k5, limit=37)) == 37
    with pytest.raises(CycleLimitExceeded):
        simple_cycles(k5, limit=36)
    with pytest.raises(ValueError):
        simple_cycles(k5, limit=0)
    # induced subgraph keeps original labels
    g = Graph(6, [(0, 1), (1, 2), (2, 0), (2, 5), (5, 4), (4, 3), (3, 2)])
    assert simple_cycles(g) == [(0, 1, 2), (2, 3, 4, 5)]
    assert simple_cycles(g, vertices=[2, 3, 4, 5]) == [(2, 3, 4, 5)]
    assert simple_cycles(g, vertices=[0, 1, 3]) == []


def test_ladder_cycles_polynomial():
    # Ladder with many simple paths but only C(k, 2) cycles.
    k = 30
    G = nx.ladder_graph(k)
    g = to_graph(G)
    assert len(simple_cycles(g)) == k * (k - 1) // 2


def theta(a: int, b: int, c: int) -> Graph:
    """Two hubs 0 and 1 joined by internally disjoint paths of the given lengths."""
    es, nxt = [], 2
    for length in (a, b, c):
        prev = 0
        for _ in range(length - 1):
            es.append((prev, nxt))
            prev, nxt = nxt, nxt + 1
        es.append((prev, 1))
    return Graph(nxt, es)


def test_theta0():
    hexagon = [(i, (i + 1) % 6) for i in range(6)]
    t0 = Graph(7, hexagon + [(0, 6), (3, 6)])
    assert is_theta0(t0)
    assert is_theta0(theta(3, 2, 3))
    T0 = to_nx(t0)
    # Exactly the 7-vertex 8-edge atlas graph isomorphic to theta0 qualifies.
    hits = 0
    for G in nx.graph_atlas_g():
        g = to_graph(G)
        expected = G.number_of_nodes() == 7 and nx.is_isomorphic(G, T0)
        assert is_theta0(g) == expected
        hits += expected
    assert hits == 1
    # Other 7-vertex 8-edge graphs of minimum degree 2: thetas, dumbbells, figure eights.
    others = [
        theta(1, 2, 5),
        theta(1, 3, 4),
        theta(2, 2, 4),
        Graph(7, [(0, 1), (1, 2), (2, 0), (2, 3), (3, 4), (4, 5), (5, 6), (6, 4)]),
        Graph(7, [(0, 1), (1, 2), (2, 0), (2, 3), (3, 4), (4, 5), (5, 6), (6, 3)]),
        Graph(7, [(0, 1), (1, 2), (2, 0), (0, 3), (3, 4), (4, 5), (5, 6), (6, 0)]),
        Graph(7, [(0, 1), (1, 2), (2, 3), (3, 0), (0, 4), (4, 5), (5, 6), (6, 0)]),
    ]
    for g in others:
        assert g.n == 7 and g.m == 8
        assert not is_theta0(g)
    # Induced subgraph inside a larger graph.
    big = Graph(9, [(u + 2, v + 2) for u, v in t0.edges] + [(0, 1), (1, 2)])
    assert not is_theta0(big)
    assert is_theta0(big, vertices=range(2, 9))
    assert not is_theta0(big, vertices=range(1, 9))


def test_predicates_with_vertices():
    g = Graph(5, [(0, 1), (1, 2), (2, 0), (2, 3), (3, 4), (4, 1)])
    assert not is_bipartite(g)
    assert is_bipartite(g, vertices=[1, 2, 3, 4])
    assert is_cycle_graph(g, vertices=[1, 2, 3, 4])
    assert not is_cycle_graph(g)
    assert not is_cycle_graph(g, vertices=[0, 1])
    assert has_even_cycle(g)
    assert not has_even_cycle(g, vertices=[0, 1, 2])
    assert has_even_cycle(g, vertices=[1, 2, 3, 4])
    # Theta with all-odd cycles is impossible: theta(1, 2, 2) has a 4-cycle.
    assert has_even_cycle(theta(1, 2, 2))
    assert not has_even_cycle(Graph(5, [(0, 1), (1, 2), (2, 0), (2, 3), (3, 4)]))


def test_bfs_and_forest():
    g = Graph(7, [(0, 2), (0, 1), (1, 3), (2, 3), (4, 5)])
    parent, order = bfs_tree(g, 0)
    assert parent == [0, 0, 0, 1, -1, -1, -1]
    assert order == [0, 1, 2, 3]
    parent, order = bfs_tree(g, 3)
    assert parent == [1, 3, 3, 3, -1, -1, -1]
    assert order == [3, 1, 2, 0]
    parent, roots = spanning_forest(g)
    assert roots == [0, 4, 6]
    assert parent == [0, 0, 0, 1, 4, 4, 6]
    for g in ALL[::7]:
        parent, roots = spanning_forest(g)
        G = to_nx(g)
        assert roots == [min(c) for c in sorted(nx.connected_components(G), key=min)]
        for v in range(g.n):
            if parent[v] != v:
                assert g.has_edge(v, parent[v])
        for r in roots:
            p, order = bfs_tree(g, r)
            dist = nx.single_source_shortest_path_length(G, r)
            assert sorted(order) == sorted(dist)
            assert all(dist[v] == dist[p[v]] + 1 for v in order if v != r)
            assert [p[v] for v in order] == [parent[v] for v in order]


def test_long_path_no_recursion():
    n = 50000
    g = Graph(n, [(i, i + 1) for i in range(n - 1)] + [(0, n - 1)])
    assert bridges(g) == []
    assert articulation_points(g) == []
    assert len(biconnected_components(g)) == 1
    assert is_cycle_graph(g)
    assert has_even_cycle(g)
    p = Graph(n, [(i, i + 1) for i in range(n - 1)])
    assert len(bridges(p)) == n - 1
    assert articulation_points(p) == list(range(1, n - 1))
    lab, groups = two_edge_connected_components(p)
    assert len(groups) == n and lab == list(range(n))


def test_empty_graph():
    g = Graph(0)
    assert components(g) == ([], [])
    assert bridges(g) == [] and articulation_points(g) == []
    assert biconnected_components(g) == []
    assert two_edge_connected_components(g) == ([], [])
    assert is_bipartite(g) and not is_cycle_graph(g) and not is_theta0(g)
    assert not has_even_cycle(g) and simple_cycles(g) == []
    assert spanning_forest(g) == ([], [])
