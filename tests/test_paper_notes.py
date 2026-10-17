"""Keep the reproductions in docs/notes/ true (see docs/notes/README.md)."""

import importlib.util
import os

from pebble_motion import Graph, equivalence_classes, feasible
from pebble_motion.oracle import bfs_reachable, group_classes, group_reachable
from pebble_motion.reconfigure import reconfigure

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "docs", "notes", "reproduce.py")
if not os.path.exists(SCRIPT):  # e.g. tests run from an sdist
    pytest.skip("docs/notes/reproduce.py is not available", allow_module_level=True)
spec = importlib.util.spec_from_file_location("reproduce", SCRIPT)
reproduce = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reproduce)


def test_theorem3_merge_first_is_unreachable():
    edges = [(0, 1), (0, 2), (2, 3), (0, 4), (4, 5)]
    G, S, A = Graph(6, edges), (1, 0, 4, 5), {2, 3, 4, 5}
    lit = reproduce.reconfigure_merge_first(6, edges, 0, S, A)
    assert lit == (3, 2, 4, 5) and not bfs_reachable(G, S, lit, False)
    assert bfs_reachable(G, S, reconfigure(G, S, A), False)
    assert not feasible(G, S, lit) and not group_reachable(G, S, lit, False)


def test_lemma6_bipartite_counterexample():
    G = Graph(6, [(0, 1), (1, 2), (3, 4), (4, 5), (0, 3), (1, 4), (2, 5)])
    assert not group_reachable(G, (0, 1, 2, 3, 4), (1, 0, 2, 3, 4), False)
    assert not feasible(G, (0, 1, 2, 3, 4), (1, 0, 2, 3, 4))


def test_cycle_formula_counterexample():
    G = Graph(5, [(i, (i + 1) % 5) for i in range(5)])
    S, D = (0, 1, 3, 2), (1, 2, 0, 3)
    assert not any(all(S[i] == D[(i + k) % 4] for i in range(4)) for k in range(4))
    assert group_reachable(G, S, D, False) and feasible(G, S, D)


def test_lemma9_condition6_or_is_wrong():
    G = Graph(5, [(0, 1), (0, 2), (0, 3), (3, 4)])
    S = (0, 4, 2)
    adj = [list(a) for a in G.adj]
    occupant = [0, -1, 2, -1, 1]
    assert (0, 1) in reproduce.lemma9_pairs(adj, occupant, "or")
    assert (0, 1) not in reproduce.lemma9_pairs(adj, occupant, "and")
    assert group_classes(G, S, False) == equivalence_classes(G, S) == [[0, 2], [1]]


def test_adjacent_closure_misses_stepping_aside_but_mark_does_not():
    from pebble_motion.trees import mark_classes
    G = Graph(5, [(0, 1), (1, 2), (0, 3), (0, 4)])
    adj = [list(a) for a in G.adj]
    occupant = [0, -1, -1, 1, 2]
    assert reproduce.lemma9_pairs(adj, occupant, "and") == set()
    assert group_classes(G, (0, 3, 4), False) == equivalence_classes(G, (0, 3, 4)) == [[0], [1, 2]]
    assert mark_classes(adj, occupant) == [[0], [1, 2]]
