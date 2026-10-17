"""The linear-time tests against the exact oracle."""

import itertools
import random

import pytest

from pebble_motion import Graph, equivalence_classes, feasible
from pebble_motion.oracle import ConfigurationGroup, group_classes, group_reachable
from pebble_motion.verdict import Verdict


def _connected_graphs_up_to(nmax):
    nx = pytest.importorskip("networkx")
    for g in nx.graph_atlas_g()[1:]:
        if g.number_of_nodes() <= nmax and nx.is_connected(g):
            yield Graph(g.number_of_nodes(), list(g.edges()))


@pytest.mark.parametrize("rotations", [False, True])
def test_exhaustive_small_graphs(rotations):
    """Every connected graph on <= 6 vertices and every occupied set: classes and
    verdicts (three goals each) agree with the oracle."""
    rng = random.Random(6)
    count = 0
    for G in _connected_graphs_up_to(6):
        for p in range(G.n + 1):
            for occ in itertools.combinations(range(G.n), p):
                S = list(occ)
                rng.shuffle(S)
                assert equivalence_classes(G, S, rotations) == group_classes(G, S, rotations), (G.edges, S)
                cg = ConfigurationGroup(G, S, rotations)
                for _ in range(3):
                    D = rng.sample(S, p) if rng.random() < 0.7 else rng.sample(range(G.n), p)
                    assert feasible(G, S, D, rotations).feasible == cg.reachable(S, D), (G.edges, S, D)
                count += 1
    assert count > 5000


def _blob(rng, start):
    L = rng.randint(3, 6)
    vs = list(range(start, start + L))
    es = [(vs[i], vs[(i + 1) % L]) for i in range(L)]
    r = rng.random()
    if r < 0.3 and L >= 4:
        a, b = rng.sample(range(L), 2)
        if (a - b) % L not in (1, L - 1):
            es.append((vs[a], vs[b]))
    elif r < 0.5:
        ws = list(range(start + L, start + L + rng.randint(2, 3)))
        cyc = [vs[0]] + ws
        es += [(cyc[i], cyc[(i + 1) % len(cyc)]) for i in range(len(cyc))]
        vs += ws
    return vs, es


def _structured_graph(rng, nmax):
    """Random 2-edge-connected rooms joined by random trees (connected)."""
    while True:
        vs, es, nxt = [], [], 0
        for _ in range(rng.choice([0, 1, 1, 2, 2, 3])):
            bv, be = _blob(rng, nxt)
            nxt += len(bv)
            vs += bv
            es += be
        for _ in range(rng.randint(0 if vs else 2, 6)):
            if vs:
                es.append((rng.choice(vs), nxt))
            vs.append(nxt)
            nxt += 1
        n = nxt
        if not 2 <= n <= nmax:
            continue
        comp = list(range(n))

        def find(x):
            while comp[x] != x:
                x = comp[x]
            return x
        for a, b in es:
            comp[find(a)] = find(b)
        roots = sorted({find(v) for v in range(n)})
        for r1, r2 in zip(roots, roots[1:]):
            a = rng.choice([v for v in range(n) if find(v) == find(r1)])
            b = rng.choice([v for v in range(n) if find(v) == find(r2)])
            es.append((a, b))
            comp[find(a)] = find(b)
        es = sorted({(min(a, b), max(a, b)) for a, b in es})
        perm = list(range(n))
        rng.shuffle(perm)
        return Graph(n, [(perm[a], perm[b]) for a, b in es])


@pytest.mark.parametrize("rotations", [False, True])
def test_random_structured_graphs(rotations):
    rng = random.Random(11 + rotations)
    cases = {}
    for _ in range(2500):
        G = _structured_graph(rng, 14)
        p = rng.randint(1, G.n)
        S = rng.sample(range(G.n), p)
        mode = rng.random()
        if mode < 0.5:
            D = rng.sample(S, p)
        elif mode < 0.8:
            D = rng.sample(range(G.n), p)
        else:
            D = list(S)
            if p >= 2:
                i, j = rng.sample(range(p), 2)
                D[i], D[j] = D[j], D[i]
        v = feasible(G, S, D, rotations)
        assert v.feasible == group_reachable(G, S, D, rotations), (G.edges, S, D, v.case)
        cases[(v.case, v.feasible)] = cases.get((v.case, v.feasible), 0) + 1
    # every case occurs, with both outcomes where both are possible
    needed = ({"tree", "cycle", "full", "one-hole", "contraction"} if not rotations
              else {"tree", "cycle", "full", "one-hole", "skeleton"})
    for case in needed:
        assert cases.get((case, True)) and cases.get((case, False)), (case, cases)


def test_disconnected_graph():
    G = Graph(7, [(0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3), (5, 6)])
    S = [0, 1, 3, 4]
    assert feasible(G, S, [1, 0, 4, 3]).feasible == group_reachable(G, S, [1, 0, 4, 3], False)
    v = feasible(G, S, [3, 1, 0, 4])
    assert not v and v.witness["pebble"] == 0
    v = feasible(G, S, [1, 0, 3, 4])
    assert v.case == "components" and len(v.parts) == 2
    assert v.classes == equivalence_classes(G, S)


def test_verdict_json_and_errors():
    G = Graph(4, [(0, 1), (1, 2), (2, 3)])
    v = feasible(G, [0, 3], [3, 0])
    assert isinstance(v, Verdict) and not v and v.to_json()["case"] == "tree"
    with pytest.raises(ValueError):
        feasible(G, [0, 0], [1, 2])
    with pytest.raises(ValueError):
        feasible(G, [0], [1, 2])
    with pytest.raises(ValueError):
        feasible(G, [5], [1])
