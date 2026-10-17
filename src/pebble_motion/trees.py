"""Equivalence classes of tokens on a tree, in linear time.

Two tokens are *equivalent* if they can trade places with no net effect on the
others (Auletta et al. 1999; Yu 2013, Sec. 4-5; Yu and Rus 2014, Sec. 4.4). Tokens
are ordinary pebbles, or *composite* tokens that stand for a whole class.

A vertex of degree >= 3 is a *fork*. A vertex may also be marked *composite* (pebble
motion with rotations): it stands for a fully occupied 2-edge-connected component and
always holds one token. Forks and composite vertices are *junctions*.

Characterization used here (validated exhaustively against labeled search, see
``docs/notes/tree-equivalence.md``). Let ``H(u, b)`` be the number of empty vertices
in the component of ``T - u`` that contains the neighbour ``b``. A token on ``u`` is
*capable* at a junction ``w`` if it can stand next to ``w`` while ``w`` and one more
neighbour of ``w`` are empty (for a composite ``w``: while one more neighbour is
empty). That happens iff

* ``u = w`` is a fork and two branches of ``w`` contain empty vertices, or ``u = w``
  is composite;
* ``u != w`` and ``H(u, b) >= d(u, w) + 1`` for a fork, ``>= d(u, w)`` for a
  composite, where ``b`` is the neighbour of ``u`` toward ``w``.

All tokens capable at the same junction form one class (they can be shuffled at the
junction), and classes are exactly the connected components of the bipartite
"capable at" relation. Writing ``slack = H(u, b) - 1 - d(u, w)``, capability means
``slack >= 0`` (fork) or ``>= -1`` (composite); slack drops by one per step, which
gives a linear algorithm: a rerooting pass computes the best slack arriving at every
vertex from every direction, each token is joined to the nearest junction it is
capable at in each direction, and consecutive junctions are joined when one token is
capable at both.
"""

from __future__ import annotations

from collections import deque
from typing import Sequence

_NEG = -(1 << 40)


class _DSU:
    __slots__ = ("parent",)

    def __init__(self, items):
        self.parent = {x: x for x in items}

    def find(self, x):
        p = self.parent
        root = x
        while p[root] != root:
            root = p[root]
        while p[x] != root:
            p[x], x = root, p[x]
        return root

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            if rb < ra:
                ra, rb = rb, ra
            self.parent[rb] = ra

    def classes(self, members):
        out = {}
        for x in members:
            out.setdefault(self.find(x), []).append(x)
        return sorted((sorted(g) for g in out.values()), key=lambda g: g[0])


class _TreeInfo:
    """Rooted tree with hole counts; ``H`` and nearest junctions in O(1)."""

    def __init__(self, adj: Sequence[Sequence[int]], occupant: Sequence[int], composite: Sequence[bool]):
        n = len(adj)
        self.n, self.adj, self.occ, self.comp = n, adj, occupant, composite
        for v in range(n):
            if composite[v] and occupant[v] < 0:
                raise ValueError(f"composite vertex {v} must be occupied")
        parent = [-1] * n
        order = []
        if n:
            parent[0] = 0
            dq = deque([0])
            while dq:
                v = dq.popleft()
                order.append(v)
                for w in adj[v]:
                    if parent[w] < 0:
                        parent[w] = v
                        dq.append(w)
        if len(order) != n or sum(len(a) for a in adj) != (2 * (n - 1) if n else 0):
            raise ValueError("the input is not a tree")
        holes = [1 if occupant[v] < 0 else 0 for v in range(n)]
        for v in reversed(order[1:]):
            holes[parent[v]] += holes[v]
        self.parent, self.order, self.holes_sub = parent, order, holes
        self.total_holes = holes[0] if n else 0
        self.junction = [composite[v] or len(adj[v]) >= 3 for v in range(n)]
        # slack threshold for being capable at a junction
        self.thr = [-1 if composite[v] else 0 for v in range(n)]
        self.cnt_nz = [sum(1 for x in adj[u] if self.H(u, x) >= 1) for u in range(n)]
        self.near = {}
        for u in range(n):
            for x in adj[u]:
                self._nearest(u, x)

    def H(self, u: int, x: int) -> int:
        """Empty vertices in the component of ``T - u`` containing the neighbour ``x``."""
        if x != u and self.parent[x] == u:
            return self.holes_sub[x]
        return self.total_holes - self.holes_sub[u]

    def _nearest(self, u: int, x: int):
        """Nearest junction seen from ``u`` through ``x``: ``(w, d)`` or ``None`` (a leaf)."""
        near = self.near
        if (u, x) in near:
            return near[(u, x)]
        chain = [(u, x)]
        while True:
            a, b = chain[-1]
            if self.junction[b] or len(self.adj[b]) == 1:
                res = (b, 1) if self.junction[b] else None
                break
            nb = self.adj[b]
            c = nb[0] if nb[0] != a else nb[1]
            if (b, c) in near:
                r = near[(b, c)]
                res = None if r is None else (r[0], r[1] + 1)
                break
            chain.append((b, c))
        for e in reversed(chain):
            near[e] = res
            if res is not None:
                res = (res[0], res[1] + 1)
        return near[(u, x)]

    def capable_here(self, u: int) -> bool:
        """The token on junction ``u`` is capable at ``u`` itself."""
        return self.comp[u] or (len(self.adj[u]) >= 3 and self.cnt_nz[u] >= 2)


def _validate(adj, occupant, composite):
    n = len(adj)
    if len(occupant) != n:
        raise ValueError("occupant must have one entry per vertex")
    composite = list(composite) if composite is not None else [False] * n
    if len(composite) != n:
        raise ValueError("composite must have one entry per vertex")
    toks = [t for t in occupant if t >= 0]
    if len(set(toks)) != len(toks):
        raise ValueError("a token occupies two vertices")
    return composite, toks


def tree_classes(adj: Sequence[Sequence[int]], occupant: Sequence[int],
                 composite: Sequence[bool] | None = None) -> list[list[int]]:
    """Partition the tokens on a tree into equivalence classes in O(n).

    ``adj`` is the adjacency of a tree on ``0..n-1``; ``occupant[v]`` is the token on
    ``v`` (a non-negative int) or ``-1``; ``composite`` optionally marks composite
    vertices. Returns the classes as sorted lists of tokens, ordered by smallest token.
    """
    composite, toks = _validate(adj, occupant, composite)
    n = len(adj)
    if n == 0:
        return []
    T = _TreeInfo(adj, occupant, composite)
    H, parent, order, thr = T.H, T.parent, T.order, T.thr
    J = lambda v: -1 - v  # DSU node of junction v (tokens are >= 0)
    dsu = _DSU(toks + [J(v) for v in range(n) if T.junction[v]])

    # best(a -> b): the largest slack with which a token on a's side of edge ab arrives at b.
    def own(a, b):
        return H(a, b) - 2 if occupant[a] >= 0 else _NEG

    down = [_NEG] * n  # best(v -> parent[v])
    for v in reversed(order[1:]):
        p = parent[v]
        val = own(v, p)
        for c in adj[v]:
            if c != p and down[c] - 1 > val:
                val = down[c] - 1
        down[v] = val
    up = [_NEG] * n  # best(parent[v] -> v)
    for a in order:
        kids = [c for c in adj[a] if c != parent[a] or a == 0]
        if a == 0:
            kids = list(adj[a])
        base = up[a] - 1 if a != 0 else _NEG
        top1 = top2 = _NEG
        arg1 = -1
        for c in kids:
            val = down[c] - 1
            if val > top1:
                top1, top2, arg1 = val, top1, c
            elif val > top2:
                top2 = val
        for v in kids:
            best = max(own(a, v), base, top2 if v == arg1 else top1)
            up[v] = best

    def best(a, b):
        return down[a] if parent[a] == b and a != b else up[b]

    # Tokens: join the junction they sit on, and the nearest junction in each direction.
    for u in range(n):
        x = occupant[u]
        if x < 0:
            continue
        if T.junction[u] and T.capable_here(u):
            dsu.union(x, J(u))
        for b in adj[u]:
            r = T.near[(u, b)]
            if r is not None and H(u, b) - 1 - r[1] >= thr[r[0]]:
                dsu.union(x, J(r[0]))

    # Consecutive junctions w1 - ... - w2: join them if a token behind one of them (seen
    # from the other) is capable at both. Tokens on w1, w2 or strictly between them were
    # already joined to both above: their nearest junctions in the two directions are w1, w2.
    top = {}  # junction -> (best, argmax neighbour, second best) of best(c -> w) over neighbours

    def behind(w, exclude):
        if w not in top:
            b1 = b2 = _NEG
            arg = -1
            for c in adj[w]:
                val = best(c, w)
                if val > b1:
                    b1, b2, arg = val, b1, c
                elif val > b2:
                    b2 = val
            top[w] = (b1, arg, b2)
        b1, arg, b2 = top[w]
        return b2 if exclude == arg else b1

    for w1 in range(n):
        if not T.junction[w1]:
            continue
        for p1 in adj[w1]:
            path = [w1, p1]
            while not T.junction[path[-1]] and len(adj[path[-1]]) == 2:
                a, b = path[-2], path[-1]
                nb = adj[b]
                path.append(nb[0] if nb[0] != a else nb[1])
            w2 = path[-1]
            if not T.junction[w2] or w2 < w1:
                continue  # dead end, or handled from the other side
            ell = len(path) - 1
            if behind(w1, p1) - ell >= thr[w2] or behind(w2, path[-2]) - ell >= thr[w1]:
                dsu.union(J(w1), J(w2))
    return dsu.classes(toks)


def _tree_classes_quadratic(adj, occupant, composite=None):
    """Reference implementation of the same characterization in O(n^2)."""
    composite, toks = _validate(adj, occupant, composite)
    n = len(adj)
    if n == 0:
        return []
    T = _TreeInfo(adj, occupant, composite)
    J = lambda v: -1 - v
    dsu = _DSU(toks + [J(v) for v in range(n) if T.junction[v]])
    for u in range(n):
        x = occupant[u]
        if x < 0:
            continue
        if T.junction[u] and T.capable_here(u):
            dsu.union(x, J(u))
        for b in adj[u]:
            hb = T.H(u, b)
            dist = {u: 0, b: 1}
            dq = deque([b])
            while dq:
                w = dq.popleft()
                d = dist[w]
                if T.junction[w] and hb - 1 - d >= T.thr[w]:
                    dsu.union(x, J(w))
                if d >= hb:
                    continue
                for y in adj[w]:
                    if y not in dist:
                        dist[y] = d + 1
                        dq.append(y)
    return dsu.classes(toks)


def _adjacent_pair_ok(T: _TreeInfo, u: int, v: int, path: list) -> bool:
    """Lemma 8 of Auletta et al. (1999) for two pebbles joined by the pebble-free ``path``;
    with composite vertices, Lemma 9 of Yu and Rus (2014), conditions 6-7 read with "and"."""

    def endpoint(x, a):
        h_a = T.H(x, a)
        outside = T.total_holes - h_a
        if T.comp[x]:
            if outside >= 1:                                       # Yu-Rus cond. 8
                return True
        elif len(T.adj[x]) >= 3 and T.cnt_nz[x] >= 2 and outside >= 2:
            return True                                            # cond. 4 (Yu-Rus cond. 6)
        for y in T.adj[x]:                                         # cond. 2 (Yu-Rus 2 and 4)
            r = T.near[(x, y)] if y != a else None
            if r is not None and T.H(x, y) >= r[1] + (1 if T.comp[r[0]] else 2):
                return True
        return False

    if endpoint(u, path[1]) or endpoint(v, path[-2]):
        return True
    for k in range(1, len(path) - 1):                              # cond. 1: interior fork
        w = path[k]
        if len(T.adj[w]) >= 3:
            ha, hb = T.H(w, path[k - 1]), T.H(w, path[k + 1])
            if T.total_holes - 1 - ha - hb >= 1 or (ha >= 1 and hb >= 1):
                return True
    return False


def mark_classes(adj: Sequence[Sequence[int]], occupant: Sequence[int],
                 composite: Sequence[bool] | None = None, _text_case3: bool = True) -> list[list[int]]:
    """Algorithm Mark of Auletta et al. (1999, Sec. 5, Fig. 5), as used on the skeleton tree
    by Yu and Rus (2014, Sec. 4.4); a reference for :func:`tree_classes`.

    The tree is rooted at a pebble and traversed by levels. When pebble ``s`` is visited, every
    pebble ``v`` below it with a pebble-free path ``s ~ v`` (``seen``) joins ``s``'s class if the
    adjacent-pair test passes; the others ("bad") are labelled by the cases of Fig. 5. Fig. 5 omits
    one subcase that the paper's text covers (Case III when ``s`` has degree 2: the bad pebbles of
    the one-hole subtree form a class of their own); it is included. Requires at least two holes.
    Quadratic in the worst case (the test walks the path).
    """
    composite, toks = _validate(adj, occupant, composite)
    n = len(adj)
    occ_v = [v for v in range(n) if occupant[v] >= 0]
    if not occ_v:
        return []
    T = _TreeInfo(adj, occupant, composite)
    if T.total_holes < 2:
        return [[t] for t in sorted(toks)]
    root = occ_v[0]
    parent = {root: root}
    order = [root]
    for x in order:
        for y in adj[x]:
            if y not in parent:
                parent[y] = x
                order.append(y)
    label = {root: 0}
    fresh = [1]

    def new():
        fresh[0] += 1
        return fresh[0] - 1

    for s in order:
        if occupant[s] < 0:
            continue
        up = parent[s] if s != root else None
        z = None  # the parent pebble of s
        if s != root:
            z = parent[s]
            while occupant[z] < 0:
                z = parent[z]
        bad = {}
        for b in adj[s]:
            if b == up:
                continue
            if occupant[b] >= 0:                      # seen(T_b): pebbles reached by empty paths
                seen = [(b, [s, b])]
            else:
                seen, back, dq = [], {b: s}, deque([b])
                while dq:
                    x = dq.popleft()
                    for y in adj[x]:
                        if y == back[x] or y in back:
                            continue
                        back[y] = x
                        if occupant[y] >= 0:
                            path = [y]
                            while path[-1] != s:
                                path.append(back[path[-1]])
                            seen.append((y, path[::-1]))
                        else:
                            dq.append(y)
            for v, path in seen:
                if _adjacent_pair_ok(T, s, v, path):
                    label[v] = label[s]
                else:
                    bad.setdefault(b, []).append(v)
        if not bad:
            continue
        nonfull = [b for b in adj[s] if T.H(s, b) >= 1]
        one_hole = [b for b in adj[s] if T.H(s, b) == 1]
        if len(nonfull) == 1:                         # Fig. 5, lines 03-10
            j = nonfull[0]
            if j != up:
                outside = [v for b, vs in bad.items() if b != j for v in vs]
                c = label[z] if z is not None else (new() if outside else None)
                for v in outside:
                    label[v] = c
                if j in bad:
                    c = new()
                    for v in bad[j]:
                        label[v] = c
            else:
                c = new()
                for vs in bad.values():
                    for v in vs:
                        label[v] = c
        elif len(one_hole) >= 2:                      # lines 11-14
            for b in one_hole[:2]:
                if b != up and b in bad:
                    c = new()
                    for v in bad[b]:
                        label[v] = c
        elif len(nonfull) == 2:                       # lines 15-17
            j = max(nonfull, key=lambda b: T.H(s, b))
            if j != up and j in bad:
                c = new()
                for v in bad[j]:
                    label[v] = c
        for vs in bad.values():                       # Case III, deg(s) = 2 (text only)
            rest = [v for v in vs if v not in label]
            if rest and not _text_case3:
                raise LookupError("Fig. 5 leaves a bad pebble unlabelled")
            if rest:
                c = new()
                for v in rest:
                    label[v] = c
    groups = {}
    for v in occ_v:
        groups.setdefault(label[v], []).append(occupant[v])
    return sorted((sorted(g) for g in groups.values()), key=lambda g: g[0])
