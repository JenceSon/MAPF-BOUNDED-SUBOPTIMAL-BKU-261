"""CBS+PC: M1's CBS with Prioritized Conflicts plugged in."""

from M1 import solve_cbs

from .conflict_selection import CARDINAL, NON_CARDINAL, SEMI_CARDINAL, PrioritizedConflicts


def solve(grid, starts, goals, timeout=60.0, **options):
    """Return (paths, stats), like M1's solve_cbs, and with the same options
    except choose_conflict. Extra entries of stats:

    pc_cardinal, pc_semi_cardinal, pc_non_cardinal -- conflicts split, by kind
    pc_mdds_built -- number of MDDs built
    pc_mdd_s      -- seconds spent building them
    pc_s          -- seconds spent on choosing conflicts, pc_mdd_s included
    """
    chooser = PrioritizedConflicts()
    paths, stats = solve_cbs(grid, starts, goals, timeout, choose_conflict=chooser, **options)
    stats.update(algorithm="CBS+PC",
                 pc_cardinal=chooser.chosen[CARDINAL],
                 pc_semi_cardinal=chooser.chosen[SEMI_CARDINAL],
                 pc_non_cardinal=chooser.chosen[NON_CARDINAL],
                 pc_mdds_built=chooser.mdds.built if chooser.mdds else 0,
                 pc_mdd_s=chooser.mdds.seconds if chooser.mdds else 0.0,
                 pc_s=chooser.seconds)
    return paths, stats
