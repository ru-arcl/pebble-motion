"""The matplotlib viewer, driven headlessly, and the command line."""

import json
import sys
from types import SimpleNamespace

import pytest

from pebble_motion import equivalence_classes
from pebble_motion.__main__ import main
from pebble_motion.examples import EXAMPLES


@pytest.fixture
def make_viewer():
    mpl = pytest.importorskip("matplotlib")
    mpl.use("Agg", force=True)
    import matplotlib.pyplot as plt

    from pebble_motion.viewer import Viewer

    made = []

    def make(name, rotations=False):
        made.append(Viewer(name, rotations))
        return made[-1]

    yield make
    for v in made:
        plt.close(v.fig)


def at(viewer, name, **kw):
    """A fake mouse event over the vertex called ``name``."""
    x, y = viewer.example.pos[viewer.example.vertex_names.index(name)]
    return SimpleNamespace(xdata=x, ydata=y, inaxes=viewer.ax, button=1, **kw)


def key(k):
    return SimpleNamespace(key=k, xdata=None, ydata=None, inaxes=None)


def vid(viewer, name):
    return viewer.example.vertex_names.index(name)


def test_tree_slide_undo_reset(make_viewer):
    v = make_viewer("tree")
    start = v.config
    assert v.verdict.feasible and v.verdict.case == "tree"
    peb = v.occupant(vid(v, "p1"))
    v.on_click(at(v, "p1"))
    assert v.selected == vid(v, "p1")
    v.on_click(at(v, "p2"))  # adjacent and empty: slides
    assert v.config[peb] == vid(v, "p2") and v.selected == vid(v, "p2")
    assert v.classes == equivalence_classes(v.graph, v.config)
    v.on_click(at(v, "y3"))  # empty but not adjacent: ignored
    assert v.config[peb] == vid(v, "p2") and len(v.history) == 1
    v.on_click(at(v, "q2"))  # another pebble: selects it, no move
    assert v.selected == vid(v, "q2") and len(v.history) == 1
    v.on_click(SimpleNamespace(xdata=-5.0, ydata=-5.0, inaxes=v.ax, button=1))  # background
    assert v.selected is None
    v.on_click(SimpleNamespace(xdata=None, ydata=None, inaxes=None, button=1))  # outside the axes
    v.on_key(key("u"))
    assert v.config == start and not v.history
    v.on_click(at(v, "p1"))
    v.on_click(at(v, "p2"))
    v.on_key(key("r"))
    assert v.config == start and v.verdict.feasible


def test_tree_hover_highlights_class_and_names_vertex(make_viewer):
    v = make_viewer("tree")
    v.on_motion(at(v, "w2"))
    assert v.hover == vid(v, "w2")
    labels = [t.get_text() for t in v.ax.texts]
    goal = v.example.vertex_names[v.example.goal[v.occupant(vid(v, "w2"))]]
    assert any(t.startswith("w2") and goal in t for t in labels)
    v.on_motion(at(v, "p2"))  # an empty vertex: just its name
    assert "p2" in [t.get_text() for t in v.ax.texts]
    v.on_motion(SimpleNamespace(xdata=None, ydata=None, inaxes=None))
    assert v.hover is None


def test_tree_play_reaches_goal(make_viewer, tmp_path):
    v = make_viewer("tree")
    v.on_click(at(v, "p1"))
    v.on_click(at(v, "p2"))
    v.on_key(key(" "))
    assert v.playing and v.config == tuple(v.example.start)
    n = len(v.preset_plan())
    for _ in range(n):
        v.step()
    assert not v.playing and v.config == tuple(v.example.goal) and len(v.history) == n
    v.save(tmp_path / "tree.png")
    assert (tmp_path / "tree.png").stat().st_size > 1000


def test_rooms_rotation_and_mode_toggle(make_viewer, tmp_path):
    v = make_viewer("rooms")
    assert not v.verdict.feasible and v.verdict.case == "contraction"
    v.on_key(key(" "))  # infeasible: nothing to play
    assert not v.playing and "not reachable" in v.status
    a0, a1, a3 = (vid(v, s) for s in ("a0", "a1", "a3"))
    p0, p1, p3 = (v.occupant(x) for x in (a0, a1, a3))
    v.on_click(at(v, "a0"))
    v.on_click(at(v, "a1"))  # occupied neighbour, slides only: selects it
    assert v.selected == a1 and not v.history
    v.on_key(key("m"))
    assert v.rotations and v.verdict.feasible and v.verdict.case == "skeleton"
    v.on_click(at(v, "a0"))
    v.on_click(at(v, "a1"))  # rotates the triangle a0 -> a1 -> a3 -> a0
    assert (v.config[p0], v.config[p1], v.config[p3]) == (a1, a3, a0)
    v.on_click(at(v, "t1"))
    v.on_click(at(v, "t3"))  # no full cycle through a corridor: nothing happens
    assert len(v.history) == 1
    v.save(tmp_path / "rooms.png")
    assert (tmp_path / "rooms.png").stat().st_size > 1000
    v.on_key(key("n"))
    assert v.example.name == "bracelet" and v.config == tuple(v.example.start)
    v.on_key(key("p"))
    v.on_key(key("p"))
    assert v.example.name == "tree"


def test_every_example_draws(make_viewer, tmp_path):
    v = make_viewer("fifteen", rotations=True)
    for name in EXAMPLES:
        v.load(name)
        v.save(tmp_path / f"{name}.png")


def test_missing_matplotlib_is_explained(monkeypatch):
    from pebble_motion import viewer

    monkeypatch.setitem(sys.modules, "matplotlib.pyplot", None)
    with pytest.raises(ImportError, match=r"pebble-motion\[viz\]"):
        viewer.Viewer("tree")


def test_cli_check_and_list(capsys):
    assert main(["check", "rooms", "--rotations"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["feasible"] and out["case"] == "skeleton"
    assert main(["list"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert [ln.split()[0] for ln in lines] == list(EXAMPLES)
    with pytest.raises(SystemExit):
        main(["check", "nope"])
