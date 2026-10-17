# How the implementation is checked

There is no original code for these papers, so we check the linear-time tests against an
independent **exact oracle** (`src/pebble_motion/oracle.py`). The oracle imports only the
graph, move and permutation modules and none of the algorithms it is used to check.

## The oracle

Pebbles that move along a closed walk of *unlabeled* configurations return to the same set
of occupied vertices, `X0 = V(S)`, permuted. Such permutations form a group. The oracle
explores the unlabeled configuration graph from `X0` with breadth-first search. Each
non-tree edge of the search tree contributes one generator, and so does each rotation of a
fully occupied simple cycle when rotations are allowed. A deterministic Schreier–Sims
(`perm.py`) then decides membership exactly.

* `D` is reachable from `S` iff `V(D)` lies in the unlabeled component of `V(S)` and the
  permutation transported along the search tree belongs to the group.
* Pebbles `i` and `j` are equivalent iff the transposition of their vertices belongs to the
  group.

The cost grows with `C(n, p)`, the number of unlabeled configurations. That is a few
hundred thousand at most for every instance used here, including all eight examples with
up to 28 vertices. On instances with at most 7 vertices, the test suite also checks the
oracle against plain breadth-first search over labeled configurations.

## What was run

| command | what | result |
|---|---|---|
| `python scripts/validate.py trees --max-n 9` | tree classes (and Auletta et al.'s `Mark`, wherever there are ≥ 2 holes) against labeled BFS: every tree with ≤ 9 vertices, every occupied set | 31,886 configurations, 0 disagreements |
| `python scripts/validate.py mark --count 1500 --max-n 16 --seed 5` | `Mark` on the skeleton tree with composite vertices and Lemma 9 corrected, as in Sec. 4.4 of [2], swapped into the rotations test | 1,500 instances, 0 disagreements |
| `python scripts/validate.py atlas --max-n 7` | every connected graph with ≤ 7 vertices (996), every occupied set, three goals each, both modes | 234,284 class checks, 702,852 goal checks, 0 disagreements |
| `python scripts/validate.py random --count 60000 --max-n 18 --seed 11` | 60,000 random graphs of rooms (cycles, chords, figure eights, θ0) and corridors with ≤ 18 vertices, each checked with slides only and with rotations | 0 disagreements |
| `python docs/notes/reproduce.py --exhaustive` | Lemma 9 variants on every tree with ≤ 8 vertices | see [`lemma9-conditions.md`](lemma9-conditions.md) |

`pytest` runs smaller versions of all of these: every connected graph with ≤ 6 vertices,
2,500 random instances per mode, disjoint unions, θ0 inside larger graphs, and the examples.
`npm test` checks that the JS engine reproduces Python's output exactly on the 436 records in
`tests/fixtures/parity.json`. A pytest case checks that the fixture file still matches Python.

## Linear time

`python scripts/benchmark.py --calls` reports wall time and Python-level function calls per
vertex. It runs on random room-and-corridor graphs up to 10⁵ vertices (or 10⁶ with
`--max-exp 6`) and on hubs: one vertex joined to thousands of forks or rooms. The number of
calls per vertex stays flat as `n` grows. Wall time per vertex creeps up at 10⁶ vertices
because of memory effects, not extra work. `tests/test_review_gaps.py` keeps the hub case
from regressing.
