"""Solvers for the unit-commitment / economic-dispatch problem.

Every solver takes a ``GridModel`` and returns a ``DispatchResult``, so they can
be benchmarked against one another. ``brute_force`` is the exact oracle that the
others are validated against.
"""

from .result import DispatchResult
from .brute_force import brute_force, economic_dispatch
from .milp import milp
from .qubo import qubo_brute, qubo_numpy
from .qaoa import qaoa

__all__ = [
    "DispatchResult",
    "brute_force",
    "economic_dispatch",
    "milp",
    "qubo_brute",
    "qubo_numpy",
    "qaoa",
]
