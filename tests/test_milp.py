"""Tests for the MILP baseline, cross-checked against the brute-force oracle.

The central guarantee: on any instance small enough for brute force, the MILP
must return the same optimal cost. That equivalence is what lets us trust the
MILP on larger instances the oracle cannot reach.
"""

import pytest

from src.grid import Generator, GridModel
from src.grid.instances import TOY_GRID_OPTIMUM, toy_grid
from src.solvers import brute_force, milp


def _grid(specs, demand):
    """Build a single-bus grid from (p_min, p_max, cost, startup) tuples."""
    gens = [
        Generator(f"G{i}", "B1", *spec) for i, spec in enumerate(specs)
    ]
    return GridModel(generators=gens, demand={"B1": demand})


# A spread of fixed instances covering p_min floors, startup trade-offs, and
# tight/loose capacity. Each is small enough to brute-force.
CROSS_CHECK_GRIDS = [
    _grid([(10, 50, 20, 100), (10, 40, 30, 100), (5, 30, 50, 50)], 70),
    _grid([(0, 100, 90, 0), (0, 30, 10, 0), (0, 30, 10, 0)], 50),
    _grid([(20, 60, 15, 200), (20, 60, 25, 50), (0, 40, 40, 0)], 80),
    _grid([(5, 25, 12, 30), (5, 25, 18, 30), (5, 25, 22, 30), (5, 25, 35, 30)], 60),
]


def test_milp_matches_oracle_on_toy_grid():
    result = milp(toy_grid())
    assert result.feasible
    assert result.committed == TOY_GRID_OPTIMUM["committed"]
    assert result.total_cost == pytest.approx(TOY_GRID_OPTIMUM["total_cost"])
    for gid, mw in TOY_GRID_OPTIMUM["outputs"].items():
        assert result.outputs[gid] == pytest.approx(mw)


@pytest.mark.parametrize("grid", CROSS_CHECK_GRIDS)
def test_milp_cost_equals_oracle(grid):
    oracle = brute_force(grid)
    result = milp(grid)
    assert result.feasible == oracle.feasible
    assert result.total_cost == pytest.approx(oracle.total_cost)


@pytest.mark.parametrize("grid", CROSS_CHECK_GRIDS)
def test_milp_dispatch_is_balanced(grid):
    result = milp(grid)
    assert sum(result.outputs.values()) == pytest.approx(grid.total_demand)


@pytest.mark.parametrize("grid", CROSS_CHECK_GRIDS)
def test_milp_respects_commitment_bounds(grid):
    result = milp(grid)
    by_id = {g.id: g for g in grid.generators}
    for gid, mw in result.outputs.items():
        if gid in result.committed:
            assert by_id[gid].p_min - 1e-6 <= mw <= by_id[gid].p_max + 1e-6
        else:
            assert mw == pytest.approx(0.0)


def test_milp_reports_infeasible():
    # Single unit with a floor of 40 MW cannot serve 5 MW of demand.
    grid = GridModel(
        generators=[Generator("G1", "B1", p_min=40, p_max=50, cost_per_mwh=20)],
        demand={"B1": 5.0},
    )
    result = milp(grid)
    assert not result.feasible
    assert result.total_cost is None
