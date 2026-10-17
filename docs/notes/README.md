# Notes on the papers

While reimplementing both papers we checked every case of both tests against an exact
oracle (Schreier–Sims over the unlabeled configuration graph, see
[`validation.md`](validation.md)). The algorithms are right in substance and every main
result stands. A few statements, though, are wrong or ambiguous as printed. Items 1–4
have minimal reproductions in [`reproduce.py`](reproduce.py), and
`tests/test_paper_notes.py` keeps them true. Item 5 is a clarification. The corrected
manuscripts are in [`../../updated-papers/`](../../updated-papers/).

```
python docs/notes/reproduce.py
```

[1] J. Yu, *A linear time algorithm for the feasibility of pebble motion on graphs*,
arXiv:1301.2342, 2013.
[2] J. Yu and D. Rus, *Pebble motion on graphs with rotations: efficient feasibility
tests and planning algorithms*, WAFR 2014, STAR 107, 2015.
[AMPP] V. Auletta, A. Monti, M. Parente, P. Persiano, *A linear-time algorithm for the
feasibility of pebble motion on trees*, Algorithmica 23, 1999.

| # | where | what | effect | here |
|---|---|---|---|---|
| 1 | [1] Thm 3 (our shorter proof of [AMPP] Thm 3) | when a surplus queue fills a deficit queue, relative to the vertex's own pebble, is unspecified; doing it first yields an unreachable configuration | can turn an infeasible instance into "feasible" | [theorem3-queue-order.md](theorem3-queue-order.md) |
| 2 | [1] Lemma 6, item 2 | "not a cycle, not θ0, p ≤ n−1 ⇒ always feasible" omits "not bipartite" | the 15-puzzle contradicts it | [lemma6-bipartite.md](lemma6-bipartite.md) |
| 3 | [1] Sec. 3; [2] Lemma 4 | the cycle criterion `s_i = d_((i+k) mod k)` (or `mod p`) compares pebble labels instead of cyclic order | wrong on valid instances | [cycle-criterion.md](cycle-criterion.md) |
| 4 | [2] Lemma 9, conditions 6–7 | "or" should be "and", as in [AMPP] Lemma 8 | declares non-equivalent pebbles equivalent | [lemma9-conditions.md](lemma9-conditions.md) |
| 5 | [1] Thms 8, 10 | the one-hole case is described informally (moving the hole between MTECs) | none found, but hard to implement as stated | [pmg-one-hole.md](pmg-one-hole.md) |

Items 1–4 are fixed in this implementation, and item 5 is made precise. Every fix is
checked against the oracle.

## Notes for implementers

These are not errors in [1] or [2], but they are easy to get wrong.
[`tree-equivalence.md`](tree-equivalence.md) has the details.

* **Equivalence classes on a tree are not path-convex.** A pebble sitting between two
  others can step aside and let them swap. So taking the transitive closure of the
  adjacent-pair test (Lemma 8 of [AMPP], Lemma 9 of [2]) is not enough. Algorithm `Mark`
  of [AMPP] handles this through its Observations 1–4, and [2] uses `Mark` unchanged.
  With the Lemma 9 correction above, `Mark` is exact in every check we ran.
* **[AMPP] Fig. 5 omits one subcase.** The text of Case III (vertex of degree 2, two
  nonfull trees with one and with two or more holes) puts the bad pebbles of each tree in
  their own class. Lines 15–17 of the pseudocode label only one of them.
