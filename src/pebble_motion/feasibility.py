"""Public entry points: :func:`feasible` and :func:`equivalence_classes`."""

from __future__ import annotations

from typing import Sequence

from .graph import Graph
from .moves import check_config, check_instance
from .pmg import pmg_connected
from .pmr import pmr_connected
from .structure import components
from ._shared import explain
from .verdict import Verdict


def _relabel(v: Verdict, pebs: list, verts: list, rotations: bool) -> Verdict:
    """Map a component verdict back to global pebble and vertex ids."""
    P = lambda i: pebs[i]
    classes = [sorted(P(i) for i in c) for c in v.classes] if v.classes is not None else None
    groups = None
    if v.groups is not None:
        groups = [dict(g, vertices=[verts[x] for x in g["vertices"]],
                       **({"root": verts[g["root"]]} if "root" in g else {})) for g in v.groups]
    wit = None
    if v.witness is not None:
        wit = dict(v.witness)
        for key in ("pebble", "occupant"):
            if key in wit:
                wit[key] = P(wit[key])
        for key in ("block", "leaves_component"):
            if key in wit:
                wit[key] = [verts[x] for x in wit[key]]
        if "class" in wit:
            wit["class"] = [P(i) for i in wit["class"]]
    reason = v.reason if v.feasible else explain(rotations, v.case, wit)
    return Verdict(v.feasible, v.case, reason, classes=classes, groups=groups, witness=wit)


def feasible(graph: Graph, start: Sequence[int], goal: Sequence[int], rotations: bool = False) -> Verdict:
    """Decide whether ``goal`` is reachable from ``start`` in O(|V| + |E|).

    ``start[i]`` and ``goal[i]`` are the vertices of pebble ``i``. With
    ``rotations=False`` pebbles only slide to adjacent empty vertices (Yu 2013); with
    ``rotations=True`` the pebbles on a fully occupied cycle may also rotate along it
    (Yu and Rus 2014). Returns a :class:`Verdict`, which is truthy iff feasible.
    """
    S, D = check_instance(graph, start, goal)
    solve = pmr_connected if rotations else pmg_connected
    cid, comps = components(graph)
    if len(comps) <= 1:
        return solve(graph, S, D)
    parts, classes, witness = [], [], None
    for k, comp in enumerate(comps):
        pebs = [i for i in range(len(S)) if cid[S[i]] == k]
        if not pebs:
            continue
        sub, verts = graph.subgraph(comp)
        loc = {v: j for j, v in enumerate(verts)}
        Sk = tuple(loc[S[i]] for i in pebs)
        leaving = [i for i in pebs if cid[D[i]] != k]
        if leaving:
            # The goal is unreachable; the classes of this component still come from its start.
            if witness is None:
                witness = {"pebble": leaving[0], "leaves_component": comp}
            classes += _relabel(solve(sub, Sk, Sk), pebs, verts, rotations).classes
            continue
        v = _relabel(solve(sub, Sk, tuple(loc[D[i]] for i in pebs)), pebs, verts, rotations)
        parts.append(v)
        classes += v.classes
        if not v.feasible and witness is None:
            witness = dict(v.witness, component=comp)
    ok = witness is None
    if ok:
        reason = "every connected component is feasible on its own"
    elif "component" not in witness:
        reason = explain(rotations, "components", witness)
    else:
        reason = "a connected component is infeasible: " + next(p.reason for p in parts if not p.feasible)
    return Verdict(ok, "components", reason, classes=sorted(classes, key=lambda c: c[0]),
                   witness=witness, parts=parts)


def equivalence_classes(graph: Graph, config: Sequence[int], rotations: bool = False) -> list:
    """Classes of pebbles that can pairwise trade places with no net effect on the others.

    Pebble labels are positions in ``config``; classes are sorted by smallest pebble.
    """
    c = check_config(graph, config)
    return feasible(graph, c, c, rotations).classes
