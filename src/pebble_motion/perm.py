"""Permutations of ``range(m)`` and an exact, deterministic Schreier-Sims group.

A permutation is a tuple ``p`` with ``p[x]`` the image of ``x``. Composition follows
function notation: ``compose(p, q)`` applies ``q`` first, then ``p``, i.e.
``compose(p, q)[x] == p[q[x]]``.
"""

from __future__ import annotations

from math import factorial
from typing import Iterable, Sequence

Perm = tuple


def identity(m: int) -> Perm:
    return tuple(range(m))


def compose(p: Sequence[int], q: Sequence[int]) -> Perm:
    """``p o q``: apply ``q`` first, then ``p``."""
    return tuple(map(p.__getitem__, q))


def inverse(p: Sequence[int]) -> Perm:
    inv = [0] * len(p)
    for x, y in enumerate(p):
        inv[y] = x
    return tuple(inv)


def is_permutation(p: Sequence[int], m: int | None = None) -> bool:
    if m is not None and len(p) != m:
        return False
    return sorted(p) == list(range(len(p)))


def from_cycles(m: int, cycles: Iterable[Sequence[int]]) -> Perm:
    """Permutation of ``range(m)`` mapping ``c[k] -> c[k+1]`` (cyclically) for each cycle ``c``.

    Cycles are applied right to left when they overlap (``from_cycles(m, [a, b])`` is ``a o b``).
    """
    result = identity(m)
    for c in reversed([tuple(c) for c in cycles]):
        if len(set(c)) != len(c) or any(not 0 <= x < m for x in c):
            raise ValueError(f"bad cycle {c} for degree {m}")
        p = list(range(m))
        for k, x in enumerate(c):
            p[x] = c[(k + 1) % len(c)]
        result = compose(tuple(p), result)
    return result


def cycles_of(p: Sequence[int]) -> list[tuple]:
    """Non-trivial cycles of ``p``, each starting at its smallest point, sorted."""
    seen = [False] * len(p)
    out = []
    for x in range(len(p)):
        if seen[x]:
            continue
        c = [x]
        seen[x] = True
        y = p[x]
        while y != x:
            c.append(y)
            seen[y] = True
            y = p[y]
        if len(c) > 1:
            out.append(tuple(c))
    return out


def parity(p: Sequence[int]) -> int:
    """0 for an even permutation, 1 for an odd one."""
    return sum(len(c) - 1 for c in cycles_of(p)) & 1


def sign(p: Sequence[int]) -> int:
    """+1 for an even permutation, -1 for an odd one."""
    return -1 if parity(p) else 1


def transposition(m: int, a: int, b: int) -> Perm:
    p = list(range(m))
    p[a], p[b] = b, a
    return tuple(p)


class _Level:
    """One level of a stabilizer chain: base point, strong generators fixing earlier points,
    and the orbit of the base point with coset representatives ``reps[y][base] == y``."""

    __slots__ = ("base", "gens", "orbit", "reps", "inv_reps", "checked")

    def __init__(self, base: int, ident: Perm):
        self.base = base
        self.gens: list[Perm] = []
        self.orbit: list[int] = [base]  # insertion order; representatives never change
        self.reps: dict[int, Perm] = {base: ident}
        self.inv_reps: dict[int, Perm] = {base: ident}
        self.checked: set[tuple[int, int]] = set()  # (orbit index, gen index) Schreier pairs done

    def add_gen(self, g: Perm) -> None:
        self.gens.append(g)
        # Extend the orbit; existing points keep their representatives.
        reps, orbit = self.reps, self.orbit
        k = 0
        while k < len(orbit):
            y = orbit[k]
            uy = reps[y]
            for s in self.gens:
                z = s[y]
                if z not in reps:
                    u = compose(s, uy)
                    reps[z] = u
                    self.inv_reps[z] = inverse(u)
                    orbit.append(z)
            k += 1


class PermGroup:
    """Permutation group on ``range(degree)`` kept as a complete stabilizer chain.

    Deterministic Schreier-Sims (Holt's incremental variant): every Schreier generator is
    sifted, so membership tests and orders are exact.
    """

    def __init__(self, degree: int, generators: Iterable[Sequence[int]] = ()):
        if not isinstance(degree, int) or degree < 0:
            raise ValueError(f"degree must be a non-negative int, got {degree!r}")
        self.degree = degree
        self._ident = identity(degree)
        self._levels: list[_Level] = []
        self._gens: list[Perm] = []
        self._order = 1
        self._full = factorial(degree)
        for g in generators:
            self.add_generator(g)

    @property
    def generators(self) -> tuple:
        """Generators accepted so far (each one enlarged the group when it was added)."""
        return tuple(self._gens)

    @property
    def base(self) -> tuple:
        return tuple(L.base for L in self._levels)

    def order(self) -> int:
        return self._order

    def is_symmetric(self) -> bool:
        return self._order == self._full

    def is_alternating(self) -> bool:
        return self.degree >= 2 and 2 * self._order == self._full

    def _check(self, g: Sequence[int]) -> Perm:
        g = tuple(g)
        if not is_permutation(g, self.degree):
            raise ValueError(f"not a permutation of range({self.degree}): {g}")
        return g

    def _sift(self, g: Perm, start: int = 0) -> tuple[Perm, int]:
        """Strip ``g`` through levels ``start..``; return ``(residue, level reached)``."""
        levels = self._levels
        for i in range(start, len(levels)):
            L = levels[i]
            y = g[L.base]
            inv = L.inv_reps.get(y)
            if inv is None:
                return g, i
            if y != L.base:
                g = tuple(map(inv.__getitem__, g))
        return g, len(levels)

    def contains(self, g: Sequence[int]) -> bool:
        g = self._check(g)
        if self._order == self._full:
            return True
        if self.is_alternating() and parity(g) == 0:
            return True
        residue, _ = self._sift(g)
        return residue == self._ident

    __contains__ = contains

    def add_generator(self, g: Sequence[int]) -> bool:
        """Add ``g``; return True iff the group grew (members are rejected by one sift)."""
        g = self._check(g)
        if self._order == self._full:
            return False
        if self.is_alternating() and parity(g) == 0:
            return False
        residue, j = self._sift(g)
        if residue == self._ident:
            return False
        self._gens.append(g)
        self._insert(residue, -1, j)
        self._complete(j)
        self._order = 1
        for L in self._levels:
            self._order *= len(L.orbit)
        return True

    def _insert(self, h: Perm, lo: int, hi: int) -> None:
        """Add ``h`` (fixing the base points of levels < hi) to levels ``lo+1..hi``."""
        if hi == len(self._levels):
            b = next(x for x in range(self.degree) if h[x] != x)
            self._levels.append(_Level(b, self._ident))
        for t in range(lo + 1, hi + 1):
            self._levels[t].add_gen(h)

    def _complete(self, i: int) -> None:
        # Invariant: levels > i form a complete chain for the group they generate.
        levels = self._levels
        while i >= 0:
            L = levels[i]
            grew = False
            for a in range(len(L.orbit)):
                y = L.orbit[a]
                uy = L.reps[y]
                for s_idx in range(len(L.gens)):
                    if (a, s_idx) in L.checked:
                        continue
                    L.checked.add((a, s_idx))
                    s = L.gens[s_idx]
                    z = s[y]
                    # Schreier generator u_z^{-1} o s o u_y fixes the base point.
                    h = compose(L.inv_reps[z], compose(s, uy))
                    if h == self._ident:
                        continue
                    residue, j = self._sift(h, i + 1)
                    if residue != self._ident:
                        self._insert(residue, i, j)
                        i = j
                        grew = True
                        break
                if grew:
                    break
            if not grew:
                i -= 1

    def __repr__(self) -> str:
        return f"PermGroup(degree={self.degree}, order={self._order})"
