"""M2: bounded-suboptimal MAPF solvers ECBS and EECBS.

Both have the shared-interface signature
    solve(grid, starts, goals, timeout=60.0, w=1.2) -> (paths, stats)
"""

from .ecbs import solve as solve_ecbs
from .eecbs import solve as solve_eecbs

__all__ = ["solve_ecbs", "solve_eecbs"]
