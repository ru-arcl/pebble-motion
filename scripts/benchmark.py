"""Time the feasibility tests on large random graphs (linear-time check).

    python scripts/benchmark.py                 # n = 1e3 .. 1e5
    python scripts/benchmark.py --max-exp 6     # up to 1e6 vertices (about two minutes)
    python scripts/benchmark.py --calls         # also count Python-level calls per vertex

Graphs: random trees of "rooms" (cycles of length 3-8, some with a chord) and single
vertices joined by bridges, plus two hub families (one vertex joined to many forks or to
many triangles), which stress high-degree junctions. For each size we time ``feasible``
for a few pebble counts that land in different cases of the analysis.
"""

from __future__ import annotations

import argparse
import cProfile
import os
import pstats
import random
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from pebble_motion import Graph, feasible  # noqa: E402


def rooms_graph(n_target: int, rng: random.Random) -> Graph:
    edges, n = [], 1
    while n < n_target:
        anchor = rng.randrange(n)
        if rng.random() < 0.3 and n + 8 <= n_target:
            L = rng.randint(3, 8)
            room = list(range(n, n + L))
            edges += [(room[i], room[(i + 1) % L]) for i in range(L)]
            if L >= 5 and rng.random() < 0.5:
                edges.append((room[0], room[L // 2]))
            edges.append((anchor, rng.choice(room)))
            n += L
        else:
            edges.append((anchor, n))
            n += 1
    perm = list(range(n))
    rng.shuffle(perm)
    return Graph(n, [(perm[a], perm[b]) for a, b in edges])


def hub_graph(n_target: int, kind: str) -> Graph:
    """Vertex 0 joined to many forks (each with two leaves) or to many triangles."""
    edges, n = [], 1
    while n + 3 <= n_target:
        a = n
        edges += [(0, a), (a, a + 1), (a, a + 2)] if kind == "forks" else [(0, a), (a, a + 1), (a + 1, a + 2), (a + 2, a)]
        n += 3
    return Graph(n, edges)


def timed(G, S, D, rot, calls):
    if calls:
        pr = cProfile.Profile()
        pr.enable()
    t0 = time.perf_counter()
    v = feasible(G, S, D, rot)
    dt = time.perf_counter() - t0
    if calls:
        pr.disable()
        return v, dt, pstats.Stats(pr).total_calls / G.n
    return v, dt, None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--max-exp", type=int, default=5)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--calls", action="store_true", help="count function calls per vertex (slower)")
    args = ap.parse_args()
    rng = random.Random(args.seed)
    print(f"{'family':>7} {'n':>9} {'m':>9} {'mode':>4} {'holes':>6} {'case':>12} {'feasible':>8} "
          f"{'seconds':>8} {'us/vertex':>9}" + (f" {'calls/vertex':>12}" if args.calls else ""))
    for e in range(3, args.max_exp + 1):
        for family in ("rooms", "forks", "rings"):
            G = rooms_graph(10 ** e, rng) if family == "rooms" else hub_graph(10 ** e, "forks" if family == "forks" else "rings")
            for holes in (1, 3, G.n // 2):
                p = G.n - holes
                S = rng.sample(range(G.n), p)
                D = list(S)
                rng.shuffle(D)
                for rot in (False, True):
                    v, dt, cpv = timed(G, S, D, rot, args.calls)
                    print(f"{family:>7} {G.n:>9} {G.m:>9} {'PMR' if rot else 'PMG':>4} {holes:>6} {v.case:>12} "
                          f"{str(v.feasible):>8} {dt:>8.3f} {1e6 * dt / G.n:>9.1f}"
                          + (f" {cpv:>12.1f}" if args.calls else ""), flush=True)


if __name__ == "__main__":
    main()
