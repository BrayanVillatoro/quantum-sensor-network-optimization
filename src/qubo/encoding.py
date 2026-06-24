"""Build and decode the one-hot QUBO for single-period unit commitment.

Encoding
--------
Each generator i is given a set of discrete operating points ("levels"):

    level 0        -> off, 0 MW, cost 0
    levels 1..L_i  -> on at a power P in [p_min, p_max], stepped by `step`
                      (p_max is always included), cost = cost_per_mwh*P + startup

Exactly one level per generator must be selected. With one binary y per level:

    H(y) =  sum_v  C_v y_v                                   (operating cost)
          + A * sum_i (sum_{v in group i} y_v - 1)^2         (one-hot per gen)
          + B * (sum_v P_v y_v - demand)^2                   (power balance)

Expanding the squares (using y^2 = y for binaries) gives the linear and
quadratic QUBO coefficients assembled below. The penalty weights A and B are
chosen to exceed the largest possible operating-cost saving from violating a
constraint, so the *unconstrained* minimum of H is a constraint-satisfying
dispatch — which is exactly what makes the QUBO faithful to the original
problem.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..grid.model import GridModel
from ..result import DispatchResult


@dataclass
class _Var:
    """One QUBO binary, i.e. one (generator, level) operating point."""

    index: int
    gen_id: str
    power: float  # MW produced if this level is selected
    cost: float   # operating cost if this level is selected
    is_off: bool


@dataclass
class QuboModel:
    """A QUBO instance plus the metadata needed to decode a solution.

    Attributes:
        linear: var index -> linear coefficient.
        quadratic: (i, j) with i < j -> coefficient.
        offset: constant energy term.
        variables: per-index operating-point metadata.
        groups: gen_id -> list of var indices forming its one-hot group.
        demand: the demand the balance penalty targets (MW).
        penalty: the (A = B) penalty weight used.
    """

    linear: dict[int, float] = field(default_factory=dict)
    quadratic: dict[tuple[int, int], float] = field(default_factory=dict)
    offset: float = 0.0
    variables: list[_Var] = field(default_factory=list)
    groups: dict[str, list[int]] = field(default_factory=dict)
    demand: float = 0.0
    penalty: float = 0.0

    @property
    def num_vars(self) -> int:
        return len(self.variables)


def _operating_points(p_min: float, p_max: float, step: float) -> list[float]:
    """Discrete on-power levels from p_min to p_max, always including p_max."""
    if step <= 0:
        raise ValueError("step must be positive.")
    powers: list[float] = []
    v = p_min
    while v < p_max:
        powers.append(round(v, 9))
        v += step
    if not powers or powers[-1] != p_max:
        powers.append(round(p_max, 9))
    return powers


def build_qubo(grid: GridModel, step: float, penalty: float | None = None) -> QuboModel:
    """Construct the one-hot QUBO for a grid instance.

    Args:
        grid: The problem instance (already validated).
        step: Discretization granularity in MW for generator output.
        penalty: Weight A = B for the one-hot and balance penalties. If None, a
            value guaranteed to dominate any operating-cost saving is derived.

    Returns:
        A fully assembled QuboModel.
    """
    model = QuboModel(demand=grid.total_demand)

    # 1. Enumerate variables (operating points) and group them per generator.
    idx = 0
    max_cost_per_gen: list[float] = []
    for g in grid.generators:
        group: list[int] = []
        # Off level.
        model.variables.append(_Var(idx, g.id, power=0.0, cost=0.0, is_off=True))
        group.append(idx)
        idx += 1
        # On levels.
        gen_costs = [0.0]
        for p in _operating_points(g.p_min, g.p_max, step):
            cost = g.cost_per_mwh * p + g.startup_cost
            model.variables.append(_Var(idx, g.id, power=p, cost=cost, is_off=False))
            group.append(idx)
            gen_costs.append(cost)
            idx += 1
        model.groups[g.id] = group
        max_cost_per_gen.append(max(gen_costs))

    # 2. Penalty weight: exceed the largest operating cost any single dispatch
    #    could incur, so violating a constraint never pays off.
    if penalty is None:
        penalty = sum(max_cost_per_gen) + 1.0
    model.penalty = penalty
    A = B = penalty
    D = model.demand

    # 3. Operating-cost linear terms.
    for v in model.variables:
        model.linear[v.index] = model.linear.get(v.index, 0.0) + v.cost

    # 4. One-hot penalty A * (sum_group y - 1)^2 per generator.
    #    Expands to: -A on each var, +2A on each within-group pair, +A constant.
    for group in model.groups.values():
        for vi in group:
            model.linear[vi] = model.linear.get(vi, 0.0) - A
        for a in range(len(group)):
            for b in range(a + 1, len(group)):
                key = (min(group[a], group[b]), max(group[a], group[b]))
                model.quadratic[key] = model.quadratic.get(key, 0.0) + 2 * A
        model.offset += A

    # 5. Balance penalty B * (sum_v P_v y_v - D)^2 across ALL variables.
    #    Linear: B*(P^2 - 2 D P); quadratic: +2 B P_i P_j; constant: B*D^2.
    vars_ = model.variables
    for v in vars_:
        model.linear[v.index] = model.linear.get(v.index, 0.0) + B * (
            v.power**2 - 2 * D * v.power
        )
    for a in range(len(vars_)):
        for b in range(a + 1, len(vars_)):
            pij = vars_[a].power * vars_[b].power
            if pij == 0.0:
                continue
            key = (vars_[a].index, vars_[b].index)
            model.quadratic[key] = model.quadratic.get(key, 0.0) + 2 * B * pij
    model.offset += B * D * D

    return model


def qubo_energy(model: QuboModel, bits: dict[int, int] | list[int]) -> float:
    """Evaluate the QUBO energy H(y) for a binary assignment."""
    if isinstance(bits, list):
        bits = {i: b for i, b in enumerate(bits)}
    energy = model.offset
    for i, coeff in model.linear.items():
        energy += coeff * bits.get(i, 0)
    for (i, j), coeff in model.quadratic.items():
        energy += coeff * bits.get(i, 0) * bits.get(j, 0)
    return energy


def decode(
    model: QuboModel, bits: dict[int, int] | list[int], solver: str, tol: float = 1e-6
) -> DispatchResult:
    """Turn a QUBO bit assignment into a DispatchResult.

    A result is feasible only if every generator selected exactly one level and
    total generation matches demand. Reported total_cost is the true operating
    cost (penalties excluded); for a feasible assignment it equals the energy.

    Args:
        model: The QUBO the bits were solved against.
        bits: Binary assignment (dict index->0/1 or list).
        solver: Name to record on the result.
        tol: Tolerance for the power-balance check.
    """
    if isinstance(bits, list):
        bits = {i: b for i, b in enumerate(bits)}

    outputs: dict[str, float] = {}
    committed: set[str] = set()
    cost = 0.0
    one_hot_ok = True

    by_index = {v.index: v for v in model.variables}
    for gen_id, group in model.groups.items():
        selected = [i for i in group if bits.get(i, 0) == 1]
        if len(selected) != 1:
            one_hot_ok = False
            # Best-effort decode: treat as off if ambiguous.
            outputs[gen_id] = 0.0
            continue
        v = by_index[selected[0]]
        outputs[gen_id] = v.power
        cost += v.cost
        if not v.is_off:
            committed.add(gen_id)

    balance_ok = abs(sum(outputs.values()) - model.demand) <= tol
    feasible = one_hot_ok and balance_ok

    return DispatchResult(
        committed=frozenset(committed),
        outputs=outputs,
        total_cost=cost if feasible else None,
        feasible=feasible,
        solver=solver,
        meta={"one_hot_ok": one_hot_ok, "balance_ok": balance_ok},
    )
