# In Plain English

A no-jargon walkthrough of what this project does and why it's built the way it
is. If the main [README](../README.md) felt dense, start here.

---

## The problem, in one sentence

A power grid operator has to decide, every few minutes: **which generators to
switch on, and how much each should produce, to meet electricity demand at the
lowest cost.**

Switching a generator on or off is a yes/no choice, and with many generators the
number of possible combinations explodes. Ten generators already give over a
thousand combinations; a realistic grid gives more combinations than there are
atoms in the universe. That blow-up is what makes the problem hard — and why
people wonder whether quantum computers could help.

---

## What this project builds — four ways to solve the same problem

Think of them as four calculators that should all give the **same answer**.

| # | Calculator | What it is | Trade-off |
|---|-----------|------------|-----------|
| 1 | **Brute force** | Tries *every* on/off combination and keeps the cheapest. | Always correct, but hopelessly slow on big grids. It's the **answer key**. |
| 2 | **MILP** | The method actually used to run real grids today. | Fast and scalable. The practical baseline. |
| 3 | **QUBO (plain Python)** | The problem *rewritten* into the special form a quantum computer needs. | Faithful, but the rewrite is lossy — see below. |
| 4 | **QUBO (Qiskit)** | The same rewritten problem, run through IBM's quantum toolkit (exact mode). | Confirms the rewrite is correct before any real quantum run. |

On the project's test grid, the cheapest possible answer is **\$1,800** — and
**all four calculators agree on it.** That agreement is the entire point of this
stage.

---

## The catch: something is lost in translation

A quantum computer can't read the problem in its everyday form. It needs it
rewritten into a format called **QUBO**, which only speaks in **on/off
switches**.

But a generator's output isn't on/off — it's a smooth dial that can be set to
any value from zero up to its maximum. To fit that into QUBO, we have to **chop
the dial into a handful of fixed settings** (say, 10 MW, 20 MW, 30 MW…). That
approximation is unavoidable, and being honest about it is a core goal of this
project rather than something to hide.

The demand requirement ("generation must exactly equal demand") also can't be
stated directly in QUBO, so it's turned into a **penalty**: missing the target
makes the answer score worse, which nudges the solver toward valid solutions.

---

## Why "all four agree" matters so much

The real quantum algorithm (called **QAOA**, coming in a later step) is finicky
and only approximate. It **will** sometimes return a wrong or slightly-off
answer. When that happens, there are normally three possible explanations:

1. the quantum method is genuinely struggling, **or**
2. we made a mistake translating the problem into QUBO, **or**
3. there's a bug in the code.

Because the four calculators above already agree on the correct answer, we've
**ruled out #2 and #3 ahead of time.** So when QAOA later misses, we can say with
confidence: *that's the quantum method's real limitation, not a setup error.*

That confidence is what makes the eventual comparison **credible** — and
credibility is the whole deliverable here. This project is **not** trying to
claim quantum beats classical (it can't, on today's hardware). It's trying to
measure, honestly, *how close quantum gets and why there's a gap.*

---

## Where we are

```
[x] Model the grid
[x] Build the answer key (brute force)
[x] Build the industrial solver (MILP)
[x] Translate to quantum form (QUBO) — and show what's lost in translation
[x] Verify the translation with Qiskit's exact solver
[x] Run the ACTUAL quantum algorithm (QAOA)
[x] Benchmark + write up: how close did quantum get, and why the gap
```

**All steps are done.** The honest answer — measured, not asserted — is in
[RESULTS.md](../RESULTS.md): on these problems the classical solvers are exact
and effectively instant, while QAOA reaches the same answer only on the smallest
cases and gets exponentially slower as the problem grows. No quantum advantage,
but a correct, quantum-ready formulation and a trustworthy baseline to measure
against.
