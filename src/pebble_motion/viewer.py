"""A small matplotlib viewer for the constructed examples.

    python -m pebble_motion view [example] [--rotations]

Pebbles are coloured by equivalence class of the current configuration (grey: a
pebble that can trade places with nobody), goals are dashed rings, 2-edge-connected
rooms are shaded, and the title shows the live verdict. Click a pebble, then an
adjacent empty vertex to slide it; with rotations, clicking an adjacent occupied
vertex rotates the shortest full cycle through that edge. Keys: space = play the
preset plan, u = undo, r = reset, m = toggle rotations, n/p = next/previous example,
q = quit.

All state changes go through :class:`Viewer` methods that take plain vertex ids or
event-like objects (``xdata``, ``ydata``, ``inaxes``, ``key``), so the viewer can be
driven headlessly with the Agg backend.
"""

from __future__ import annotations

import math
from collections import deque
from typing import Optional

from .examples import EXAMPLES
from .feasibility import equivalence_classes, feasible
from .graph import Graph
from .moves import InvalidMove, Move, Rotate, Slide, apply_move
from .plan import plan, simplify
from .structure import two_edge_connected_components

# Same search schedule as scripts/make_demo_data.py.
SEARCH = [(1.5, 100_000), (4.0, 400_000), (8.0, 600_000)]

PALETTE = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2",
           "#bcbd22", "#17becf", "#aec7e8", "#ffbb78", "#98df8a", "#ff9896", "#c5b0d5"]
LONER = "#b8b8b8"
ROOM_FILL, ROOM_EDGE = "#e7eef7", "#cfdcec"
EDGE, VERTEX, INK = "#9a9a9a", "#d0d0d0", "#222222"
OK, BAD = "#1b7f3b", "#b3261e"
HELP = "click pebble, then neighbour  |  space play  u undo  r reset  m rotations  n/p example  q quit"


def _pyplot():
    try:
        import matplotlib.pyplot as plt
    except ImportError as e:
        raise ImportError('the viewer needs matplotlib: pip install "pebble-motion[viz]"') from e
    return plt


def full_cycle_through(graph: Graph, config, u: int, v: int) -> Optional[tuple]:
    """Shortest fully occupied cycle through edge ``(u, v)``, as ``(u, v, ...)``; or None.

    Rotating along it moves the pebble on ``u`` to ``v``.
    """
    occ = set(config)
    if not (u in occ and v in occ and graph.has_edge(u, v)):
        return None
    prev = {v: v}
    q = deque([v])
    while q:
        x = q.popleft()
        for w in graph.adj[x]:
            if w in prev or w not in occ or (x == v and w == u):
                continue
            prev[w] = x
            if w == u:
                path = [x]
                while path[-1] != v:
                    path.append(prev[path[-1]])
                return (u,) + tuple(reversed(path))
            q.append(w)
    return None


def best_plan(graph: Graph, start, goal, rotations: bool) -> Optional[list]:
    for weight, budget in SEARCH:
        moves = plan(graph, start, goal, rotations, weight=weight, max_expansions=budget)
        if moves is not None:
            return simplify(graph, start, moves, rotations)
    return None


def _hull(points):
    pts = sorted(set(points))
    if len(pts) <= 2:
        return pts

    def half(seq):
        out = []
        for p in seq:
            while len(out) >= 2 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1])
                                     - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]

    return half(pts) + half(reversed(pts))


def _rounded_hull(points, pad):
    """Convex hull of ``points`` grown by ``pad`` (approximated by 16 directions)."""
    ring = [(pad * math.cos(2 * math.pi * k / 16), pad * math.sin(2 * math.pi * k / 16)) for k in range(16)]
    return _hull([(x + dx, y + dy) for x, y in points for dx, dy in ring])


class Viewer:
    """Interactive state plus drawing for one figure; see the module docstring."""

    def __init__(self, name: Optional[str] = None, rotations: bool = False, interval: int = 350):
        plt = _pyplot()
        self.names = list(EXAMPLES)
        self.rotations = rotations
        self.interval = interval
        self._plans: dict = {}
        self._verdicts: dict = {}
        self._classes: dict = {}
        self._timer = None
        self._queue: list = []
        self.fig = plt.figure(figsize=(10, 6.5))
        self.ax = self.fig.add_axes((0.02, 0.1, 0.96, 0.82))
        self.info = self.fig.text(0.5, 0.015, "", ha="center", va="bottom", fontsize=9, color="#555555",
                                  wrap=True)
        canvas = self.fig.canvas
        manager = getattr(canvas, "manager", None)
        if manager is not None:
            # The default handler binds r, p, ... to navigation; we use those keys.
            if getattr(manager, "key_press_handler_id", None) is not None:
                canvas.mpl_disconnect(manager.key_press_handler_id)
            manager.set_window_title("pebble-motion viewer")
        canvas.mpl_connect("button_press_event", self.on_click)
        canvas.mpl_connect("motion_notify_event", self.on_motion)
        canvas.mpl_connect("key_press_event", self.on_key)
        self.load(name or self.names[0])

    # -- state ---------------------------------------------------------------

    def load(self, name: str) -> None:
        if name not in EXAMPLES:
            raise KeyError(f"unknown example {name!r}; choose from {', '.join(self.names)}")
        self.stop()
        self.example = EXAMPLES[name]
        self.graph = self.example.graph
        self.config = tuple(self.example.start)
        self.history: list = []
        self.selected: Optional[int] = None
        self.hover: Optional[int] = None
        self.status = ""
        pos = self.example.pos
        self.unit = min((math.dist(pos[a], pos[b]) for a, b in self.graph.edges), default=1.0)
        _, rooms = two_edge_connected_components(self.graph)
        self.rooms = [r for r in rooms if len(r) >= 3]
        self.draw()

    @property
    def verdict(self):
        key = (self.example.name, self.config, self.rotations)
        if key not in self._verdicts:
            self._verdicts[key] = feasible(self.graph, self.config, self.example.goal, self.rotations)
        return self._verdicts[key]

    @property
    def classes(self) -> list:
        key = (self.example.name, self.config, self.rotations)
        if key not in self._classes:
            cls = equivalence_classes(self.graph, self.config, self.rotations)
            self._classes[key] = cls if cls is not None else [[i] for i in range(len(self.config))]
        return self._classes[key]

    def occupant(self, v: int) -> Optional[int]:
        try:
            return self.config.index(v)
        except ValueError:
            return None

    def name_of(self, v: int) -> str:
        names = self.example.vertex_names
        return names[v] if names else str(v)

    def vertex_at(self, x, y) -> Optional[int]:
        if x is None or y is None:
            return None
        best = min(range(self.graph.n), key=lambda v: math.dist(self.example.pos[v], (x, y)))
        return best if math.dist(self.example.pos[best], (x, y)) <= 0.45 * self.unit else None

    def apply(self, move: Move) -> bool:
        """Apply ``move`` if legal (recording it for undo); return whether it was."""
        try:
            new = apply_move(self.graph, self.config, move, self.rotations)
        except InvalidMove:
            return False
        self.history.append(self.config)
        self.config = new
        return True

    def click_vertex(self, v: Optional[int]) -> Optional[Move]:
        """Select a pebble, or move the selected pebble toward ``v``; returns the move made."""
        sel = self.selected
        if v is None or v == sel:
            self.selected = None
            return None
        occ = self.occupant(v)
        move = None
        if sel is not None and self.graph.has_edge(sel, v):
            if occ is None:
                move = Slide(self.occupant(sel), sel, v)
            elif self.rotations:
                cyc = full_cycle_through(self.graph, self.config, sel, v)
                move = Rotate(cyc) if cyc else None
        if move is not None and self.apply(move):
            self.selected = v if isinstance(move, Slide) else None
            return move
        if occ is not None:
            self.selected = v
        return None

    def undo(self) -> None:
        if self.history:
            self.config = self.history.pop()
            self.selected = None

    def reset(self) -> None:
        self.config = tuple(self.example.start)
        self.history = []
        self.selected = None

    def toggle_rotations(self) -> None:
        self.rotations = not self.rotations
        self.selected = None

    # -- playback ------------------------------------------------------------

    @property
    def playing(self) -> bool:
        return bool(self._queue)

    def preset_plan(self) -> Optional[list]:
        key = (self.example.name, self.rotations)
        if key not in self._plans:
            self._plans[key] = best_plan(self.graph, self.example.start, self.example.goal, self.rotations)
        return self._plans[key]

    def play(self) -> None:
        """Reset to the start and animate the preset plan with a matplotlib timer."""
        ex = self.example
        if not feasible(self.graph, ex.start, ex.goal, self.rotations):
            self.status = "no plan: the goal is not reachable from the start"
            return
        if (ex.name, self.rotations) not in self._plans:
            self.status = "searching for a plan..."
            self.draw()
            self.fig.canvas.draw()
            self.fig.canvas.flush_events()
        moves = self.preset_plan()
        if moves is None:
            self.status = "the planner gave up"
            return
        self.reset()
        self._queue = list(moves)
        self.status = f"playing a {len(moves)}-move plan"
        if moves:
            self._timer = self.fig.canvas.new_timer(interval=self.interval)
            self._timer.add_callback(self._tick)
            self._timer.start()

    def step(self) -> bool:
        """Apply the next planned move; return whether more moves remain."""
        if self._queue:
            self.apply(self._queue.pop(0))
            if not self._queue:
                self.stop()
                self.status = "plan finished"
        return self.playing

    def _tick(self) -> None:
        self.step()
        self.draw()

    def stop(self) -> None:
        self._queue = []
        if self._timer is not None:
            self._timer.stop()
            self._timer = None

    # -- event handlers ------------------------------------------------------

    def on_click(self, event) -> None:
        if event.inaxes is not self.ax:
            return
        self.stop()
        self.status = ""
        self.click_vertex(self.vertex_at(event.xdata, event.ydata))
        self.draw()

    def on_motion(self, event) -> None:
        v = self.vertex_at(event.xdata, event.ydata) if event.inaxes is self.ax else None
        if v != self.hover:
            self.hover = v
            self.draw()

    def on_key(self, event) -> None:
        key = event.key
        if key in (" ", "space"):
            if self.playing:
                self.stop()
                self.status = "stopped"
            else:
                self.play()
        elif key in ("u", "r", "m", "n", "p"):
            self.stop()
            self.status = ""
            if key == "u":
                self.undo()
            elif key == "r":
                self.reset()
            elif key == "m":
                self.toggle_rotations()
            else:
                k = self.names.index(self.example.name) + (1 if key == "n" else -1)
                self.load(self.names[k % len(self.names)])
                return
        elif key == "q":
            _pyplot().close(self.fig)
            return
        else:
            return
        self.draw()

    # -- drawing -------------------------------------------------------------

    def colors(self) -> list:
        """Colour per pebble: one palette colour per class of two or more pebbles."""
        out = [LONER] * len(self.config)
        k = 0
        for c in self.classes:
            if len(c) >= 2:
                for i in c:
                    out[i] = PALETTE[k % len(PALETTE)]
                k += 1
        return out

    def draw(self) -> None:
        from matplotlib.collections import LineCollection
        from matplotlib.patches import Circle, Polygon

        ax, ex, pos, u = self.ax, self.example, self.example.pos, self.unit
        ax.clear()
        ax.set_axis_off()
        ax.set_aspect("equal")
        r_peb, r_vtx = 0.28 * u, 0.09 * u
        for room in self.rooms:
            ax.add_patch(Polygon(_rounded_hull([pos[v] for v in room], 0.42 * u), closed=True,
                                 fc=ROOM_FILL, ec=ROOM_EDGE, lw=1, zorder=0))
        ax.add_collection(LineCollection([(pos[a], pos[b]) for a, b in self.graph.edges],
                                         colors=EDGE, linewidths=1.6, zorder=1))
        for v in range(self.graph.n):
            ax.add_patch(Circle(pos[v], r_vtx, fc=VERTEX, ec="none", zorder=2))

        color = self.colors()
        cls_of = {i: c for c in self.classes for i in c}
        hovered = self.occupant(self.hover) if self.hover is not None else None
        focus = set(cls_of[hovered]) if hovered is not None else None
        for i, g in enumerate(ex.goal):
            ax.add_patch(Circle(pos[g], 1.18 * r_peb, fill=False, ec=color[i], ls="--", lw=1.2,
                                alpha=0.25 if focus is not None and i not in focus else 0.6, zorder=2))
        if self.selected is not None:
            ax.add_patch(Circle(pos[self.selected], 1.5 * r_peb, fc="none", ec=INK, lw=2, zorder=3))
            for w in self.graph.adj[self.selected]:
                if self.occupant(w) is None:
                    ax.add_patch(Circle(pos[w], 0.6 * r_peb, fc="none", ec=INK, lw=1, alpha=0.5, zorder=3))
        for i, v in enumerate(self.config):
            dim = focus is not None and i not in focus
            edge, lw = (INK, 2.4) if focus is not None and not dim else ("white", 1)
            ax.add_patch(Circle(pos[v], r_peb, fc=color[i], ec=edge, lw=lw, alpha=0.3 if dim else 1, zorder=4))
            ax.text(*pos[v], str(i + 1), ha="center", va="center", fontsize=8, color="white" if not dim else INK,
                    fontweight="bold", zorder=5, alpha=0.5 if dim else 1)
        if hovered is not None:
            (x0, y0), (x1, y1) = pos[self.config[hovered]], pos[ex.goal[hovered]]
            ax.plot([x0, x1], [y0, y1], color=color[hovered], lw=1.5, ls=":", alpha=0.8, zorder=3)
        if self.hover is not None:
            label = self.name_of(self.hover)
            if hovered is not None:
                label += f"  pebble {hovered + 1} -> {self.name_of(ex.goal[hovered])}"
            ax.annotate(label, pos[self.hover], xytext=(12, 12), textcoords="offset points", fontsize=9,
                        zorder=6, bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#888888", lw=0.6))

        xs, ys = [p[0] for p in pos], [p[1] for p in pos]
        m = 0.7 * u
        ax.set_xlim(min(xs) - m, max(xs) + m)
        ax.set_ylim(max(ys) + m, min(ys) - m)  # y points down
        v = self.verdict
        mode = "PMR (slides + rotations)" if self.rotations else "PMG (slides only)"
        ax.set_title(f"{ex.title}   |   {mode}   |   case: {v.case}   |   "
                     f"{'Reachable' if v.feasible else 'Not reachable'}",
                     color=OK if v.feasible else BAD, fontsize=11, fontweight="bold")
        moves = f"{len(self.history)} move{'s' if len(self.history) != 1 else ''}"
        lines = [v.reason, "  |  ".join(s for s in (moves, self.status, HELP) if s)]
        self.info.set_text("\n".join(lines))
        self.fig.canvas.draw_idle()

    def save(self, path) -> None:
        self.fig.savefig(path, dpi=100)


def view(name: Optional[str] = None, rotations: bool = False) -> Viewer:
    """Open the interactive viewer and block until the window is closed."""
    plt = _pyplot()
    viewer = Viewer(name, rotations)
    plt.show()
    return viewer
