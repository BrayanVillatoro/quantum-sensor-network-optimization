"""Grid data model: generators, lines, and the network they form.

This package defines the problem instance only — no solving logic. Every solver
(brute force, LP, MILP, QUBO/quantum) reads from these objects, so getting the
representation right here is what keeps the rest of the project simple.
"""

from .model import Generator, Line, GridModel

__all__ = ["Generator", "Line", "GridModel"]
