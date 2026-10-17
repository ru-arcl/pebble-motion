# A Study of Pebble Motion on Graphs, with Rotations

**Can labeled pebbles on a graph reach a goal arrangement? Decided in linear time, with or without rotations.**

[![Demo: pebbles sliding and rotating on a graph](docs/media/demo.gif)](https://ru-arcl.github.io/pebble-motion/)

[**Live demo**](https://ru-arcl.github.io/pebble-motion/) · [design](docs/DESIGN.md) · [notes on the papers](docs/notes/README.md) · [updated papers](updated-papers/)

## The idea

Put `p` labeled pebbles on distinct vertices of a graph with `n` vertices. In one move a
pebble slides to an adjacent empty vertex (*pebble motion on graphs*, PMG). In the variant
*with rotations* (PMR), the pebbles on a fully occupied cycle may also advance one step
together. Is the goal configuration reachable from the start? Sam Loyd's 15-puzzle is the
special case of a 4×4 grid with one empty cell.

We showed that both questions can be answered in `O(|V| + |E|)` time. First, move the
start onto the goal's set of vertices along a spanning tree. Then shrink every
2-edge-connected "room" of the graph: to an edge carrying a composite pebble without
rotations, or to a composite vertex with rotations. This leaves a tree. The instance is
feasible exactly when every pebble can trade places with the pebble sitting on its goal,
and those *equivalence classes* can be computed on the tree in linear time. A few small
cases need their own group theory: one hole (Wilson's theorem) and a fully packed graph
with rotations (alternating and cyclic groups).

![Equivalence classes on the rooms example, with slides only and with rotations, and the trees the graph reduces to](docs/media/classes.png)

*The `rooms` example. With slides only, the 25 pebbles fall into six classes, so pebbles 10
and 17 can never trade places. With rotations, a full room needs one hole less and the
classes merge. Bottom: the trees each test actually works on. Figures and the demo number
pebbles from 1; the API numbers them from 0.*

## What's here

| path | what |
|---|---|
| `src/pebble_motion/` | the feasibility tests (`feasible`, `equivalence_classes`), a validating move simulator, a heuristic planner for small instances, eight constructed examples, and a matplotlib viewer; standard library only |
| `src/pebble_motion/oracle.py` | an exact, independent oracle: Schreier–Sims over the unlabeled configuration graph |
| `docs/` | the browser demo (vanilla JS, works from `file://`); `docs/js/engine.js` is a JS port held to exact parity with Python |
| `docs/notes/` | where the papers are wrong or ambiguous, with reproductions |
| `updated-papers/` | corrected versions of both papers (LaTeX and PDF); the changes are listed in their Appendix A |
| `scripts/` | large-scale validation against the oracle, benchmark, and the generators for fixtures and demo data |
| `tests/` | `pytest` suite (Python) and `npm test` (JS parity) |

## Quick start

```bash
pip install .                     # or: pip install ".[viz]" for the viewer
python -m pytest -q               # needs pytest and networkx
```

```python
from pebble_motion import Graph, feasible, equivalence_classes

grid = Graph(16, [(4*r + c, 4*r + c + 1) for r in range(4) for c in range(3)]
                 + [(4*r + c, 4*r + c + 4) for r in range(3) for c in range(4)])
loyd = list(range(13)) + [14, 13]          # pebble i on cell i; pebbles 13, 14 (tiles 14, 15) swapped
solved = list(range(15))

v = feasible(grid, loyd, solved)                    # slides only
print(v.feasible, v.case, "-", v.reason)
print(feasible(grid, loyd, solved, rotations=True).feasible)
print(equivalence_classes(Graph(5, [(0, 1), (1, 2), (0, 3), (0, 4)]), [0, 3, 4]))
```

```
False one-hole - the permutation required on block [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15] is odd, but the block is bipartite
True
[[0], [1, 2]]
```

More to try:

```bash
python -m pebble_motion list                         # the eight examples
python -m pebble_motion check rooms --rotations      # verdict as JSON
python -m pebble_motion view rooms --rotations       # interactive viewer (needs matplotlib)
python scripts/validate.py atlas --max-n 6           # compare with the exact oracle
python scripts/benchmark.py --calls                  # timings up to 10^5 vertices
npm test                                             # JS engine == Python on 436 fixtures
```

The demo is a static page: open `docs/index.html` in a browser, or use the
[live demo](https://ru-arcl.github.io/pebble-motion/).

**How we checked it** ([details](docs/notes/validation.md)). Both tests agree with the
exact oracle on every connected graph with at most 7 vertices, for every set of occupied
vertices (234,284 class checks and 702,852 goal checks over both modes). They also agree on
60,000 random graphs made of rooms and corridors with up to 18 vertices, each checked with
and without rotations. The tree step agrees with labeled breadth-first search on every tree
with at most 9 vertices. The work is linear: `python scripts/benchmark.py --calls` shows a
constant number of Python-level calls per vertex from 10³ to 10⁵ vertices, including hubs
of thousands of forks or rooms. A graph with 10⁶ vertices takes 7–27 s on a laptop.

## Differences from the papers

The algorithms are those of the papers, and every main result stands. The following
points differ; each has a note with a minimal counterexample in
[`docs/notes/`](docs/notes/README.md), and the corrected manuscripts are in
[`updated-papers/`](updated-papers/).

* **Tree classes.** Condition 6 of Lemma 9 of [2] needs "and" instead of "or", as in
  Lemma 8 of Auletta et al. By default we compute classes on the tree with an equivalent
  "capability at a junction" characterization, which is linear time without case analysis.
  Auletta et al.'s `Mark`, which [2] uses, is also included (`trees.mark_classes`) and
  agrees with it.
* **Reconfiguration.** The Theorem 3 reconfiguration fixes when a surplus queue fills a
  deficit queue; one reading of [1] produces an unreachable configuration.
* **One hole, slides only.** This case (Theorems 8 and 10 of [1]) is stated precisely, as
  a product of Wilson groups of the blocks rooted at the hole. Lemma 6 of [1] also needs
  "not bipartite".
* **Cycles.** The cycle criterion compares cyclic order, not pebble labels.
* **Planning.** The papers' `O(n³)` planners are not reimplemented. `pebble_motion.plan`
  is a weighted A* that is good enough for the small instances in the demo.

There was no original code for these papers; the oracle stands in as the independent
reference.

## Citation

```bibtex
@misc{yu2013pebble,
  author        = {Jingjin Yu},
  title         = {A Linear Time Algorithm for the Feasibility of Pebble Motion on Graphs},
  year          = {2013},
  eprint        = {1301.2342},
  archivePrefix = {arXiv},
  primaryClass  = {cs.DS}
}

@incollection{yu2015rotations,
  author    = {Jingjin Yu and Daniela Rus},
  title     = {Pebble Motion on Graphs with Rotations: Efficient Feasibility Tests and Planning Algorithms},
  booktitle = {Algorithmic Foundations of Robotics XI},
  series    = {Springer Tracts in Advanced Robotics},
  volume    = {107},
  pages     = {729--746},
  publisher = {Springer},
  year      = {2015},
  doi       = {10.1007/978-3-319-16595-0_42}
}
```

[1] J. Yu, arXiv:1301.2342 (2013). [2] J. Yu and D. Rus, WAFR 2014, STAR 107 (2015).

Code: BSD-3-Clause © Algorithmic Robotics and Control (ARC) Lab, Rutgers University. The
manuscripts in `updated-papers/` are © the authors and not covered by this license.
