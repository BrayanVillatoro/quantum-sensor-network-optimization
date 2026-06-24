"""Mixed-integer linear programming baseline (PuLP / CBC).

This is the realistic classical solver: it scales to instances the brute-force
oracle cannot touch, while still returning a provably optimal answer (subject to
the solver closing the gap). On small instances it must agree with brute force —
that agreement is what licenses trusting it on larger ones.

Formulation (single period, copper-plate balance), per generator i:

    minimize   sum_i  cost_i * p_i  +  startup_i * u_i
    subject to p_i <= p_max_i * u_i           (off unit produces nothing)
               p_i >= p_min_i * u_i           (committed unit honours its floor)
               sum_i p_i == demand            (power balance)
               u_i in {0, 1},  p_i >= 0

The big-M coupling here is exact: p_max_i is the tightest possible bound on p_i,
so no artificial M is introduced.
"""

from __future__ import annotations

import pulp

from ..grid.model import GridModel
from .result import DispatchResult


def milp(grid: GridModel) -> DispatchResult:
    """Solve unit commitment as a MILP.

    Args:
        grid: The problem instance. Assumed already validated.

    Returns:
        The optimal DispatchResult, or an infeasible result if the solver
        cannot satisfy the balance constraint.
    """
    problem = pulp.LpProblem("unit_commitment", pulp.LpMinimize)

    u = {g.id: pulp.LpVariable(f"u_{g.id}", cat="Binary") for g in grid.generators}
    p = {
        g.id: pulp.LpVariable(f"p_{g.id}", lowBound=0, upBound=g.p_max)
        for g in grid.generators
    }

    problem += pulp.lpSum(
        g.cost_per_mwh * p[g.id] + g.startup_cost * u[g.id] for g in grid.generators
    )

    for g in grid.generators:
        problem += p[g.id] <= g.p_max * u[g.id]
        problem += p[g.id] >= g.p_min * u[g.id]

    problem += pulp.lpSum(p[g.id] for g in grid.generators) == grid.total_demand

    status = problem.solve(pulp.PULP_CBC_CMD(msg=False))

    if pulp.LpStatus[status] != "Optimal":
        return DispatchResult(
            committed=frozenset(),
            outputs={g.id: 0.0 for g in grid.generators},
            total_cost=None,
            feasible=False,
            solver="milp",
            meta={"status": pulp.LpStatus[status]},
        )

    outputs = {g.id: float(p[g.id].value()) for g in grid.generators}
    committed = frozenset(g.id for g in grid.generators if u[g.id].value() > 0.5)

    return DispatchResult(
        committed=committed,
        outputs=outputs,
        total_cost=float(pulp.value(problem.objective)),
        feasible=True,
        solver="milp",
        meta={"status": "Optimal"},
    )
