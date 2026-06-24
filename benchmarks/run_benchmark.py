"""Run the solver benchmark and write results to results/benchmark.csv.

Usage:
    python benchmarks/run_benchmark.py

Instances grow in QUBO-variable (qubit) count so the output shows how the
classical solvers stay fast and exact while QAOA's runtime and optimality gap
grow with problem size. QAOA is capped to small instances on purpose — noiseless
statevector simulation scales as 2**qubits, which is itself a headline finding.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Allow running as a plain script (python benchmarks/run_benchmark.py).
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.benchmark import records_to_csv, records_to_markdown, run_benchmark  # noqa: E402
from src.grid import Generator, GridModel  # noqa: E402

# QAOA simulation cost explodes with qubit count, so only instances at or below
# this many QUBO variables get the quantum solver.
QAOA_QUBIT_CAP = 8


def _grid(specs, demand):
    gens = [Generator(f"G{i}", "B1", *spec) for i, spec in enumerate(specs)]
    return GridModel(generators=gens, demand={"B1": demand})


# (name, grid, step). Chosen so optima land on the discretization grid; QUBO-var
# counts roughly: tiny=4, small=8, medium=12, large=16.
INSTANCES = [
    ("tiny", _grid([(20, 20, 10, 0), (20, 20, 30, 0)], 20), 10),
    ("small", _grid([(0, 20, 10, 0), (0, 20, 20, 50)], 30), 10),
    ("medium", _grid([(10, 30, 15, 50), (10, 30, 25, 50), (0, 20, 40, 0)], 50), 10),
    ("large", _grid([(10, 50, 20, 100), (10, 40, 30, 100), (5, 30, 50, 50)], 70), 10),
]


def main() -> None:
    records = []
    for name, grid, step in INSTANCES:
        from src.qubo.encoding import build_qubo

        n_vars = build_qubo(grid, step).num_vars
        run_qaoa = n_vars <= QAOA_QUBIT_CAP
        print(f"Running '{name}' ({n_vars} qubits, QAOA={'on' if run_qaoa else 'SKIPPED'})...")
        records.extend(
            run_benchmark(
                [(name, grid, step)],
                run_qaoa=run_qaoa,
                qaoa_seeds=(0, 1, 2),
                qaoa_kwargs={"reps": 2, "maxiter": 80, "shots": 512},
            )
        )

    out_dir = Path(__file__).resolve().parents[1] / "results"
    out_dir.mkdir(exist_ok=True)
    csv_path = out_dir / "benchmark.csv"
    csv_path.write_text(records_to_csv(records), encoding="utf-8")

    print("\n" + records_to_markdown(records))
    print(f"\nWrote {csv_path}")


if __name__ == "__main__":
    main()
