# Benchmark Results

An honest comparison of five solvers on the same unit-commitment instances. The
headline is **not** that quantum wins — it doesn't, and can't, at these scales.
The headline is what an apples-to-apples measurement actually shows.

> Reproduce with: `python benchmarks/run_benchmark.py`, which writes the full
> data to `results/benchmark.csv` (generated locally; not committed). Numbers
> below are from a noiseless `StatevectorSampler` simulation; real hardware
> would be worse, not better.

---

## The numbers

Four instances of growing size. "Qubits" is the number of binary variables in
the QUBO. "Gap %" is cost above the true (continuous) optimum found by brute
force. QAOA is reported as the best of 3 random seeds.

| Instance | Gens | Qubits | Solver | Feasible | Cost | Gap % | Time (s) |
|---|---|---|---|---|---|---|---|
| tiny | 2 | 4 | brute_force | yes | 200 | 0.0 | 0.000 |
| tiny | 2 | 4 | milp | yes | 200 | 0.0 | 0.025 |
| tiny | 2 | 4 | qubo_numpy | yes | 200 | 0.0 | 1.220* |
| tiny | 2 | 4 | **qaoa** | yes | 200 | 0.0 | **1.502** |
| small | 2 | 8 | brute_force | yes | 450 | 0.0 | 0.000 |
| small | 2 | 8 | milp | yes | 450 | 0.0 | 0.028 |
| small | 2 | 8 | qubo_numpy | yes | 450 | 0.0 | 0.008 |
| small | 2 | 8 | **qaoa** | yes | 450 | 0.0 | **18.870** |
| medium | 3 | 12 | brute_force | yes | 1050 | 0.0 | 0.000 |
| medium | 3 | 12 | milp | yes | 1050 | 0.0 | 0.032 |
| medium | 3 | 12 | qubo_numpy | yes | 1050 | 0.0 | 0.013 |
| large | 3 | 16 | brute_force | yes | 1800 | 0.0 | 0.000 |
| large | 3 | 16 | milp | yes | 1800 | 0.0 | 0.019 |
| large | 3 | 16 | qubo_numpy | yes | 1800 | 0.0 | 0.039 |

\* The first Qiskit call in a process pays a one-time import/setup cost; later
exact QUBO solves are sub-0.05 s.

QAOA is **not run** on the 12- and 16-qubit instances: noiseless statevector
simulation costs roughly `2**qubits`, so those runs are prohibitively slow on a
laptop. That omission is itself a result (see below).

---

## What this actually shows

**1. The whole pipeline agrees — empirically, not just on the toy case.**
On every instance, all solvers that ran returned the *same* optimal cost (0.0 %
gap). Five independent methods — exhaustive search, LP/MILP, an exact QUBO
solve in pure Python, the same QUBO through Qiskit, and QAOA — converge on one
answer. This is the payoff of building classical-first: the comparison is
trustworthy because "correct" was established five different ways.

**2. Classical solvers are instant and exact at every size tested.**
MILP never exceeds ~0.03 s and is always optimal. This is the bar quantum has to
clear, and the reason no one runs grids on quantum computers today.

**3. QAOA can match the optimum on toy sizes — but the cost explodes.**
QAOA found the exact optimum on both the 4- and 8-qubit instances. But its
runtime went from **1.5 s → 18.9 s** for just **4 → 8 qubits** — about a 12×
jump for 4 extra qubits, exactly the exponential blow-up expected from
statevector simulation. At 8 qubits QAOA is already **~2,000× slower** than the
exact QUBO solver (18.9 s vs 0.008 s) while producing the *same* answer. The 12-
and 16-qubit instances couldn't be run with QAOA at all on this machine.

**4. QAOA is stochastic — single runs miss.**
Individual seeds do *not* reliably find the optimum (during development a single
10-qubit run returned a feasible-but-wrong \$700 against a \$500 optimum). The
table's clean 0.0 % gaps are **best-of-3-seeds**, which recovers the optimum but
multiplies the already-large runtime by the number of seeds.

**5. The reported gaps are 0 % partly by construction.**
These instances were chosen so the optimum lands exactly on the discretization
grid. A finer dial (smaller `step`) would represent output more faithfully but
cost more qubits; a coarser one would introduce a real discretization gap *even
for the exact solvers*. The QUBO mapping trades qubits for fidelity, and these
results sit at the favorable end of that trade on purpose.

---

## Honest takeaway

On classical hardware, for this problem, **the classical solvers win
decisively** — they are exact and effectively instantaneous, while QAOA is
exponentially slower to reach the same answer and stochastic about reaching it
at all. Nothing here demonstrates, or claims, quantum advantage.

What the project *does* deliver is the thing that's actually achievable today: a
correct, validated formulation of the problem in quantum-ready form, and an
honest measurement of where the quantum approach stands. The encoding is in
place for the day hardware is large and quiet enough to change this picture —
and the benchmark above is the baseline that day would have to beat.
