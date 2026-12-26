import json

import pytest

from M1 import solve_cbs
from M1.cbs import CTNode, Problem
from M1.conflicts import Conflict, find_conflicts
from M1.grid import Grid

from .helpers import check_solution, optimal_sum_of_costs, random_instances, sum_of_costs

# Two agents must pass each other in a corridor; the only place to step aside is (1, 1).
SWAP = (["...", "@.@"], [(0, 0), (0, 2)], [(0, 2), (0, 0)])

SMALL = (random_instances(seed=1, how_many=60, height=5, width=5, agents=2, obstacle_ratio=0.2)
         + random_instances(seed=2, how_many=40, height=4, width=4, agents=3, obstacle_ratio=0.15))
SOLVABLE = [(instance, optimum) for instance in SMALL
            if (optimum := optimal_sum_of_costs(*instance)) is not None]


def cost_alone(instance):
    """Sum of the shortest path lengths when every agent is alone on the map."""
    grid, starts, goals = instance
    return sum(Grid(grid).distances_to(goal)[start] for start, goal in zip(starts, goals))


# CBS must expand every CT node that costs less than the optimum. When the
# optimum is far above the cost of the root, there are too many of them, so
# those instances are tested apart (see the test on the lower bound).
EASY = [(instance, optimum) for instance, optimum in SOLVABLE if optimum - cost_alone(instance) <= 10]
HARD = [(instance, optimum) for instance, optimum in SOLVABLE if optimum - cost_alone(instance) > 10]


def test_most_random_instances_are_used():
    assert len(EASY) >= 80 and len(HARD) >= 1


def test_agents_that_do_not_meet_keep_their_shortest_paths():
    grid = ["....", "...."]
    paths, stats = solve_cbs(grid, [(0, 0), (1, 0)], [(0, 3), (1, 3)])
    assert stats["status"] == "solved" and stats["soc"] == 6 and stats["makespan"] == 3
    assert stats["hl_expanded"] == 0 and stats["hl_generated"] == 1 and stats["ll_calls"] == 2
    check_solution(grid, [(0, 0), (1, 0)], [(0, 3), (1, 3)], paths)


def test_swap_in_a_corridor_with_one_side_cell():
    paths, stats = solve_cbs(*SWAP)
    check_solution(*SWAP, paths)
    assert stats["soc"] == sum_of_costs(paths) == optimal_sum_of_costs(*SWAP)
    assert stats["hl_expanded"] >= 1 and stats["hl_generated"] > stats["hl_expanded"]


def test_optimal_on_random_instances():
    for instance, optimum in EASY:
        paths, stats = solve_cbs(*instance, timeout=30)
        assert stats["status"] == "solved"
        check_solution(*instance, paths)
        assert sum_of_costs(paths) == optimum
        assert stats["soc"] == stats["lb"] == optimum
        assert stats["makespan"] == max(len(path) - 1 for path in paths)


def test_lower_bound_is_valid_after_a_timeout():
    for instance, optimum in HARD:
        paths, stats = solve_cbs(*instance, timeout=1)
        if paths is None:
            assert stats["status"] == "timeout" and cost_alone(instance) <= stats["lb"] <= optimum
        else:
            assert stats["soc"] == optimum


def test_paths_do_not_end_with_waits_on_the_goal():
    for instance, _ in EASY:
        paths, _ = solve_cbs(*instance)
        assert all(len(path) == 1 or path[-2] != path[-1] for path in paths)


def test_stats_have_the_fields_the_experiment_runner_reads():
    _, stats = solve_cbs(*SWAP)
    for name in ("status", "soc", "makespan", "lb", "runtime_s", "hl_expanded", "hl_generated",
                 "ll_expanded", "ll_generated"):
        assert stats[name] is not None
    assert stats["algorithm"] == "CBS" and stats["w"] == 1.0
    json.dumps(stats)


def test_no_agents():
    paths, stats = solve_cbs(["."], [], [])
    assert paths == [] and stats["status"] == "solved" and stats["soc"] == 0


def test_cells_may_be_lists_and_the_map_may_be_numbers():
    paths, stats = solve_cbs([[0, 0, 0], [1, 0, 1]], [[0, 0], [0, 2]], [[0, 2], [0, 0]])
    assert stats["soc"] == solve_cbs(*SWAP)[1]["soc"]
    assert all(isinstance(cell, tuple) for path in paths for cell in path)


def test_no_solution_when_an_agent_cannot_reach_its_goal():
    paths, stats = solve_cbs([".@."], [(0, 0)], [(0, 2)])
    assert paths is None and stats["status"] == "no_solution" and stats["soc"] is None


def test_timeout_when_agents_block_each_other_for_ever():
    paths, stats = solve_cbs([".."], [(0, 0), (0, 1)], [(0, 1), (0, 0)], timeout=0.3)
    assert paths is None and stats["status"] == "timeout"
    assert stats["lb"] > 2  # the bound has risen above the cost of the root
    assert stats["runtime_s"] < 5


def test_zero_time_limit():
    paths, stats = solve_cbs(*SWAP, timeout=0)
    assert paths is None and stats["status"] == "timeout"


@pytest.mark.parametrize("starts, goals", [
    ([(0, 0), (0, 0)], [(0, 1), (0, 2)]),  # the same start twice
    ([(0, 0), (0, 1)], [(0, 2), (0, 2)]),  # the same goal twice
    ([(1, 0)], [(0, 0)]),                  # start on an obstacle
    ([(0, 0)], [(0, 5)]),                  # goal outside the map
    ([(0, 0)], []),                        # one start, no goal
])
def test_bad_instances_are_refused(starts, goals):
    with pytest.raises(ValueError):
        solve_cbs(["...", "@.@"], starts, goals)


# --- hooks ---

def last_conflict(node):
    return node.conflicts[-1]


def take_child_with_fewer_conflicts(node, child):
    return child.cost == node.cost and len(child.conflicts) < len(node.conflicts)


def test_node_conflicts_are_kept_up_to_date():
    seen = []

    def check(node):
        assert node.conflicts == find_conflicts(node.paths)
        assert node.cost == sum_of_costs(node.paths)
        seen.append(node)
        return node.conflicts[0]

    for instance, _ in EASY:
        solve_cbs(*instance, choose_conflict=check)
    assert len(seen) > 20


def test_any_choice_of_conflict_stays_optimal():
    for instance, optimum in EASY:
        paths, stats = solve_cbs(*instance, choose_conflict=last_conflict)
        check_solution(*instance, paths)
        assert stats["soc"] == optimum


def test_hook_can_be_named_as_text():
    by_function = solve_cbs(*SWAP, choose_conflict=last_conflict)[1]
    by_name = solve_cbs(*SWAP, choose_conflict="M1.tests.test_cbs:last_conflict")[1]
    assert by_name["soc"] == by_function["soc"]
    assert by_name["hl_expanded"] == by_function["hl_expanded"]
    with pytest.raises(AttributeError):
        solve_cbs(*SWAP, choose_conflict="M1.tests.test_cbs:no_such_function")


def test_hook_sees_the_instance_and_the_constraints():
    def check(node):
        assert node.problem.starts == [(0, 0), (0, 2)] and node.problem.goals == [(0, 2), (0, 0)]
        assert node.problem.grid.is_free((1, 1))
        assert len(node.constraints()) == node.depth
        assert node.constraints() == sorted(
            node.constraints_for(0) + node.constraints_for(1),
            key=node.constraints().index)
        if node.parent is not None:
            assert node.constraint == node.constraints()[0]
        return node.conflicts[0]

    solve_cbs(*SWAP, choose_conflict=check)


def test_admissible_heuristic_stays_optimal_and_expands_no_more_nodes():
    def one_if_conflicts(node):  # a solution below a node with conflicts may still cost node.cost
        return 0

    def perfect_on_swap(node):
        return max(0, optimum - node.cost)

    optimum = optimal_sum_of_costs(*SWAP)
    plain = solve_cbs(*SWAP, heuristic=one_if_conflicts)[1]
    guided = solve_cbs(*SWAP, heuristic=perfect_on_swap)[1]
    assert plain["soc"] == guided["soc"] == optimum
    assert guided["hl_expanded"] <= plain["hl_expanded"]


def test_bypass_stays_optimal():
    used = 0
    for instance, optimum in EASY:
        paths, stats = solve_cbs(*instance, bypass=take_child_with_fewer_conflicts, trace=True)
        check_solution(*instance, paths)
        assert stats["soc"] == optimum
        used += sum(event["event"] == "bypass" for event in stats["trace"])
    assert used > 0


def test_ct_node_reads_constraints_up_to_the_root():
    problem = Problem(["..."], [(0, 0)], [(0, 2)])
    root = CTNode(problem, None, None, [], 0, [])
    child = CTNode(problem, root, ("c1",), [], 0, [])
    assert root.constraints() == [] and child.depth == 1 and child.constraints() == [("c1",)]


# --- trace ---

def test_trace_lists_every_step():
    paths, stats = solve_cbs(*SWAP, trace=True)
    events = stats["trace"]
    generated = [e for e in events if e["event"] == "generate"]
    expanded = [e for e in events if e["event"] == "expand"]
    assert len(generated) == stats["hl_generated"] and len(expanded) == stats["hl_expanded"]
    assert generated[0]["parent"] is None and generated[0]["constraint"] is None
    assert isinstance(expanded[0]["conflict"], Conflict)
    assert events[-1]["event"] == "solution"
    solution = generated[events[-1]["node"]]
    assert solution["paths"] == paths and solution["conflicts"] == []
    assert "trace" not in solve_cbs(*SWAP)[1]


# --- together with the teammates' code, when it is on the branch ---

def test_same_cost_as_ecbs_with_w_1():
    pytest.importorskip("M2.ecbs")  # the M2 folder exists on every branch, its code does not
    import M2 as m2
    for instance, optimum in EASY[:30]:
        assert m2.solve_ecbs(*instance, timeout=30, w=1.0)[1]["soc"] == optimum


def test_solutions_pass_the_m4_checker():
    validator = pytest.importorskip("M4.validator")
    for instance, optimum in EASY[:30]:
        paths, stats = solve_cbs(*instance)
        assert validator.validate(*instance, paths) == []
        assert validator.sum_of_costs(paths) == stats["soc"]
        assert validator.makespan(paths) == stats["makespan"]
