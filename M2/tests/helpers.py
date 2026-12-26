"""Test helpers written independently of the solver code: a solution
validator, an exact brute-force solver and a random instance generator."""

import heapq
import itertools
import random
from collections import deque

MOVES = ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1))


def free(grid, cell):
    r, c = cell
    return 0 <= r < len(grid) and 0 <= c < len(grid[0]) and grid[r][c] == "."


def validate(grid, starts, goals, paths):
    """Raise AssertionError unless the paths form a valid MAPF solution."""
    assert len(paths) == len(starts)
    for i, path in enumerate(paths):
        assert path[0] == tuple(starts[i]) and path[-1] == tuple(goals[i]), f"agent {i} endpoints"
        for a, b in zip(path, path[1:]):
            assert free(grid, b), f"agent {i} enters blocked cell {b}"
            assert abs(a[0] - b[0]) + abs(a[1] - b[1]) <= 1, f"agent {i} jumps {a}->{b}"
    pos = lambda p, t: p[min(t, len(p) - 1)]
    horizon = max(len(p) for p in paths)
    for t in range(horizon):
        for i, j in itertools.combinations(range(len(paths)), 2):
            assert pos(paths[i], t) != pos(paths[j], t), f"vertex conflict {i},{j} at t={t}"
            assert not (pos(paths[i], t) == pos(paths[j], t + 1)
                        and pos(paths[i], t + 1) == pos(paths[j], t)
                        and pos(paths[i], t) != pos(paths[i], t + 1)), f"swap {i},{j} at t={t}"


def soc(paths):
    return sum(len(p) - 1 for p in paths)


def optimal_soc(grid, starts, goals):
    """Exact optimal sum of costs by Dijkstra over joint states.

    State = (positions, finished mask). A finished agent stands on its goal
    for ever; an unfinished agent pays 1 per time step. Finishing is free but
    allowed only on the goal, so the total paid is exactly the sum of costs.
    None if the instance has no solution.
    """
    k = len(starts)
    start = (tuple(map(tuple, starts)), 0)
    full = (1 << k) - 1
    best = {start: 0}
    heap = [(0, 0, start)]
    tie = itertools.count(1)
    while heap:
        cost, _, state = heapq.heappop(heap)
        if cost > best[state]:
            continue
        positions, mask = state
        if mask == full:
            return cost
        # Free action: finish any unfinished agent standing on its goal.
        for i in range(k):
            if not mask >> i & 1 and positions[i] == tuple(goals[i]):
                nxt = (positions, mask | 1 << i)
                if cost < best.get(nxt, float("inf")):
                    best[nxt] = cost
                    heapq.heappush(heap, (cost, next(tie), nxt))
        moving = [i for i in range(k) if not mask >> i & 1]
        options = [[(positions[i][0] + dr, positions[i][1] + dc) for dr, dc in MOVES
                    if free(grid, (positions[i][0] + dr, positions[i][1] + dc))] for i in moving]
        for choice in itertools.product(*options):
            new = list(positions)
            for i, cell in zip(moving, choice):
                new[i] = cell
            if len(set(new)) < k:
                continue  # vertex conflict
            if any(new[i] == positions[j] and new[j] == positions[i] and new[i] != positions[i]
                   for i, j in itertools.combinations(range(k), 2)):
                continue  # swap
            nxt = (tuple(new), mask)
            ncost = cost + len(moving)
            if ncost < best.get(nxt, float("inf")):
                best[nxt] = ncost
                heapq.heappush(heap, (ncost, next(tie), nxt))
    return None


def random_instance(rng, height, width, agents, obstacle_ratio):
    """Random map with distinct starts and goals in one connected region."""
    while True:
        grid = ["".join("@" if rng.random() < obstacle_ratio else "." for _ in range(width))
                for _ in range(height)]
        cells = [(r, c) for r in range(height) for c in range(width) if grid[r][c] == "."]
        if len(cells) < 2 * agents:
            continue
        seen, queue = {cells[0]}, deque([cells[0]])
        while queue:
            r, c = queue.popleft()
            for dr, dc in MOVES[1:]:
                n = (r + dr, c + dc)
                if free(grid, n) and n not in seen:
                    seen.add(n)
                    queue.append(n)
        if len(seen) != len(cells):
            continue
        starts = rng.sample(cells, agents)
        goals = rng.sample(cells, agents)
        return grid, starts, goals


def instance_set(seed, count, height, width, agents, obstacle_ratio):
    rng = random.Random(seed)
    return [random_instance(rng, height, width, agents, obstacle_ratio) for _ in range(count)]
