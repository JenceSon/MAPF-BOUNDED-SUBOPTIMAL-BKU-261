import pytest

from M1.cbs import CTNode, Problem, solve
from M1.conflicts import Conflict, find_conflicts, path_cost, split
from M1.low_level import space_time_astar
from M1.tests.helpers import random_instances
from M3.conflict_selection import (CARDINAL, NON_CARDINAL, SEMI_CARDINAL, PrioritizedConflicts,
                                   classify)
from M3.mdd import build_mdd

from .helpers import FOUR_AGENTS, cell, path

OPEN = ["...."] * 3


def root(rows, paths):
    """A CT node without constraints that holds the given paths."""
    paths = [path(names) for names in paths]
    problem = Problem(rows, [p[0] for p in paths], [p[-1] for p in paths])
    return CTNode(problem, None, None, paths, sum(map(path_cost, paths)), find_conflicts(paths))


def kinds(node):
    problem = node.problem
    mdds = [build_mdd(problem.grid, p[0], p[-1], path_cost(p)) for p in node.paths]
    return [classify(c, mdds[c.a1], mdds[c.a2]) for c in node.conflicts]


# The six examples of the report: figures "Ba loai vertex conflict" and "Ba loai edge conflict".
@pytest.mark.parametrize("rows, paths, conflict, kind", [
    (["@.@", "...", "@.@"], ["a2 b2 c2", "b1 b2 b3"], Conflict(0, 1, cell("b2"), 1), CARDINAL),
    (OPEN, ["a2 b2 c2 d2", "b1 b2 b3 c3"], Conflict(0, 1, cell("b2"), 1), SEMI_CARDINAL),
    (OPEN, ["d2 c2 b2 b1", "c1 c2 c3 b3 a3"], Conflict(0, 1, cell("c2"), 1), NON_CARDINAL),
    (OPEN, ["a1 b1 c1 d1", "d1 c1 b1 a1"], Conflict(0, 1, (cell("b1"), cell("c1")), 1), CARDINAL),
    (OPEN, ["a1 b1 c1 d1", "d1 c1 b1 a1 a2"], Conflict(0, 1, (cell("b1"), cell("c1")), 1),
     SEMI_CARDINAL),
    (OPEN, ["a1 b1 c1 d1 d2", "d1 c1 b1 a1 a2"], Conflict(0, 1, (cell("b1"), cell("c1")), 1),
     NON_CARDINAL),
])
def test_examples_of_the_three_kinds(rows, paths, conflict, kind):
    node = root(rows, paths)
    assert node.conflicts == [conflict] and kinds(node) == [kind]


def test_agent_parked_on_its_goal_is_forced():
    # Agent 0 stops on b2 at t=1. Agent 1 walks through b2 at t=2, where it also
    # had other choices, so only agent 0 is forced.
    node = root(OPEN, ["a2 b2", "a1 b1 b2 b3 c3"])
    assert node.conflicts == [Conflict(0, 1, cell("b2"), 2)] and kinds(node) == [SEMI_CARDINAL]


def test_picks_the_first_cardinal_conflict():
    # The table of the 4-agent example in the report.
    node = root(FOUR_AGENTS[0], ["e2 e3 d3 c3 b3 b4", "e4 d4 d3 c3 b3 b4 b5",
                                 "e5 e4 d4 d3 d2 d1", "d3 e3 e2"])
    a_b = [Conflict(0, 1, cell(name), t) for name, t in (("d3", 2), ("c3", 3), ("b3", 4), ("b4", 5))]
    assert node.conflicts == [Conflict(0, 3, cell("e3"), 1), *a_b]
    assert kinds(node) == [NON_CARDINAL, SEMI_CARDINAL, CARDINAL, CARDINAL, CARDINAL]
    choose = PrioritizedConflicts()
    assert choose(node) == a_b[1]
    assert choose.chosen == [0, 0, 1]


def test_without_a_cardinal_conflict_the_first_of_the_best_kind_wins():
    semi = root(OPEN, ["a2 b2 c2 d2", "b1 b2 b3 c3"])
    non = root(OPEN, ["d2 c2 b2 b1", "c1 c2 c3 b3 a3"])
    for node, kind in ((semi, SEMI_CARDINAL), (non, NON_CARDINAL)):
        choose = PrioritizedConflicts()
        assert choose(node) == node.conflicts[0] and choose.chosen[kind] == 1


def test_kind_is_the_number_of_children_that_cost_more():
    """The kind read from the MDDs against planning again with A*, for every
    conflict of every node that CBS expands."""
    seen = [0, 0, 0]

    def checked(node):
        problem, best = node.problem, []
        for conflict in node.conflicts:
            constraints = [node.constraints_for(a) for a in (conflict.a1, conflict.a2)]
            mdds = [build_mdd(problem.grid, problem.starts[a], problem.goals[a],
                              path_cost(node.paths[a]), cs)
                    for a, cs in zip((conflict.a1, conflict.a2), constraints)]
            kind = classify(conflict, *mdds)
            dearer = 0
            for new, old in zip(split(conflict), constraints):
                a = new.agent
                p = space_time_astar(problem.grid, problem.starts[a], problem.goals[a],
                                     old + [new]).path
                dearer += p is None or path_cost(p) > path_cost(node.paths[a])
            assert kind == dearer
            seen[kind] += 1
            best.append(kind)
        chosen = choose(node)
        assert chosen == node.conflicts[best.index(max(best))]
        return chosen

    for grid, starts, goals in random_instances(11, 60, 5, 5, 5, 0.15):
        choose = PrioritizedConflicts()
        solve(grid, starts, goals, timeout=0.3, choose_conflict=checked)
    assert min(seen) > 100
