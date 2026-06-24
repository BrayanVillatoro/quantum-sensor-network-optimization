"""Shared result type returned by every solver.

Lives at the package root (not under ``solvers``) so both the solvers and the
QUBO encoder can depend on it without creating an import cycle.

A common result shape lets the benchmark harness compare brute force, LP, MILP,
and quantum solvers on equal footing.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class DispatchResult:
    """The outcome of solving one grid instance.

    Attributes:
        committed: Ids of the generators that are on.
        outputs: Mapping of generator id -> output in MW (0.0 for off units).
        total_cost: Total cost in $ (energy + startup), or None if infeasible.
        feasible: Whether a feasible dispatch was found.
        solver: Name of the solver that produced this result.
        meta: Free-form solver-specific details (e.g. combinations evaluated).
    """

    committed: frozenset[str]
    outputs: dict[str, float]
    total_cost: float | None
    feasible: bool
    solver: str
    meta: dict = field(default_factory=dict)
