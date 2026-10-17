"""Cases found missing by the adversarial review: disconnected graphs, theta-0 inside larger
graphs, explanations, Python/fixture drift, linear scaling at hubs, input validation."""

import cProfile
import json
import os
import pstats
import random
import sys

import pytest

from pebble_motion import Graph, Rotate, Slide, apply_moves, equivalence_classes, feasible
from pebble_motion.oracle import ConfigurationGroup, group_classes, group_reachable
from pebble_motion.plan import plan

HERE = os.path.dirname(os.path.abspath(__file__))
THETA = [(k, (k + 1) % 6) for k in range(6)] + [(0, 6), (3, 6)]


# --- disconnected graphs -----------------------------------------------------------------

def test_infeasible_second_component_is_reported_with_global_ids():
    G = Graph(7, [(0, 1), (1, 2), (3, 4), (4, 5), (5, 6)])
    S, D = [0, 4, 5], [0, 5, 4]
    v = feasible(G, S, D)
    assert not v and not group_reachable(G, S, D, False)
    assert v.witness == {"pebble": 1, "occupant": 2, "component": [3, 4, 5, 6]}
    assert "pebble 1 is not equivalent to pebble 2" in v.reason


def test_block_reason_uses_global_vertices():
    G = Graph(9, [(0, 1), (1, 2), (3, 4), (4, 5), (5, 6), (6, 7), (7, 8), (8, 3), (3, 6)])
    v = feasible(G, [0, 4, 5, 6, 7, 8], [0, 5, 4, 6, 7, 8])
    assert not v and v.witness["block"] == [3, 4, 5, 6, 7, 8]
    assert "[3, 4, 5, 6, 7, 8]" in v.reason


def test_classes_partition_all_pebbles_when_a_pebble_changes_component():
    G = Graph(6, [(0, 1), (1, 2), (2, 0), (3, 4), (4, 5)])
    S = [0, 1, 3]
    v = feasible(G, S, [0, 1, 5][::-1])
    assert not v
    assert sorted(q for c in v.classes for q in c) == [0, 1, 2]
    assert v.classes == equivalence_classes(G, S) == group_classes(G, S, False)


@pytest.mark.parametrize("rotations", [False, True])
def test_disjoint_unions_against_oracle(rotations):
    nx = pytest.importorskip("networkx")
    small = [g for g in nx.graph_atlas_g()[1:60] if nx.is_connected(g)]
    rng = random.Random(3 + rotations)
    for _ in range(300):
        a, b = rng.choice(small), rng.choice(small)
        U = nx.disjoint_union(a, b)
        G = Graph(U.number_of_nodes(), list(U.edges()))
        p = rng.randint(0, G.n)
        S = rng.sample(range(G.n), p)
        D = rng.sample(S, p) if rng.random() < 0.7 else rng.sample(range(G.n), p)
        cg = ConfigurationGroup(G, S, rotations)
        v = feasible(G, S, D, rotations)
        assert v.feasible == cg.reachable(S, D), (G.edges, S, D)
        assert v.classes == group_classes(G, S, rotations), (G.edges, S)


# --- theta-0 ------------------------------------------------------------------------------

@pytest.mark.parametrize("rotations", [False, True])
def test_theta0_every_hole_position(rotations):
    G = Graph(7, THETA)
    rng = random.Random(7)
    seen = set()
    for hole in range(7):
        S = [v for v in range(7) if v != hole]
        cg = ConfigurationGroup(G, S, rotations)
        for _ in range(60):
            D = rng.sample(S, 6)
            ok = feasible(G, S, D, rotations).feasible
            assert ok == cg.reachable(S, D)
            seen.add(ok)
    assert seen == {True, False} or rotations


@pytest.mark.parametrize("rotations", [False, True])
def test_theta0_inside_larger_graphs(rotations):
    graphs = [
        THETA + [(6, 7), (7, 8), (2, 9)],                                  # tails
        THETA + [(1, 7), (7, 8), (8, 1)],                                  # a triangle on a cut vertex
        THETA + [(4, 7), (7, 8), (8, 9), (9, 10), (10, 7)],                 # corridor to a 4-cycle
        THETA + [(6, 7), (7, 8), (8, 9), (9, 10), (10, 11), (11, 6), (6, 12), (9, 12)],  # two thetas
    ]
    rng = random.Random(11)
    for edges in graphs:
        G = Graph.from_edges(edges)
        for k in (1, 2):
            for _ in range(40):
                S = rng.sample(range(G.n), G.n - k)
                cg = ConfigurationGroup(G, S, rotations)
                for _ in range(3):
                    D = rng.sample(S, len(S))
                    assert feasible(G, S, D, rotations).feasible == cg.reachable(S, D), (edges, S, D)


def test_one_hole_reason_when_a_pebble_must_leave_its_block():
    G = Graph(7, [(0, 1), (1, 2), (3, 4), (4, 5), (0, 3), (1, 4), (2, 5), (2, 6)])
    v = feasible(G, [1, 2, 3, 4, 5, 6], [6, 2, 3, 4, 5, 1])
    assert not v and v.witness["kind"] == "leaves" and "moves a pebble out of the block" in v.reason


# --- Python output == committed fixtures ----------------------------------------------------

def test_parity_fixture_matches_python():
    sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
    from make_parity_fixtures import record
    with open(os.path.join(HERE, "fixtures", "parity.json")) as f:
        recs = json.load(f)["records"]
    for r in recs:
        G = Graph.from_dict(r["graph"])
        assert record(G, r["start"], r["goal"], r["rotations"]) == r


def test_parity_fixture_covers_every_case_and_outcome():
    with open(os.path.join(HERE, "fixtures", "parity.json")) as f:
        recs = json.load(f)["records"]
    seen = {(r["rotations"], r["verdict"]["case"], r["verdict"]["feasible"]) for r in recs}
    for rot, cases in ((False, ["tree", "cycle", "full", "one-hole", "contraction", "components"]),
                       (True, ["tree", "cycle", "full", "one-hole", "skeleton", "components"])):
        for case in cases:
            assert (rot, case, True) in seen and (rot, case, False) in seen, (rot, case)


def test_demo_data_verdicts_match_python():
    from pebble_motion.examples import EXAMPLES
    with open(os.path.join(HERE, "..", "docs", "data", "examples.js")) as f:
        text = f.read()
    data = json.loads(text[text.index("=") + 1:].rstrip().rstrip(";"))
    for d in data["examples"]:
        ex = EXAMPLES[d["name"]]
        assert d["start"] == list(ex.start) and d["goal"] == list(ex.goal)
        for key, rot in (("pmg", False), ("pmr", True)):
            want = json.loads(json.dumps(feasible(ex.graph, ex.start, ex.goal, rot).to_json()))
            assert d["modes"][key]["verdict"] == want


# --- linear time at high-degree junctions --------------------------------------------------

def _calls_per_vertex(G, S, D, rotations):
    pr = cProfile.Profile()
    pr.enable()
    feasible(G, S, D, rotations)
    pr.disable()
    return pstats.Stats(pr).total_calls / G.n


def _hub_of_forks(k):
    edges = []
    for i in range(k):
        f = 1 + 3 * i
        edges += [(0, f), (f, f + 1), (f, f + 2)]
    return Graph(1 + 3 * k, edges)


def _hub_of_rooms(k):
    edges = []
    for i in range(k):
        a = 1 + 3 * i
        edges += [(0, a), (a, a + 1), (a + 1, a + 2), (a + 2, a)]
    return Graph(1 + 3 * k, edges)


@pytest.mark.parametrize("make,rotations,holes", [(_hub_of_forks, False, 3), (_hub_of_rooms, True, 3),
                                                  (_hub_of_rooms, False, 3)])
def test_work_per_vertex_is_bounded_at_hubs(make, rotations, holes):
    per = []
    for k in (300, 2400):
        G = make(k)
        rng = random.Random(k)
        S = rng.sample(range(G.n), G.n - holes)
        D = list(S)
        rng.shuffle(D)
        per.append(_calls_per_vertex(G, S, D, rotations))
    assert per[1] < 1.3 * per[0], per


# --- input validation and the planner ------------------------------------------------------

def test_input_validation_is_strict():
    G = Graph(3, [(0, 1), (1, 2)])
    with pytest.raises((TypeError, ValueError)):
        feasible(G, [0.9], [1])
    with pytest.raises(TypeError):
        Graph(3, [(0, 1.7)])
    with pytest.raises(ValueError):
        apply_moves(G, [0, 0], [])
    tri = Graph(3, [(0, 1), (1, 2), (2, 0)])
    with pytest.raises(ValueError):
        apply_moves(tri, (0, 1, 2), [Rotate((0, 1, 2))])          # slides only by default
    assert apply_moves(tri, (0, 1, 2), [Rotate((0, 1, 2))], rotations=True) == (1, 2, 0)
    assert apply_moves(G, [0], [Slide(0, 0, 1)]) == (1,)


def test_plan_gives_up_quietly_when_there_are_too_many_cycles():
    K = Graph(6, [(a, b) for a in range(6) for b in range(a + 1, 6)])
    assert plan(K, [0, 1, 2, 3, 4], [1, 0, 2, 3, 4], rotations=True, max_cycles=10) is None
