"""Tests for the QUBO formulation itself (no solver, no Qiskit).

These verify the encoding is faithful: a feasible assignment's QUBO energy
equals its true operating cost, and any constraint violation costs strictly
more than the penalty weight is meant to guarantee.
"""

import pytest

from src.grid.instances import toy_grid
from src.qubo import build_qubo, decode, qubo_energy
from src.qubo.encoding import _operating_points


def _bits_for(model, target_powers):
    """Select, per generator, the level whose power matches target (None=off)."""
    bits = {v.index: 0 for v in model.variables}
    by_index = {v.index: v for v in model.variables}
    for gen_id, group in model.groups.items():
        want = target_powers.get(gen_id)  # None -> off
        for i in group:
            v = by_index[i]
            if (want is None and v.is_off) or (want is not None and v.power == want):
                bits[i] = 1
                break
        else:
            raise AssertionError(f"No level with power {want} for {gen_id}")
    return bits


def test_operating_points_include_bounds():
    assert _operating_points(10, 50, 10) == [10, 20, 30, 40, 50]
    # p_max always included even when step doesn't divide the range.
    pts = _operating_points(5, 30, 10)
    assert pts[0] == 5 and pts[-1] == 30


def test_each_generator_has_off_plus_on_levels():
    model = build_qubo(toy_grid(), step=10)
    # G1: off + {10,20,30,40,50} = 6; G2: off + {10,20,30,40} = 5; G3: off + 4 = 5
    assert [len(model.groups[g]) for g in ("G1", "G2", "G3")] == [6, 5, 5]
    assert model.num_vars == 16


def test_feasible_energy_equals_operating_cost():
    model = build_qubo(toy_grid(), step=10)
    # The known optimum: G1=50, G2=20, G3 off -> cost 1800.
    bits = _bits_for(model, {"G1": 50, "G2": 20, "G3": None})
    assert qubo_energy(model, bits) == pytest.approx(1800.0)


def test_balance_violation_is_penalized_above_feasible():
    model = build_qubo(toy_grid(), step=10)
    feasible = qubo_energy(model, _bits_for(model, {"G1": 50, "G2": 20, "G3": None}))
    # Under-serve demand (60 MW instead of 70) -> must cost more after penalty.
    under = qubo_energy(model, _bits_for(model, {"G1": 50, "G2": 10, "G3": None}))
    assert under > feasible


def test_one_hot_violation_is_penalized():
    model = build_qubo(toy_grid(), step=10)
    feasible = qubo_energy(model, _bits_for(model, {"G1": 50, "G2": 20, "G3": None}))
    # Force two levels on for G1 (violate one-hot) on top of the optimum.
    bits = _bits_for(model, {"G1": 50, "G2": 20, "G3": None})
    extra = next(i for i in model.groups["G1"] if bits[i] == 0)
    bits[extra] = 1
    assert qubo_energy(model, bits) > feasible


def test_decode_feasible_assignment():
    model = build_qubo(toy_grid(), step=10)
    bits = _bits_for(model, {"G1": 50, "G2": 20, "G3": None})
    result = decode(model, bits, solver="test")
    assert result.feasible
    assert result.committed == frozenset({"G1", "G2"})
    assert result.outputs == {"G1": 50.0, "G2": 20.0, "G3": 0.0}
    assert result.total_cost == pytest.approx(1800.0)


def test_decode_flags_infeasible_balance():
    model = build_qubo(toy_grid(), step=10)
    bits = _bits_for(model, {"G1": 50, "G2": 10, "G3": None})  # 60 != 70
    result = decode(model, bits, solver="test")
    assert not result.feasible
    assert result.total_cost is None
