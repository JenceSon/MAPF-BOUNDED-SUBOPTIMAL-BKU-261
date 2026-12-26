"""Stand-in solvers for testing the runner without any teammate's code.

Each has the shared-interface signature
    solve(grid, starts, goals, timeout, **options) -> (paths, stats)
and misbehaves in exactly one way.
"""

import os
import time


def note_call(starts, options):
    """With the option log=FILE, add a line "<process id> <number of agents>"
    to FILE, so a test can see which runs really happened."""
    if "log" in options:
        with open(options["log"], "a") as log:
            log.write(f"{os.getpid()} {len(starts)}\n")


def straight_paths(starts, goals):
    """Every agent walks along its row and then along its column, ignoring
    obstacles and the other agents."""
    paths = []
    for (row, col), (goal_row, goal_col) in zip(starts, goals):
        path = [(row, col)]
        while col != goal_col:
            col += 1 if goal_col > col else -1
            path.append((row, col))
        while row != goal_row:
            row += 1 if goal_row > row else -1
            path.append((row, col))
        paths.append(path)
    return paths


def straight(grid, starts, goals, timeout, **options):
    """A well-behaved solver, as long as the straight paths do not collide."""
    note_call(starts, options)
    paths = straight_paths(starts, goals)
    soc = sum(len(path) - 1 for path in paths)
    stats = {"status": "solved", "soc": soc, "lb": soc,
             "makespan": max(len(path) - 1 for path in paths), "runtime_s": 0.01,
             "hl_expanded": 3, "hl_generated": 5, "ll_expanded": 40, "ll_generated": 70,
             "options": options, "timeout_given": timeout,
             "pid": os.getpid(), "hash_seed": os.environ.get("PYTHONHASHSEED")}
    return paths, stats


def chatty(grid, starts, goals, timeout, **options):
    print("debug output from the solver")
    return straight(grid, starts, goals, timeout, **options)


def crashing(grid, starts, goals, timeout, **options):
    raise RuntimeError("boom")


def gives_up(grid, starts, goals, timeout, **options):
    return None, {"status": "timeout", "lb": 3}


def finds_nothing(grid, starts, goals, timeout, **options):
    return None, {}


def silent_slow(grid, starts, goals, timeout, **options):
    """Runs out of time and returns no status."""
    time.sleep(timeout + 0.05)
    return None, {}


def slow(grid, starts, goals, timeout, **options):
    """Finds a solution, but only after the time limit."""
    time.sleep(timeout + 0.05)
    return straight(grid, starts, goals, timeout, **options)


def hangs(grid, starts, goals, timeout, **options):
    """Ignores its time limit completely."""
    note_call(starts, options)
    time.sleep(3600)


def wrong_cost(grid, starts, goals, timeout, **options):
    paths, stats = straight(grid, starts, goals, timeout, **options)
    stats["soc"] += 1
    return paths, stats


def loose_bound(grid, starts, goals, timeout, **options):
    """Reports a lower bound one below its cost: fine for w = 1.2, broken for w = 1."""
    paths, stats = straight(grid, starts, goals, timeout, **options)
    stats["lb"] = stats["soc"] - 1
    return paths, stats


def impossible_bound(grid, starts, goals, timeout, **options):
    """Reports a lower bound above the cost of its own solution."""
    paths, stats = straight(grid, starts, goals, timeout, **options)
    stats["lb"] = stats["soc"] + 1
    return paths, stats


def garbage(grid, starts, goals, timeout, **options):
    return "not a (paths, stats) pair"


def fails_above_two_agents(grid, starts, goals, timeout, **options):
    """Solves up to 2 agents and reports a timeout for more."""
    if len(starts) > 2:
        note_call(starts, options)
        return None, {"status": "timeout"}
    return straight(grid, starts, goals, timeout, **options)


def bare(grid, starts, goals, timeout, **options):
    """Reports no numbers at all, and pads every path with two waits on the goal."""
    return [path + [path[-1]] * 2 for path in straight_paths(starts, goals)], {}


def dies(grid, starts, goals, timeout, **options):
    """The whole process ends without a result, as when the system kills it."""
    note_call(starts, options)
    os._exit(3)


def dies_once(grid, starts, goals, timeout, **options):
    """Dies the first time it is called (it leaves the file options["marker"]
    behind), and works from then on."""
    if not os.path.exists(options["marker"]):
        open(options["marker"], "w").close()
        os._exit(3)
    return straight(grid, starts, goals, timeout, **options)
