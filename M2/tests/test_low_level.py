import pytest

from M2.conflicts import ConflictAvoidanceTable, Constraint
from M2.focal_low_level import focal_search
from M2.grid import Grid

OPEN_5X5 = Grid(["....."] * 5)
NO_OTHERS = ConflictAvoidanceTable([])


def plan(grid, start, goal, constraints=(), others=(), w=1.0):
    return focal_search(grid, start, goal, list(constraints), ConflictAvoidanceTable(list(others)), w)


def test_shortest_path_without_constraints():
    res = plan(OPEN_5X5, (0, 0), (2, 3))
    assert len(res.path) - 1 == 5 and res.f_min == 5


def test_vertex_constraint_forces_wait_or_detour():
    corridor = Grid(["....."])
    res = plan(corridor, (0, 0), (0, 4), [Constraint(0, (0, 2), 2)])
    assert res.path[2] != (0, 2)
    assert len(res.path) - 1 == 5  # one extra step: a wait is the only way round


def test_edge_constraint():
    corridor = Grid(["..."])
    res = plan(corridor, (0, 0), (0, 2), [Constraint(0, ((0, 0), (0, 1)), 0)])
    assert res.path[:2] == [(0, 0), (0, 0)] and len(res.path) - 1 == 3


def test_ban_on_goal_delays_the_finish():
    # The agent may not stand on its goal at t=6, so it cannot stop before t=7.
    res = plan(OPEN_5X5, (0, 0), (0, 2), [Constraint(0, (0, 2), 6)])
    assert len(res.path) - 1 == 7 and res.path[6] != (0, 2)
    assert res.f_min == 7


def test_no_path_when_goal_unreachable():
    walled = Grid([".@."])
    res = plan(walled, (0, 0), (0, 2))
    assert res.path is None


def test_no_path_when_constraints_trap_the_agent():
    dead_end = Grid(["..."])
    trap = [Constraint(0, (0, 0), 1), Constraint(0, (0, 1), 1)]  # nowhere to be at t=1
    assert plan(dead_end, (0, 0), (0, 2), trap).path is None


@pytest.mark.parametrize("w", [1.0, 1.2, 1.5, 2.0])
def test_bound_on_returned_cost(w):
    others = [[(2, 0), (2, 1), (2, 2), (2, 3), (2, 4)], [(4, 2), (3, 2), (2, 2), (1, 2), (0, 2)]]
    res = plan(OPEN_5X5, (2, 4), (2, 0), others=others, w=w)
    optimal = 4
    assert res.f_min <= optimal <= len(res.path) - 1 <= w * res.f_min


def test_uses_the_slack_to_avoid_conflicts():
    # Another agent walks the straight row; with w = 1.5 our agent may take
    # the parallel row (two extra steps) and avoid every conflict.
    other = [[(1, 0), (1, 1), (1, 2), (1, 3), (1, 4)]]
    tight = plan(OPEN_5X5, (1, 4), (1, 0), others=other, w=1.0)
    loose = plan(OPEN_5X5, (1, 4), (1, 0), others=other, w=1.5)
    assert len(tight.path) - 1 == 4
    assert len(loose.path) - 1 <= 1.5 * loose.f_min
    cat = ConflictAvoidanceTable(other)
    count = lambda p: sum(cat.move_count(p[t], p[t + 1], t) for t in range(len(p) - 1))
    assert count(loose.path) == 0 < count(tight.path)
