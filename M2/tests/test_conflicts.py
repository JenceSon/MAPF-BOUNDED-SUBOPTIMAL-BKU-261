import random
from itertools import combinations

from M2.conflicts import (Conflict, ConflictAvoidanceTable, Constraint, find_conflicts,
                          split)


def test_vertex_conflict():
    paths = [[(0, 0), (0, 1), (0, 2)], [(1, 1), (0, 1), (1, 1)]]
    assert find_conflicts(paths) == [Conflict(0, 1, (0, 1), 1)]


def test_swapping_conflict_is_reported_once():
    paths = [[(0, 0), (0, 1)], [(0, 1), (0, 0)]]
    assert find_conflicts(paths) == [Conflict(0, 1, ((0, 0), (0, 1)), 0)]


def test_conflict_with_agent_parked_at_its_goal():
    # Agent 0 reaches (0, 1) at t=1 and stays; agent 1 walks through it at t=2.
    paths = [[(0, 0), (0, 1)], [(1, 1), (1, 1), (0, 1), (0, 2)]]
    assert find_conflicts(paths) == [Conflict(0, 1, (0, 1), 2)]


def test_following_is_not_a_conflict():
    paths = [[(0, 0), (0, 1), (0, 2)], [(0, 1), (0, 2), (0, 3)]]
    assert find_conflicts(paths) == []


def test_conflicts_are_in_time_order():
    paths = [[(0, 0), (0, 1), (0, 2)], [(0, 1), (0, 0), (0, 2)]]
    found = find_conflicts(paths)
    assert [c.t for c in found] == [0, 2]


def naive_conflicts(paths):
    """Reference: look at every time step and every pair of agents."""
    pos = lambda p, t: p[min(t, len(p) - 1)]
    found = []
    horizon = max(len(p) for p in paths)
    for t in range(horizon):
        for a, b in combinations(range(len(paths)), 2):
            if pos(paths[a], t) == pos(paths[b], t):
                found.append(Conflict(a, b, pos(paths[a], t), t))
        for a, b in combinations(range(len(paths)), 2):
            u, v = pos(paths[a], t), pos(paths[a], t + 1)
            if u != v and pos(paths[b], t) == v and pos(paths[b], t + 1) == u:
                found.append(Conflict(a, b, (u, v), t))
    return found


def test_matches_naive_scan_on_random_paths():
    rng = random.Random(0)
    for _ in range(300):
        k = rng.randint(2, 5)
        goals = rng.sample([(r, c) for r in range(3) for c in range(3)], k)
        paths = []
        for goal in goals:
            path = [(rng.randrange(3), rng.randrange(3))]
            for _ in range(rng.randint(0, 6)):
                r, c = path[-1]
                dr, dc = rng.choice([(0, 0), (0, 1), (0, -1), (1, 0), (-1, 0)])
                path.append((min(2, max(0, r + dr)), min(2, max(0, c + dc))))
            paths.append(path + [goal])  # may jump at the end: fine for this check
        assert find_conflicts(paths) == naive_conflicts(paths)


def test_split():
    assert split(Conflict(0, 1, (2, 2), 3)) == (Constraint(0, (2, 2), 3), Constraint(1, (2, 2), 3))
    a, b = split(Conflict(0, 1, ((0, 0), (0, 1)), 4))
    assert a == Constraint(0, ((0, 0), (0, 1)), 4)
    assert b == Constraint(1, ((0, 1), (0, 0)), 4)


def test_conflict_avoidance_table_counts():
    others = [[(0, 0), (0, 1), (0, 2)],  # agent 0, parks at (0, 2) from t=2
              [(1, 0), (0, 0)]]           # agent 1, parks at (0, 0) from t=1
    cat = ConflictAvoidanceTable(others + [[(5, 5)]], skip=2)
    assert cat.vertex_count((0, 1), 1) == 1
    assert cat.vertex_count((0, 2), 7) == 1          # parked agent
    assert cat.vertex_count((0, 0), 0) == 1 and cat.vertex_count((0, 0), 5) == 1
    assert cat.move_count((0, 2), (0, 1), 0) == 1    # vertex with agent 0 at (0, 1), t=1
    assert cat.move_count((0, 1), (0, 0), 0) == 2    # vertex with agent 1 at t=1 + swap with agent 0
    assert cat.future_count((0, 1), 0) == 1 and cat.future_count((0, 1), 1) == 0
    assert cat.last_change == 2
