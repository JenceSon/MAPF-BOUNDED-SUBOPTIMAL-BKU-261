"""Conflicts between paths and the constraints that CBS uses to resolve them.

Conventions (the team's shared interface, the same as in M2 and M4):
- A path is a list of cells; path[t] is the agent's cell at time t. After the
  last cell the agent stays on it (its goal) for ever.
- Vertex conflict (a1, a2, cell, t): both agents are at `cell` at time t.
- Edge conflict (a1, a2, (u, v), t): between t and t+1, a1 moves u -> v while
  a2 moves v -> u (they swap cells).
- Vertex constraint (agent, cell, t): the agent must not be at `cell` at time t.
- Edge constraint (agent, (u, v), t): the agent must not move u -> v between
  t and t+1.
Two agents may follow each other: entering a cell that another agent leaves in
the same step is not a conflict.
"""

from typing import NamedTuple


class Constraint(NamedTuple):
    agent: int
    loc: tuple  # a cell (r, c), or an edge ((r1, c1), (r2, c2))
    t: int


class Conflict(NamedTuple):
    a1: int     # always a1 < a2
    a2: int
    loc: tuple  # a cell, or for an edge conflict the move (u, v) made by a1
    t: int


def is_edge(loc):
    """True for an edge ((r1, c1), (r2, c2)), False for a cell (r, c)."""
    return isinstance(loc[0], tuple)


def path_cost(path):
    """The time step at which the agent reaches its last cell and never leaves
    it again. Waiting on the goal at the end of a path costs nothing."""
    t = len(path) - 1
    while t > 0 and path[t - 1] == path[-1]:
        t -= 1
    return t


def conflict_order(conflict):
    """Sort key: by time; at the same time a vertex conflict comes before an
    edge conflict (which happens between t and t+1); then by agent numbers."""
    return conflict.t, is_edge(conflict.loc), conflict.a1, conflict.a2


def conflicts_between(a1, path1, a2, path2):
    """Conflicts between the paths of two agents, a1 < a2, in time order.

    Both paths are replayed up to the time the later agent arrives. After that
    both agents stand still on different cells, so nothing new can happen.
    """
    end1, end2 = len(path1) - 1, len(path2) - 1
    last = max(path_cost(path1), path_cost(path2))
    found = []
    here1, here2 = path1[0], path2[0]
    for t in range(last + 1):
        if here1 == here2:
            found.append(Conflict(a1, a2, here1, t))
        if t == last:
            break
        next1 = path1[t + 1] if t < end1 else path1[end1]
        next2 = path2[t + 1] if t < end2 else path2[end2]
        if next1 == here2 and next2 == here1 and here1 != next1:
            found.append(Conflict(a1, a2, (here1, next1), t))
        here1, here2 = next1, next2
    return found


def conflicts_of_agent(paths, agent):
    """Conflicts between one agent and every other agent (not sorted)."""
    found = []
    for other, path in enumerate(paths):
        if other < agent:
            found += conflicts_between(other, path, agent, paths[agent])
        elif other > agent:
            found += conflicts_between(agent, paths[agent], other, path)
    return found


def find_conflicts(paths):
    """All conflicts between the paths, sorted by `conflict_order`. Every
    (pair of agents, time step) that collides is one conflict."""
    found = []
    for a2 in range(len(paths)):
        for a1 in range(a2):
            found += conflicts_between(a1, paths[a1], a2, paths[a2])
    found.sort(key=conflict_order)
    return found


def split(conflict):
    """The two constraints CBS branches on: forbid the conflict for a1 in one
    child and for a2 in the other. Every conflict-free solution obeys at least
    one of the two, so no solution is lost by branching."""
    a1, a2, loc, t = conflict
    if is_edge(loc):
        u, v = loc
        return Constraint(a1, (u, v), t), Constraint(a2, (v, u), t)
    return Constraint(a1, loc, t), Constraint(a2, loc, t)
