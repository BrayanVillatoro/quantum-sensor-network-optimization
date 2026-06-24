"""QAOA solver: the actual quantum algorithm, on a simulator.

QAOA (Quantum Approximate Optimization Algorithm) is the headline method this
project exists to evaluate. Unlike every solver before it, QAOA is:

* **approximate** — it samples low-cost solutions, with no guarantee of finding
  the optimum, and
* **stochastic** — results vary run to run unless a seed is fixed.

It runs on the *same* QuadraticProgram the exact ``qubo_numpy`` solver already
validated, so any gap between QAOA's answer and the known optimum is a property
of QAOA (depth, optimizer, sampling noise) — not of the formulation.

This uses Qiskit's ideal ``StatevectorSampler`` (noiseless simulation). It is
not quantum hardware and claims no quantum advantage; it measures how QAOA
behaves on small instances where the right answer is already known.
"""

from __future__ import annotations

from ..grid.model import GridModel
from ..qubo.encoding import build_qubo, decode
from .qubo import _to_quadratic_program
from .result import DispatchResult


def qaoa(
    grid: GridModel,
    step: float,
    reps: int = 2,
    maxiter: int = 150,
    shots: int = 1024,
    seed: int | None = None,
    penalty: float | None = None,
) -> DispatchResult:
    """Solve the unit-commitment QUBO with QAOA on a statevector simulator.

    Args:
        grid: The problem instance.
        step: Output discretization in MW.
        reps: QAOA circuit depth p (number of cost/mixer layers). Higher depth
            can reach better solutions but costs more to simulate and optimize.
        maxiter: Maximum classical-optimizer (COBYLA) iterations.
        shots: Measurement samples per circuit evaluation.
        seed: Sampler seed for reproducibility. None => nondeterministic.
        penalty: One-hot/balance penalty weight (derived if None).

    Returns:
        The decoded best solution QAOA found. May be sub-optimal or, if QAOA
        lands on a constraint-violating bitstring, infeasible.
    """
    import numpy as np
    from qiskit.primitives import StatevectorSampler
    from qiskit_algorithms import QAOA
    from qiskit_algorithms.optimizers import COBYLA
    from qiskit_optimization.algorithms import MinimumEigenOptimizer

    model = build_qubo(grid, step, penalty)
    qp = _to_quadratic_program(model)

    sampler = StatevectorSampler(seed=seed, default_shots=shots)
    quantum_solver = QAOA(
        sampler=sampler,
        optimizer=COBYLA(maxiter=maxiter),
        reps=reps,
        initial_point=np.zeros(2 * reps),
    )
    solution = MinimumEigenOptimizer(quantum_solver).solve(qp)

    bits = {i: int(round(x)) for i, x in enumerate(solution.x)}
    result = decode(model, bits, solver="qaoa")
    result.meta.update(
        {
            "energy": float(solution.fval),
            "num_vars": model.num_vars,
            "reps": reps,
            "maxiter": maxiter,
            "shots": shots,
            "seed": seed,
        }
    )

    # The optimizer's evaluation count, when the underlying result exposes it.
    inner = getattr(solution, "min_eigen_solver_result", None)
    evals = getattr(inner, "cost_function_evals", None)
    if evals is not None:
        result.meta["cost_function_evals"] = int(evals)

    return result
