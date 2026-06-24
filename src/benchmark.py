"""Benchmark harness: run every solver on an instance and compare honestly.

For each instance this records, per solver: feasibility, cost, optimality gap,
and wall-clock runtime. The optimality gap is measured against the *continuous*
optimum found by the brute-force oracle, so it captures both sources of error
the QUBO/quantum path introduces:

* **discretization loss** — chopping continuous output into levels (affects the
  exact QUBO solvers too), and
* **approximation loss** — QAOA failing to reach even the discretized optimum.

The harness deliberately depends only on the standard library plus the solvers,
so it produces a plain CSV anyone can open. Plotting is left to the caller.
"""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass

from .grid.model import GridModel
from .qubo.encoding import build_qubo
from .result import DispatchResult
from .solvers import brute_force, milp, qaoa, qubo_numpy


@dataclass
class BenchmarkRecord:
    """One (instance, solver) measurement."""

    instance: str
    generators: int
    qubo_vars: int
    solver: str
    feasible: bool
    total_cost: float | None
    gap_pct: float | None
    runtime_s: float
    notes: str = ""


def _timed(fn, *args, **kwargs) -> tuple[DispatchResult, float]:
    """Run a solver and return (result, wall-clock seconds)."""
    start = time.perf_counter()
    result = fn(*args, **kwargs)
    return result, time.perf_counter() - start


def optimality_gap(cost: float | None, optimal: float | None) -> float | None:
    """Percent above the optimal cost, or None if undefined."""
    if cost is None or optimal is None or optimal <= 0:
        return None
    return (cost - optimal) / optimal * 100.0


def benchmark_instance(
    name: str,
    grid: GridModel,
    step: float,
    *,
    run_brute: bool = True,
    run_milp: bool = True,
    run_qubo_exact: bool = True,
    run_qaoa: bool = True,
    qaoa_seeds: tuple[int, ...] = (0, 1, 2),
    qaoa_kwargs: dict | None = None,
) -> list[BenchmarkRecord]:
    """Run the selected solvers on one instance and return their records.

    The continuous optimum (brute force) sets the reference for every gap. QAOA
    is run across ``qaoa_seeds`` and the best feasible run is reported, since a
    single stochastic run understates what the method can do.
    """
    grid.validate()
    qaoa_kwargs = qaoa_kwargs or {}
    n_gen = len(grid.generators)
    n_vars = build_qubo(grid, step).num_vars

    # Reference optimum from the oracle (also a benchmarked solver).
    oracle, oracle_t = _timed(brute_force, grid)
    optimal = oracle.total_cost

    records: list[BenchmarkRecord] = []

    def add(result: DispatchResult, runtime: float, notes: str = ""):
        records.append(
            BenchmarkRecord(
                instance=name,
                generators=n_gen,
                qubo_vars=n_vars,
                solver=result.solver,
                feasible=result.feasible,
                total_cost=result.total_cost,
                gap_pct=optimality_gap(result.total_cost, optimal),
                runtime_s=runtime,
                notes=notes,
            )
        )

    if run_brute:
        add(oracle, oracle_t, "exact oracle (continuous)")
    if run_milp:
        result, t = _timed(milp, grid)
        add(result, t, "exact (continuous)")
    if run_qubo_exact:
        result, t = _timed(qubo_numpy, grid, step)
        add(result, t, f"exact on discretized QUBO (step={step})")
    if run_qaoa:
        best: DispatchResult | None = None
        total_t = 0.0
        for seed in qaoa_seeds:
            result, t = _timed(qaoa, grid, step, seed=seed, **qaoa_kwargs)
            total_t += t
            if result.feasible and (
                best is None or result.total_cost < best.total_cost
            ):
                best = result
        if best is None:  # never feasible; report the last run for context
            best = result
        add(best, total_t, f"best of {len(qaoa_seeds)} seeds")

    return records


def run_benchmark(instances, **kwargs) -> list[BenchmarkRecord]:
    """Benchmark a list of (name, grid, step) instances; flatten all records."""
    records: list[BenchmarkRecord] = []
    for name, grid, step in instances:
        records.extend(benchmark_instance(name, grid, step, **kwargs))
    return records


def records_to_csv(records: list[BenchmarkRecord]) -> str:
    """Render records as CSV text (stdlib only, no pandas)."""
    import csv
    import io

    buf = io.StringIO()
    fields = list(asdict(records[0]).keys()) if records else []
    writer = csv.DictWriter(buf, fieldnames=fields)
    writer.writeheader()
    for r in records:
        writer.writerow(asdict(r))
    return buf.getvalue()


def records_to_markdown(records: list[BenchmarkRecord]) -> str:
    """Render records as a GitHub-flavoured Markdown table."""
    headers = ["Instance", "Gens", "Qubits", "Solver", "Feasible", "Cost", "Gap %", "Time (s)"]
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    for r in records:
        cost = "—" if r.total_cost is None else f"{r.total_cost:.0f}"
        gap = "—" if r.gap_pct is None else f"{r.gap_pct:.1f}"
        lines.append(
            "| "
            + " | ".join(
                [
                    r.instance,
                    str(r.generators),
                    str(r.qubo_vars),
                    r.solver,
                    "yes" if r.feasible else "no",
                    cost,
                    gap,
                    f"{r.runtime_s:.3f}",
                ]
            )
            + " |"
        )
    return "\n".join(lines)
