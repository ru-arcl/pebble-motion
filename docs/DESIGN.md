# Design

This document is the contract the code is built against. It is updated as decisions
settle; where we deviate from the papers, the reason and the evidence live in
[`docs/notes/`](notes/).

## Scope

Two feasibility problems on a simple undirected graph `G = (V, E)`, `|V| = n`, with
`p <= n` labeled pebbles, start configuration `S` and goal configuration `D`
(`S[i]` is the vertex of pebble `i`):

| problem | moves | paper |
|---|---|---|
| **PMG** (pebble motion on graphs) | a pebble slides to an adjacent empty vertex | Yu, arXiv:1301.2342 (2013) |
| **PMR** (pebble motion with rotations) | slides, plus: the pebbles on a fully occupied simple cycle advance one step together | Yu and Rus, WAFR 2014 (STAR 107, 2015) |

The package answers *is `D` reachable from `S`?* in `O(|V| + |E|)` time and explains
why (which case of the analysis applied, the equivalence classes of pebbles, the
offending pebble or group). It also ships an exact but exponential oracle, a planner
for small instances, constructed examples, a matplotlib viewer and a browser demo.

There is **no original code** for these papers, so there is no `compat="original"`
mode and no differential run against an original implementation. The independent
oracle (below) plays that role.

## Public API (`pebble_motion`)

```python
Graph(n, edges)                                   # vertices 0..n-1
feasible(graph, start, goal, rotations=False)     # -> Verdict (truthy iff feasible)
equivalence_classes(graph, config, rotations=False)
apply_moves(graph, config, moves, rotations=False)  # validating simulator (Slide, Rotate)
pebble_motion.plan.plan(graph, start, goal, ...)  # heuristic planner, small instances only
pebble_motion.examples.EXAMPLES                   # the eight constructed instances
pebble_motion.oracle                              # exact, exponential reachability oracle
```

`Verdict` fields: `feasible`, `case` (stable id of the deciding case), `reason`
(one sentence), `classes` (pebble equivalence classes when the case is
exchange-based), `groups` (per-block / per-component group checks when the case is
group-based), `witness` (why it is infeasible), `reduction` (intermediate objects for
visualization).

## Pipeline

Both tests share the same skeleton.

1. **Components.** Pebbles cannot leave their connected component; each component is
   an independent instance. On a disconnected graph the verdict has case `components`,
   one `parts` entry per component that holds pebbles, and ids mapped back to the graph.
2. **Same vertex set (Theorem 3 of [1] / Theorem 4 of [2]).** On a BFS spanning tree,
   compute in linear time a configuration `S'` with `V(S') = V(D)` that is reachable
   from `S`. We use a *stream* formulation of the paper's surplus/deficit queues
   (`reconfigure.py`): at each vertex the pebble already sitting there leaves first,
   children's surplus queues follow in vertex order, deeper deficit vertices are
   filled first and the vertex itself is filled last. The literal order of queue
   operations in the paper can produce an unreachable `S'`
   (see `notes/theorem3-queue-order.md`).
3. **Case analysis** on `p` relative to `n`, the number `n_M` of vertices on
   2-edge-connected components (MTEC in [1], TECC in [2]) and the structure of `G`.

### PMG (simple moves only)

| case id | condition | test |
|---|---|---|
| `trivial` | `p = 0` | feasible |
| `full` | `p = n` | `S == D` (nothing can move) |
| `tree` | `G` is a tree | `p = n-1`: `S' == D`; `p <= n-2`: equivalence classes on the tree |
| `cycle` | `G` is a cycle | cyclic order of the pebbles is preserved |
| `one-hole` | `p = n-1` | block-by-block puzzle groups rooted at the hole (Wilson) |
| `two-edge-connected` | `G` 2-edge-connected, not a cycle, `p <= n-2` | always feasible (Thm 8) |
| `sparse` | `p <= n_M - 3` (or a single MTEC with `p = n_M - 2`) | always feasible (Thm 11, Lemma 17) |
| `contraction` | `n_M - 2 <= p <= n-2` otherwise | contract each MTEC to an edge (Lemma 16), classes on the resulting tree |

**One hole (`p = n-1`).** With the hole at `h`, every closed walk of the hole is a
product of loops around fundamental cycles, so the reachable permutations form the
direct product over nontrivial blocks `B` (biconnected components with at least 3
vertices) of Wilson's puzzle group of `B` acting on `B \ {r_B}`, where `r_B` is the
vertex of `B` closest to `h`. Every position outside those sets is fixed. Per block:
cycle -> cyclic shifts of the `|B|-1` positions; `theta_0` -> the order-120 group
(computed by closure); bipartite -> even permutations; otherwise -> all permutations.
This makes Theorems 8 and 10 of [1] precise (see `notes/pmg-one-hole.md`).

**Contraction (Lemma 16).** Reconfigure so that every MTEC `H` holds `|H|-1` or `|H|`
pebbles. Replace `H` by an edge `v1 - v2` with every bridge into `H` re-attached to
`v1`. The `|H|-1` pebbles on `H` become one composite token on `v2`; `v1` is empty if
`H` has a hole, otherwise it holds a boundary pebble chosen as in the remarks after
Lemma 16. The result is an ordinary tree instance with the same number of holes.

### PMR (slides and rotations)

| case id | condition | test |
|---|---|---|
| `trivial` | `p = 0` | feasible |
| `tree` | `G` is a tree | same as PMG |
| `cycle` | `G` is a cycle | cyclic order preserved (rotations when `p = n`) |
| `full` | `p = n` | Prop. 2: branch vertices fixed, TECC by TECC: cycle -> rotation, no even cycle -> even permutation, else anything |
| `one-hole` | `p = n-1` | Prop. 3: classes grow from the hole's TECC over TECCs and their neighbours |
| `sparse` | `p < N(TECCs)` | always feasible (Thm 5) |
| `skeleton` | `N(TECCs) <= p <= n-2` | fill every TECC, collapse each into a composite vertex, classes on the skeleton tree (Lemma 9) |

### Equivalence classes on trees (`trees.py`)

Input: a tree whose vertices are ordinary or *composite* (PMR only; a composite vertex
is a full TECC and always holds one composite token), and an occupancy map. Two tokens
are equivalent iff they can trade places with no net effect on the others.

The papers use `Mark` of Auletta et al. [AMPP]: an adjacent-pair test (Lemma 8 of
[AMPP], Lemma 9 of [2]) plus Observations 1–4, which handle pebbles that become adjacent
only after the pebble between them steps aside. A plain transitive closure of the
adjacent-pair test is not enough (`notes/tree-equivalence.md`). `trees.mark_classes`
implements `Mark` as a reference. The default, `trees.tree_classes`, uses an equivalent
junction-centred characterization. Let `H(u, b)` be the number of holes in the component of
`T - u` containing the neighbour `b`. A token on `u` is *capable* at a junction `w`
(a fork, i.e. degree >= 3, or a composite vertex) iff

* `u = w` is a fork with holes in two of its branches, or `u = w` is composite; or
* `H(u, b) >= d(u, w) + 1` for a fork and `>= d(u, w)` for a composite, where `b` is
  the neighbour of `u` toward `w`.

The classes are the connected components of "capable at". Each condition of Lemma 9,
once corrected, is the case where both tokens of an adjacent pair are capable at one
junction. With `slack = H(u, b) - 1 - d(u, w)`, a rerooting DP (two traversals) gives
the best slack arriving at every vertex from every direction. Joining tokens to their
nearest capable junction, and joining consecutive junctions that share a capable
token, reproduces the components in `O(n)`. `_tree_classes_quadratic` implements the
definition directly as a reference.

## Planning and examples

`plan.py` runs weighted A* over labeled configurations (heuristic: sum of
shortest-path distances; rotations of every full simple cycle when allowed). It is
exponential in the worst case and only meant for the small instances in the demo. The
papers' `O(n^3)` constructive planners are not reimplemented.

`examples.py` holds eight constructed instances (at most 28 vertices) that exercise
the main cases of both tests (tree, one hole, full, sparse, contraction and skeleton); the
cycle, 2-edge-connected, trivial and components cases are covered by the test suite. `tests/test_examples.py` checks their verdicts against the
oracle. `scripts/make_demo_data.py` precomputes their plans for the browser demo.

## Oracle (`oracle.py`, independent of the code above)

* `bfs_*`: breadth-first search over labeled configurations (tiny instances).
* `ConfigurationGroup`: BFS over *unlabeled* configurations (occupied vertex sets);
  every non-tree edge and every rotation of a full cycle gives a generator of the
  group of position permutations of `V(S)`; a deterministic Schreier-Sims (`perm.py`)
  decides membership. Exact, and practical whenever `C(n, p)` is at most a few
  hundred thousand, which covers every example in this repository (up to 40 vertices).

## Determinism (needed for Python/JS parity)

Adjacency lists are sorted; spanning trees are BFS from the smallest vertex of each
component; children are processed in increasing vertex id; canonical choices (which
MTEC gets a hole, which extra vertices are filled) are by smallest vertex id. Classes
are reported sorted by smallest member.
