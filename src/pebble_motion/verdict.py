"""The result type of the feasibility tests."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Verdict:
    """Outcome of a feasibility test; truthy iff the goal is reachable.

    ``case`` names the branch of the case analysis that decided the instance (see
    ``docs/DESIGN.md``). ``classes`` lists pebble equivalence classes when the case is
    exchange-based; ``groups`` lists per-block (or per-component) group checks when
    it is group-based; ``witness`` explains an infeasible answer; ``reduction`` holds
    intermediate objects (reconfigured configurations, the contracted tree) for
    visualization. ``parts`` holds one verdict per connected component when the graph
    is disconnected.
    """

    feasible: bool
    case: str
    reason: str
    classes: Optional[list] = None
    groups: Optional[list] = None
    witness: Optional[dict] = None
    reduction: Optional[dict] = None
    parts: Optional[list] = field(default=None, repr=False)

    def __bool__(self) -> bool:
        return self.feasible

    def to_json(self) -> dict:
        out = {"feasible": self.feasible, "case": self.case, "reason": self.reason}
        for key in ("classes", "groups", "witness", "reduction"):
            val = getattr(self, key)
            if val is not None:
                out[key] = val
        if self.parts is not None:
            out["parts"] = [p.to_json() for p in self.parts]
        return out
