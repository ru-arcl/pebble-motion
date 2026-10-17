# Lemma 6, item 2: a missing "not bipartite"

**Where.** Lemma 6 of [1]: "Let I = (G, S, Π) be a PPG instance in which G is a
2-connected graph. … I is always feasible if: 1. G is not a cycle and p ≤ n − 2, or
2. G is not a cycle, not the θ0 graph, and p ≤ n − 1."

**Problem.** Item 2 is false for bipartite graphs. By Wilson's theorem, a 2-connected
bipartite graph other than a cycle, with one hole, reaches only the *even* permutations.
The 15-puzzle is the classic counterexample. The paragraph just before the lemma states
the bipartite exception correctly; only the lemma drops it.

**Reproduction.**

```
2x3 grid, S = (0, 1, 2, 3, 4)  D = (1, 0, 2, 3, 4)
Lemma 6 item 2 says: feasible;  truth: False ; our test: False (the permutation required on block [0, 1, 2, 3, 4, 5] is odd, but the block is bipartite)
```

**Corrected statement.** Item 2: *G is not a cycle, not bipartite, not θ0, and
p ≤ n − 1.* The bipartite one-hole case needs the parity check, as the text before the
lemma says. Our one-hole test (`pmg.one_hole_case`) applies that check block by block.
The `fifteen` example (Loyd's 14–15 swap) exercises it.
