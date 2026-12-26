import random

import pytest

from M1.conflicts import Constraint
from M1.grid import Grid
from M1.low_level import space_time_astar
from M3.mdd import MDDCache, build_mdd

from .helpers import cell

STAY_OR_MOVE = ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1))


def cells(names):
    return {cell(name) for name in names.split()}


def all_paths(rows, start, goal, cost, constraints):
    """Every path that is on the goal at time `cost` and may stay there, by
    trying all walks. Shares no code with build_mdd."""
    if any(c.loc == goal and c.t >= cost for c in constraints):
        return set()
    banned = {(c.loc, c.t) for c in constraints}
    walks = [(start,)] if (start, 0) not in banned else []
    for t in range(cost):
        longer = []
        for walk in walks:
            r, c = walk[-1]
            for dr, dc in STAY_OR_MOVE:
                nxt = (r + dr, c + dc)
                if (0 <= nxt[0] < len(rows) and 0 <= nxt[1] < len(rows[0])
                        and rows[nxt[0]][nxt[1]] == "."
                        and (nxt, t + 1) not in banned
                        and ((walk[-1], nxt), t) not in banned):
                    longer.append(walk + (nxt,))
        walks = longer
    return {walk for walk in walks if walk[-1] == goal}


def paths_in(mdd):
    paths = [(u,) for u in mdd.levels[0]]
    for steps in mdd.moves:
        paths = [path + (v,) for path in paths for u, v in steps if u == path[-1]]
    return paths


def random_case(rng):
    """A 3x3 map, two cells, and up to four constraints of either kind."""
    while True:
        rows = ["".join("@" if rng.random() < 0.15 else "." for _ in range(3)) for _ in range(3)]
        grid = Grid(rows)
        free = [(r, c) for r in range(3) for c in range(3) if rows[r][c] == "."]
        start, goal = rng.choice(free), rng.choice(free)
        if start not in grid.distances_to(goal):
            continue
        constraints = []
        for _ in range(rng.randrange(5)):
            u, t = rng.choice(free), rng.randrange(5)
            v = rng.choice((u, *grid.neighbours(u)))
            constraints.append(Constraint(0, rng.choice((u, (u, v))), t))
        return rows, grid, start, goal, constraints


def test_example_of_the_report():
    mdd = build_mdd(Grid(["..."] * 3), cell("a1"), cell("c2"), 3)
    assert mdd.levels == [cells("a1"), cells("b1 a2"), cells("c1 b2"), cells("c2")]
    assert [mdd.num_moves(t) for t in range(3)] == [2, 3, 2]
    assert len(paths_in(mdd)) == 3


@pytest.mark.parametrize("seed", range(4))
def test_holds_exactly_the_paths_found_by_exhaustive_search(seed):
    rng = random.Random(seed)
    some, none = 0, 0
    for _ in range(100):
        rows, grid, start, goal, constraints = random_case(rng)
        for cost in range(7):
            expected = all_paths(rows, start, goal, cost, constraints)
            mdd = build_mdd(grid, start, goal, cost, constraints)
            if mdd is None:
                assert not expected
                none += 1
                continue
            found = paths_in(mdd)
            assert len(found) == len(set(found)) and set(found) == expected
            # No useless cell or step: each one lies on some path.
            assert mdd.levels == [{p[t] for p in expected} for t in range(cost + 1)]
            assert [set(s) for s in mdd.moves] == [{(p[t], p[t + 1]) for p in expected}
                                                   for t in range(cost)]
            some += 1
    assert some > 50 and none > 50


def test_forbidding_a_cell_or_step_raises_the_cost_only_when_it_is_the_only_one():
    rng = random.Random(7)
    raised, same = 0, 0
    for _ in range(200):
        _, grid, start, goal, constraints = random_case(rng)
        path = space_time_astar(grid, start, goal, constraints).path
        if path is None:
            continue
        cost = len(path) - 1
        mdd = build_mdd(grid, start, goal, cost, constraints)
        options = [(u, t, mdd.width(t)) for t in range(1, cost + 1) for u in mdd.levels[t]]
        options += [(step, t, mdd.num_moves(t)) for t in range(cost) for step in mdd.moves[t]]
        for loc, t, choices in options:
            new = space_time_astar(grid, start, goal, constraints + [Constraint(0, loc, t)]).path
            if choices == 1:
                assert new is None or len(new) - 1 > cost
                raised += 1
            else:
                assert len(new) - 1 == cost
                same += 1
    assert raised > 100 and same > 100


def test_parked_agent_has_one_choice_after_its_cost():
    mdd = build_mdd(Grid(["..."]), cell("a1"), cell("c1"), 2)
    assert mdd.width(2) == mdd.width(3) == mdd.width(50) == 1
    assert mdd.num_moves(2) == mdd.num_moves(50) == 1


def test_agent_that_starts_on_its_goal():
    mdd = build_mdd(Grid(["..."]), cell("a1"), cell("a1"), 0)
    assert mdd.levels == [cells("a1")] and mdd.moves == []


def test_none_when_no_path_has_that_cost():
    grid, a1, c1 = Grid(["...", "@@@", "..."]), cell("a1"), cell("c1")
    assert build_mdd(grid, a1, c1, 1) is None                           # too short
    assert build_mdd(grid, a1, cell("a3"), 9) is None                   # not reachable
    assert build_mdd(grid, a1, c1, 2, [Constraint(0, c1, 5)]) is None   # parked too early
    assert build_mdd(grid, a1, c1, 6, [Constraint(0, c1, 5)]) is not None


def test_cache_builds_only_what_changed():
    cache = MDDCache(Grid(["..."] * 3), [cell("a1"), cell("a3")], [cell("c2"), cell("c3")])
    first, other = cache.get(0, 3), cache.get(1, 2)
    b1, b2 = Constraint(0, cell("b1"), 1), Constraint(0, cell("b2"), 2)
    child = cache.get(0, 3, [b1, b2])
    assert child is not first and cache.built == 3
    assert cache.get(0, 3) is first and cache.get(1, 2) is other
    assert cache.get(0, 3, [b2, b1]) is child  # the order of the constraints is irrelevant
    assert cache.built == 3
