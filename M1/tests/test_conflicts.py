import random

import pytest

from M1.conflicts import (Conflict, Constraint, conflict_order, conflicts_of_agent,
                          find_conflicts, is_edge, path_cost, split)

from .helpers import where

A, B, C, D = (0, 0), (0, 1), (0, 2), (0, 3)
X, Y = (1, 1), (1, 2)


def test_no_conflict_between_separate_paths():
    assert find_conflicts([[A, B], [X, Y]]) == []


def test_vertex_conflict():
    assert find_conflicts([[A, B, C], [X, B, Y]]) == [Conflict(0, 1, B, 1)]


def test_edge_conflict_names_the_move_of_the_first_agent():
    assert find_conflicts([[A, B], [B, A]]) == [Conflict(0, 1, (A, B), 0)]
    assert find_conflicts([[B, A], [A, B]]) == [Conflict(0, 1, (B, A), 0)]


def test_following_is_not_a_conflict():
    assert find_conflicts([[A, B, C], [B, C, D]]) == []


def test_agent_parked_on_its_goal_blocks_the_cell():
    # Agent 0 stops on B at t=1; agent 1 walks through B at t=3.
    assert find_conflicts([[A, B], [(2, 1), (2, 1), X, B, C]]) == [Conflict(0, 1, B, 3)]


def test_waiting_agents_collide_at_every_time_step():
    # Agent 1 waits on B until t=2; agent 0 stands on B at t=1 and t=2.
    conflicts = find_conflicts([[A, B, B, C], [B, B, B, X]])
    assert Conflict(0, 1, B, 1) in conflicts and Conflict(0, 1, B, 2) in conflicts


def test_order_is_time_then_vertex_before_edge_then_agents():
    paths = [[A, B, C], [B, A, C], [X, B, D]]
    conflicts = find_conflicts(paths)
    assert conflicts == sorted(conflicts, key=conflict_order)
    assert conflicts[0] == Conflict(0, 1, (A, B), 0)
    assert conflicts[1] == Conflict(0, 2, B, 1)
    assert Conflict(0, 1, C, 2) in conflicts


def test_first_agent_number_is_always_the_smaller():
    for conflict in find_conflicts([[A, B, C], [C, B, A], [X, B, Y]]):
        assert conflict.a1 < conflict.a2


def test_conflicts_of_one_agent_are_the_ones_that_name_it():
    paths = [[A, B, C], [C, B, A], [X, B, Y], [(3, 3)]]
    everything = find_conflicts(paths)
    for agent in range(len(paths)):
        mine = sorted(conflicts_of_agent(paths, agent), key=conflict_order)
        assert mine == [c for c in everything if agent in (c.a1, c.a2)]


def brute_force_conflicts(paths):
    """Every colliding (pair, time step), found by looking at each time step."""
    found = []
    last = max(path_cost(path) for path in paths)
    for t in range(last + 1):
        for b in range(len(paths)):
            for a in range(b):
                a_now, b_now = where(paths[a], t), where(paths[b], t)
                a_next, b_next = where(paths[a], t + 1), where(paths[b], t + 1)
                both_parked = t > max(path_cost(paths[a]), path_cost(paths[b]))
                if a_now == b_now and not both_parked:
                    found.append(Conflict(a, b, a_now, t))
                if a_now != a_next and a_next == b_now and b_next == a_now:
                    found.append(Conflict(a, b, (a_now, a_next), t))
    return sorted(found, key=conflict_order)


def test_random_walks_against_brute_force():
    rng = random.Random(7)
    for _ in range(300):
        paths, goals = [], set()
        while len(paths) < 4:
            cell = (rng.randrange(3), rng.randrange(3))
            path = [cell]
            for _ in range(rng.randrange(6)):
                dr, dc = rng.choice(((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)))
                cell = (min(2, max(0, cell[0] + dr)), min(2, max(0, cell[1] + dc)))
                path.append(cell)
            if path[-1] not in goals:  # goals are distinct in every instance
                goals.add(path[-1])
                paths.append(path)
        assert find_conflicts(paths) == brute_force_conflicts(paths)


def test_path_cost_ignores_waiting_on_the_goal_at_the_end():
    assert path_cost([A]) == 0
    assert path_cost([A, B, C]) == 2
    assert path_cost([A, B, B, B]) == 1
    assert path_cost([A, B, A, A]) == 2  # leaving the goal and coming back counts


def test_split_gives_one_constraint_per_agent():
    assert split(Conflict(0, 1, B, 3)) == (Constraint(0, B, 3), Constraint(1, B, 3))
    assert split(Conflict(0, 1, (A, B), 2)) == (Constraint(0, (A, B), 2), Constraint(1, (B, A), 2))


def test_is_edge():
    assert is_edge((A, B)) and not is_edge(A)


def test_same_conflicts_as_m2():
    m2 = pytest.importorskip("M2.conflicts")
    rng = random.Random(11)
    for _ in range(200):
        paths, goals = [], set()
        while len(paths) < 4:
            cell = (rng.randrange(3), rng.randrange(3))
            path = [cell]
            for _ in range(rng.randrange(6)):
                dr, dc = rng.choice(((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)))
                cell = (min(2, max(0, cell[0] + dr)), min(2, max(0, cell[1] + dc)))
                path.append(cell)
            # M2 expects paths without waits on the goal at the end.
            if path[-1] not in goals and (len(path) == 1 or path[-2] != path[-1]):
                goals.add(path[-1])
                paths.append(path)
        assert [tuple(c) for c in find_conflicts(paths)] == [tuple(c) for c in m2.find_conflicts(paths)]
