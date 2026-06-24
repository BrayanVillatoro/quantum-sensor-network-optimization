"""Tests pinning the brute-force oracle to hand-computed optima.

These are the project's ground-truth assertions: if brute force ever stops
producing the optimum worked out by hand in ``instances.py``, something is
wrong here, not in a downstream solver.
"""

import pytest

from src.grid import Generator, GridModel
from src.grid.instances import TOY_GRID_OPTIMUM, toy_grid
from src.solvers import brute_force, economic_dispatch


def test_toy_grid_matches_hand_computed_optimum():
    result = brute_force(toy_grid())

    assert result.feasible
    assert result.committed == TOY_GRID_OPTIMUM["committed"]
    assert result.total_cost == TOY_GRID_OPTIMUM["total_cost"]
    assert result.outputs == TOY_GRID_OPTIMUM["outputs"]


def test_brute_force_evaluates_all_combinations():
    result = brute_force(toy_grid())
    assert result.meta["combinations_evaluated"] == 2**3


def test_dispatch_meets_demand_exactly():
    result = brute_force(toy_grid())
    assert sum(result.outputs.values()) == pytest.approx(70.0)


def test_off_units_produce_zero():
    result = brute_force(toy_grid())
    for gid, mw in result.outputs.items():
        if gid not in result.committed:
            assert mw == 0.0


def test_economic_dispatch_respects_bounds():
    gens = toy_grid().generators
    outputs, _ = economic_dispatch(gens[:2], demand=70.0)
    for g in gens[:2]:
        assert g.p_min <= outputs[g.id] <= g.p_max


def test_economic_dispatch_infeasible_when_demand_too_low():
    # Both committed units have a floor; demand below the combined floor cannot
    # be served without violating p_min.
    gens = [
        Generator("A", "B1", p_min=20, p_max=50, cost_per_mwh=10),
        Generator("B", "B1", p_min=20, p_max=50, cost_per_mwh=10),
    ]
    assert economic_dispatch(gens, demand=10.0) is None


def test_infeasible_grid_returns_infeasible_result():
    # A single unit whose floor exceeds demand: no commitment can serve 5 MW
    # (turn it on -> min 40 MW; leave it off -> 0 MW).
    grid = GridModel(
        generators=[Generator("G1", "B1", p_min=40, p_max=50, cost_per_mwh=20)],
        demand={"B1": 5.0},
    )
    result = brute_force(grid)
    assert not result.feasible
    assert result.total_cost is None


def test_picks_cheaper_of_two_valid_commitments():
    # One expensive big unit vs two cheap small units that together cover demand.
    grid = GridModel(
        generators=[
            Generator("BIG", "B1", p_min=0, p_max=100, cost_per_mwh=90, startup_cost=0),
            Generator("S1", "B1", p_min=0, p_max=30, cost_per_mwh=10, startup_cost=0),
            Generator("S2", "B1", p_min=0, p_max=30, cost_per_mwh=10, startup_cost=0),
        ],
        demand={"B1": 50.0},
    )
    result = brute_force(grid)
    # Cheapest: run both small units flat out (30+20) at $10, BIG off.
    assert result.committed == frozenset({"S1", "S2"})
    assert result.total_cost == pytest.approx(500.0)
