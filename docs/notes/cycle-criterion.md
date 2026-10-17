# The cycle criterion compares labels, not cyclic order

**Where.** Section 3 of [1]: "I is feasible if and only if `s_i = d_((i+k) mod k)` for
some fixed natural number k." Lemma 4 of [2]: "… if and only if `s_i = d_((i+k) mod p)`."

**Problem.** `mod k` is a typo for `mod p`. More importantly, the formula, read
literally, compares the vertex of pebble `i` in `S` with the vertex of pebble `i + k` in
`D`. That is a statement about how the pebbles happen to be *numbered*. The intended
invariant is that pebbles never pass each other on a cycle: reading the occupied vertices
around the cycle, the sequence of pebbles in `D` must be a rotation of the sequence in
`S`. The two agree only when the labels already follow the cycle order.

**Reproduction** (5-cycle, 4 pebbles, same occupied vertices):

```
5-cycle, S = (0, 1, 3, 2), D = (1, 2, 0, 3): formula says False, truth True, our test True
5-cycle, S = (0, 1, 4, 2), D = (1, 2, 0, 4): formula says False, truth True, our test True
```

**Corrected statement.** Let `u_0, …, u_(p−1)` be the occupied vertices in cyclic order,
let `a_t = S⁻¹(u_t)` and let `b_t = D⁻¹(u_t)`. Then the instance is feasible iff
`b_t = a_((t+k) mod p)` for some fixed `k` and all `t`. The same holds with rotations
when `p = n` (`_shared.cyclic_shift`).
