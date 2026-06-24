"""QUBO formulation of single-period unit commitment.

QUBO (Quadratic Unconstrained Binary Optimization) is the form quantum solvers
like QAOA consume. It is *binary-only* and *unconstrained*, which forces two
modelling compromises that are the whole reason this layer is interesting:

1. Continuous generator output has no native binary form, so each generator's
   output is **discretized** into a set of power levels (one-hot encoded:
   exactly one level per generator, including an "off" level).
2. The demand-balance equality has no native unconstrained form, so it becomes
   a quadratic **penalty** term whose weight must dominate any cost saving from
   violating it.

The encoding here is built and tested in pure Python so the formulation can be
verified independently of any quantum (or Qiskit) machinery.
"""

from .encoding import QuboModel, build_qubo, decode, qubo_energy

__all__ = ["QuboModel", "build_qubo", "decode", "qubo_energy"]
