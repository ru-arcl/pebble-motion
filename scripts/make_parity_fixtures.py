"""Write tests/fixtures/parity.json: inputs and Python outputs that the JS engine must match.

    python scripts/make_parity_fixtures.py

Every record holds a graph, a start, a goal, the mode, ``Verdict.to_json()`` and the
equivalence classes of the start. ``npm test`` compares docs/js/engine.js against it.
"""

from __future__ import annotations

import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from pebble_motion import Graph, equivalence_classes, feasible  # noqa: E402
from pebble_motion.examples import EXAMPLES  # noqa: E402
from validate import _structured  # noqa: E402

OUT = os.path.join(HERE, "..", "tests", "fixtures", "parity.json")


def record(G, S, D, rot):
    rec = {"graph": G.to_dict(), "start": list(S), "goal": list(D), "rotations": rot,
           "verdict": feasible(G, S, D, rot).to_json(), "classes": equivalence_classes(G, S, rot)}
    return json.loads(json.dumps(rec))  # tuples -> lists, as stored


def disjoint_union(G, H):
    return Graph(G.n + H.n, list(G.edges) + [(u + G.n, v + G.n) for u, v in H.edges])


# every (mode, case, outcome) that can occur, at least this many times
NEED = {(rot, case, ok): 3 for rot, cases in
        ((False, ["tree", "cycle", "full", "one-hole", "contraction", "components"]),
         (True, ["tree", "cycle", "full", "one-hole", "skeleton", "components"]))
        for case in cases for ok in (True, False)}


def main():
    rng = random.Random(20261016)
    recs = []
    for ex in EXAMPLES.values():
        for rot in (False, True):
            recs.append(record(ex.graph, ex.start, ex.goal, rot))
    # hand-picked edge cases
    theta = Graph(7, [(k, (k + 1) % 6) for k in range(6)] + [(0, 6), (3, 6)])
    special = [
        (Graph(0, []), [], []),
        (Graph(1, []), [0], [0]),
        (Graph(3, [(0, 1)]), [0, 2], [1, 2]),                                  # disconnected
        (Graph(7, [(0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3), (5, 6)]), [0, 1, 3, 4], [1, 0, 4, 3]),
        (Graph(7, [(0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3), (5, 6)]), [0, 1, 3, 4], [3, 1, 0, 4]),
        (theta, [0, 1, 2, 3, 4, 5], [1, 2, 0, 3, 4, 5]),
        (theta, [0, 1, 2, 3, 4, 5], [1, 0, 3, 2, 5, 4]),
        (Graph(5, [(0, 1), (1, 2), (0, 3), (0, 4)]), [0, 3, 4], [0, 4, 3]),     # stepping aside
    ]
    for G, S, D in special:
        for rot in (False, True):
            recs.append(record(G, S, D, rot))
    count = {}
    for r in recs:
        key = (r["rotations"], r["verdict"]["case"], r["verdict"]["feasible"])
        count[key] = count.get(key, 0) + 1

    def wanted(rec):
        key = (rec["rotations"], rec["verdict"]["case"], rec["verdict"]["feasible"])
        return count.get(key, 0) < NEED.get(key, 0)

    while len(recs) < 420 or any(count.get(k, 0) < m for k, m in NEED.items()):
        G = _structured(rng, 16)
        if rng.random() < 0.15:
            G = disjoint_union(G, _structured(rng, 8))
        p = rng.randint(0, G.n)
        S = rng.sample(range(G.n), p)
        D = rng.sample(S, p) if rng.random() < 0.6 else rng.sample(range(G.n), p)
        pair = [record(G, S, D, rot) for rot in (False, True)]
        if len(recs) < 420 or any(wanted(r) for r in pair):
            for r in pair:
                key = (r["rotations"], r["verdict"]["case"], r["verdict"]["feasible"])
                count[key] = count.get(key, 0) + 1
            recs += pair
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump({"generator": "scripts/make_parity_fixtures.py", "records": recs}, f, separators=(",", ":"))
    print(f"wrote {len(recs)} records to {os.path.relpath(OUT)} ({os.path.getsize(OUT) // 1024} KiB)")


if __name__ == "__main__":
    main()
