"""Multi-valued Decision Diagram (MDD) of one agent (Sharon et al., AIJ 2013).

The MDD of cost c stores every path of an agent that is on its goal at time c
and can stay there, and that obeys the agent's constraints:

    levels[t] = the cells the agent can be in at time t, t = 0..c
    moves[t]  = the steps (u, v) it can take from time t to t + 1, t = 0..c-1
                (u == v when it waits)

Every cell and every step lies on at least one such path, and every such path
is in the MDD. So a level with one cell means that all these paths are in that
cell at that time: forbid it and no path of cost c is left. The same holds for
a single step between two levels.

Conventions for paths, conflicts and constraints are those of M1/conflicts.py.
"""

import time

from M1.conflicts import is_edge


class MDD:
    __slots__ = ("cost", "levels", "moves")

    def __init__(self, cost, levels, moves):
        self.cost = cost
        self.levels = levels
        self.moves = moves

    def width(self, t):
        """Number of cells the agent can be in at time t. After `cost` the
        agent is parked on its goal, so there is only one."""
        return len(self.levels[t]) if t <= self.cost else 1

    def num_moves(self, t):
        """Number of steps the agent can take from time t to t + 1."""
        return len(self.moves[t]) if t < self.cost else 1


def build_mdd(grid, start, goal, cost, constraints=()):
    """The MDD of cost `cost`, or None if no path of that cost obeys the constraints.

    grid        -- an M1 Grid
    constraints -- the Constraints of this agent (the agent field is not read)

    CBS passes the cost of the agent's shortest path. With a larger cost the MDD
    also holds paths that reach the goal earlier and wait there.
    """
    banned_cells, banned_moves = set(), set()
    for constraint in constraints:
        loc, t = constraint.loc, constraint.t
        if is_edge(loc):
            banned_moves.add((loc[0], loc[1], t))
        elif loc == goal and t >= cost:
            return None  # the agent may not be parked on its goal at time t
        else:
            banned_cells.add((loc, t))

    dist = grid.distances_to(goal)
    if dist.get(start, cost + 1) > cost or (start, 0) in banned_cells:
        return None

    # Forward pass: every step the agent can take from the start. Cells too far
    # from the goal to arrive in time are skipped here already. The backward
    # pass would remove them anyway, so the result is the same, only sooner.
    levels, moves = [{start}], []
    for t in range(cost):
        time_left = cost - (t + 1)
        steps = [(u, v)
                 for u in levels[t]
                 for v in (u, *grid.neighbours(u))
                 if dist[v] <= time_left
                 and (v, t + 1) not in banned_cells
                 and (u, v, t) not in banned_moves]
        moves.append(steps)
        levels.append({v for _, v in steps})
    if not levels[cost]:
        return None

    # Backward pass: drop the steps into cells that were removed, then the
    # cells that have no step left. levels[cost] can only be {goal}.
    for t in range(cost - 1, -1, -1):
        moves[t] = [(u, v) for u, v in moves[t] if v in levels[t + 1]]
        levels[t] = {u for u, _ in moves[t]}
    return MDD(cost, levels, moves)


class MDDCache:
    """The MDDs already built for one problem.

    A CBS child differs from its parent in the constraints of one agent only,
    so the MDDs of all other agents are found here again.
    """

    def __init__(self, grid, starts, goals):
        self.grid = grid
        self.starts = starts
        self.goals = goals
        self.built = 0      # number of MDDs that had to be built
        self.seconds = 0.0  # time spent on building them
        self._mdds = {}

    def get(self, agent, cost, constraints=()):
        key = (agent, cost, frozenset(constraints))
        if key not in self._mdds:
            began = time.perf_counter()
            self._mdds[key] = build_mdd(self.grid, self.starts[agent], self.goals[agent],
                                        cost, constraints)
            self.built += 1
            self.seconds += time.perf_counter() - began
        return self._mdds[key]
