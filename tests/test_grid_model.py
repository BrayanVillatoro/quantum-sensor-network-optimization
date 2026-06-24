"""Tests for the grid data model and its validation."""

import pytest

from src.grid import Generator, GridModel, Line
from src.grid.instances import toy_grid


def test_toy_grid_is_valid():
    toy_grid().validate()


def test_totals_and_buses():
    grid = toy_grid()
    assert grid.total_demand == 70.0
    assert grid.total_max_capacity == 120.0  # 50 + 40 + 30
    assert grid.buses == ["B1"]


def test_rejects_empty_grid():
    with pytest.raises(ValueError, match="no generators"):
        GridModel(demand={"B1": 10.0}).validate()


def test_rejects_duplicate_ids():
    grid = GridModel(
        generators=[
            Generator("G1", "B1", 0, 50, 20),
            Generator("G1", "B1", 0, 40, 30),
        ],
        demand={"B1": 10.0},
    )
    with pytest.raises(ValueError, match="Duplicate generator id"):
        grid.validate()


def test_rejects_pmax_below_pmin():
    grid = GridModel(
        generators=[Generator("G1", "B1", 50, 10, 20)],
        demand={"B1": 10.0},
    )
    with pytest.raises(ValueError, match="below p_min"):
        grid.validate()


def test_rejects_demand_exceeding_capacity():
    grid = GridModel(
        generators=[Generator("G1", "B1", 0, 50, 20)],
        demand={"B1": 100.0},
    )
    with pytest.raises(ValueError, match="Infeasible"):
        grid.validate()


def test_rejects_self_looping_line():
    grid = GridModel(
        generators=[Generator("G1", "B1", 0, 50, 20)],
        lines=[Line("B1", "B1", 100.0)],
        demand={"B1": 10.0},
    )
    with pytest.raises(ValueError, match="to itself"):
        grid.validate()


def test_rejects_negative_demand():
    grid = GridModel(
        generators=[Generator("G1", "B1", 0, 50, 20)],
        demand={"B1": -5.0},
    )
    with pytest.raises(ValueError, match="negative demand"):
        grid.validate()
