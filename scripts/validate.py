"""Check the linear-time tests against the exact oracle at scale.

    python scripts/validate.py atlas --max-n 7        # every connected graph, every occupied set
    python scripts/validate.py random --count 60000 --max-n 18 --seed 11
    python scripts/validate.py trees --max-n 9        # tree classes and Mark vs labeled search
    python scripts/validate.py mark --count 1500 --max-n 16 --seed 5   # Mark on skeleton trees

Requires networkx (for the graph atlas and tree enumeration). Prints one summary line per
mode; any disagreement is printed and makes the exit status non-zero.
"""

from __future__ import annotations

import argparse
import itertools
import os
import random
import sys
import time
from collections import deque
from math import comb

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from pebble_motion import Graph, equivalence_classes, feasible  # noqa: E402
from pebble_motion.oracle import ConfigurationGroup, OracleLimitExceeded, group_classes  # noqa: E402
from pebble_motion.trees import mark_classes, tree_classes  # noqa: E402


def atlas(args):
    import networkx as nx
    rng = random.Random(args.seed)
    graphs = [g for g in nx.graph_atlas_g()[1:] if g.number_of_nodes() <= args.max_n and nx.is_connected(g)]
    bad = 0
    for rot in (False, True):
        t0, classes, goals = time.time(), 0, 0
        for g in graphs:
            G = Graph(g.number_of_nodes(), list(g.edges()))
            for p in range(G.n + 1):
                for occ in itertools.combinations(range(G.n), p):
                    S = list(occ)
                    rng.shuffle(S)
                    cg = ConfigurationGroup(G, S, rot)
                    if equivalence_classes(G, S, rot) != group_classes(G, S, rot):
                        bad += 1
                        print("CLASSES", G.edges, S, rot)
                    classes += 1
                    for _ in range(args.goals):
                        D = rng.sample(S, p) if rng.random() < 0.7 else rng.sample(range(G.n), p)
                        if feasible(G, S, D, rot).feasible != cg.reachable(S, D):
                            bad += 1
                            print("VERDICT", G.edges, S, D, rot)
                        goals += 1
        print(f"atlas rotations={rot}: {len(graphs)} connected graphs (n <= {args.max_n}), "
              f"{classes} class checks, {goals} goal checks, {bad} disagreements, {time.time() - t0:.0f} s")
    return bad


def _structured(rng, nmax):
    """Random 2-edge-connected rooms (cycles, chords, cycles sharing a vertex, theta-0) joined by trees."""
    while True:
        es, vs, nxt = [], [], 0
        for _ in range(rng.choice([0, 1, 1, 2, 2, 3])):
            L = rng.randint(3, 6)
            room = list(range(nxt, nxt + L))
            es += [(room[i], room[(i + 1) % L]) for i in range(L)]
            r = rng.random()
            if r < 0.3 and L >= 4:
                a, b = rng.sample(range(L), 2)
                if (a - b) % L not in (1, L - 1):
                    es.append((room[a], room[b]))
            elif r < 0.5:
                extra = list(range(nxt + L, nxt + L + rng.randint(2, 3)))
                cyc = [room[0]] + extra
                es += [(cyc[i], cyc[(i + 1) % len(cyc)]) for i in range(len(cyc))]
                room += extra
            elif r < 0.6 and L == 6:          # theta-0: a vertex joined to opposite hexagon vertices
                es += [(room[0], nxt + L), (room[3], nxt + L)]
                room.append(nxt + L)
            nxt += len(room)
            vs += room
        for _ in range(rng.randint(0 if vs else 2, 6)):
            if vs:
                es.append((rng.choice(vs), nxt))
            vs.append(nxt)
            nxt += 1
        n = nxt
        if not 2 <= n <= nmax:
            continue
        comp = list(range(n))

        def find(x):
            while comp[x] != x:
                x = comp[x]
            return x
        for a, b in es:
            comp[find(a)] = find(b)
        roots = sorted({find(v) for v in range(n)})
        for r1, r2 in zip(roots, roots[1:]):
            a = rng.choice([v for v in range(n) if find(v) == find(r1)])
            b = rng.choice([v for v in range(n) if find(v) == find(r2)])
            es.append((a, b))
            comp[find(a)] = find(b)
        es = sorted({(min(a, b), max(a, b)) for a, b in es})
        perm = list(range(n))
        rng.shuffle(perm)
        return Graph(n, [(perm[a], perm[b]) for a, b in es])


def random_instances(args):
    bad = 0
    for rot in (False, True):
        rng = random.Random(args.seed)
        t0, cases, done = time.time(), {}, 0
        while done < args.count:
            G = _structured(rng, args.max_n)
            p = rng.randint(1, G.n)
            if comb(G.n, p) > 120_000:
                continue
            S = rng.sample(range(G.n), p)
            mode = rng.random()
            if mode < 0.5:
                D = rng.sample(S, p)
            elif mode < 0.8:
                D = rng.sample(range(G.n), p)
            else:
                D = list(S)
                if p >= 2:
                    i, j = rng.sample(range(p), 2)
                    D[i], D[j] = D[j], D[i]
            try:
                cg = ConfigurationGroup(G, S, rot)
            except OracleLimitExceeded:
                continue
            v = feasible(G, S, D, rot)
            if v.feasible != cg.reachable(S, D):
                bad += 1
                print("VERDICT", G.n, G.edges, S, D, rot, v.case)
            if done % 4 == 0 and equivalence_classes(G, S, rot) != group_classes(G, S, rot):
                bad += 1
                print("CLASSES", G.n, G.edges, S, rot)
            cases[(v.case, v.feasible)] = cases.get((v.case, v.feasible), 0) + 1
            done += 1
        summary = ", ".join(f"{c}:{'T' if f else 'F'}={k}" for (c, f), k in sorted(cases.items()))
        print(f"random rotations={rot}: {done} instances (n <= {args.max_n}), {bad} disagreements, "
              f"{time.time() - t0:.0f} s\n  {summary}")
    return bad


def trees(args):
    import networkx as nx
    bad, total, t0 = 0, 0, time.time()
    for n in range(1, args.max_n + 1):
        shapes = nx.nonisomorphic_trees(n) if n > 1 else [nx.empty_graph(1)]
        for T in shapes:
            adj = [sorted(T.neighbors(v)) for v in range(n)]
            for p in range(n + 1):
                for occ in itertools.combinations(range(n), p):
                    occupant = [-1] * n
                    for i, v in enumerate(occ):
                        occupant[v] = i
                    truth = _bfs_classes(adj, occ)
                    if tree_classes(adj, occupant) != truth:
                        bad += 1
                        print("TREE", sorted(T.edges()), occ)
                    if n - p >= 2 and mark_classes(adj, occupant) != truth:
                        bad += 1
                        print("MARK", sorted(T.edges()), occ)
                    total += 1
    print(f"trees: every tree with n <= {args.max_n}, every occupied set: {total} configurations "
          f"(tree_classes; Mark where >= 2 holes), {bad} disagreements, {time.time() - t0:.0f} s")
    return bad


def mark_skeleton(args):
    """Yu-Rus Sec. 4.4 as printed: Mark on the skeleton tree (composite vertices), against the oracle."""
    import pebble_motion._shared as shared
    rng = random.Random(args.seed)
    done = bad = 0
    t0 = time.time()
    while done < args.count:
        G = _structured(rng, args.max_n)
        p = rng.randint(1, G.n)
        if comb(G.n, p) > 60_000:
            continue
        S = rng.sample(range(G.n), p)
        if feasible(G, S, S, True).case != "skeleton":
            continue
        D = rng.sample(S, p)
        truth_cls = group_classes(G, S, True)
        truth = ConfigurationGroup(G, S, True).reachable(S, D)
        shared.tree_classes = mark_classes
        try:
            cls, ok = equivalence_classes(G, S, True), feasible(G, S, D, True).feasible
        finally:
            shared.tree_classes = tree_classes
        if cls != truth_cls or ok != truth:
            bad += 1
            print("MARK-SKELETON", G.n, G.edges, S, D)
        done += 1
    print(f"mark: {done} random instances in the skeleton case of rotations (n <= {args.max_n}), Mark with "
          f"corrected Lemma 9 vs oracle: {bad} disagreements, {time.time() - t0:.0f} s")
    return bad


def _bfs_classes(adj, occ):
    start = tuple(occ)
    seen, dq = {start}, deque([start])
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
    cls = list(range(p))
    for i in range(p):
        for j in range(i + 1, p):
            c = list(start)
            c[i], c[j] = c[j], c[i]
            if tuple(c) in seen:
                a, b = cls[i], cls[j]
                cls = [a if x == b else x for x in cls]
    groups = {}
    for i in range(p):
        groups.setdefault(cls[i], []).append(i)
    return sorted(groups.values(), key=lambda g: g[0])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["atlas", "random", "trees", "mark"])
    ap.add_argument("--max-n", type=int, default=7)
    ap.add_argument("--count", type=int, default=10000)
    ap.add_argument("--goals", type=int, default=3)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    bad = {"atlas": atlas, "random": random_instances, "trees": trees, "mark": mark_skeleton}[args.what](args)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
