import subprocess
import sys

from M4.validator import makespan, path_cost, sum_of_costs, validate

GRID = ["....",
        ".@..",
        "...."]


def kinds(faults):
    return [fault.kind for fault in faults]


# ---- solutions that are fine

def test_a_collision_free_solution_has_no_faults():
    paths = [[(0, 0), (0, 1), (0, 2), (0, 3)],   # agent 0 along the top row
             [(2, 3), (2, 2), (2, 1), (2, 0)]]   # agent 1 along the bottom row, the other way

    assert validate(GRID, [(0, 0), (2, 3)], [(0, 3), (2, 0)], paths) == []


def test_an_agent_may_wait():
    paths = [[(0, 0), (0, 0), (0, 1), (0, 1), (0, 2)]]

    assert validate(GRID, [(0, 0)], [(0, 2)], paths) == []


def test_an_agent_may_enter_a_cell_another_agent_just_left():
    paths = [[(0, 0), (0, 1), (0, 2)],
             [(0, 1), (0, 2), (0, 3)]]

    assert validate(GRID, [(0, 0), (0, 1)], [(0, 2), (0, 3)], paths) == []


def test_cells_given_as_lists_are_accepted():
    paths = [[[0, 0], [0, 1]]]

    assert validate(GRID, [(0, 0)], [(0, 1)], paths) == []


# ---- faults of one path

def test_wrong_number_of_paths_is_a_fault():
    assert kinds(validate(GRID, [(0, 0), (2, 3)], [(0, 1), (2, 2)], [[(0, 0), (0, 1)]])) == ["count"]


def test_an_empty_path_is_a_fault():
    faults = validate(GRID, [(0, 0), (2, 3)], [(0, 1), (2, 2)], [[(0, 0), (0, 1)], []])

    assert kinds(faults) == ["empty"]
    assert faults[0].agents == (1,)


def test_a_path_that_does_not_begin_at_the_start_is_a_fault():
    faults = validate(GRID, [(0, 0)], [(0, 2)], [[(0, 1), (0, 2)]])

    assert kinds(faults) == ["start"]
    assert faults[0].agents == (0,)


def test_a_path_that_does_not_end_at_the_goal_is_a_fault():
    faults = validate(GRID, [(0, 0)], [(0, 2)], [[(0, 0), (0, 1)]])

    assert kinds(faults) == ["goal"]


def test_stepping_onto_an_obstacle_is_a_fault():
    faults = validate(GRID, [(0, 1)], [(2, 1)], [[(0, 1), (1, 1), (2, 1)]])

    assert kinds(faults) == ["cell"]
    assert faults[0].t == 1


def test_stepping_off_the_map_is_a_fault():
    # Row -1 must not be read as "the last row".
    faults = validate(GRID, [(0, 0)], [(0, 0)], [[(0, 0), (-1, 0), (0, 0)]])

    assert kinds(faults) == ["cell"]
    assert faults[0].t == 1


def test_stepping_past_the_right_edge_is_a_fault():
    faults = validate(GRID, [(0, 3)], [(0, 3)], [[(0, 3), (0, 4), (0, 3)]])

    assert kinds(faults) == ["cell"]


def test_jumping_two_cells_is_a_fault():
    faults = validate(GRID, [(0, 0)], [(0, 2)], [[(0, 0), (0, 2)]])

    assert kinds(faults) == ["move"]
    assert faults[0].t == 0


def test_a_diagonal_move_is_a_fault():
    faults = validate(GRID, [(2, 2)], [(1, 3)], [[(2, 2), (1, 3)]])

    assert kinds(faults) == ["move"]


# ---- collisions between agents

def test_two_agents_in_one_cell_at_the_same_time_is_a_fault():
    paths = [[(0, 2), (1, 2), (2, 2)],   # agent 0 goes down column 2
             [(1, 3), (1, 2)]]           # agent 1 steps into (1, 2) at t=1, as agent 0 passes

    faults = validate(GRID, [(0, 2), (1, 3)], [(2, 2), (1, 2)], paths)

    assert kinds(faults) == ["vertex"]
    assert faults[0].agents == (0, 1)
    assert faults[0].t == 1


def test_two_agents_swapping_cells_is_a_fault():
    paths = [[(0, 0), (0, 1)],
             [(0, 1), (0, 0)]]

    faults = validate(GRID, [(0, 0), (0, 1)], [(0, 1), (0, 0)], paths)

    assert kinds(faults) == ["swap"]
    assert faults[0].agents == (0, 1)
    assert faults[0].t == 0   # the move between t=0 and t=1


def test_walking_through_an_agent_that_never_left_its_goal_is_a_fault():
    paths = [[(0, 1)],                    # agent 0 starts on its goal and stays
             [(0, 0), (0, 1), (0, 2)]]    # agent 1 walks through it

    faults = validate(GRID, [(0, 1), (0, 0)], [(0, 1), (0, 2)], paths)

    assert kinds(faults) == ["vertex"]
    assert faults[0].t == 1


def test_an_agent_stays_on_its_goal_after_its_path_ends():
    paths = [[(0, 0), (0, 1)],                             # agent 0 arrives at t=1 and stays
             [(0, 3), (0, 3), (0, 2), (0, 1), (0, 0)]]     # agent 1 walks through (0, 1) at t=3

    faults = validate(GRID, [(0, 0), (0, 3)], [(0, 1), (0, 0)], paths)

    assert kinds(faults) == ["vertex"]
    assert faults[0].agents == (0, 1)
    assert faults[0].t == 3


def test_every_fault_is_reported_not_only_the_first():
    paths = [[(0, 1), (0, 2)],            # wrong start for agent 0 ...
             [(0, 3), (0, 2)]]            # ... and both agents end on (0, 2)

    faults = validate(GRID, [(0, 0), (0, 3)], [(0, 2), (0, 2)], paths)

    assert kinds(faults) == ["start", "vertex"]


# ---- costs, computed without trusting the solver

def test_path_cost_is_the_time_the_agent_reaches_its_goal():
    assert path_cost([(0, 0), (0, 1), (0, 2)]) == 2


def test_path_cost_does_not_count_waiting_on_the_goal_at_the_end():
    assert path_cost([(0, 0), (0, 1), (0, 1), (0, 1)]) == 1


def test_path_cost_counts_until_the_agent_reaches_its_goal_for_the_last_time():
    # Starts on its goal, steps aside to let someone pass, comes back.
    assert path_cost([(0, 1), (0, 0), (0, 1)]) == 2


def test_path_cost_is_zero_for_an_agent_that_never_moves():
    assert path_cost([(0, 1)]) == 0
    assert path_cost([(0, 1), (0, 1)]) == 0


def test_sum_of_costs_and_makespan():
    paths = [[(0, 0), (0, 1), (0, 2), (0, 3)],   # cost 3
             [(2, 3), (2, 2), (2, 2)],           # cost 1: the last wait is on the goal
             [(2, 0)]]                           # cost 0

    assert sum_of_costs(paths) == 4
    assert makespan(paths) == 3


# ---- independence from the solvers

def test_the_checker_loads_no_solver_code():
    # It must stay a separate implementation, so a bug in a solver's own
    # conflict detection cannot hide here.
    code = ("import sys, M4.validator; "
            "print([m for m in sys.modules if m.split('.')[0] in ('M1', 'M2', 'M3')])")
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)

    assert result.stdout.strip() == "[]", result.stderr
