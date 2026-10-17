"""Configurations, moves and a validating simulator.

A *configuration* of ``p`` pebbles is a tuple ``c`` of distinct vertices; ``c[i]`` is the
vertex occupied by pebble ``i`` (the paper's ``S = <s_1, ..., s_p>``, zero-based).

Two kinds of moves exist:

* :class:`Slide` -- one pebble moves to an adjacent empty vertex (both papers);
* :class:`Rotate` -- the pebbles on a fully occupied simple cycle advance one step
  along it simultaneously (pebble motion *with rotations*, Yu and Rus).
"""

from __future__ import annotations

import operator
from dataclasses import dataclass
from typing import Iterable, Sequence, Union

from .graph import Graph

Config = tuple


@dataclass(frozen=True)
class Slide:
    """Pebble ``pebble`` moves along edge ``(src, dst)``; ``dst`` must be empty."""

    pebble: int
    src: int
    dst: int

    def to_json(self) -> dict:
        return {"type": "slide", "pebble": self.pebble, "from": self.src, "to": self.dst}


@dataclass(frozen=True)
class Rotate:
    """The pebble on ``cycle[i]`` moves to ``cycle[(i + 1) % len(cycle)]`` for every ``i``.

    ``cycle`` lists the vertices of a simple cycle of the graph (length >= 3) in
    traversal order; every vertex on it must be occupied.
    """

    cycle: tuple

    def to_json(self) -> dict:
        return {"type": "rotate", "cycle": list(self.cycle)}


Move = Union[Slide, Rotate]


class InvalidMove(ValueError):
    """Raised when a move is not legal in the current configuration."""


def move_from_json(d: dict) -> Move:
    if d["type"] == "slide":
        return Slide(int(d["pebble"]), int(d["from"]), int(d["to"]))
    if d["type"] == "rotate":
        return Rotate(tuple(int(v) for v in d["cycle"]))
    raise ValueError(f"unknown move type {d.get('type')!r}")


def check_config(graph: Graph, config: Sequence[int], name: str = "configuration") -> Config:
    """Validate and return ``config`` as a tuple of ints."""
    try:
        c = tuple(operator.index(v) for v in config)
    except TypeError:
        raise ValueError(f"{name}: vertices must be integers") from None
    for v in c:
        if not 0 <= v < graph.n:
            raise ValueError(f"{name}: vertex {v} is outside 0..{graph.n - 1}")
    if len(set(c)) != len(c):
        raise ValueError(f"{name}: two pebbles share a vertex")
    return c


def check_instance(graph: Graph, start: Sequence[int], goal: Sequence[int]) -> tuple[Config, Config]:
    s = check_config(graph, start, "start")
    g = check_config(graph, goal, "goal")
    if len(s) != len(g):
        raise ValueError(f"start has {len(s)} pebbles but goal has {len(g)}")
    return s, g


def apply_move(graph: Graph, config: Sequence[int], move: Move, rotations: bool = False) -> Config:
    """Return the configuration after ``move``; raise :class:`InvalidMove` if illegal."""
    c = list(config)
    if isinstance(move, Slide):
        i, u, v = move.pebble, move.src, move.dst
        if not 0 <= i < len(c):
            raise InvalidMove(f"no pebble {i}")
        if c[i] != u:
            raise InvalidMove(f"pebble {i} is at {c[i]}, not {u}")
        if not graph.has_edge(u, v):
            raise InvalidMove(f"({u}, {v}) is not an edge")
        if v in c:
            raise InvalidMove(f"vertex {v} is occupied")
        c[i] = v
        return tuple(c)
    if isinstance(move, Rotate):
        if not rotations:
            raise InvalidMove("rotations are not allowed in this problem")
        cyc = tuple(move.cycle)
        L = len(cyc)
        if L < 3 or len(set(cyc)) != L:
            raise InvalidMove(f"{cyc} is not a simple cycle")
        for a, b in zip(cyc, cyc[1:] + cyc[:1]):
            if not graph.has_edge(a, b):
                raise InvalidMove(f"({a}, {b}) is not an edge of the cycle {cyc}")
        where = {v: i for i, v in enumerate(c)}
        if any(v not in where for v in cyc):
            raise InvalidMove(f"cycle {cyc} is not fully occupied")
        nxt = {a: b for a, b in zip(cyc, cyc[1:] + cyc[:1])}
        for v in cyc:
            c[where[v]] = nxt[v]
        return tuple(c)
    raise TypeError(f"not a move: {move!r}")


def apply_moves(graph: Graph, config: Sequence[int], moves: Iterable[Move], rotations: bool = False) -> Config:
    """Apply ``moves`` in order, validating the start and every move; rotations are only
    legal with ``rotations=True`` (as in :func:`pebble_motion.feasible`)."""
    c = check_config(graph, config, "start")
    for k, mv in enumerate(moves):
        try:
            c = apply_move(graph, c, mv, rotations)
        except InvalidMove as e:
            raise InvalidMove(f"move #{k} {mv}: {e}") from None
    return c
