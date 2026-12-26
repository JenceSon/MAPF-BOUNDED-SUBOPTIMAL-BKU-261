"""M1: CBS, the optimal MAPF solver.

Shared-interface signature:
    solve_cbs(grid, starts, goals, timeout=60.0, **options) -> (paths, stats)
"""

from .cbs import solve as solve_cbs

__all__ = ["solve_cbs"]
