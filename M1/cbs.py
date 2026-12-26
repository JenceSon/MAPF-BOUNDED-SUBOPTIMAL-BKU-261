"""Conflict-Based Search (Sharon et al., Artificial Intelligence 2015): an
optimal MAPF solver for the sum-of-costs objective.

High level: best-first search on the constraint tree (CT). A CT node holds a
set of constraints and, for every agent, a shortest path that obeys the agent's
constraints. Its cost is the sum of the path costs, which is a lower bound on
the cost of every solution that obeys the node's constraints.

    OPEN = CT nodes not yet expanded, in a binary heap ordered by
           (cost + h, number of conflicts, order of creation)

The node taken from OPEN is a solution if it has no conflicts. Otherwise one
conflict is chosen and split into two children, each with one more constraint
and a new path for the one agent that got the constraint.

Three hooks let M3 plug in improvements without changing this file:
    choose_conflict(node) -> the Conflict of node.conflicts to split
    heuristic(node)       -> h, a number that never overestimates how much the
                             cheapest solution below the node costs above node.cost
    bypass(node, child)   -> True to give `node` the paths of `child` instead of
                             splitting it; only sound when child.cost == node.cost
                             and the child has fewer conflicts
Defaults: the first (earliest) conflict, 0, never bypass. With the defaults
this is the original CBS.
"""

import heapq
import importlib
import time
from itertools import count

from .conflicts import conflict_order, conflicts_of_agent, find_conflicts, path_cost, split
from .grid import as_grid
from .low_level import SearchTimeout, space_time_astar


class Problem:
    """One MAPF instance: the map, and a start and a goal cell per agent."""

    def __init__(self, grid, starts, goals):
        self.grid = as_grid(grid)
        self.starts = [tuple(cell) for cell in starts]
        self.goals = [tuple(cell) for cell in goals]
        if len(self.starts) != len(self.goals):
            raise ValueError("starts and goals must have the same length")
        for cell in self.starts + self.goals:
            if not self.grid.is_free(cell):
                raise ValueError(f"cell {cell} is an obstacle or outside the map")
        if len(set(self.starts)) != len(self.starts) or len(set(self.goals)) != len(self.goals):
            raise ValueError("starts must be distinct and goals must be distinct")


class CTNode:
    """One node of the constraint tree.

    A node stores only the constraint that was added when it was created. Its
    full constraint set is the union of the constraints on the way up to the root.
    """

    __slots__ = ("problem", "parent", "constraint", "paths", "cost", "conflicts", "h", "depth", "id")

    def __init__(self, problem, parent, constraint, paths, cost, conflicts):
        self.problem = problem        # grid, starts and goals, for the hooks
        self.parent = parent
        self.constraint = constraint  # None for the root
        self.paths = paths            # one path per agent
        self.cost = cost              # sum of the path costs
        self.conflicts = conflicts    # all conflicts between the paths, in time order
        self.h = 0
        self.depth = 0 if parent is None else parent.depth + 1
        self.id = 0                   # order of creation, set by the search

    def constraints_for(self, agent):
        """The constraints of one agent, newest first."""
        return [c for c in self.constraints() if c.agent == agent]

    def constraints(self):
        """All constraints of the node, newest first."""
        node, result = self, []
        while node is not None:
            if node.constraint is not None:
                result.append(node.constraint)
            node = node.parent
        return result


def first_conflict(node):
    return node.conflicts[0]


def zero_heuristic(node):
    return 0


def no_bypass(node, child):
    return False


def _hook(value, default):
    """A hook is given as a function, or as the text "module:function" so that
    it can be named in a JSON config of the experiment runner."""
    if value is None:
        return default
    if callable(value):
        return value
    module_name, _, function_name = str(value).partition(":")
    return getattr(importlib.import_module(module_name), function_name)


def solve(grid, starts, goals, timeout=60.0, choose_conflict=None, heuristic=None, bypass=None,
          trace=False):
    """Return (paths, stats). paths is None unless stats["status"] == "solved".

    status is "solved", "timeout" or "no_solution". "no_solution" means an
    agent cannot reach its goal even alone. If every agent can, but the agents
    block each other for ever, the search does not end and the status is "timeout".

    stats["lb"] is a lower bound on the optimal sum of costs; it equals
    stats["soc"] when solved and is still valid after a timeout.
    With trace=True, stats["trace"] lists every step of the high level.
    """
    began = time.perf_counter()
    deadline = began + timeout
    problem = Problem(grid, starts, goals)
    choose_conflict = _hook(choose_conflict, first_conflict)
    heuristic = _hook(heuristic, zero_heuristic)
    bypass = _hook(bypass, no_bypass)
    stats = {"algorithm": "CBS", "w": 1.0, "status": None, "soc": None, "makespan": None,
             "lb": None, "runtime_s": None, "hl_expanded": 0, "hl_generated": 0,
             "ll_calls": 0, "ll_expanded": 0, "ll_generated": 0}
    events = [] if trace else None
    lb = None

    def plan(agent, constraints):
        result = space_time_astar(problem.grid, problem.starts[agent], problem.goals[agent],
                                  constraints, deadline)
        stats["ll_calls"] += 1
        stats["ll_expanded"] += result.expanded
        stats["ll_generated"] += result.generated
        return result.path

    def register(node):
        node.id = stats["hl_generated"]
        stats["hl_generated"] += 1
        if trace:
            events.append({"event": "generate", "node": node.id,
                           "parent": None if node.parent is None else node.parent.id,
                           "constraint": node.constraint, "cost": node.cost,
                           "conflicts": list(node.conflicts),
                           "paths": [list(path) for path in node.paths]})
        return node

    def make_root():
        paths = []
        for agent in range(len(problem.starts)):
            path = plan(agent, ())
            if path is None:
                return None
            paths.append(path)
        cost = sum(path_cost(path) for path in paths)
        return register(CTNode(problem, None, None, paths, cost, find_conflicts(paths)))

    def make_child(node, constraint):
        """`node` plus one constraint: only the constrained agent gets a new
        path. None if that agent has no path any more."""
        agent = constraint.agent
        path = plan(agent, node.constraints_for(agent) + [constraint])
        if path is None:
            return None
        paths = list(node.paths)
        paths[agent] = path
        cost = node.cost - path_cost(node.paths[agent]) + path_cost(path)
        # Conflicts between the other agents stay as they are.
        conflicts = [c for c in node.conflicts if agent != c.a1 and agent != c.a2]
        conflicts += conflicts_of_agent(paths, agent)
        conflicts.sort(key=conflict_order)
        return register(CTNode(problem, node, constraint, paths, cost, conflicts))

    order = count()
    open_heap = []  # (cost + h, number of conflicts, order of insertion, node)

    def push(node):
        node.h = heuristic(node)
        heapq.heappush(open_heap, (node.cost + node.h, len(node.conflicts), next(order), node))

    def finish(status, node=None):
        stats["status"] = status
        stats["runtime_s"] = time.perf_counter() - began
        stats["lb"] = lb
        if trace:
            stats["trace"] = events
        if node is None:
            return None, stats
        stats["soc"] = stats["lb"] = node.cost
        stats["makespan"] = max((path_cost(path) for path in node.paths), default=0)
        return [list(path) for path in node.paths], stats

    try:
        root = make_root()
        if root is None:
            return finish("no_solution")
        push(root)
        while open_heap:
            if time.perf_counter() > deadline:
                raise SearchTimeout
            f, _, _, node = heapq.heappop(open_heap)
            # Every solution lies below a node of OPEN, and f is the smallest
            # value in OPEN, so no solution costs less than f.
            lb = f if lb is None else max(lb, f)
            if not node.conflicts:
                if trace:
                    events.append({"event": "solution", "node": node.id})
                return finish("solved", node)
            stats["hl_expanded"] += 1
            conflict = choose_conflict(node)
            if trace:
                events.append({"event": "expand", "node": node.id, "conflict": conflict})
            children = []
            for constraint in split(conflict):
                child = make_child(node, constraint)
                if child is None:
                    continue
                if bypass(node, child):
                    # Keep the node's constraints, take the child's paths, and
                    # put the node back instead of its children.
                    node.paths, node.cost, node.conflicts = child.paths, child.cost, child.conflicts
                    if trace:
                        events.append({"event": "bypass", "node": node.id, "child": child.id})
                    children = [node]
                    break
                children.append(child)
            for child in children:
                push(child)
        return finish("no_solution")
    except SearchTimeout:
        return finish("timeout")
