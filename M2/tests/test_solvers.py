import pytest

from M2 import solve_ecbs, solve_eecbs
from .helpers import instance_set, optimal_soc, soc, validate

SOLVERS = {"ECBS": solve_ecbs, "EECBS": solve_eecbs}
W_VALUES = [1.0, 1.05, 1.2, 1.5, 2.0]

# Small random instances whose optimum the brute-force solver can compute.
INSTANCES = (instance_set(seed=1, count=15, height=4, width=4, agents=3, obstacle_ratio=0.15)
             + instance_set(seed=2, count=15, height=4, width=5, agents=3, obstacle_ratio=0.2)
             + instance_set(seed=3, count=6, height=3, width=4, agents=4, obstacle_ratio=0.0))
OPTIMA = [optimal_soc(*inst) for inst in INSTANCES]


@pytest.mark.parametrize("name", SOLVERS)
@pytest.mark.parametrize("w", W_VALUES)
def test_cost_is_within_w_of_optimal(name, w):
    solved = 0
    for (grid, starts, goals), optimum in zip(INSTANCES, OPTIMA):
        if optimum is None:  # unsolvable: covered by test_unsolvable_instance_times_out
            continue
        paths, stats = SOLVERS[name](grid, starts, goals, timeout=10, w=w)
        assert stats["status"] == "solved", (grid, starts, goals)
        validate(grid, starts, goals, paths)
        assert soc(paths) == stats["soc"]
        assert stats["lb"] <= optimum <= stats["soc"] <= w * stats["lb"] + 1e-9
        if w == 1.0:
            assert stats["soc"] == optimum
        solved += 1
    assert solved >= 30


@pytest.mark.parametrize("name", SOLVERS)
def test_corridor_swap_with_side_pocket(name):
    # Two agents swap ends of a corridor; one must step into the pocket in
    # the middle while the other passes. (A pocket next to an end would make
    # the instance unsolvable: its only exit would be the other agent's goal.)
    grid = [".....",
            "@@.@@"]
    starts, goals = [(0, 0), (0, 4)], [(0, 4), (0, 0)]
    optimum = optimal_soc(grid, starts, goals)
    # 11 = 6 + 5: one agent makes 4 moves plus 2 into and out of the pocket;
    # the other makes 4 moves plus 1 wait, because it could reach the middle
    # at t=2 but the first agent only clears it at t=3.
    assert optimum == 11
    paths, stats = SOLVERS[name](grid, starts, goals, timeout=10, w=1.0)
    validate(grid, starts, goals, paths)
    assert stats["soc"] == optimum


@pytest.mark.parametrize("name", SOLVERS)
def test_agent_must_leave_its_goal(name):
    # Agent 0 starts on its goal in the middle of the only corridor; agent 1
    # must pass, so agent 0 steps aside into the pocket and comes back.
    grid = [".....",
            "@@.@@"]
    starts, goals = [(0, 2), (0, 0)], [(0, 2), (0, 4)]
    paths, stats = SOLVERS[name](grid, starts, goals, timeout=10, w=1.0)
    validate(grid, starts, goals, paths)
    assert stats["soc"] == optimal_soc(grid, starts, goals)
    assert len(paths[0]) > 1


@pytest.mark.parametrize("name", SOLVERS)
def test_unreachable_goal_is_reported(name):
    paths, stats = SOLVERS[name]([".@."], [(0, 0)], [(0, 2)], timeout=5)
    assert paths is None and stats["status"] == "no_solution"


@pytest.mark.parametrize("name", SOLVERS)
def test_unsolvable_instance_times_out(name):
    # Swapping in a corridor without a pocket is impossible, but CBS-style
    # search cannot prove it: it keeps adding constraints until the deadline.
    paths, stats = SOLVERS[name](["..."], [(0, 0), (0, 2)], [(0, 2), (0, 0)], timeout=1)
    assert paths is None and stats["status"] == "timeout"
    assert stats["lb"] >= 4  # still a valid lower bound


@pytest.mark.parametrize("name", SOLVERS)
def test_medium_instance(name):
    (grid, starts, goals), = instance_set(seed=7, count=1, height=16, width=16, agents=20,
                                          obstacle_ratio=0.2)
    paths, stats = SOLVERS[name](grid, starts, goals, timeout=30, w=1.2)
    assert stats["status"] == "solved"
    validate(grid, starts, goals, paths)
    assert stats["soc"] <= 1.2 * stats["lb"] + 1e-9


def test_bad_input_is_rejected():
    with pytest.raises(ValueError):
        solve_ecbs(["..."], [(0, 0), (0, 0)], [(0, 1), (0, 2)])
    with pytest.raises(ValueError):
        solve_ecbs(["..."], [(0, 0)], [(0, 2)], w=0.9)
    with pytest.raises(ValueError):
        solve_eecbs([".@."], [(0, 0)], [(0, 1)])
