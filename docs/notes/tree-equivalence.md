# Equivalence classes on trees

Both papers reduce the general case to a tree, then compute equivalence classes of
pebbles on that tree. In [1] the reduction is Lemma 16 (each MTEC becomes an edge); in
[2] it is Section 4.4 (each TECC becomes a composite vertex). [1] then uses the linear-time
algorithm of Auletta, Monti, Parente and Persiano [AMPP]. [2] applies `Mark` from [AMPP]
"without any change at the pseudocode level", with Lemma 9 in place of [AMPP]'s Lemma 8 as
the test for two adjacent pebbles, and states that Observations 1–4 of [AMPP] still hold.

## A pitfall: classes are not path-convex

Two pebbles are *adjacent* when no pebble sits strictly between them. It is tempting to
compute classes as the transitive closure of the adjacent-pair test. That would only work
if classes were path-convex, that is, if every pebble on the path between two equivalent
pebbles were in their class too. They are not:

```
tree edges ((0, 1), (0, 3), (0, 4), (1, 2))  S = (0, 3, 4)
truth (oracle classes): [[0], [1, 2]] ; ours: [[0], [1, 2]]
```

Pebbles 1 and 2 sit on two leaves of the fork 0, and pebble 0 sits on the fork. Pebble 0
walks into the empty leg `0 – 1 – 2`. The fork is then empty with a second empty
neighbour, so 1 and 2 swap, and pebble 0 walks back. Over all 7,078 placements with at
least two pebbles and two holes on trees with at most 8 vertices, the closure of the
(corrected) adjacent-pair test misses 592 equivalent pairs:

```
python docs/notes/reproduce.py --exhaustive
```

**`Mark` does not have this problem.** When it visits a pebble `s`, the pebbles adjacent
to `s` that are not equivalent to it ("bad") are labelled by Observations 1–4 of [AMPP].
Observation 3 is exactly the stepping-aside case: two bad pebbles in different subtrees
of `F(s)` are equivalent iff a third subtree has at least two holes, because `s` steps
into it. We implemented `Mark` (`pebble_motion.trees.mark_classes`) and checked it
against labeled breadth-first search on every tree with at most 9 vertices and every
placement: 30,948 configurations, no errors (`python scripts/validate.py trees --max-n 9`).
With composite vertices and Lemma 9 corrected ([`lemma9-conditions.md`](lemma9-conditions.md)),
it also matches the oracle on 1,500 random instances of the skeleton case of [2].

One detail of [AMPP] is worth knowing. In Case III (two nonfull trees, one with exactly
one hole and one with two or more), the text says that when `s` has degree 2, "the bad
vertices in T_i and T_j are in two different equivalence classes". Lines 15–17 of Fig. 5
create a class only for `T_j`. `mark_classes` follows the text. The pseudocode alone
leaves some bad pebble unlabelled on 863 of the 7,078 placements above.

## What the implementation uses: capability at a junction

`trees.tree_classes`, the default, uses an equivalent characterization that is linear
time without case analysis. Call a fork (degree ≥ 3) or a composite vertex a *junction*.
Let `H(u, b)` be the number of empty vertices in the component of `T − u` that contains
the neighbour `b`. A token on `u` is **capable at junction `w`** if it can stand next to
`w` while `w` and one more neighbour of `w` are empty (for a composite `w`: while one more
neighbour is empty). This holds iff:

* `u = w` is a fork and two branches of `w` contain empty vertices, or `u = w` is
  composite; or
* `u ≠ w` and `H(u, b) ≥ d(u, w) + 1` for a fork, or `H(u, b) ≥ d(u, w)` for a composite,
  where `b` is the neighbour of `u` toward `w`.

The classes are the connected components of the bipartite relation "token is capable at
junction". Every condition of Lemma 8 of [AMPP] and of Lemma 9 of [2] is the special case
"both tokens of an adjacent pair are capable at the same junction". Observation 3 is the
case "the bad pebbles are capable at the junction `s` empties when it steps aside". We
have no written proof of the characterization. It agrees with labeled search on every tree
with at most 9 vertices, with `Mark` on random trees with composite vertices, and with
the oracle on every graph in [`validation.md`](validation.md).

**Linear time.** Write `slack = H(u, b) − 1 − d(u, w)`. Capability means `slack ≥ 0` at a
fork and `slack ≥ −1` at a composite, and slack drops by one per step away from `u`.

1. Two traversals (a rerooting DP) give, for every directed edge `a → b`, the best slack
   with which a token on `a`'s side arrives at `b`.
2. Each token is joined to the nearest junction it is capable at in each direction, and
   to the junction it sits on.
3. Consecutive junctions are joined when a token behind one of them is capable at both.
   Tokens on a junction or strictly between two junctions need no extra step, because
   their nearest junctions in the two directions are exactly those two.

The cost is `O(n)`, including at high-degree hubs (`tests/test_review_gaps.py`).
`_tree_classes_quadratic` implements the definition directly as a reference.
