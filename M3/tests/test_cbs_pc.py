import pytest

from M1 import solve_cbs
from M1.tests.helpers import (check_solution, optimal_sum_of_costs, random_instances,
                              sum_of_costs)
from M3 import solve_cbs_pc

from .helpers import FOUR_AGENTS, crossing


@pytest.mark.parametrize("seed, height, width, agents, obstacles, how_many", [
    (1, 3, 3, 3, 0.1, 25), (2, 4, 4, 2, 0.2, 40), (3, 2, 5, 3, 0.0, 25), (4, 3, 4, 3, 0.15, 6)])
def test_cost_is_the_optimum_found_by_exhaustive_search(seed, height, width, agents, obstacles,
                                                        how_many):
    solved = 0
    for grid, starts, goals in random_instances(seed, how_many, height, width, agents, obstacles):
        optimum = optimal_sum_of_costs(grid, starts, goals)
        if optimum is None:
            continue
        paths, stats = solve_cbs_pc(grid, starts, goals, timeout=2)
        if stats["status"] == "timeout":
            continue
        check_solution(grid, starts, goals, paths)
        assert sum_of_costs(paths) == stats["soc"] == optimum
        solved += 1
    assert solved >= 0.8 * how_many


@pytest.mark.parametrize("seed, size, agents, obstacles", [(5, 6, 5, 0.15), (6, 8, 8, 0.1)])
def test_same_cost_as_plain_cbs_with_fewer_nodes(seed, size, agents, obstacles):
    both, plain_nodes, pc_nodes = 0, 0, 0
    for grid, starts, goals in random_instances(seed, 40, size, size, agents, obstacles):
        plain = solve_cbs(grid, starts, goals, timeout=0.5)[1]
        paths, pc = solve_cbs_pc(grid, starts, goals, timeout=0.5)
        if plain["status"] != "solved" or pc["status"] != "solved":
            continue
        check_solution(grid, starts, goals, paths)
        assert pc["soc"] == plain["soc"]
        both += 1
        plain_nodes += plain["hl_expanded"]
        pc_nodes += pc["hl_expanded"]
    assert both >= 20 and pc_nodes < plain_nodes


# CT nodes opened, the solution included (hl_expanded does not count it).
@pytest.mark.parametrize("k, plain_nodes, pc_nodes", [(1, 2, 2), (2, 7, 6), (3, 45, 32), (4, 622, 344)])
def test_crossing_agents_example_of_the_report(k, plain_nodes, pc_nodes):
    plain, pc = solve_cbs(*crossing(k))[1], solve_cbs_pc(*crossing(k))[1]
    assert plain["soc"] == pc["soc"] == 4 * k + 1
    assert (plain["hl_expanded"] + 1, pc["hl_expanded"] + 1) == (plain_nodes, pc_nodes)


def test_four_agents_example_needs_fewer_nodes():
    plain, pc = solve_cbs(*FOUR_AGENTS)[1], solve_cbs_pc(*FOUR_AGENTS)[1]
    assert plain["soc"] == pc["soc"] == 19
    assert pc["hl_expanded"] < plain["hl_expanded"]


def test_stats():
    _, stats = solve_cbs_pc(*FOUR_AGENTS)
    assert stats["algorithm"] == "CBS+PC"
    split = stats["pc_cardinal"] + stats["pc_semi_cardinal"] + stats["pc_non_cardinal"]
    assert split == stats["hl_expanded"]
    # At most one MDD per agent at the root and one more for every other node.
    assert 0 < stats["pc_mdds_built"] <= 4 + stats["hl_generated"] - 1
    assert 0 < stats["pc_mdd_s"] <= stats["pc_s"] <= stats["runtime_s"]


def test_no_conflict_and_no_solution():
    _, stats = solve_cbs_pc(["..."] * 2, [(0, 0), (1, 0)], [(0, 2), (1, 2)])
    assert stats["status"] == "solved" and stats["pc_mdds_built"] == 0
    paths, stats = solve_cbs_pc([".@."], [(0, 0)], [(0, 2)])
    assert paths is None and stats["status"] == "no_solution"
