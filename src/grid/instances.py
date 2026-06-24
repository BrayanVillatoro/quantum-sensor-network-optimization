"""Fixed benchmark instances with known, hand-verifiable optima.

These instances are the project's ground truth. Their optimal solutions are
worked out by hand below so that every solver — brute force, LP, MILP, and the
QUBO/quantum path — can be checked against an answer that does not depend on
any solver being correct. Keep them small and DO NOT change their numbers;
the test suite pins solver behaviour to these optima.
"""

from __future__ import annotations

from .model import Generator, GridModel


def toy_grid() -> GridModel:
    """A 3-generator, single-bus instance with a known optimum.

    Generators (single bus "B1", copper-plate balance):

        id   p_min  p_max  $/MWh  startup
        G1     10     50     20     100
        G2     10     40     30     100
        G3      5     30     50      50

    Total demand: 70 MW.

    Hand-computed optimum
    ---------------------
    Commit {G1, G2} (G3 off). Economic dispatch by merit order: start each
    committed unit at its p_min (G1=10, G2=10 -> 20 MW), then add the cheapest
    incremental capacity first — fill G1 to its p_max (50 MW), leaving 10 MW
    served by G2 (20 MW).

        Outputs:  G1 = 50 MW, G2 = 20 MW, G3 = 0 MW
        Energy cost:  50*20 + 20*30          = 1000 + 600 = 1600
        Startup cost: 100 (G1) + 100 (G2)    =              200
        Total cost:                          =             1800

    Every other commitment is more expensive or infeasible (checked by hand:
    {G1,G2,G3}=1950, {G1,G3}=2150, {G2,G3}=2850, {G1} alone infeasible).

    Returns:
        A fresh GridModel each call (callers may mutate freely).
    """
    return GridModel(
        generators=[
            Generator(id="G1", bus="B1", p_min=10, p_max=50, cost_per_mwh=20, startup_cost=100),
            Generator(id="G2", bus="B1", p_min=10, p_max=40, cost_per_mwh=30, startup_cost=100),
            Generator(id="G3", bus="B1", p_min=5, p_max=30, cost_per_mwh=50, startup_cost=50),
        ],
        lines=[],
        demand={"B1": 70.0},
    )


# The known optimum of toy_grid(), for use in tests and benchmark validation.
TOY_GRID_OPTIMUM = {
    "committed": frozenset({"G1", "G2"}),
    "outputs": {"G1": 50.0, "G2": 20.0, "G3": 0.0},
    "total_cost": 1800.0,
}
