from __future__ import annotations

import random
from math import factorial

import pytest

from pebble_motion.perm import (
    PermGroup,
    compose,
    cycles_of,
    from_cycles,
    identity,
    inverse,
    parity,
    sign,
    transposition,
)


def test_basic_operations():
    p = (1, 2, 0, 3)
    q = (0, 1, 3, 2)
    assert compose(p, q) == tuple(p[q[x]] for x in range(4))
    assert compose(p, inverse(p)) == identity(4) == compose(inverse(p), p)
    assert from_cycles(4, [(0, 1, 2)]) == p
    # from_cycles applies right to left: (0 1) o (1 2)
    assert from_cycles(3, [(0, 1), (1, 2)]) == compose(transposition(3, 0, 1), transposition(3, 1, 2))
    assert cycles_of(from_cycles(6, [(4, 2, 5), (1, 3)])) == [(1, 3), (2, 5, 4)]
    assert sign(p) == 1 and parity(p) == 0
    assert sign(q) == -1 and parity(q) == 1
    assert sign(identity(0)) == 1
    with pytest.raises(ValueError):
        from_cycles(3, [(0, 0)])


def test_degenerate_groups():
    for m in range(4):
        g = PermGroup(m)
        assert g.order() == 1
        assert g.contains(identity(m))
    assert not PermGroup(3).add_generator(identity(3))
    with pytest.raises(ValueError):
        PermGroup(3).add_generator((0, 0, 1))


def _cyc(m):
    return [tuple((x + 1) % m for x in range(m))]


def _sym(m):
    return [transposition(m, 0, 1), tuple((x + 1) % m for x in range(m))]


def _alt(m):
    return [from_cycles(m, [(0, 1, k)]) for k in range(2, m)]


def _dihedral(m):
    return [tuple((x + 1) % m for x in range(m)), tuple((-x) % m for x in range(m))]


def _pgl25():
    # PGL(2, 5) acting on the projective line {0..4, inf=5}
    def act(a, b, c, d):
        img = []
        for x in range(6):
            if x == 5:
                img.append(5 if c == 0 else (a * pow(c, -1, 5)) % 5)
            else:
                den = (c * x + d) % 5
                img.append(5 if den == 0 else ((a * x + b) * pow(den, -1, 5)) % 5)
        return tuple(img)

    return [act(1, 1, 0, 1), act(2, 0, 0, 1), act(0, 1, 1, 0)]


@pytest.mark.parametrize(
    "m,gens,order",
    [
        (5, _sym(5), 120),
        (9, _sym(9), factorial(9)),
        (8, _alt(8), factorial(8) // 2),
        (7, _cyc(7), 7),
        (10, _dihedral(10), 20),
        (6, _pgl25(), 120),
    ],
)
def test_known_orders(m, gens, order):
    g = PermGroup(m, gens)
    assert g.order() == order
    for h in gens:
        assert g.contains(h)


def _random_gens(rng, m):
    gens = []
    for _ in range(rng.randint(1, 3)):
        kind = rng.random()
        if kind < 0.4:
            k = rng.randint(2, m)
            p = list(range(m))
            pts = rng.sample(range(m), k)
            for a, b in zip(pts, pts[1:] + pts[:1]):
                p[a] = b
            gens.append(tuple(p))
        elif kind < 0.7:
            # product of disjoint transpositions/3-cycles: tends to give small groups
            p = list(range(m))
            pts = rng.sample(range(m), m - m % 2)
            for a, b in zip(pts[0::2], pts[1::2]):
                p[a], p[b] = b, a
            gens.append(tuple(p))
        else:
            p = list(range(m))
            rng.shuffle(p)
            gens.append(tuple(p))
    return gens


def test_against_sympy_random():
    combinatorics = pytest.importorskip("sympy.combinatorics")
    Permutation, PermutationGroup = combinatorics.Permutation, combinatorics.PermutationGroup
    rng = random.Random(12345)
    for _ in range(150):
        m = rng.randint(2, 10)
        gens = _random_gens(rng, m)
        ours = PermGroup(m, gens)
        ref = PermutationGroup([Permutation(list(g)) for g in gens])
        assert ours.order() == ref.order()
        for _ in range(15):
            p = list(range(m))
            rng.shuffle(p)
            assert ours.contains(p) == ref.contains(Permutation(p))
        for h in gens:
            assert ours.contains(h)


def test_against_sympy_named():
    named = pytest.importorskip("sympy.combinatorics.named_groups")
    combinatorics = pytest.importorskip("sympy.combinatorics")
    Permutation = combinatorics.Permutation
    rng = random.Random(7)
    cases = [
        (named.SymmetricGroup(6), _sym(6)),
        (named.AlternatingGroup(7), _alt(7)),
        (named.CyclicGroup(9), _cyc(9)),
        (named.DihedralGroup(8), _dihedral(8)),
    ]
    for ref, gens in cases:
        m = ref.degree
        ours = PermGroup(m, gens)
        assert ours.order() == ref.order()
        for _ in range(50):
            p = list(range(m))
            rng.shuffle(p)
            assert ours.contains(p) == ref.contains(Permutation(p))
    # PGL(2,5) on 6 points: check against a sympy group with the same generators
    gens = _pgl25()
    ref = combinatorics.PermutationGroup([Permutation(list(g)) for g in gens])
    ours = PermGroup(6, gens)
    assert ours.order() == ref.order() == 120
    for _ in range(100):
        p = list(range(6))
        rng.shuffle(p)
        assert ours.contains(p) == ref.contains(Permutation(p))


def test_add_generator_reports_growth():
    g = PermGroup(5)
    assert g.add_generator(from_cycles(5, [(0, 1, 2)]))
    assert not g.add_generator(from_cycles(5, [(0, 2, 1)]))
    assert g.add_generator(from_cycles(5, [(2, 3, 4)]))
    assert g.order() == 60
    assert not g.add_generator(from_cycles(5, [(0, 1), (2, 3)]))
    assert g.add_generator(transposition(5, 0, 1))
    assert g.order() == 120
    assert not g.add_generator(transposition(5, 3, 4))
    assert len(g.generators) == 3


def test_many_redundant_generators_degree_48():
    rng = random.Random(99)
    m = 48
    blocks = [list(range(0, 20)), list(range(20, 47))]  # point 47 fixed
    g = PermGroup(m)
    grew = 0
    for _ in range(20000):
        blk = rng.choice(blocks)
        a, b, c = rng.sample(blk, 3)
        grew += g.add_generator(from_cycles(m, [(a, b, c)]))
    assert g.order() == (factorial(20) // 2) * (factorial(27) // 2)
    assert grew < 200
    assert not g.contains(transposition(m, 0, 1))
    assert not g.contains(compose(transposition(m, 0, 1), transposition(m, 20, 21)))
    assert g.contains(compose(transposition(m, 0, 1), transposition(m, 2, 3)))
    assert not g.contains(transposition(m, 0, 47))
