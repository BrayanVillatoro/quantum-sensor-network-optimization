"""Brute-force unit commitment: the project's correctness oracle.

This solver enumerates all 2^n on/off combinations of generators and, for each,
computes the optimal economic dispatch in closed form. It is guaranteed to
return the global optimum, so it is the reference answer that every faster or
fancier solver (LP, MILP, QUBO/quantum) is checked against.

It is exponential by design and only intended for small instances (roughly
n <= 20 generators). That is fine: its job is to be obviously correct, not fast.

Scope matches the single-period model: copper-plate power balance
(total generation == total demand), no network flow limits yet.
"""

from __future__ import annotations

from itertools import product

from ..grid.model import Generator, GridModel
from .result import DispatchResult


def economic_dispatch(
    committed: list[Generator], demand: float
) -> tuple[dict[str, float], float] | None:
    """Optimal output for a *fixed* set of committed generators.

    With a single power-balance constraint and box bounds [p_min, p_max] per
    unit, the cost-minimal dispatch is the classic merit-order solution: hold
    every committed unit at its p_min, then add the cheapest incremental MW
    first until demand is met. This is provably optimal for the fixed
    commitment, which is what makes the enclosing brute-force search exact.

    Args:
        committed: The generators that are on. May be empty.
        demand: Total demand to serve, in MW.

    Returns:
        (outputs, energy_cost) where outputs maps generator id -> MW, or None
        if this commitment cannot meet demand within [sum p_min, sum p_max].
    """
    min_total = sum(g.p_min for g in committed)
    max_total = sum(g.p_max for g in committed)

    # Feasibility: committed floors must not overshoot demand, and committed
    # ceilings must be able to reach it.
    if demand < min_total or demand > max_total:
        return None

    # Start every unit at its floor, then distribute the remainder by ascending
    # marginal cost (cheapest headroom first).
    outputs = {g.id: g.p_min for g in committed}
    remaining = demand - min_total
    for g in sorted(committed, key=lambda x: x.cost_per_mwh):
        if remaining <= 0:
            break
        headroom = g.p_max - g.p_min
        add = min(headroom, remaining)
        outputs[g.id] += add
        remaining -= add

    energy_cost = sum(g.cost_per_mwh * outputs[g.id] for g in committed)
    return outputs, energy_cost


def brute_force(grid: GridModel) -> DispatchResult:
    """Solve unit commitment by exhaustive enumeration. Guaranteed optimal.

    Args:
        grid: The problem instance. Assumed already validated.

    Returns:
        The least-cost feasible DispatchResult, or an infeasible result if no
        commitment can meet demand.
    """
    gens = grid.generators
    demand = grid.total_demand

    best: DispatchResult | None = None
    evaluated = 0
    feasible_count = 0

    # Each combination is a tuple of booleans, one per generator.
    for on_flags in product((False, True), repeat=len(gens)):
        evaluated += 1
        committed = [g for g, on in zip(gens, on_flags) if on]

        dispatch = economic_dispatch(committed, demand)
        if dispatch is None:
            continue
        feasible_count += 1

        outputs_on, energy_cost = dispatch
        startup_cost = sum(g.startup_cost for g in committed)
        total_cost = energy_cost + startup_cost

        if best is None or total_cost < best.total_cost:
            outputs = {g.id: outputs_on.get(g.id, 0.0) for g in gens}
            best = DispatchResult(
                committed=frozenset(g.id for g in committed),
                outputs=outputs,
                total_cost=total_cost,
                feasible=True,
                solver="brute_force",
                meta={"combinations_evaluated": evaluated},
            )

    if best is None:
        return DispatchResult(
            committed=frozenset(),
            outputs={g.id: 0.0 for g in gens},
            total_cost=None,
            feasible=False,
            solver="brute_force",
            meta={"combinations_evaluated": evaluated},
        )

    best.meta["combinations_evaluated"] = evaluated
    best.meta["feasible_combinations"] = feasible_count
    return best
