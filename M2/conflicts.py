"""Conflicts between paths, the constraints that resolve them, and the
conflict-avoidance table used by the low level.

Conventions (shared with the team plan):
- A path is a list of cells; path[t] is the agent's cell at time t. After its
  last cell the agent stays at its goal forever.
- Vertex conflict (a1, a2, cell, t): both agents are at `cell` at time t.
- Edge (swapping) conflict (a1, a2, (u, v), t): between t and t+1, a1 moves
  u -> v while a2 moves v -> u.
- Vertex constraint (agent, cell, t): the agent must not be at `cell` at time t.
- Edge constraint (agent, (u, v), t): the agent must not move u -> v between t and t+1.
"""

from bisect import bisect_right
from collections import defaultdict
from itertools import combinations
from typing import NamedTuple


class Constraint(NamedTuple):
    agent: int
    loc: tuple  # a cell (r, c) or an edge ((r1, c1), (r2, c2))
    t: int


class Conflict(NamedTuple):
    a1: int  # always a1 < a2
    a2: int
    loc: tuple  # a cell, or for an edge conflict the move (u, v) made by a1
    t: int


def is_edge(loc):
    """True if loc is an edge ((r1, c1), (r2, c2)), False if it is a cell (r, c)."""
    return isinstance(loc[0], tuple)


def path_cost(path):
    """Number of time steps until the agent reaches its goal for the last time."""
    return len(path) - 1


def find_conflicts(paths):
    """All conflicts between the paths, sorted by time; at the same t, vertex
    conflicts come before edge conflicts (which happen between t and t+1),
    then by agent ids. Every colliding (pair of agents, time step) is one conflict.

    Each path is read once: while an agent is still moving it is indexed by
    (cell, t); once it has arrived it is "parked" on its goal for ever.
    Runs in O(total path length + C log C), C = number of conflicts.
    """
    moving = defaultdict(list)  # (cell, t) -> agents there at t, t < their arrival
    moves = defaultdict(list)   # (u, v, t) -> agents moving u -> v between t and t+1
    parked = defaultdict(list)  # goal cell -> (arrival time, agent)
    for agent, path in enumerate(paths):
        arrival = path_cost(path)
        for t in range(arrival):
            moving[(path[t], t)].append(agent)
            if path[t + 1] != path[t]:
                moves[(path[t], path[t + 1], t)].append(agent)
        parked[path[-1]].append((arrival, agent))

    found = []  # (t, kind, Conflict); kind 0 = vertex, 1 = edge
    for (cell, t), agents in moving.items():
        for a, b in combinations(agents, 2):  # two moving agents on one cell
            found.append((t, 0, Conflict(a, b, cell, t)))
        for arrival, p in parked.get(cell, ()):  # a moving agent on a parked agent's goal
            if arrival <= t:
                for a in agents:
                    found.append((t, 0, Conflict(min(a, p), max(a, p), cell, t)))
    for cell, stays in parked.items():  # two agents parked on one cell (only if goals repeat)
        for (ta, a), (tb, b) in combinations(stays, 2):
            t = max(ta, tb)
            found.append((t, 0, Conflict(min(a, b), max(a, b), cell, t)))
    for (u, v, t), agents in moves.items():
        if (u, v) < (v, u):  # look at each pair of opposite moves only once
            for a in agents:
                for b in moves.get((v, u, t), ()):
                    found.append((t, 1, Conflict(a, b, (u, v), t) if a < b
                                  else Conflict(b, a, (v, u), t)))
    found.sort(key=lambda item: (item[0], item[1], item[2].a1, item[2].a2))
    return [conflict for _, _, conflict in found]


def split(conflict):
    """The two constraints CBS-style search branches on: forbid the conflict
    for a1 in one child and for a2 in the other. Any conflict-free solution
    satisfies at least one of them, so no solution is lost."""
    a1, a2, loc, t = conflict
    if is_edge(loc):
        u, v = loc
        return Constraint(a1, (u, v), t), Constraint(a2, (v, u), t)
    return Constraint(a1, loc, t), Constraint(a2, loc, t)


class ConflictAvoidanceTable:
    """The fixed paths of all other agents, indexed so that the low level can
    count in O(1) how many conflicts one move of the replanned agent causes."""

    def __init__(self, paths, skip=None):
        self._at = defaultdict(int)       # (cell, t) -> agents at cell at time t, while still moving
        self._moves = defaultdict(int)    # (u, v, t) -> agents moving u -> v between t and t+1
        self._parked = defaultdict(list)  # cell -> arrival times of agents that stay there forever
        self._visits = defaultdict(list)  # cell -> sorted times (before arrival) some agent is there
        self.last_change = 0              # after this time no other agent moves any more
        for agent, path in enumerate(paths):
            if agent == skip:
                continue
            arrival = path_cost(path)
            self.last_change = max(self.last_change, arrival)
            for t in range(arrival):
                cell, nxt = path[t], path[t + 1]
                self._at[(cell, t)] += 1
                self._visits[cell].append(t)
                if nxt != cell:
                    self._moves[(cell, nxt, t)] += 1
            self._parked[path[-1]].append(arrival)
        for times in self._visits.values():
            times.sort()

    def vertex_count(self, cell, t):
        """Other agents at `cell` at time t."""
        return self._at.get((cell, t), 0) + sum(1 for arrival in self._parked.get(cell, ())
                                                 if arrival <= t)

    def move_count(self, u, v, t):
        """Conflicts caused by being at u at time t and at v at time t+1:
        vertex conflicts at (v, t+1) plus swapping conflicts on the edge."""
        count = self.vertex_count(v, t + 1)
        if u != v:
            count += self._moves.get((v, u, t), 0)
        return count

    def future_count(self, cell, t):
        """Conflicts caused by staying at `cell` forever from time t on: visits
        by other agents after t. (No other agent parks on this cell, because
        goals are distinct.)"""
        times = self._visits.get(cell, ())
        return len(times) - bisect_right(times, t)
