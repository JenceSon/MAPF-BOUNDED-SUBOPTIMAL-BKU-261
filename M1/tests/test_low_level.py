import random
import time
from collections import deque

import pytest

from M1.conflicts import Constraint, is_edge
from M1.grid import Grid
from M1.low_level import SearchTimeout, space_time_astar

from .helpers import random_instance


def obeys(path, constraints):
    """True if the path, followed by standing on its last cell for ever, breaks
    none of the constraints."""
    for constraint in constraints:
        t = constraint.t
        here = path[t] if t < len(path) else path[-1]
        after = path[t + 1] if t + 1 < len(path) else path[-1]
        if is_edge(constraint.loc):
            if (here, after) == constraint.loc:
                return False
        elif here == constraint.loc:
            return False
    return True


def is_walk(grid, path):
    return all(grid.is_free(b) and abs(a[0] - b[0]) + abs(a[1] - b[1]) <= 1
               for a, b in zip(path, path[1:]))


def test_shortest_path_without_constraints():
    grid = Grid(["...", ".@.", "..."])
    result = space_time_astar(grid, (0, 1), (2, 1))
    assert len(result.path) - 1 == 4
    assert result.path[0] == (0, 1) and result.path[-1] == (2, 1)
    assert is_walk(grid, result.path)
    assert result.expanded > 0 and result.generated >= len(result.path)


def test_start_equals_goal():
    assert space_time_astar(Grid(["."]), (0, 0), (0, 0)).path == [(0, 0)]


def test_vertex_constraint_costs_one_step_in_a_corridor():
    grid = Grid(["..."])
    constraints = [Constraint(0, (0, 1), 1)]
    path = space_time_astar(grid, (0, 0), (0, 2), constraints).path
    assert len(path) - 1 == 3 and obeys(path, constraints)


def test_vertex_constraint_is_free_when_there_is_another_shortest_path():
    grid = Grid(["..", ".."])
    constraints = [Constraint(0, (0, 1), 1)]
    path = space_time_astar(grid, (0, 0), (1, 1), constraints).path
    assert path == [(0, 0), (1, 0), (1, 1)]


def test_edge_constraint_forbids_one_move_at_one_time():
    grid = Grid(["..."])
    constraints = [Constraint(0, ((0, 0), (0, 1)), 0)]
    path = space_time_astar(grid, (0, 0), (0, 2), constraints).path
    assert len(path) - 1 == 3 and obeys(path, constraints)
    # The same move at another time, and the opposite move, stay allowed.
    for other in (Constraint(0, ((0, 0), (0, 1)), 1), Constraint(0, ((0, 1), (0, 0)), 0)):
        assert len(space_time_astar(grid, (0, 0), (0, 2), [other]).path) - 1 == 2


def test_agent_cannot_stop_on_its_goal_before_a_later_constraint_on_it():
    grid = Grid(["..."])
    constraints = [Constraint(0, (0, 2), 3)]
    path = space_time_astar(grid, (0, 0), (0, 2), constraints).path
    assert len(path) - 1 == 4  # arriving at t=2 is too early: it must be away at t=3
    assert path[3] != (0, 2) and path[-1] == (0, 2) and path[-2] != (0, 2)


def test_no_path_when_the_goal_cannot_be_reached():
    assert space_time_astar(Grid([".@."]), (0, 0), (0, 2)).path is None


def test_no_path_when_the_constraints_leave_no_cell_to_stand_on():
    grid = Grid([".."])
    constraints = [Constraint(0, (0, 0), 1), Constraint(0, (0, 1), 1)]
    assert space_time_astar(grid, (0, 0), (0, 1), constraints).path is None
    assert space_time_astar(grid, (0, 0), (0, 1), [Constraint(0, (0, 0), 0)]).path is None


def test_deadline_in_the_past_raises():
    # The clock is read once every 256 expansions, so the path must be long.
    grid = Grid(["." * 600])
    assert space_time_astar(grid, (0, 0), (0, 599)).expanded > 256
    with pytest.raises(SearchTimeout):
        space_time_astar(grid, (0, 0), (0, 599), deadline=time.perf_counter() - 1)


def shortest_by_bfs(grid, start, goal, constraints):
    """Length of a shortest path under the constraints, by plain BFS over
    (cell, t) up to a time after which nothing is forbidden. None if no path."""
    cell_bans = {(c.loc, c.t) for c in constraints if not is_edge(c.loc)}
    move_bans = {(c.loc[0], c.loc[1], c.t) for c in constraints if is_edge(c.loc)}
    earliest_stop = max([c.t + 1 for c in constraints if c.loc == goal], default=0)
    limit = max([c.t for c in constraints], default=0) + grid.num_free + 2
    if (start, 0) in cell_bans:
        return None
    seen, queue = {(start, 0)}, deque([(start, 0)])
    while queue:
        cell, t = queue.popleft()
        if cell == goal and t >= earliest_stop:
            return t
        if t == limit:
            continue
        for nxt in (cell, *grid.neighbours(cell)):
            if ((nxt, t + 1) in seen or (nxt, t + 1) in cell_bans or (cell, nxt, t) in move_bans):
                continue
            seen.add((nxt, t + 1))
            queue.append((nxt, t + 1))
    return None


def test_random_constraints_against_bfs():
    rng = random.Random(3)
    for _ in range(300):
        rows, (start,), (goal,) = random_instance(rng, 4, 4, 1, 0.2)
        grid = Grid(rows)
        cells = [(r, c) for r in range(4) for c in range(4) if grid.is_free((r, c))]
        constraints = []
        for _ in range(rng.randrange(8)):
            cell = rng.choice(cells)
            if rng.random() < 0.5 and grid.neighbours(cell):
                constraints.append(Constraint(0, (cell, rng.choice(grid.neighbours(cell))),
                                              rng.randrange(6)))
            else:
                constraints.append(Constraint(0, cell, rng.randrange(1, 7)))
        path = space_time_astar(grid, start, goal, constraints).path
        expected = shortest_by_bfs(grid, start, goal, constraints)
        if expected is None:
            assert path is None
        else:
            assert len(path) - 1 == expected
            assert path[0] == start and path[-1] == goal
            assert is_walk(grid, path) and obeys(path, constraints)
