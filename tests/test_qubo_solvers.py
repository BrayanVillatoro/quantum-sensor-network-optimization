"""Tests tying the QUBO solvers back to the brute-force oracle.

The pure-Python ``qubo_brute`` validates the formulation; ``qubo_numpy`` (Qiskit)
validates the bridge to the quantum path. Both must reproduce the oracle's
optimum on instances whose optimum lands on the discretization grid.
"""

import pytest

from src.grid import Generator, GridModel
from src.grid.instances import TOY_GRID_OPTIMUM, toy_grid
from src.solvers import brute_force, qubo_brute, qubo_numpy


def _grid(specs, demand):
    gens = [Generator(f"G{i}", "B1", *spec) for i, spec in enumerate(specs)]
    return GridModel(generators=gens, demand={"B1": demand})


# Instances whose optimum lands exactly on a step grid, so the discretized QUBO
# optimum should equal the continuous oracle optimum. Kept small: the Qiskit
# exact solver is 2**(num QUBO vars), so these stay well under ~12 variables.
GRID_ALIGNED = [
    (_grid([(0, 30, 10, 0), (0, 30, 20, 0)], 40), 10),            # 10 vars
    (_grid([(10, 30, 15, 50), (10, 30, 25, 50), (0, 20, 40, 0)], 50), 10),  # 12 vars
]


def test_qubo_brute_matches_oracle_on_toy_grid():
    result = qubo_brute(toy_grid(), step=10)
    assert result.feasible
    assert result.committed == TOY_GRID_OPTIMUM["committed"]
    assert result.total_cost == pytest.approx(TOY_GRID_OPTIMUM["total_cost"])
    assert result.outputs == TOY_GRID_OPTIMUM["outputs"]


@pytest.mark.parametrize("grid, step", GRID_ALIGNED)
def test_qubo_brute_cost_equals_oracle(grid, step):
    oracle = brute_force(grid)
    result = qubo_brute(grid, step=step)
    assert result.feasible
    assert result.total_cost == pytest.approx(oracle.total_cost)


def test_qubo_brute_rejects_oversized_instance():
    # Tiny step on a wide range blows past the enumeration cap.
    big = _grid([(0, 1000, 10, 0)], 500)
    with pytest.raises(ValueError, match="capped"):
        qubo_brute(big, step=1)


# --- Qiskit path -----------------------------------------------------------

pytest.importorskip("qiskit_optimization")
pytest.importorskip("qiskit_algorithms")


def test_qubo_numpy_matches_oracle_on_toy_grid():
    result = qubo_numpy(toy_grid(), step=10)
    assert result.feasible
    assert result.committed == TOY_GRID_OPTIMUM["committed"]
    assert result.total_cost == pytest.approx(TOY_GRID_OPTIMUM["total_cost"])


@pytest.mark.parametrize("grid, step", GRID_ALIGNED)
def test_qubo_numpy_cost_equals_oracle(grid, step):
    oracle = brute_force(grid)
    result = qubo_numpy(grid, step=step)
    assert result.feasible
    assert result.total_cost == pytest.approx(oracle.total_cost)


def test_qubo_numpy_and_brute_agree():
    # The two QUBO solvers solve the identical formulation -> identical answer.
    grid, step = GRID_ALIGNED[0]
    a = qubo_brute(grid, step=step)
    b = qubo_numpy(grid, step=step)
    assert a.committed == b.committed
    assert a.total_cost == pytest.approx(b.total_cost)
    assert a.meta["energy"] == pytest.approx(b.meta["energy"])
