"""Tree equivalence classes against labeled search, and linear vs quadratic."""

import itertools
import random
from collections import deque

import pytest

from pebble_motion.trees import _tree_classes_quadratic, tree_classes


def _all_trees(n):
    """All labeled trees on n vertices via Pruefer sequences (n <= 6 keeps this small)."""
    if n == 1:
        yield [[]]
        return
    if n == 2:
        yield [[1], [0]]
        return
    for seq in itertools.product(range(n), repeat=n - 2):
        degree = [1] * n
        for x in seq:
            degree[x] += 1
        adj = [[] for _ in range(n)]
        for x in seq:
            leaf = next(i for i in range(n) if degree[i] == 1)
            adj[leaf].append(x)
            adj[x].append(leaf)
            degree[leaf] -= 1
            degree[x] -= 1
        u, v = [i for i in range(n) if degree[i] == 1]
        adj[u].append(v)
        adj[v].append(u)
        yield [sorted(a) for a in adj]


def _bfs_classes(adj, occ):
    """Labeled BFS: pebble i starts on occ[i]; i ~ j iff the swapped configuration is reachable."""
    start = tuple(occ)
    seen = {start}
    dq = deque([start])
    while dq:
        c = dq.popleft()
        busy = set(c)
        for i, u in enumerate(c):
            for v in adj[u]:
                if v not in busy:
                    nc = c[:i] + (v,) + c[i + 1:]
                    if nc not in seen:
                        seen.add(nc)
                        dq.append(nc)
    p = len(start)
    parent = list(range(p))

    def find(x):
        while parent[x] != x:
            x = parent[x]
        return x
    for i in range(p):
        for j in range(i + 1, p):
            c = list(start)
            c[i], c[j] = c[j], c[i]
            if tuple(c) in seen:
                parent[find(j)] = find(i)
    groups = {}
    for i in range(p):
        groups.setdefault(find(i), []).append(i)
    return sorted((sorted(g) for g in groups.values()), key=lambda g: g[0])


@pytest.mark.parametrize("n", range(1, 7))
def test_exhaustive_against_labeled_search(n):
    """Every labeled tree on n <= 6 vertices and every occupied set."""
    seen_shapes = set()
    for adj in _all_trees(n):
        key = tuple(tuple(a) for a in adj)
        if key in seen_shapes:
            continue
        seen_shapes.add(key)
        for p in range(n + 1):
            for occ in itertools.combinations(range(n), p):
                occupant = [-1] * n
                for i, v in enumerate(occ):
                    occupant[v] = i
                truth = _bfs_classes(adj, list(occ)) if p else []
                assert tree_classes(adj, occupant) == truth, (adj, occ)


def test_pebble_on_fork_steps_aside():
    """Leaves 3 and 4 of fork 0 swap although the pebble on the fork is not equivalent
    to them: it steps into the leg 0-1-2. Adjacent-pair closure misses this."""
    adj = [[1, 3, 4], [0, 2], [1], [0], [0]]
    occupant = [0, -1, -1, 1, 2]
    assert tree_classes(adj, occupant) == [[0], [1, 2]]


def test_linear_matches_quadratic_with_composites():
    rng = random.Random(2024)
    for _ in range(1500):
        n = rng.randint(1, 50)
        adj = [[] for _ in range(n)]
        for v in range(1, n):
            u = rng.randrange(v)
            adj[u].append(v)
            adj[v].append(u)
        perm = list(range(n))
        rng.shuffle(perm)
        adj2 = [[] for _ in range(n)]
        for u in range(n):
            for v in adj[u]:
                adj2[perm[u]].append(perm[v])
        adj = [sorted(a) for a in adj2]
        comp = [rng.random() < 0.15 for _ in range(n)]
        dens = rng.random()
        occupant, t = [-1] * n, 0
        for v in range(n):
            if comp[v] or rng.random() < dens:
                occupant[v] = t
                t += 1
        assert tree_classes(adj, occupant, comp) == _tree_classes_quadratic(adj, occupant, comp)


def test_input_validation():
    with pytest.raises(ValueError):
        tree_classes([[1], [0, 2], [1, 0]], [-1, -1, -1])  # not a tree
    with pytest.raises(ValueError):
        tree_classes([[1], [0]], [-1, 0], [True, False])  # empty composite vertex
    with pytest.raises(ValueError):
        tree_classes([[1], [0]], [0, 0])


@pytest.mark.parametrize("n", range(2, 7))
def test_mark_matches_labeled_search(n):
    """Auletta et al.'s Mark (with the Case III subcase from the text) on every tree <= 6."""
    from pebble_motion.trees import mark_classes
    seen_shapes = set()
    for adj in _all_trees(n):
        key = tuple(tuple(a) for a in adj)
        if key in seen_shapes:
            continue
        seen_shapes.add(key)
        for p in range(1, n - 1):
            for occ in itertools.combinations(range(n), p):
                occupant = [-1] * n
                for i, v in enumerate(occ):
                    occupant[v] = i
                assert mark_classes(adj, occupant) == _bfs_classes(adj, list(occ)), (adj, occ)


def test_mark_matches_tree_classes_with_composites():
    from pebble_motion.trees import mark_classes
    rng = random.Random(77)
    for _ in range(1500):
        n = rng.randint(2, 40)
        adj = [[] for _ in range(n)]
        for v in range(1, n):
            u = rng.randrange(v)
            adj[u].append(v)
            adj[v].append(u)
        adj = [sorted(a) for a in adj]
        comp = [rng.random() < 0.15 for _ in range(n)]
        occupant, t = [-1] * n, 0
        dens = rng.random()
        for v in range(n):
            if comp[v] or rng.random() < dens:
                occupant[v] = t
                t += 1
        if n - t < 2:
            continue
        assert mark_classes(adj, occupant, comp) == tree_classes(adj, occupant, comp)
