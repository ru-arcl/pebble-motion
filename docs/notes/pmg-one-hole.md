# One hole without rotations: Theorems 8 and 10 of [1], made precise

**Where.** Theorem 8 (second half) and Theorem 10 of [1] decide the case `p = n − 1`.
They check the instance restricted to each MTEC (or block) that contains the hole. To
reach the other MTECs, they "update S to S′ such that another MTEC … will now have one
unoccupied vertex", apply the same movements to `D`, and repeat. Finally they require
`s_i = d_i` for "the rest of the pebbles".

**Why we restate it.** Both "the instance restricted to an MTEC" and "the rest of the
pebbles" depend on where the hole is. Pebbles also shift by one position along every
bridge path the hole crosses. The argument is sound, but as written it does not pin
down an algorithm. We found no wrong verdict that follows from it.

**Precise version (`pmg.one_hole_case`).** After the Theorem 3 reduction the hole sits
on the same vertex `h` in `S'` and `D`. Every closed walk of the hole is a product of
loops around fundamental cycles, and every such loop stays inside one block. So the
reachable position permutations form the direct product, over the blocks `B` with at
least three vertices, of Wilson's puzzle group of `B`. That group acts on `B − {r_B}`,
where `r_B` is the vertex of `B` nearest to `h`. Every position outside these sets is
fixed. Per block:

| block | allowed permutations of `B − {r_B}` |
|---|---|
| cycle | cyclic shifts (`|B| − 1` of them) |
| θ0 | the order-120 group (PGL(2,5)), computed by brute force on 7 vertices |
| bipartite, not a cycle | even permutations |
| anything else | all permutations |

The sets `B − {r_B}` are pairwise disjoint, so the test is linear. With rotations
(Proposition 3 of [2]) the structure is different: classes grow from the hole's TECC
(`pmr.one_hole_case`).
