import json
import signal
import subprocess
import sys
import time

import pytest

from M4.run_one import run_job
from .helpers import fake, make_data_dir


@pytest.fixture
def data_dir(tmp_path):
    return make_data_dir(tmp_path)


def job(data_dir, solver, **changes):
    base = {"solver": fake(solver), "args": {}, "map": "lanes", "scen_set": "random",
            "scen_id": 1, "agents": 2, "timeout": 5, "data_dir": str(data_dir)}
    return {**base, **changes}


def test_a_valid_solution_is_solved_with_costs_computed_from_the_paths(data_dir):
    result = run_job(job(data_dir, "straight"))

    assert result["status"] == "solved"
    assert result["detail"] == ""
    assert result["soc"] == 6        # two agents, three steps each
    assert result["makespan"] == 3
    assert result["lb"] == 6
    assert result["soc_over_lb"] == 1.0


def test_costs_do_not_depend_on_what_the_solver_reports(data_dir):
    # This solver reports nothing and pads its paths with waits on the goal.
    result = run_job(job(data_dir, "bare"))

    assert result["status"] == "solved"
    assert result["soc"] == 6
    assert result["makespan"] == 3
    assert result["lb"] is None and result["soc_over_lb"] is None


def test_the_solver_counters_are_kept(data_dir):
    result = run_job(job(data_dir, "straight"))

    assert (result["hl_expanded"], result["hl_generated"]) == (3, 5)
    assert (result["ll_expanded"], result["ll_generated"]) == (40, 70)
    assert result["runtime_s"] == 0.01
    assert result["solver_stats"]["ll_generated"] == 70


def test_time_and_peak_memory_are_measured(data_dir):
    result = run_job(job(data_dir, "straight"))

    assert 0 <= result["wall_s"] < 5
    if sys.platform != "win32":
        assert result["peak_mem_mb"] > 1


def test_the_solver_receives_the_time_limit_and_its_options(data_dir):
    result = run_job(job(data_dir, "straight", timeout=7, args={"w": 1.5}))

    assert result["solver_stats"]["timeout_given"] == 7
    assert result["solver_stats"]["options"] == {"w": 1.5}


def test_the_agent_count_selects_the_first_k_agents(data_dir):
    result = run_job(job(data_dir, "straight", agents=4))

    assert result["soc"] == 3 + 3 + 2 + 1


def test_a_colliding_solution_is_invalid(data_dir):
    result = run_job(job(data_dir, "straight", scen_id=2))   # head-on: straight paths swap cells

    assert result["status"] == "invalid"
    assert "swap" in result["detail"]
    assert result["soc"] is None


def test_a_crash_in_the_solver_is_an_error(data_dir):
    result = run_job(job(data_dir, "crashing"))

    assert result["status"] == "error"
    assert "RuntimeError: boom" in result["detail"]


def test_a_reported_timeout_is_a_timeout_and_keeps_the_lower_bound(data_dir):
    result = run_job(job(data_dir, "gives_up"))

    assert result["status"] == "timeout"
    assert result["lb"] == 3
    assert result["soc"] is None


def test_no_solution_and_no_status_before_the_limit_means_no_solution(data_dir):
    assert run_job(job(data_dir, "finds_nothing"))["status"] == "no_solution"


def test_no_solution_and_no_status_after_the_limit_means_timeout(data_dir):
    assert run_job(job(data_dir, "silent_slow", timeout=0.05))["status"] == "timeout"


def test_a_solution_found_after_the_time_limit_is_a_timeout(data_dir):
    result = run_job(job(data_dir, "slow", timeout=0.05))

    assert result["status"] == "timeout"
    assert "after the time limit" in result["detail"]
    assert result["wall_s"] > 0.05


def test_a_wrong_reported_cost_is_invalid(data_dir):
    result = run_job(job(data_dir, "wrong_cost"))

    assert result["status"] == "invalid"
    assert "7" in result["detail"] and "6" in result["detail"]


def test_a_cost_above_w_times_the_lower_bound_is_invalid(data_dir):
    result = run_job(job(data_dir, "loose_bound", args={"w": 1.0}))   # soc 6, lb 5

    assert result["status"] == "invalid"
    assert "lower bound" in result["detail"]


def test_a_cost_within_w_times_the_lower_bound_is_solved(data_dir):
    result = run_job(job(data_dir, "loose_bound", args={"w": 1.2}))   # 6 <= 1.2 * 5

    assert result["status"] == "solved"
    assert result["soc_over_lb"] == pytest.approx(1.2)


def test_a_lower_bound_above_the_cost_is_invalid(data_dir):
    result = run_job(job(data_dir, "impossible_bound"))   # soc 6, lb 7

    assert result["status"] == "invalid"
    assert "lower bound" in result["detail"]


def test_a_solver_that_returns_something_else_is_an_error(data_dir):
    result = run_job(job(data_dir, "garbage"))

    assert result["status"] == "error"
    assert "(paths, stats)" in result["detail"]


@pytest.mark.parametrize("spec", ["no_such_module_xyz:solve", "M4.tests.fake_solvers:no_such_function",
                                  "no_colon_here"])
def test_a_solver_that_cannot_be_loaded_is_an_error_naming_it(data_dir, spec):
    result = run_job({**job(data_dir, "straight"), "solver": spec})

    assert result["status"] == "error"
    assert spec in result["detail"]
    assert result["wall_s"] is None   # nothing ran


def test_an_instance_that_cannot_be_built_is_an_error(data_dir):
    result = run_job(job(data_dir, "straight", agents=99))

    assert result["status"] == "error"
    assert "99" in result["detail"]


# ---- the command line

def command(data_dir, solver, *extra):
    return [sys.executable, "-m", "M4.run_one", "--solver", fake(solver), "--map", "lanes",
            "--scen-set", "random", "--scen-id", "1", "--agents", "2", "--timeout", "5",
            "--data-dir", str(data_dir), *extra]


def test_the_command_prints_one_json_line_even_if_the_solver_prints(data_dir):
    done = subprocess.run(command(data_dir, "chatty", "--arg", "w=1.5"), capture_output=True, text=True)

    assert done.returncode == 0, done.stderr
    lines = done.stdout.splitlines()
    assert len(lines) == 1
    result = json.loads(lines[0])
    assert result["status"] == "solved"
    assert result["soc"] == 6
    assert result["solver_stats"]["options"] == {"w": 1.5}


@pytest.mark.skipif(not hasattr(signal, "SIGALRM"), reason="needs Unix alarm signals")
def test_kill_after_ends_a_solver_that_ignores_its_time_limit(data_dir):
    began = time.perf_counter()
    done = subprocess.run(command(data_dir, "hangs", "--kill-after", "1"), capture_output=True, text=True)

    assert done.returncode == -signal.SIGALRM
    assert time.perf_counter() - began < 10
