# Theorem 3: the order of queue operations matters

**Where.** Proof of Theorem 3 in [1], our "shorter constructive proof" of Theorem 3 of
Auletta et al. [AMPP]. The theorem is true. [AMPP]'s own algorithm `Reduce` inserts the
vertex's own pebble at the front of its list before any matching, which is the correct
order. Theorem 4 of [2] cites [AMPP] directly and is not affected.

**Statement.** Process the tree leaves-first. Each processed subtree keeps a *surplus
queue* (pebbles that must leave through its root) or a *deficit queue* (vertices of
`V(D)` that must be filled from outside). When `v` becomes the root of several
subtrees, the queues are merged ("filling `Q⁻_i` from the back with pebbles of `Q⁺_j`
starting from the front"), and `v`'s own pebble is inserted in front of a surplus queue
(or a pebble is taken from its back when `v ∈ V(D)`).

**Problem.** For two surplus queues the proof fixes the order: "before processing v,
merge Q⁺_i, Q⁺_j", and then `v`'s own pebble is inserted at the front. That is the
right order. What the proof leaves open is *when a surplus queue fills a deficit queue*
relative to `v`'s own pebble. Doing that merge first as well — the reading that treats it
like the surplus-surplus merge — is wrong. If `v` holds a pebble, that pebble blocks every
pebble that has to pass through `v`, so it must be the *first* to enter a deficit subtree,
not the last.

**Reproduction.** Tree `j1 – v – i1 – i2` with a third branch `v – w – x`
(ids `v=0, j1=1, i1=2, i2=3, w=4, x=5`). Pebble 0 sits on `j1`, pebble 1 on `v`, and the
`w`-branch is full. Target set `{i1, i2, w, x}`:

```
merge-first S' = (3, 2, 4, 5)  reachable from S: False
stream     S' = (2, 3, 4, 5)  reachable from S: True
goal D = (3, 2, 4, 5): merge-first reduction gives S' == D, i.e. 'feasible'; truth: False; our test: False
```

With the merge-first order the reduction outputs a configuration that cannot be
reached. The test then declares the goal `D = (3, 2, 4, 5)` feasible because
`S' = D`. It is not: pebble 1 can only retreat into the `i`-branch, so it always ends
deeper than pebble 0.

**Fix (`reconfigure.py`).** At each vertex the *stream* of pebbles that pass through it
is `v`'s own pebble first, followed by the children's surplus queues in vertex order. The
stream fills the children's deficits, deepest vertices first, and `v` itself is filled
last. Everything still runs in linear time. `realize()` produces explicit slides for the
result, and the tests replay them on random trees and graphs.
