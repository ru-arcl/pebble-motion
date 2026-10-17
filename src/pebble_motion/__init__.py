"""Feasibility tests for pebble motion on graphs (Yu 2013; Yu and Rus 2014)."""

from .feasibility import equivalence_classes, feasible
from .graph import Graph
from .moves import InvalidMove, Rotate, Slide, apply_move, apply_moves
from .verdict import Verdict

__version__ = "1.0.0"

__all__ = [
    "Graph", "Slide", "Rotate", "InvalidMove", "apply_move", "apply_moves",
    "feasible", "equivalence_classes", "Verdict", "__version__",
]
