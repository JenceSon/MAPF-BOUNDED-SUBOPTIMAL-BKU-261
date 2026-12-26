import csv
import json
import os
import platform
import signal
import subprocess
import sys
import time

import pytest

from M4.run_batch import ConfigError, run_batch, uncommitted_changes
from .helpers import fake, make_data_dir


@pytest.fixture
def data_dir(tmp_path):
    return make_data_dir(tmp_path)


def setting(solver, **args):
    return {"name": solver, "solver": fake(solver), "args": args}


def config(*settings, **changes):
    base = {"name": "test", "timeout": 5, "grace": 1, "workers": 1, "scen_set": "random",
            "scen_ids": [1], "maps": {"lanes": [1, 2]}, "settings": list(settings)}
    return {**base, **changes}


def run(cfg, tmp_path, data_dir, out="out", **options):
    run_batch(cfg, tmp_path / out, data_dir=data_dir, echo=lambda line: None, **options)
    return rows(tmp_path / out)


def rows(out_dir):
    with open(out_dir / "runs.csv", newline="") as file:
        return list(csv.DictReader(file))


def calls(log):
    """Agent counts of the runs that really happened, in order."""
    return [int(line.split()[1]) for line in log.read_text().splitlines()] if log.exists() else []


def by_agents(table):
    return {int(row["agents"]): row for row in table}


# ---- one row per job

def test_every_job_gets_one_row(tmp_path, data_dir):
    table = run(config(setting("straight"), scen_ids=[1, 3]), tmp_path, data_dir)

    assert sorted((row["scen_id"], row["agents"]) for row in table) == [
        ("1", "1"), ("1", "2"), ("3", "1"), ("3", "2")]
    assert {row["status"] for row in table} == {"solved"}
    assert {row["success"] for row in table} == {"1"}


def test_a_row_says_what_was_run_and_what_came_out(tmp_path, data_dir):
    table = run(config(setting("straight", w=1.5)), tmp_path, data_dir)

    row = by_agents(table)[2]
    assert (row["experiment"], row["setting"], row["solver"]) == ("test", "straight", fake("straight"))
    assert (row["map"], row["scen_set"], row["scen_id"]) == ("lanes", "random", "1")
    assert (row["w"], json.loads(row["args"])) == ("1.5", {"w": 1.5})
    assert (row["soc"], row["makespan"], row["lb"]) == ("6", "3", "6")
    assert (row["hl_expanded"], row["ll_generated"]) == ("3", "70")
    assert (float(row["timeout"]), row["workers"]) == (5.0, "1")
    assert float(row["wall_s"]) >= 0
    assert json.loads(row["solver_stats"])["options"] == {"w": 1.5}   # the solver got its option


def test_each_run_is_a_fresh_process_with_a_fixed_hash_seed(tmp_path, data_dir):
    table = run(config(setting("straight"), scen_ids=[1, 3]), tmp_path, data_dir)

    stats = [json.loads(row["solver_stats"]) for row in table]
    pids = [s["pid"] for s in stats]
    assert len(set(pids)) == 4 and os.getpid() not in pids
    assert {s["hash_seed"] for s in stats} == {"0"}


# ---- time limit

def test_a_solver_that_ignores_the_time_limit_is_killed_and_the_batch_goes_on(tmp_path, data_dir):
    began = time.perf_counter()
    table = run(config(setting("hangs"), setting("straight"), timeout=0.3, grace=0.3,
                       maps={"lanes": [1]}), tmp_path, data_dir)

    by_setting = {row["setting"]: row for row in table}
    assert by_setting["hangs"]["status"] == "timeout"
    assert "killed" in by_setting["hangs"]["detail"]
    assert by_setting["hangs"]["success"] == "0"
    assert by_setting["straight"]["status"] == "solved"
    assert time.perf_counter() - began < 20


# ---- skip rule

def test_after_a_failure_larger_agent_counts_are_skipped_not_run(tmp_path, data_dir):
    log = tmp_path / "calls.log"
    table = run(config(setting("fails_above_two_agents", log=str(log)), maps={"lanes": [1, 2, 3, 4]}),
                tmp_path, data_dir)

    statuses = {agents: row["status"] for agents, row in by_agents(table).items()}
    assert statuses == {1: "solved", 2: "solved", 3: "timeout", 4: "skipped"}
    assert by_agents(table)[4]["success"] == "0"
    assert "3 agents" in by_agents(table)[4]["detail"]
    assert calls(log) == [1, 2, 3]   # the 4-agent run never started


def test_a_failure_only_stops_its_own_scenario_and_setting(tmp_path, data_dir):
    table = run(config(setting("fails_above_two_agents"), setting("straight"),
                       scen_ids=[1, 3], maps={"lanes": [2, 3, 4]}), tmp_path, data_dir)

    found = {(row["setting"], row["scen_id"], row["agents"]): row["status"] for row in table}
    for scen_id in ("1", "3"):
        assert found[("fails_above_two_agents", scen_id, "2")] == "solved"
        assert found[("fails_above_two_agents", scen_id, "3")] == "timeout"
        assert found[("fails_above_two_agents", scen_id, "4")] == "skipped"
        assert found[("straight", scen_id, "4")] == "solved"
    assert len(table) == 12


# ---- stopping and starting again

def test_starting_again_runs_nothing_twice(tmp_path, data_dir):
    log = tmp_path / "calls.log"
    cfg = config(setting("straight", log=str(log)))
    first = run(cfg, tmp_path, data_dir)

    second = run(cfg, tmp_path, data_dir)

    assert calls(log) == [1, 2]
    assert second == first


def test_starting_again_runs_only_what_is_missing(tmp_path, data_dir):
    log = tmp_path / "calls.log"
    run(config(setting("straight", log=str(log)), maps={"lanes": [1, 2]}), tmp_path, data_dir)

    table = run(config(setting("straight", log=str(log)), maps={"lanes": [1, 2, 3, 4]}), tmp_path, data_dir)

    assert calls(log) == [1, 2, 3, 4]
    assert sorted(by_agents(table)) == [1, 2, 3, 4]


def test_starting_again_still_skips_after_a_recorded_failure(tmp_path, data_dir):
    log = tmp_path / "calls.log"
    solver = setting("fails_above_two_agents", log=str(log))
    run(config(solver, maps={"lanes": [1, 2, 3]}), tmp_path, data_dir)

    table = run(config(solver, maps={"lanes": [1, 2, 3, 4]}), tmp_path, data_dir)

    assert by_agents(table)[4]["status"] == "skipped"
    assert calls(log) == [1, 2, 3]


def test_a_row_cut_off_by_a_crash_is_dropped_and_run_again(tmp_path, data_dir):
    log = tmp_path / "calls.log"
    cfg = config(setting("straight", log=str(log)))
    run(cfg, tmp_path, data_dir)
    results = tmp_path / "out" / "runs.csv"
    results.write_bytes(results.read_bytes()[:-25])   # as if the batch died while writing the last row

    table = run(cfg, tmp_path, data_dir)

    assert sorted(by_agents(table)) == [1, 2]
    assert {row["status"] for row in table} == {"solved"}
    assert calls(log) == [1, 2, 2]   # only the cut-off run was repeated


def test_results_made_with_another_time_limit_are_not_mixed_in(tmp_path, data_dir):
    run(config(setting("straight"), timeout=5), tmp_path, data_dir)

    with pytest.raises(ConfigError, match="time limit"):
        run(config(setting("straight"), timeout=9), tmp_path, data_dir)


def test_results_made_by_another_solver_under_the_same_name_are_not_reused(tmp_path, data_dir):
    run(config({"name": "S", "solver": fake("straight"), "args": {}}), tmp_path, data_dir)

    with pytest.raises(ConfigError, match="S"):
        run(config({"name": "S", "solver": fake("bare"), "args": {}}), tmp_path, data_dir)


def test_results_made_with_other_options_under_the_same_name_are_not_reused(tmp_path, data_dir):
    run(config({"name": "S", "solver": fake("straight"), "args": {"w": 1.2}}), tmp_path, data_dir)

    with pytest.raises(ConfigError, match="S"):
        run(config({"name": "S", "solver": fake("straight"), "args": {"w": 2.0}}), tmp_path, data_dir)


def test_results_of_another_scenario_set_are_not_mixed_in(tmp_path, data_dir):
    run(config(setting("straight"), scen_set="random"), tmp_path, data_dir)

    with pytest.raises(ConfigError, match="even"):
        run(config(setting("straight"), scen_set="even"), tmp_path, data_dir)


def test_a_setting_that_left_the_config_keeps_its_rows(tmp_path, data_dir):
    run(config(setting("straight"), setting("bare")), tmp_path, data_dir)

    table = run(config(setting("bare")), tmp_path, data_dir)

    assert sorted({row["setting"] for row in table}) == ["bare", "straight"]


# ---- runs that failed for a reason that is not the solver's

def test_a_run_whose_process_dies_without_a_result_is_an_error(tmp_path, data_dir):
    table = run(config(setting("dies"), maps={"lanes": [1]}), tmp_path, data_dir)

    assert table[0]["status"] == "error"
    assert "exit code 3" in table[0]["detail"]


def test_retry_errors_runs_the_errors_and_what_was_skipped_after_them_again(tmp_path, data_dir):
    cfg = config(setting("dies_once", marker=str(tmp_path / "marker")), maps={"lanes": [1, 2, 3]})
    first = run(cfg, tmp_path, data_dir)
    assert [by_agents(first)[n]["status"] for n in (1, 2, 3)] == ["error", "skipped", "skipped"]
    assert run(cfg, tmp_path, data_dir) == first   # a plain restart leaves them as they are

    table = run(cfg, tmp_path, data_dir, retry_errors=True)

    assert [by_agents(table)[n]["status"] for n in (1, 2, 3)] == ["solved", "solved", "solved"]
    assert len(table) == 3   # the old rows are gone, not doubled


def test_retry_errors_leaves_timeouts_and_their_skipped_runs_alone(tmp_path, data_dir):
    log = tmp_path / "calls.log"
    cfg = config(setting("fails_above_two_agents", log=str(log)), setting("dies"), maps={"lanes": [2, 3, 4]})
    run(cfg, tmp_path, data_dir)
    assert calls(log) == [2, 3]

    table = run(cfg, tmp_path, data_dir, retry_errors=True)

    found = {(row["setting"], row["agents"]): row["status"] for row in table}
    assert found[("fails_above_two_agents", "3")] == "timeout"
    assert found[("fails_above_two_agents", "4")] == "skipped"
    assert calls(log) == [2, 3]            # the timeout was not run again
    assert found[("dies", "2")] == "error"  # this one was, and died again
    assert len(table) == 6


# ---- several at once

def test_one_and_four_at_a_time_give_the_same_rows(tmp_path, data_dir):
    cfg = config(setting("fails_above_two_agents"), setting("straight"),
                 scen_ids=[1, 3], maps={"lanes": [1, 2, 3, 4]})

    def outcome(table):
        return sorted((r["setting"], r["scen_id"], int(r["agents"]), r["status"], r["soc"]) for r in table)

    one = run(cfg, tmp_path, data_dir, out="one", workers=1)
    four = run(cfg, tmp_path, data_dir, out="four", workers=4)

    assert outcome(four) == outcome(one)
    assert len(one) == 16
    assert {row["workers"] for row in four} == {"4"}


# ---- mistakes in the config are found before anything runs

def test_a_solver_that_cannot_be_loaded_stops_the_batch_before_it_starts(tmp_path, data_dir):
    cfg = config(setting("straight"), {"name": "ghost", "solver": "no_such_module_xyz:solve", "args": {}})

    with pytest.raises(ConfigError, match="no_such_module_xyz:solve"):
        run(cfg, tmp_path, data_dir)
    assert not (tmp_path / "out" / "runs.csv").exists()


def test_an_agent_count_the_scenario_cannot_give_stops_the_batch_before_it_starts(tmp_path, data_dir):
    log = tmp_path / "calls.log"

    with pytest.raises(ConfigError, match="99"):
        run(config(setting("straight", log=str(log)), maps={"lanes": [1, 99]}), tmp_path, data_dir)
    assert calls(log) == []


def test_two_settings_with_the_same_name_are_refused(tmp_path, data_dir):
    with pytest.raises(ConfigError, match="straight"):
        run(config(setting("straight"), setting("straight", w=2)), tmp_path, data_dir)


@pytest.mark.parametrize("name", [" padded", "padded ", "two  spaces", "a\ttab"])
def test_a_setting_name_with_stray_whitespace_is_refused(tmp_path, data_dir, name):
    log = tmp_path / "calls.log"

    with pytest.raises(ConfigError, match="name"):
        run(config({"name": name, "solver": fake("straight"), "args": {"log": str(log)}}), tmp_path, data_dir)
    assert calls(log) == []


def test_a_scenario_number_listed_twice_is_refused(tmp_path, data_dir):
    with pytest.raises(ConfigError, match="scen_ids"):
        run(config(setting("straight"), scen_ids=[1, 3, 1]), tmp_path, data_dir)


# ---- the machine is recorded

def test_the_machine_and_versions_are_recorded_for_every_session(tmp_path, data_dir):
    cfg = config(setting("straight"))
    run(cfg, tmp_path, data_dir, workers=2)
    run(cfg, tmp_path, data_dir, workers=2)

    sessions = json.loads((tmp_path / "out" / "environment.json").read_text())
    assert len(sessions) == 2
    assert sessions[0]["python"] == platform.python_version()
    assert sessions[0]["cpu_count"] == os.cpu_count()
    assert (sessions[0]["workers"], sessions[0]["timeout"]) == (2, 5)
    assert "pandas" in sessions[0]["libraries"]


def test_files_git_does_not_track_do_not_count_as_uncommitted_changes(tmp_path):
    def git(*arguments):
        subprocess.run(["git", "-c", "user.name=test", "-c", "user.email=test@example.com", *arguments],
                       cwd=tmp_path, check=True, capture_output=True)

    git("init")
    (tmp_path / "code.py").write_text("x = 1\n")
    git("add", "code.py")
    git("commit", "-m", "first")
    (tmp_path / "runs.csv").write_text("results, not code\n")   # like a results folder

    assert uncommitted_changes(tmp_path) is False
    (tmp_path / "code.py").write_text("x = 2\n")
    assert uncommitted_changes(tmp_path) is True


def test_outside_a_git_repo_uncommitted_changes_are_unknown(tmp_path):
    assert uncommitted_changes(tmp_path) is None


# ---- the command line

def write_config(tmp_path, cfg):
    path = tmp_path / "config.json"
    path.write_text(json.dumps(cfg))
    return path


def test_the_command_runs_a_config_file(tmp_path, data_dir):
    path = write_config(tmp_path, config(setting("straight")))

    done = subprocess.run([sys.executable, "-m", "M4.run_batch", str(path), "--out", str(tmp_path / "out"),
                           "--data-dir", str(data_dir)], capture_output=True, text=True)

    assert done.returncode == 0, done.stderr
    assert [row["status"] for row in rows(tmp_path / "out")] == ["solved", "solved"]
    assert "2 solved" in done.stdout


def test_progress_is_written_at_once_when_output_goes_to_a_file(tmp_path, data_dir):
    log = tmp_path / "calls.log"
    path = write_config(tmp_path, config(setting("hangs", log=str(log)), timeout=60))
    with open(tmp_path / "progress.txt", "w") as progress:
        batch = subprocess.Popen([sys.executable, "-m", "M4.run_batch", str(path), "--out", str(tmp_path / "out"),
                                  "--data-dir", str(data_dir)], stdout=progress, stderr=subprocess.PIPE)
        try:
            deadline = time.perf_counter() + 20
            while not log.exists() and time.perf_counter() < deadline:
                time.sleep(0.05)   # wait until the first run is going
            assert log.exists()

            # The batch is still busy, yet what it has printed so far can be read.
            assert "2 runs to do" in (tmp_path / "progress.txt").read_text()
        finally:
            batch.send_signal(signal.SIGTERM)
            batch.communicate(timeout=20)


def test_the_command_can_retry_errors(tmp_path, data_dir):
    path = write_config(tmp_path, config(setting("dies_once", marker=str(tmp_path / "marker")),
                                         maps={"lanes": [1, 2]}))
    command = [sys.executable, "-m", "M4.run_batch", str(path), "--out", str(tmp_path / "out"),
               "--data-dir", str(data_dir)]
    subprocess.run(command, capture_output=True, text=True)

    done = subprocess.run([*command, "--retry-errors"], capture_output=True, text=True)

    assert done.returncode == 0, done.stderr
    assert [row["status"] for row in rows(tmp_path / "out")] == ["solved", "solved"]


@pytest.mark.skipif(sys.platform == "win32", reason="sends a Unix interrupt signal")
def test_an_interrupt_stops_the_runs_and_records_nothing_for_them(tmp_path, data_dir):
    log = tmp_path / "calls.log"
    path = write_config(tmp_path, config(setting("hangs", log=str(log)), timeout=60))
    batch = subprocess.Popen([sys.executable, "-m", "M4.run_batch", str(path), "--out", str(tmp_path / "out"),
                              "--data-dir", str(data_dir)], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             start_new_session=True)   # its own process group, apart from this test run
    deadline = time.perf_counter() + 20
    while not log.exists() and time.perf_counter() < deadline:
        time.sleep(0.05)   # wait until the solver is really running
    assert log.exists()

    os.killpg(batch.pid, signal.SIGINT)   # what Ctrl-C in a terminal does: the whole group gets it
    batch.communicate(timeout=20)

    assert batch.returncode == 130
    assert rows(tmp_path / "out") == []   # the cut-short run was not written as a failure
    solver_pid = int(log.read_text().split()[0])
    time.sleep(0.2)
    with pytest.raises(ProcessLookupError):
        os.kill(solver_pid, 0)   # the solver process is gone
