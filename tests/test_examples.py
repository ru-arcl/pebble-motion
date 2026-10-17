"""The constructed examples: verdicts, oracle agreement, and plans."""

import pytest

from pebble_motion import apply_moves, feasible
from pebble_motion.examples import EXAMPLES
from pebble_motion.oracle import group_reachable
from pebble_motion.plan import plan

EXPECTED = {
    #           PMG                        PMR
    "fifteen": (("one-hole", False), ("one-hole", True)),
    "theta": (("one-hole", False), ("one-hole", True)),
    "ring": (("contraction", True), ("sparse", True)),
    "tree": (("tree", True), ("tree", True)),
    "rooms": (("contraction", False), ("skeleton", True)),
    "bracelet": (("full", False), ("full", True)),
    "molecule": (("one-hole", False), ("one-hole", True)),
    "sparse": (("sparse", True), ("sparse", True)),
}


def test_every_example_is_listed():
    assert set(EXAMPLES) == set(EXPECTED)
    assert 5 <= len(EXAMPLES) <= 10
    assert all(e.graph.n <= 40 and len(e.pos) == e.graph.n for e in EXAMPLES.values())


@pytest.mark.parametrize("name", sorted(EXPECTED))
@pytest.mark.parametrize("rotations", [False, True])
def test_verdict_and_oracle(name, rotations):
    ex = EXAMPLES[name]
    v = feasible(ex.graph, ex.start, ex.goal, rotations)
    assert (v.case, v.feasible) == EXPECTED[name][rotations]
    assert group_reachable(ex.graph, ex.start, ex.goal, rotations) == v.feasible


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_plans_for_feasible_examples(name):
    ex = EXAMPLES[name]
    for rotations in (False, True):
        if not feasible(ex.graph, ex.start, ex.goal, rotations):
            assert plan(ex.graph, ex.start, ex.goal, rotations) is None
            continue
        moves = plan(ex.graph, ex.start, ex.goal, rotations, weight=4.0 if name == "rooms" else 1.5,
                     max_expansions=400_000)
        assert moves is not None
        assert apply_moves(ex.graph, ex.start, moves, rotations) == tuple(ex.goal)
