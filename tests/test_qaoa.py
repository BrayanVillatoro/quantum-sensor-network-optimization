"""Tests for the QAOA solver.

QAOA is approximate and stochastic, so these assert *behaviour* rather than an
exact optimum:

* it produces a valid, decodable result,
* it is reproducible under a fixed seed,
* it never beats the exact QUBO minimum (a sanity bound), and
* it gets into the right ballpark on a small instance.

A deliberately tiny 4-qubit instance keeps the simulator cost low; QAOA's gap to
the optimum on *larger* instances is measured by the benchmark scripts, not by
the test suite (statevector simulation grows exponentially with qubit count).
"""

import pytest

from src.grid import Generator, GridModel
from src.solvers import qaoa, qubo_numpy

pytest.importorskip("qiskit_algorithms")
pytest.importorskip("qiskit")


def _tiny_grid():
    # 4 QUBO variables (two fixed-output units, each off/on). Demand 20 MW is met
    # by exactly one unit; the cheaper G0 is optimal at $200.
    return GridModel(
        generators=[
            Generator("G0", "B1", 20, 20, 10, 0),
            Generator("G1", "B1", 20, 20, 30, 0),
        ],
        demand={"B1": 20},
    )


OPTIMUM_COST = 200.0


def test_qaoa_returns_valid_result():
    result = qaoa(_tiny_grid(), step=10, reps=1, maxiter=20, shots=256, seed=1)
    assert result.solver == "qaoa"
    assert set(result.outputs) == {"G0", "G1"}
    assert result.meta["num_vars"] == 4
    assert {"reps", "maxiter", "shots", "seed", "energy"} <= set(result.meta)


def test_qaoa_is_reproducible_with_seed():
    a = qaoa(_tiny_grid(), step=10, reps=1, maxiter=30, shots=256, seed=7)
    b = qaoa(_tiny_grid(), step=10, reps=1, maxiter=30, shots=256, seed=7)
    assert a.outputs == b.outputs
    assert a.total_cost == b.total_cost
    assert a.meta["energy"] == pytest.approx(b.meta["energy"])


def test_qaoa_does_not_beat_exact_optimum():
    grid = _tiny_grid()
    exact = qubo_numpy(grid, step=10)
    approx = qaoa(grid, step=10, reps=1, maxiter=40, shots=256, seed=3)
    # QAOA's energy can't be below the true minimum (allow tiny float slack).
    assert approx.meta["energy"] >= exact.meta["energy"] - 1e-6


def test_qaoa_gets_into_the_ballpark():
    # Across a few seeds, at least one run should be feasible and close to
    # optimal. Documents capability without demanding QAOA always be exact.
    grid = _tiny_grid()
    feasible_costs = [
        r.total_cost
        for seed in range(3)
        if (r := qaoa(grid, step=10, reps=1, maxiter=40, shots=256, seed=seed)).feasible
    ]
    assert feasible_costs, "QAOA found no feasible solution across 3 seeds"
    assert min(feasible_costs) <= 1.5 * OPTIMUM_COST
