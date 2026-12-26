"""Low level of ECBS and EECBS: focal search for one agent in space-time.

A search state is (cell, t). Every action (move to a neighbour or wait) takes
one time step and costs 1, so g = t.

    h(cell, t) = max(dist(cell, goal), earliest_finish - t)   admissible and consistent
    f = g + h                                                 lower bound on the path cost
    OPEN  = all generated, not yet expanded nodes, ordered by f
    FOCAL = nodes in OPEN with f <= w * f_min, ordered by the number of
            conflicts with other agents' paths (fewest first)

The search always expands the best FOCAL node. It returns a path of cost
<= w * f_min and the value f_min, which is a lower bound on the cost of this
agent's optimal path under its constraints:

    f_min <= optimal cost <= returned cost <= w * f_min
"""

import heapq
import time
from itertools import count
from math import inf
from typing import NamedTuple

from .conflicts import is_edge

EPS = 1e-9  # guards "x <= w * y" against floating-point rounding (all costs are integers)


class SearchTimeout(Exception):
    """The deadline passed during the search."""


class LowLevelResult(NamedTuple):
    path: list | None  # None if no path satisfies the constraints
    f_min: float       # lower bound on the optimal path cost (inf if there is no path)
    expanded: int
    generated: int


class _Node:
    __slots__ = ("cell", "t", "finished", "f", "conflicts", "parent", "closed", "in_focal")

    def __init__(self, cell, t, finished, f, conflicts, parent):
        self.cell = cell
        self.t = t                  # = g
        self.finished = finished    # True: the agent stops here and stays at its goal forever
        self.f = f
        self.conflicts = conflicts  # conflicts along the path from the start to this node
        self.parent = parent
        self.closed = False         # expanded already
        self.in_focal = False       # has entered FOCAL (FOCAL only grows, see below)


def focal_search(grid, start, goal, constraints, cat, w, deadline=None):
    """Find a path for one agent.

    grid        -- a Grid
    constraints -- this agent's Constraint list
    cat         -- ConflictAvoidanceTable built from the other agents' paths
    w           -- suboptimality factor, w >= 1
    deadline    -- time.perf_counter() value after which SearchTimeout is raised
    """
    vertex_bans, edge_bans = set(), set()
    last_ban = -1       # time of the latest constraint
    last_goal_ban = -1  # latest time the agent may not be at its goal
    for c in constraints:
        last_ban = max(last_ban, c.t)
        if is_edge(c.loc):
            edge_bans.add((c.loc[0], c.loc[1], c.t))
        else:
            vertex_bans.add((c.loc, c.t))
            if c.loc == goal:
                last_goal_ban = max(last_goal_ban, c.t)
    # The agent can stop at its goal only after the last ban on its goal;
    # stopping earlier would make it stand on the goal at that banned time.
    earliest_finish = last_goal_ban + 1

    dist = grid.distances_to(goal)
    if start not in dist or (start, 0) in vertex_bans:
        return LowLevelResult(None, inf, 0, 0)

    # After time `static_from` nothing changes any more: no constraint applies
    # and every other agent has stopped. A path that is still moving after that
    # can only gain from cutting loops, so it needs at most num_free more steps.
    static_from = max(last_ban + 1, cat.last_change)
    horizon = static_from + grid.num_free

    tie = count()     # insertion counter: makes ties deterministic
    open_heap = []    # (f, tie, node): every open node, to read f_min
    wait_heap = []    # (f, tie, node): open nodes with f above the FOCAL threshold
    focal_heap = []   # (conflicts, f, -t, not finished, tie, node): FOCAL
    nodes = {}        # (cell, t, finished) -> node: duplicate detection
    threshold = -inf  # w * f_min
    expanded = 0

    def to_focal(node):
        # Fewest conflicts first; ties: smaller f, then deeper (closer to the
        # goal), then a "stop here" node before its twin that keeps moving.
        node.in_focal = True
        heapq.heappush(focal_heap, (node.conflicts, node.f, -node.t, not node.finished,
                                    next(tie), node))

    def push(cell, t, finished, conflicts, parent):
        key = (cell, t, finished)
        node = nodes.get(key)
        if node is not None:
            # Same state again. g = t is the same, so only the conflict count
            # can be better: keep the path with fewer conflicts.
            if not node.closed and conflicts < node.conflicts:
                node.conflicts = conflicts
                node.parent = parent
                if node.in_focal:  # its old FOCAL entry is now stale and will be skipped
                    to_focal(node)
            return
        f = t if finished else t + max(dist[cell], earliest_finish - t)
        node = _Node(cell, t, finished, f, conflicts, parent)
        nodes[key] = node
        heapq.heappush(open_heap, (f, next(tie), node))
        if f <= threshold + EPS:
            to_focal(node)
        else:
            heapq.heappush(wait_heap, (f, next(tie), node))

    def push_state(cell, t, conflicts, parent):
        push(cell, t, False, conflicts, parent)
        if cell == goal and t >= earliest_finish:
            # Option "stop here": the agent stays on its goal forever, so the
            # visits of other agents to this cell after t are conflicts too.
            push(cell, t, True, conflicts + cat.future_count(cell, t), parent)

    push_state(start, 0, cat.vertex_count(start, 0), None)

    while True:
        while open_heap and open_heap[0][2].closed:
            heapq.heappop(open_heap)
        if not open_heap:
            return LowLevelResult(None, inf, expanded, len(nodes))
        f_min = open_heap[0][0]
        # f_min never decreases (h is consistent), so the threshold only rises
        # and nodes only ever move from WAIT into FOCAL.
        if w * f_min > threshold:
            threshold = w * f_min
            while wait_heap and wait_heap[0][0] <= threshold + EPS:
                to_focal(heapq.heappop(wait_heap)[2])

        conflicts, *_, node = heapq.heappop(focal_heap)
        if node.closed or conflicts != node.conflicts:
            continue  # stale entry left behind by a conflict-count update

        if node.finished:
            return LowLevelResult(_path_to(node, goal), f_min, expanded, len(nodes))

        node.closed = True
        expanded += 1
        if deadline is not None and expanded % 256 == 0 and time.perf_counter() > deadline:
            raise SearchTimeout
        t, u = node.t, node.cell
        if t + 1 > horizon:
            continue
        for v in (u, *grid.neighbours(u)):  # wait, or move to a neighbour
            if (v, t + 1) in vertex_bans or (u, v, t) in edge_bans:
                continue
            push_state(v, t + 1, node.conflicts + cat.move_count(u, v, t), node)


def _path_to(node, goal):
    path = []
    while node is not None:
        path.append(node.cell)
        node = node.parent
    path.reverse()
    # Waits at the goal just before stopping change nothing (the agent is on
    # its goal at those times either way), so drop them: cost only goes down.
    while len(path) > 1 and path[-2] == goal:
        path.pop()
    return path
