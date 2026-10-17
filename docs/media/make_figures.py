"""Regenerate docs/media/classes.png (the key-concept figure in the README).

    python docs/media/make_figures.py

Top: the `rooms` example, pebbles coloured by equivalence class, with slides only (left)
and with rotations (right). Bottom: the trees each test reduces the graph to: every MTEC
contracted to an edge v1-v2 holding a composite token (Yu 2013, Lemma 16), and every
TECC collapsed to a composite vertex (Yu and Rus 2014, Sec. 4.4). Everything drawn comes
from pebble_motion's own outputs.
"""

from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Polygon  # noqa: E402

from pebble_motion import feasible  # noqa: E402
from pebble_motion._shared import cycle_order, tecc_info  # noqa: E402
from pebble_motion.examples import EXAMPLES  # noqa: E402
from pebble_motion.structure import is_cycle_graph  # noqa: E402

# Reference categorical palette (fixed order) and neutral ink.
PALETTE = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
GREY, INK, MUTED, ROOM = "#b9b8b2", "#0b0b0b", "#52514e", "#ecebe6"


def class_colors(classes):
    color, k = {}, 0
    for c in classes:
        if len(c) > 1:
            for q in c:
                color[q] = PALETTE[k % len(PALETTE)]
            k += 1
        else:
            color[c[0]] = GREY
    return color


def hull(points):
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def draw_graph(ax, ex, classes, title):
    G, pos = ex.graph, ex.pos
    lab, rooms = tecc_info(G)
    for room in rooms:
        ring = cycle_order(G, room) if is_cycle_graph(G, room) else None
        poly = [pos[v] for v in ring] if ring else hull([pos[v] for v in room])
        ax.add_patch(Polygon(poly, closed=True, facecolor=ROOM, edgecolor="none", zorder=0))
    for u, v in G.edges:
        ax.plot([pos[u][0], pos[v][0]], [pos[u][1], pos[v][1]], color=MUTED, lw=1.2, zorder=1)
    color = class_colors(classes)
    at = {v: i for i, v in enumerate(ex.start)}
    for v in range(G.n):
        x, y = pos[v]
        if v in at:
            i = at[v]
            ax.add_patch(plt.Circle((x, y), 0.3, facecolor=color[i], edgecolor="white", lw=1.5, zorder=3))
            ax.text(x, y, str(i + 1), ha="center", va="center", fontsize=7.5, zorder=4,
                    color="white" if color[i] != GREY else INK, fontweight="bold")
        else:
            ax.add_patch(plt.Circle((x, y), 0.17, facecolor="white", edgecolor=MUTED, lw=1.2, zorder=3))
    ax.set_title(title, fontsize=10.5, color=INK, loc="left")


def draw_tree(ax, ex, verdict, title, classes):
    tree = verdict.reduction["tree"]
    pos = ex.pos
    color = class_colors(classes)
    xy = []
    for kind, origin in zip(tree["kind"], tree["origin"]):
        if kind == "vertex":
            xy.append(pos[origin])
        else:
            cx = sum(pos[v][0] for v in origin) / len(origin)
            cy = sum(pos[v][1] for v in origin) / len(origin)
            xy.append((cx, cy - 1.0) if kind == "v2" else (cx, cy))
    for a, b in tree["edges"]:
        ax.plot([xy[a][0], xy[b][0]], [xy[a][1], xy[b][1]], color=MUTED, lw=1.2, zorder=1)
    p = len(ex.start)
    tokens = {int(k): v for k, v in tree["tokens"].items()}
    for node, tok in enumerate(tree["occupant"]):
        x, y = xy[node]
        kind = tree["kind"][node]
        if tok < 0:
            ax.add_patch(plt.Circle((x, y), 0.17, facecolor="white", edgecolor=MUTED, lw=1.2, zorder=3))
            continue
        members = tokens.get(tok, [tok])
        c = color[members[0]]
        if tok >= p:  # composite token
            r = 0.42
            ax.add_patch(plt.Rectangle((x - r, y - r), 2 * r, 2 * r, facecolor=c, edgecolor="white",
                                       lw=1.5, zorder=3, joinstyle="round"))
            ax.text(x, y, f"×{len(members)}", ha="center", va="center", fontsize=7.5, color="white",
                    fontweight="bold", zorder=4)
        else:
            ax.add_patch(plt.Circle((x, y), 0.3, facecolor=c, edgecolor="white", lw=1.5, zorder=3))
            ax.text(x, y, str(tok + 1), ha="center", va="center", fontsize=7.5, zorder=4,
                    color="white" if c != GREY else INK, fontweight="bold")
        if kind == "composite":
            ax.add_patch(plt.Circle((x, y), 0.62, facecolor="none", edgecolor=INK, lw=1.0, ls="--", zorder=2))
    ax.set_title(title, fontsize=10.5, color=INK, loc="left")


def main():
    ex = EXAMPLES["rooms"]
    vg = feasible(ex.graph, ex.start, ex.goal, False)
    vr = feasible(ex.graph, ex.start, ex.goal, True)
    fig, axes = plt.subplots(2, 2, figsize=(13, 7.4))
    nt = lambda cl: sum(1 for c in cl if len(c) > 1)
    draw_graph(axes[0, 0], ex, vg.classes, f"Slides only: {nt(vg.classes)} classes, pebbles 10 and 17 cannot trade places")
    draw_graph(axes[0, 1], ex, vr.classes, f"With rotations: {nt(vr.classes)} classes, they can")
    draw_tree(axes[1, 0], ex, vg, "Slides only, after reconfiguration: MTEC → edge v1–v2, composite token ■", vg.classes)
    draw_tree(axes[1, 1], ex, vr, "With rotations, after reconfiguration: TECC → composite vertex (dashed)", vr.classes)
    for ax in axes.flat:
        ax.set_aspect("equal")
        ax.invert_yaxis()
        ax.axis("off")
        ax.margins(0.04)
    fig.text(0.01, 0.01, "Colour = equivalence class (pebbles that can trade places with no net effect); "
             "grey = alone in its class; white = empty vertex; shaded = 2-edge-connected room.",
             fontsize=9, color=MUTED)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    out = os.path.join(HERE, "classes.png")
    fig.savefig(out, dpi=110, facecolor="white")
    print("wrote", os.path.relpath(out))


if __name__ == "__main__":
    main()
