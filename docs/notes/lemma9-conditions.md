# Lemma 9 of [2]: conditions 6–7 need "and"

**Where.** Lemma 9 of [2] lists nine conditions under which two adjacent pebbles `p1`
(on `u`) and `p2` (on `v`) of the skeleton tree are equivalent. Condition 6 reads:
"Vertex u is a fork vertex. Then at least two trees of F(u) has empty vertices **or**
there are at least two empty vertices outside T(u, v)." Condition 7 is the same with `u`
and `v` exchanged.

**Problem.** With "or" the condition is too weak. A swap at the fork `u` needs `p1` to
step into one branch and a second empty neighbour of `u` at the same time. That takes
two empty vertices outside `T(u, v)`, and it takes empty vertices in two different
branches of `u`, one of which may be `T(u, v)` itself.

**Reproduction.** A spider with centre `u = 0`: leaves `b = 1` (empty) and `c = 2`, and a
leg `0 – x – v` with `x = 3` empty and `v = 4`. Pebble 0 is on `u`, pebble 1 on `v` and
pebble 2 on `c`:

```
pebbles 0 (on fork u) and 1 (on v) are adjacent; T(u,v) = {x, v} and {b} both have holes, so condition 6 as printed says they are equivalent
truth (oracle classes): [[0, 2], [1]] ; ours: [[0, 2], [1]]
```

**Corrected condition 6.** *u is a fork, at least two trees of F(u) contain empty
vertices, **and** at least two empty vertices lie outside T(u, v).* This is condition 4 of
Lemma 8 of Auletta et al., which Lemma 9 adapts: "Vertex u has degree greater than 2 and,
denoting by A1 the tree of F(u) that contains v, we have that at least two trees of F(u)
are not full **and** at least two holes are outside of A1." So "or" is a transcription
error. We checked it exhaustively on
every tree with at most 8 vertices and every placement with at least two pebbles and two
holes, 7,078 configurations in all, against labeled breadth-first search
(`python docs/notes/reproduce.py --exhaustive`):

```
condition 6 with 'or':  1992 pairs declared equivalent that are not
condition 6 with 'and': 0 such pairs; 0 equivalent adjacent pairs missed
```

**The other conditions.** Read with "full" meaning "has no empty vertex", conditions 1–5,
8 and 9 agree with what we derive in [`tree-equivalence.md`](tree-equivalence.md):

* 1: interior fork;
* 4–5: `d(w, u) + 2` empty vertices for a fork beyond `u`;
* 2–3: `d(w, u) + 1` for a composite vertex beyond `u`;
* 8–9: one empty vertex in another branch of a composite endpoint.

With "and", `Mark` on the skeleton tree is exact in every check we ran
(`python scripts/validate.py mark`); with "or" it merges classes that must stay apart, as in
the spider above.
