"""Solvers that operate on the QUBO formulation.

Two exact solvers, neither of them quantum yet:

* ``qubo_brute`` enumerates every bitstring in pure Python. It exists to prove
  the *formulation* is correct: if the global minimum of the QUBO energy decodes
  to the same dispatch the brute-force oracle found, the penalty weights and
  encoding are sound.
* ``qubo_numpy`` solves the identical QUBO through ``qiskit-optimization`` using
  the exact classical ``NumPyMinimumEigensolver``. This is the bridge to the
  quantum path: QAOA/VQE will later plug into the *same* QuadraticProgram, so
  validating it here isolates "is the QUBO right?" from "is the quantum solver
  behaving?".
"""

from __future__ import annotations

from itertools import product

from ..grid.model import GridModel
from ..qubo.encoding import QuboModel, build_qubo, decode, qubo_energy
from .result import DispatchResult

# Brute enumeration is 2**num_vars; refuse instances that would hang.
_MAX_BRUTE_VARS = 22


def qubo_brute(grid: GridModel, step: float, penalty: float | None = None) -> DispatchResult:
    """Find the exact QUBO minimum by enumerating all bitstrings (pure Python).

    Args:
        grid: The problem instance.
        step: Output discretization in MW.
        penalty: One-hot/balance penalty weight (derived if None).

    Returns:
        The decoded least-energy assignment.
    """
    model = build_qubo(grid, step, penalty)
    n = model.num_vars
    if n > _MAX_BRUTE_VARS:
        raise ValueError(
            f"QUBO has {n} variables; brute enumeration capped at {_MAX_BRUTE_VARS}. "
            "Use qubo_numpy or a coarser step."
        )

    best_bits: tuple[int, ...] | None = None
    best_energy = float("inf")
    for bits in product((0, 1), repeat=n):
        e = qubo_energy(model, list(bits))
        if e < best_energy:
            best_energy = e
            best_bits = bits

    result = decode(model, list(best_bits), solver="qubo_brute")
    result.meta["energy"] = best_energy
    result.meta["num_vars"] = n
    return result


def qubo_numpy(grid: GridModel, step: float, penalty: float | None = None) -> DispatchResult:
    """Solve the QUBO with qiskit-optimization's exact NumPyMinimumEigensolver.

    Args:
        grid: The problem instance.
        step: Output discretization in MW.
        penalty: One-hot/balance penalty weight (derived if None).

    Returns:
        The decoded optimal assignment.
    """
    # Imported lazily so the rest of the package works without Qiskit installed.
    from qiskit_algorithms import NumPyMinimumEigensolver
    from qiskit_optimization import QuadraticProgram
    from qiskit_optimization.algorithms import MinimumEigenOptimizer

    model = build_qubo(grid, step, penalty)
    qp = _to_quadratic_program(model)

    optimizer = MinimumEigenOptimizer(NumPyMinimumEigensolver())
    solution = optimizer.solve(qp)

    # solution.x is aligned to variable creation order, which is var index order.
    bits = {i: int(round(x)) for i, x in enumerate(solution.x)}
    result = decode(model, bits, solver="qubo_numpy")
    result.meta["energy"] = float(solution.fval)
    result.meta["num_vars"] = model.num_vars
    return result


def _to_quadratic_program(model: QuboModel):
    """Convert our QuboModel into a qiskit-optimization QuadraticProgram."""
    from qiskit_optimization import QuadraticProgram

    qp = QuadraticProgram("unit_commitment_qubo")
    for v in model.variables:
        qp.binary_var(name=f"y{v.index}")

    linear = {f"y{i}": c for i, c in model.linear.items()}
    quadratic = {(f"y{i}", f"y{j}"): c for (i, j), c in model.quadratic.items()}
    qp.minimize(constant=model.offset, linear=linear, quadratic=quadratic)
    return qp
