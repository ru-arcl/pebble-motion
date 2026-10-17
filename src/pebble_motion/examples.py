"""Eight constructed instances that exercise the main cases of both feasibility tests.

Each example fixes a graph with a drawing (``pos[v] = (x, y)``, ``y`` pointing down),
a start and a goal. Every verdict below was checked against the exact oracle in
``pebble_motion.oracle`` (``tests/test_examples.py`` re-checks them):

    example    n   p   PMG (slides only)         PMR (with rotations)   idea
    fifteen   16  15   infeasible (one-hole)     feasible (one-hole)    rotations break parity
    theta      7   6   infeasible (one-hole)     feasible (one-hole)    Wilson's exceptional graph
    ring       7   5   feasible (contraction)    feasible (sparse)      a pendant reverses a cycle
    tree      16  14   feasible (tree)           feasible (tree)        a pebble steps aside
    rooms     28  25   infeasible (contraction)  feasible (skeleton)    rooms joined by corridors
    bracelet  10  10   infeasible (full)         feasible (full)        packed graph, even perms
    molecule  21  20   infeasible (one-hole)     feasible (one-hole)    classes grow from the hole
    sparse    20   4   feasible (sparse)         feasible (sparse)      plenty of room
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

from .graph import Graph


@dataclass(frozen=True)
class Example:
    name: str
    title: str
    idea: str
    graph: Graph
    pos: tuple
    start: tuple
    goal: tuple
    vertex_names: Optional[tuple] = None

    def to_json(self) -> dict:
        d = {"name": self.name, "title": self.title, "idea": self.idea,
             "n": self.graph.n, "edges": [list(e) for e in self.graph.edges],
             "pos": [[round(x, 3), round(y, 3)] for x, y in self.pos],
             "start": list(self.start), "goal": list(self.goal)}
        if self.vertex_names:
            d["vertex_names"] = list(self.vertex_names)
        return d


def _named(spec_v: dict, spec_e: list):
    names = list(spec_v)
    idx = {k: i for i, k in enumerate(names)}
    return tuple(names), tuple(spec_v[k] for k in names), [(idx[a], idx[b]) for a, b in spec_e]


def _swap(S, *pairs):
    D = list(S)
    for a, b in pairs:
        D[a], D[b] = D[b], D[a]
    return tuple(D)


def _cycle(S, *pebbles):
    """Pebble ``pebbles[k]`` moves to where ``pebbles[k+1]`` starts."""
    D = list(S)
    for k, a in enumerate(pebbles):
        D[a] = S[pebbles[(k + 1) % len(pebbles)]]
    return tuple(D)


def _fifteen() -> Example:
    pos = tuple((float(c), float(r)) for r in range(4) for c in range(4))
    edges = [(4 * r + c, 4 * r + c + 1) for r in range(4) for c in range(3)]
    edges += [(4 * r + c, 4 * (r + 1) + c) for r in range(3) for c in range(4)]
    start = tuple(range(13)) + (14, 13)
    return Example("fifteen", "Loyd's 14-15 puzzle",
                   "The 4x4 grid is bipartite, so with slides alone only even permutations are "
                   "reachable and Loyd's swap is impossible; one rotation of a full 2x2 block "
                   "is an odd permutation and fixes it.",
                   Graph(16, edges), pos, start, tuple(range(15)))


def _theta() -> Example:
    pos = tuple((math.sin(2 * math.pi * k / 6), -math.cos(2 * math.pi * k / 6)) for k in range(6)) + ((0.0, 0.0),)
    edges = [(k, (k + 1) % 6) for k in range(6)] + [(0, 6), (3, 6)]
    S = tuple(range(6))
    return Example("theta", "Wilson's theta-0",
                   "Wilson's theta-0 is not bipartite, yet with one hole its puzzle group has only 120 of "
                   "the 720 permutations: no element fixes three pebbles, so a 3-cycle is "
                   "unreachable by slides. Rotations make every permutation reachable.",
                   Graph(7, edges), pos, S, _cycle(S, 0, 1, 2))


def _ring() -> Example:
    pos = tuple((math.cos(2 * math.pi * k / 6 + math.pi), math.sin(2 * math.pi * k / 6 + math.pi))
                for k in range(6)) + ((-2.0, 0.0),)
    edges = [(k, (k + 1) % 6) for k in range(6)] + [(0, 6)]
    return Example("ring", "A ring with a tail",
                   "On a bare cycle pebbles keep their cyclic order forever. One pendant vertex "
                   "and two holes are enough to reverse it (Corollary 7).",
                   Graph(7, edges), pos, (1, 2, 3, 4, 5), (5, 4, 3, 2, 1))


def _tree() -> Example:
    names, pos, edges = _named(
        dict(r=(3.0, 2.0), s=(4.0, 2.0), u=(5.0, 2.0), p1=(2.0, 2.0), p2=(1.0, 2.0), p3=(0.0, 2.0),
             q1=(3.0, 1.0), q2=(3.0, 0.0), w1=(3.0, 3.0), w2=(2.0, 4.0), w3=(4.0, 4.0),
             x1=(6.0, 1.2), x2=(7.0, 0.6), y1=(6.0, 2.8), y2=(7.0, 3.4), y3=(6.0, 3.9)),
        [("p3", "p2"), ("p2", "p1"), ("p1", "r"), ("r", "q1"), ("q1", "q2"), ("r", "w1"), ("w1", "w2"),
         ("w1", "w3"), ("r", "s"), ("s", "u"), ("u", "x1"), ("x1", "x2"), ("u", "y1"), ("y1", "y2"), ("y1", "y3")])
    S = (0, 1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14)
    return Example("tree", "Two holes on a tree",
                   "Pebbles on the leaves w2 and w3 can trade places although the pebble on the "
                   "fork w1 between them cannot trade with either: it steps aside to s, two "
                   "vertices away, using the hole at y3.",
                   Graph(16, edges), pos, S, _swap(S, (8, 9), (0, 7)), names)


def _rooms() -> Example:
    names, pos, edges = _named(
        dict(a0=(0.6, 2.0), a1=(1.6, 1.0), a2=(2.6, 2.0), a3=(1.6, 3.0),
             t0=(3.6, 2.0), t1=(4.6, 2.0), t2=(5.6, 2.0), t3=(4.6, 1.0), t4=(4.6, 0.0), t5=(4.6, 3.0),
             b0=(6.6, 2.0), b1=(7.3, 1.1), b2=(8.4, 1.4), b3=(8.4, 2.6), b4=(7.3, 2.9),
             t6=(9.5, 1.0), t7=(10.5, 1.0), c0=(11.5, 1.0), c1=(12.1, 0.2), c2=(12.1, 1.8),
             t8=(10.5, 2.0), t9=(10.5, 3.0), t10=(9.5, 3.0), t11=(11.5, 3.0),
             t12=(1.6, 4.0), t13=(1.6, 5.0), t14=(0.6, 5.0), t15=(2.6, 5.0)),
        [("a0", "a1"), ("a1", "a2"), ("a2", "a3"), ("a3", "a0"), ("a1", "a3"),
         ("a2", "t0"), ("t0", "t1"), ("t1", "t2"), ("t1", "t3"), ("t3", "t4"), ("t1", "t5"), ("t2", "b0"),
         ("b0", "b1"), ("b1", "b2"), ("b2", "b3"), ("b3", "b4"), ("b4", "b0"),
         ("b2", "t6"), ("t6", "t7"), ("t7", "c0"), ("c0", "c1"), ("c1", "c2"), ("c2", "c0"),
         ("t7", "t8"), ("t8", "t9"), ("t9", "t10"), ("t9", "t11"),
         ("a3", "t12"), ("t12", "t13"), ("t13", "t14"), ("t13", "t15")])
    S = (0, 1, 2, 3, 4, 5, 6, 7, 9, 10, 11, 13, 14, 15, 16, 17, 19, 20, 21, 22, 23, 24, 25, 26, 27)
    return Example("rooms", "Three rooms, three holes",
                   "Three 2-edge-connected rooms joined by corridors, with three holes. Slides "
                   "alone split the pebbles into six classes, so the pebbles on b0 and c2 cannot "
                   "trade places; with rotations a full room needs one hole less and the classes "
                   "merge.",
                   Graph(28, edges), pos, S, _swap(S, (9, 16)), names)


def _bracelet() -> Example:
    names, pos, edges = _named(
        dict(a0=(0.0, 0.4), a1=(0.0, 1.6), x=(1.0, 1.0), b1=(1.6, 0.1), b2=(2.7, 0.3), b3=(2.9, 1.6),
             y=(2.0, 2.0), c1=(1.6, 3.0), c2=(2.8, 2.9), z=(3.6, -0.3)),
        [("a0", "a1"), ("a1", "x"), ("x", "a0"), ("x", "b1"), ("b1", "b2"), ("b2", "b3"), ("b3", "y"),
         ("y", "x"), ("y", "c1"), ("c1", "c2"), ("c2", "y"), ("b2", "z")])
    S = tuple(range(10))
    return Example("bracelet", "A packed bracelet",
                   "Every vertex is occupied, so only rotations can move pebbles. All cycles are "
                   "odd, so every rotation is an even permutation and exactly the even "
                   "permutations of the nine cycle pebbles are reachable; the pebble on z never moves.",
                   Graph(10, edges), pos, S, _cycle(S, 0, 5, 8), names)


def _molecule() -> Example:
    names, pos, edges = _named(
        dict(v1=(0.0, 1.2), v2=(0.7, 0.5), v3=(0.6, 2.4),
             d0=(1.6, 0.6), d1=(2.6, 0.6), d2=(3.6, 0.6), d3=(1.6, 1.8), d4=(2.6, 1.8), d5=(3.6, 1.8),
             v4=(2.6, 2.9), e0=(4.6, 1.2), v5=(5.6, 1.2), v6=(5.6, 0.2), v7=(6.6, 0.0),
             t0=(6.6, 1.2), t1=(7.3, 0.5), t2=(7.3, 1.9), v8=(8.3, 0.2),
             u0=(8.3, 1.9), u1=(9.1, 1.3), u2=(9.1, 2.6)),
        [("v1", "v2"), ("v2", "d0"), ("v3", "d3"), ("d0", "d1"), ("d1", "d2"), ("d3", "d4"), ("d4", "d5"),
         ("d0", "d3"), ("d1", "d4"), ("d2", "d5"), ("d4", "v4"), ("d5", "e0"), ("e0", "v5"), ("v5", "v6"),
         ("v6", "v7"), ("v5", "t0"), ("t0", "t1"), ("t1", "t2"), ("t2", "t0"), ("t1", "v8"), ("t2", "u0"),
         ("u0", "u1"), ("u1", "u2"), ("u2", "u0")])
    S = tuple(v for v in range(21) if v != 13)
    return Example("molecule", "One hole, many rooms",
                   "With a single hole and rotations, a room together with its neighbours forms one "
                   "class, rooms joined by a bridge merge, and pebbles caught between rooms stay "
                   "put. Slides alone allow far less: the domino room is bipartite.",
                   Graph(21, edges), pos, S, _swap(S, (3, 8), (15, 18)), names)


def _sparse() -> Example:
    V = {f"h{k}": (1.2 + 1.1 * math.cos(2 * math.pi * k / 6), 2.0 + 1.1 * math.sin(2 * math.pi * k / 6))
         for k in range(6)}
    V.update(c0=(3.4, 2.0), c1=(4.4, 2.0), c2=(5.4, 2.0), c3=(6.4, 2.0), c4=(5.4, 1.0), c5=(5.4, 3.0),
             c6=(5.4, 4.0), s0=(7.4, 1.5), s1=(8.4, 1.5), s2=(8.4, 2.5), s3=(7.4, 2.5),
             m0=(1.2, 4.2), m1=(1.2, 5.2), m2=(0.2, 5.2))
    E = [(f"h{k}", f"h{(k + 1) % 6}") for k in range(6)]
    E += [("h0", "c0"), ("c0", "c1"), ("c1", "c2"), ("c2", "c3"), ("c2", "c4"), ("c2", "c5"), ("c5", "c6"),
          ("c3", "s0"), ("s0", "s1"), ("s1", "s2"), ("s2", "s3"), ("s3", "s0"), ("h1", "m0"),
          ("m0", "m1"), ("m1", "m2")]
    names, pos, edges = _named(V, E)
    return Example("sparse", "Plenty of room",
                   "With at most n_M - 3 pebbles (n_M = vertices on 2-edge-connected rooms) every "
                   "arrangement is reachable (Theorem 11; Theorem 5 with rotations).",
                   Graph(20, edges), pos, (2, 3, 4, 5), (16, 15, 14, 13), names)


EXAMPLES = {e.name: e for e in (_fifteen(), _theta(), _ring(), _tree(), _rooms(), _bracelet(),
                                _molecule(), _sparse())}


def get(name: str) -> Example:
    return EXAMPLES[name]
