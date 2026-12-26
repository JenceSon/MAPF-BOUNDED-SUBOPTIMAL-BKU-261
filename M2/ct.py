"""Constraint tree (CT) pieces shared by ECBS and EECBS: the CT node, the root,
node expansion (split a conflict, replan one agent) and the result format."""

import time

from .conflicts import ConflictAvoidanceTable, find_conflicts, path_cost, split
from .focal_low_level import focal_search, SearchTimeout
from .grid import as_grid


class CTNode:
    """One node of the constraint tree.

    Only the constraint added when the node was created is stored; the node's
    full constraint set is the union of the constraints on its path to the root.
    """

    __slots__ = ("parent", "constraint", "paths", "lbs", "cost", "lb", "conflicts", "h_c",
                 "depth", "seq", "expanded", "h_hat", "f_hat", "in_focal")

    def __init__(self, parent, constraint, paths, lbs):
        self.parent = parent
        self.constraint = constraint
        self.paths = paths                      # one path per agent
        self.lbs = lbs                          # lbs[i] <= optimal cost of agent i under its constraints
        self.cost = sum(path_cost(p) for p in paths)  # sum of costs of these paths
        self.lb = sum(lbs)                      # lower bound on every solution in this subtree
        self.conflicts = find_conflicts(paths)  # in time order
        self.h_c = len(self.conflicts)          # number of conflicts
        self.depth = 0 if parent is None else parent.depth + 1
        self.seq = 0                            # insertion counter, set by the high level
        self.expanded = False
        self.h_hat = 0.0                        # EECBS only
        self.f_hat = 0.0                        # EECBS only
        self.in_focal = False                   # EECBS only

    def constraints_for(self, agent):
        node, result = self, []
        while node is not None:
            if node.constraint is not None and node.constraint.agent == agent:
                result.append(node.constraint)
            node = node.parent
        return result


class SearchContext:
    """The instance, w, the deadline and the statistics of one solver run."""

    def __init__(self, algorithm, grid, starts, goals, w, timeout):
        self.algorithm = algorithm
        self.grid = as_grid(grid)
        self.starts = [tuple(s) for s in starts]
        self.goals = [tuple(g) for g in goals]
        self.w = float(w)
        self.started = time.perf_counter()
        self.deadline = self.started + timeout
        if self.w < 1:
            raise ValueError("w must be >= 1")
        if len(self.starts) != len(self.goals):
            raise ValueError("starts and goals must have the same length")
        for cell in self.starts + self.goals:
            if not self.grid.is_free(cell):
                raise ValueError(f"cell {cell} is blocked or outside the map")
        if len(set(self.starts)) != len(self.starts) or len(set(self.goals)) != len(self.goals):
            raise ValueError("starts must be distinct and goals must be distinct")
        self.stats = {"hl_generated": 0, "hl_expanded": 0,
                      "ll_calls": 0, "ll_expanded": 0, "ll_generated": 0}

    def check_time(self):
        if time.perf_counter() > self.deadline:
            raise SearchTimeout

    def plan(self, agent, constraints, paths):
        """Low-level call: path for `agent` that avoids conflicts with `paths`."""
        cat = ConflictAvoidanceTable(paths, skip=agent)
        result = focal_search(self.grid, self.starts[agent], self.goals[agent],
                              constraints, cat, self.w, self.deadline)
        self.stats["ll_calls"] += 1
        self.stats["ll_expanded"] += result.expanded
        self.stats["ll_generated"] += result.generated
        return result

    def root(self):
        """Plan agents one by one, each avoiding the agents planned before it.
        None if some agent cannot reach its goal at all."""
        paths, lbs = [], []
        for agent in range(len(self.starts)):
            result = self.plan(agent, [], paths)
            if result.path is None:
                return None
            paths.append(result.path)
            lbs.append(result.f_min)
        self.stats["hl_generated"] += 1
        return CTNode(None, None, paths, lbs)

    def expand(self, node):
        """Split the earliest conflict of `node` into two children. A child
        whose agent has no path under the new constraint is dropped."""
        node.expanded = True
        self.stats["hl_expanded"] += 1
        children = []
        for constraint in split(node.conflicts[0]):
            agent = constraint.agent
            result = self.plan(agent, node.constraints_for(agent) + [constraint], node.paths)
            if result.path is None:
                continue
            paths = list(node.paths)
            paths[agent] = result.path
            lbs = list(node.lbs)
            # The child has more constraints than the parent, so the parent's
            # bound for this agent is still valid; keep the larger of the two.
            lbs[agent] = max(result.f_min, node.lbs[agent])
            children.append(CTNode(node, constraint, paths, lbs))
        self.stats["hl_generated"] += len(children)
        node.paths = node.lbs = node.conflicts = None  # not needed any more: free memory
        return children

    def result(self, status, node=None, lb=None):
        """(paths, stats). paths is None unless status == "solved"."""
        stats = dict(self.stats)
        stats.update(algorithm=self.algorithm, w=self.w, status=status,
                     runtime_s=time.perf_counter() - self.started,
                     lb=lb, soc=None, makespan=None, suboptimality_bound=None)
        if status != "solved":
            return None, stats
        paths = [list(p) for p in node.paths]
        stats["soc"] = node.cost
        stats["makespan"] = max((path_cost(p) for p in paths), default=0)
        stats["suboptimality_bound"] = node.cost / lb if lb else 1.0  # soc / lb, proven <= w
        return paths, stats
