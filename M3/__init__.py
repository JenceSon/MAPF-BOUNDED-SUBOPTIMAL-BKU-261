"""M3: Prioritized Conflicts, an improvement of CBS, built on MDDs.

Shared-interface signature:
    solve_cbs_pc(grid, starts, goals, timeout=60.0, **options) -> (paths, stats)
"""

from .cbs_pc import solve as solve_cbs_pc

__all__ = ["solve_cbs_pc"]
