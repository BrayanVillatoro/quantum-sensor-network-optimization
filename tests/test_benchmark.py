"""Tests for the benchmark harness (logic only; QAOA excluded for speed)."""

import pytest

from src.benchmark import (
    benchmark_instance,
    optimality_gap,
    records_to_csv,
    records_to_markdown,
)
from src.grid import Generator, GridModel


def _grid():
    # Optimum: G0=30 ($300) + G1=10 ($200) = $500.
    return GridModel(
        generators=[
            Generator("G0", "B1", 0, 30, 10, 0),
            Generator("G1", "B1", 0, 30, 20, 0),
        ],
        demand={"B1": 40},
    )


def test_optimality_gap_math():
    assert optimality_gap(550, 500) == pytest.approx(10.0)
    assert optimality_gap(500, 500) == pytest.approx(0.0)
    assert optimality_gap(None, 500) is None
    assert optimality_gap(500, 0) is None


def test_benchmark_records_classical_solvers():
    records = benchmark_instance(
        "t", _grid(), step=10, run_qaoa=False
    )
    solvers = {r.solver for r in records}
    assert solvers == {"brute_force", "milp", "qubo_numpy"}
    for r in records:
        assert r.generators == 2
        assert r.qubo_vars == 10
        assert r.runtime_s >= 0
        # Every exact solver should hit the optimum -> zero gap.
        assert r.feasible and r.gap_pct == pytest.approx(0.0)


def test_csv_and_markdown_render():
    records = benchmark_instance("t", _grid(), step=10, run_qaoa=False)
    csv = records_to_csv(records)
    assert csv.splitlines()[0].startswith("instance,generators,qubo_vars,solver")
    assert "brute_force" in csv

    md = records_to_markdown(records)
    assert md.startswith("| Instance | Gens | Qubits |")
    assert "qubo_numpy" in md
