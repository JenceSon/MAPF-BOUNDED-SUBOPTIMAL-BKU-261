"""Test helpers that share no code with the solver: a solution checker, an
exact solver by exhaustive search, and a random instance generator."""

import heapq
import itertools
import random
from collections import deque

STAY_OR_MOVE = ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1))


def is_free(grid, cell):
    r, c = cell
    return 0 <= r < len(grid) and 0 <= c < len(grid[0]) and grid[r][c] == "."


def where(path, t):
    return path[t] if t < len(path) else path[-1]


def check_solution(grid, starts, goals, paths):
    """Raise AssertionError unless the paths are a valid MAPF solution."""
    assert len(paths) == len(starts)
    for agent, path in enumerate(paths):
        assert path[0] == tuple(starts[agent]), f"agent {agent} does not begin at its start"
        assert path[-1] == tuple(goals[agent]), f"agent {agent} does not end at its goal"
        for (r1, c1), (r2, c2) in zip(path, path[1:]):
            assert is_free(grid, (r2, c2)), f"agent {agent} enters the obstacle {(r2, c2)}"
            assert abs(r1 - r2) + abs(c1 - c2) <= 1, f"agent {agent} jumps"
    for t in range(max(map(len, paths), default=0)):
        for a, b in itertools.combinations(range(len(paths)), 2):
            a_now, b_now = where(paths[a], t), where(paths[b], t)
            a_next, b_next = where(paths[a], t + 1), where(paths[b], t + 1)
            assert a_now != b_now, f"agents {a} and {b} are both at {a_now} at t={t}"
            assert not (a_now != a_next and a_next == b_now and b_next == a_now), \
                f"agents {a} and {b} swap cells at t={t}"


def cost_of(path):
    """Time step at which the agent reaches its goal for the last time."""
    t = len(path) - 1
    while t > 0 and path[t - 1] == path[-1]:
        t -= 1
    return t


def sum_of_costs(paths):
    return sum(cost_of(path) for path in paths)


def optimal_sum_of_costs(grid, starts, goals):
    """The optimal sum of costs, by Dijkstra over the joint states of all
    agents. None if the instance has no solution.

    A joint state is (cells of all agents, set of retired agents). In one time
    step every agent that is not retired either retires (only on its goal; it
    then stands there for ever and pays nothing more) or waits or moves, which
    costs 1. The total paid is the sum of costs.
    """
    k = len(starts)
    goals = [tuple(g) for g in goals]
    first = (tuple(tuple(s) for s in starts), frozenset())
    best = {first: 0}
    heap = [(0, 0, first)]
    ticket = itertools.count(1)
    while heap:
        cost, _, state = heapq.heappop(heap)
        if cost > best[state]:
            continue
        cells, retired = state
        if len(retired) == k:
            return cost
        choices = []
        for agent in range(k):
            if agent in retired:
                choices.append([(cells[agent], True)])
                continue
            r, c = cells[agent]
            options = [((r + dr, c + dc), False) for dr, dc in STAY_OR_MOVE
                       if is_free(grid, (r + dr, c + dc))]
            if cells[agent] == goals[agent]:
                options.append((cells[agent], True))
            choices.append(options)
        for choice in itertools.product(*choices):
            new_cells = tuple(cell for cell, _ in choice)
            if len(set(new_cells)) < k:
                continue  # two agents in one cell
            if any(new_cells[a] == cells[b] and new_cells[b] == cells[a] and new_cells[a] != cells[a]
                   for a, b in itertools.combinations(range(k), 2)):
                continue  # two agents swap cells
            new_retired = frozenset(agent for agent, (_, stop) in enumerate(choice) if stop)
            new_cost = cost + k - len(new_retired)
            new_state = (new_cells, new_retired)
            if new_cost < best.get(new_state, float("inf")):
                best[new_state] = new_cost
                heapq.heappush(heap, (new_cost, next(ticket), new_state))
    return None


def random_instance(rng, height, width, agents, obstacle_ratio):
    """A random map whose free cells are connected, with distinct starts and
    distinct goals."""
    while True:
        grid = ["".join("@" if rng.random() < obstacle_ratio else "." for _ in range(width))
                for _ in range(height)]
        free = [(r, c) for r in range(height) for c in range(width) if grid[r][c] == "."]
        if len(free) < 2 * agents:
            continue
        seen, queue = {free[0]}, deque([free[0]])
        while queue:
            r, c = queue.popleft()
            for dr, dc in STAY_OR_MOVE[1:]:
                nxt = (r + dr, c + dc)
                if is_free(grid, nxt) and nxt not in seen:
                    seen.add(nxt)
                    queue.append(nxt)
        if len(seen) == len(free):
            return grid, rng.sample(free, agents), rng.sample(free, agents)


def random_instances(seed, how_many, height, width, agents, obstacle_ratio):
    rng = random.Random(seed)
    return [random_instance(rng, height, width, agents, obstacle_ratio) for _ in range(how_many)]
