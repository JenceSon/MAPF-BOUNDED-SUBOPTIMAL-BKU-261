"""Independent check of a MAPF solution.

This file deliberately shares no code with the solvers (M1, M2, M3) and does
not use their find_conflicts: it replays the solution one time step at a
time, so a bug in a solver's own conflict detection cannot hide here.

Rules checked (the team's shared interface):
- a path is a list of cells; path[t] is where the agent is at time t;
- after its last cell the agent stays there (on its goal) for ever;
- one step moves to a 4-neighbour cell or waits, and never leaves the free cells;
- vertex collision: two agents in the same cell at the same time;
- swap collision: two agents exchange cells in one step.
An agent may enter a cell that another agent leaves in the same step.

The grid is the one benchmark.load_map returns: rows of '.' (free) and '@'.
"""

from typing import NamedTuple


class Fault(NamedTuple):
    kind: str       # "count", "empty", "start", "goal", "cell", "move", "vertex" or "swap"
    agents: tuple   # the agent, or the two agents, involved
    t: "int | None" # time step; for "move" and "swap" the step from t to t+1
    text: str       # the same, as a sentence


def validate(grid, starts, goals, paths):
    """All faults of a solution. An empty list means the solution is valid."""
    if len(paths) != len(starts):
        return [Fault("count", (), None, f"{len(paths)} paths for {len(starts)} agents")]
    paths = [[tuple(cell) for cell in path] for path in paths]
    empty = [Fault("empty", (agent,), None, f"agent {agent} has an empty path")
             for agent, path in enumerate(paths) if not path]
    if empty:
        return empty
    faults = []
    for agent, path in enumerate(paths):
        faults += _path_faults(grid, agent, tuple(starts[agent]), tuple(goals[agent]), path)
    return faults + _collisions(paths)


def _path_faults(grid, agent, start, goal, path):
    """Faults of one path on its own."""
    faults = []
    if path[0] != start:
        faults.append(Fault("start", (agent,), 0,
                            f"agent {agent} begins at {path[0]}, not at its start {start}"))
    if path[-1] != goal:
        faults.append(Fault("goal", (agent,), len(path) - 1,
                            f"agent {agent} ends at {path[-1]}, not at its goal {goal}"))
    for t, (row, col) in enumerate(path):
        # The bounds are tested first: grid[-1] would silently read the last row.
        on_map = 0 <= row < len(grid) and 0 <= col < len(grid[0])
        if not on_map or grid[row][col] != ".":
            faults.append(Fault("cell", (agent,), t,
                                f"agent {agent} is at {(row, col)} at t={t}, which is not a free cell"))
    for t in range(len(path) - 1):
        (r1, c1), (r2, c2) = path[t], path[t + 1]
        if abs(r1 - r2) + abs(c1 - c2) > 1:
            faults.append(Fault("move", (agent,), t,
                                f"agent {agent} jumps from {path[t]} to {path[t + 1]} at t={t}"))
    return faults


def _collisions(paths):
    """Replay all paths together, one time step at a time."""

    def position(agent, t):
        path = paths[agent]
        return path[t] if t < len(path) else path[-1]  # parked on the goal

    faults = []
    before = {}  # cell -> agent that was there one step ago
    for t in range(max(len(path) for path in paths)):
        now = {}  # cell -> agent that is there at time t
        for agent in range(len(paths)):
            cell = position(agent, t)
            if cell in now:
                faults.append(Fault("vertex", (now[cell], agent), t,
                                    f"agents {now[cell]} and {agent} are both at {cell} at t={t}"))
            else:
                now[cell] = agent
        for agent in range(len(paths)):
            if t == 0:
                break
            left, entered = position(agent, t - 1), position(agent, t)
            other = before.get(entered)  # who stood, one step ago, where this agent is now
            if (left != entered and other is not None and other > agent
                    and position(other, t) == left):
                faults.append(Fault("swap", (agent, other), t - 1,
                                    f"agents {agent} and {other} swap {left} and {entered} "
                                    f"between t={t - 1} and t={t}"))
        before = now
    return faults


def path_cost(path):
    """The time step at which the agent reaches its goal for the last time.
    Waiting on the goal at the end of the path costs nothing."""
    t = len(path) - 1
    while t > 0 and tuple(path[t - 1]) == tuple(path[-1]):
        t -= 1
    return t


def sum_of_costs(paths):
    return sum(path_cost(path) for path in paths)


def makespan(paths):
    return max((path_cost(path) for path in paths), default=0)
