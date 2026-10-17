"""Command line: ``python -m pebble_motion {list,check,view}``.

    python -m pebble_motion list
    python -m pebble_motion check rooms --rotations      # verdict as JSON
    python -m pebble_motion view [rooms] [--rotations]   # needs matplotlib
"""

from __future__ import annotations

import argparse
import json
import sys

from .examples import EXAMPLES
from .feasibility import feasible


def _example(name: str):
    if name not in EXAMPLES:
        raise SystemExit(f"unknown example {name!r}; choose from {', '.join(EXAMPLES)}")
    return EXAMPLES[name]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m pebble_motion", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="list the constructed examples")
    for cmd, nargs, hlp in (("check", None, "print the verdict as JSON"),
                            ("view", "?", "open the interactive matplotlib viewer")):
        p = sub.add_parser(cmd, help=hlp)
        p.add_argument("example", nargs=nargs, help=f"one of: {', '.join(EXAMPLES)}")
        p.add_argument("--rotations", action="store_true", help="allow rotations of full cycles (PMR)")
    args = ap.parse_args(argv)

    if args.cmd == "list":
        for ex in EXAMPLES.values():
            ok = ["feasible" if feasible(ex.graph, ex.start, ex.goal, r) else "infeasible" for r in (False, True)]
            print(f"{ex.name:9s} n={ex.graph.n:<3d} p={len(ex.start):<3d} "
                  f"PMG {ok[0]:10s} PMR {ok[1]:10s} {ex.title}")
    elif args.cmd == "check":
        ex = _example(args.example)
        print(json.dumps(feasible(ex.graph, ex.start, ex.goal, args.rotations).to_json(), indent=2))
    else:
        if args.example is not None:
            _example(args.example)
        from .viewer import view
        try:
            view(args.example, args.rotations)
        except ImportError as e:
            print(e, file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
