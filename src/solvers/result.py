"""Re-export of the shared result type.

The definition lives in :mod:`src.result` to avoid an import cycle between the
``solvers`` and ``qubo`` packages. This module is kept so existing
``from .result import DispatchResult`` imports within ``solvers`` keep working.
"""

from ..result import DispatchResult

__all__ = ["DispatchResult"]
