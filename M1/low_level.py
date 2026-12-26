"""Low level of CBS: space-time A* for one agent.

A state is (cell, t). From a state the agent waits or moves to a neighbour;
both take one time step and cost 1, so g = t.

    h(cell, t) = max(dist(cell, goal), earliest_stop - t)
    f = g + h

dist is the BFS distance on the map without constraints. earliest_stop is the
first time step after the last constraint on the goal cell: the agent may stop
on its goal only from then on, because once it stops it stands there for ever.
h never overestimates and is consistent, so the first goal state taken from
OPEN gives a shortest path that obeys the constraints.

Data structures: OPEN is a binary heap ordered by (f, -t, cell), so among equal
f the deeper state is expanded first. `came_from` is a hash table keyed by
(cell, t); it is also the duplicate check. Every state has g = t, so a state
reached a second time is never better and is pushed only once.
"""

import heapq
import time
from typing import NamedTuple

from .conflicts import is_edge


class SearchTimeout(Exception):
    """The deadline passed during the search."""


class LowLevelResult(NamedTuple):
    path: "list | None"  # None when no path obeys the constraints
    expanded: int
    generated: int


def space_time_astar(grid, start, goal, constraints=(), deadline=None):
    """A shortest path from start to goal that obeys the agent's constraints.

    grid        -- a Grid
    constraints -- the Constraints of this agent (the agent field is not read)
    deadline    -- a time.perf_counter() value; SearchTimeout is raised after it
    """
    banned_cells, banned_moves = set(), set()
    earliest_stop = 0
    for constraint in constraints:
        loc, t = constraint.loc, constraint.t
        if is_edge(loc):
            banned_moves.add((loc[0], loc[1], t))
        else:
            banned_cells.add((loc, t))
            if loc == goal:
                earliest_stop = max(earliest_stop, t + 1)

    dist = grid.distances_to(goal)
    if start not in dist or (start, 0) in banned_cells:
        return LowLevelResult(None, 0, 0)

    # No time limit is needed for the search to end. After the last constraint
    # the agent can walk straight to its goal, so a state later than that is
    # only reached when a path exists; before that there are finitely many states.
    open_heap = [(max(dist[start], earliest_stop), 0, start)]  # (f, -t, cell)
    came_from = {(start, 0): None}  # (cell, t) -> the cell at time t - 1
    expanded = 0
    while open_heap:
        _, minus_t, cell = heapq.heappop(open_heap)
        t = -minus_t
        if cell == goal and t >= earliest_stop:
            return LowLevelResult(_path_to(came_from, cell, t), expanded, len(came_from))
        expanded += 1
        if deadline is not None and expanded % 256 == 0 and time.perf_counter() > deadline:
            raise SearchTimeout
        t_next = t + 1
        for nxt in (cell, *grid.neighbours(cell)):  # wait, or move to a neighbour
            state = (nxt, t_next)
            if state in came_from or state in banned_cells or (cell, nxt, t) in banned_moves:
                continue
            came_from[state] = cell
            f = t_next + max(dist[nxt], earliest_stop - t_next)
            heapq.heappush(open_heap, (f, -t_next, nxt))
    return LowLevelResult(None, expanded, len(came_from))


def _path_to(came_from, cell, t):
    path = [cell]
    while t > 0:
        cell = came_from[(cell, t)]
        t -= 1
        path.append(cell)
    path.reverse()
    return path
