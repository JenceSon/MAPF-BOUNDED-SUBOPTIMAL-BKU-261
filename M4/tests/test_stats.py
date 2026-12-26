import csv
import subprocess
import sys

import pandas as pd
import pytest

from M4.run_batch import COLUMNS
from M4.stats import compare_runtimes, compared_instances, cross_check, load_runs, summarise


def run_row(setting, scen_id, status="solved", wall_s=1.0, soc="", lb="", hl_expanded="",
            agents=10, map_name="m", timeout=60, scen_set="random"):
    """One line of runs.csv, with every column the runner writes."""
    solved = status == "solved"
    row = dict.fromkeys(COLUMNS, "")
    row.update(experiment="test", setting=setting, solver="x:solve", args="{}", map=map_name,
               scen_set=scen_set, scen_id=scen_id, agents=agents, status=status, success=int(solved),
               wall_s="" if status == "skipped" else wall_s, timeout=timeout, workers=1,
               soc=soc if solved else "", lb=lb, hl_expanded=hl_expanded if solved else "",
               soc_over_lb=soc / lb if solved and soc != "" and lb != "" else "")
    return row


def runs_file(tmp_path, rows):
    path = tmp_path / "runs.csv"
    with open(path, "w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return path


def summary_of(tmp_path, rows):
    return summarise(load_runs(runs_file(tmp_path, rows)))


def line(table, **where):
    for column, value in where.items():
        table = table[table[column] == value]
    assert len(table) == 1, table
    return table.iloc[0]


# ---- the summary table

def test_success_rate_counts_every_unsolved_run_as_a_failure(tmp_path):
    table = summary_of(tmp_path, [run_row("A", 1), run_row("A", 2), run_row("A", 3, "timeout", 60.0),
                                  run_row("A", 4, "skipped"), run_row("A", 5, "invalid", 2.0)])

    row = line(table, setting="A")
    assert (row["runs"], row["solved"]) == (5, 2)
    assert row["success_rate"] == 0.4


def test_time_of_a_failed_run_is_the_time_limit(tmp_path):
    # Solved in 1, 2 and 3 s; one run killed 70 s in. Times used: 1, 2, 3, 60.
    table = summary_of(tmp_path, [run_row("A", 1, wall_s=1.0), run_row("A", 2, wall_s=2.0),
                                  run_row("A", 3, wall_s=3.0), run_row("A", 4, "timeout", 70.0)])

    row = line(table, setting="A")
    assert row["time_median"] == 2.5
    assert row["time_q1"] == 1.75
    assert row["time_q3"] == 17.25


def test_there_is_one_line_per_map_setting_and_agent_count(tmp_path):
    table = summary_of(tmp_path, [run_row("B", 1, agents=20), run_row("A", 1, agents=20),
                                  run_row("A", 1, agents=10), run_row("A", 1, map_name="k")])

    assert list(zip(table["map"], table["setting"], table["agents"])) == [
        ("k", "A", 10), ("m", "A", 10), ("m", "A", 20), ("m", "B", 20)]


def test_costs_are_averaged_over_the_instances_every_setting_solved(tmp_path):
    # A solves scenarios 1, 2 and 3; B solves 1 and 2 only. Costs are compared on 1 and 2.
    table = summary_of(tmp_path, [
        run_row("A", 1, soc=10, lb=10, hl_expanded=1), run_row("A", 2, soc=20, lb=20, hl_expanded=3),
        run_row("A", 3, soc=30, lb=30, hl_expanded=50),
        run_row("B", 1, soc=12, lb=10, hl_expanded=5), run_row("B", 2, soc=22, lb=20, hl_expanded=7),
        run_row("B", 3, "timeout", 60.0, lb=28)])

    a, b = line(table, setting="A"), line(table, setting="B")
    assert (a["common_instances"], b["common_instances"]) == (2, 2)
    assert (a["soc_mean"], b["soc_mean"]) == (15, 17)
    assert a["soc_over_lb_mean"] == 1.0
    assert b["soc_over_lb_mean"] == pytest.approx((1.2 + 1.1) / 2)
    assert (a["hl_expanded_mean"], b["hl_expanded_mean"]) == (2, 6)


def test_costs_are_empty_where_no_instance_was_solved_by_every_setting(tmp_path):
    table = summary_of(tmp_path, [run_row("A", 1, soc=10, lb=10), run_row("B", 1, "timeout", 60.0)])

    a = line(table, setting="A")
    assert a["common_instances"] == 0
    assert pd.isna(a["soc_mean"])


def test_instances_are_matched_per_agent_count(tmp_path):
    # With 20 agents only A solves scenario 1, so that count has no common instance.
    table = summary_of(tmp_path, [
        run_row("A", 1, soc=10, lb=10, agents=10), run_row("B", 1, soc=11, lb=10, agents=10),
        run_row("A", 1, soc=40, lb=40, agents=20), run_row("B", 1, "timeout", 60.0, agents=20)])

    assert line(table, setting="A", agents=10)["soc_mean"] == 10
    assert line(table, setting="A", agents=20)["common_instances"] == 0


def test_the_same_scenario_number_in_two_scenario_sets_is_two_instances(tmp_path):
    rows = [run_row(setting, 1, soc=soc, lb=10, wall_s=wall, scen_set=scen_set)
            for setting, soc, wall in (("A", 10, 1.0), ("B", 12, 2.0)) for scen_set in ("random", "even")]
    rows.append(run_row("A", 2, soc=50, lb=50, scen_set="even"))        # only A solved this one
    rows.append(run_row("B", 2, "timeout", 60.0, scen_set="even"))
    runs = load_runs(runs_file(tmp_path, rows))

    assert line(summarise(runs), setting="A")["common_instances"] == 2
    assert line(summarise(runs), setting="A")["soc_mean"] == 10
    assert line(compare_runtimes(runs), setting_a="A")["pairs"] == 3


# ---- comparing two settings

def test_wilcoxon_p_value_for_six_instances_all_won_by_the_same_setting(tmp_path):
    # B is slower by 1, 2, ..., 6 s. Exact two-sided signed-rank test: p = 2 / 2**6.
    rows = [run_row("A", i, wall_s=1.0) for i in range(1, 7)]
    rows += [run_row("B", i, wall_s=1.0 + i) for i in range(1, 7)]

    table = compare_runtimes(load_runs(runs_file(tmp_path, rows)))

    row = line(table, setting_a="A", setting_b="B")
    assert row["p_value"] == pytest.approx(0.03125)
    assert (row["pairs"], row["a_faster"], row["b_faster"], row["ties"]) == (6, 6, 0, 0)
    assert (row["median_a"], row["median_b"]) == (1.0, 4.5)


def test_wilcoxon_counts_a_failed_run_as_the_time_limit(tmp_path):
    # A always needs 5 s. B fails on five of six instances, i.e. 60 s.
    rows = [run_row("A", i, wall_s=5.0) for i in range(1, 7)]
    rows += [run_row("B", 1, wall_s=1.0)] + [run_row("B", i, "skipped") for i in range(2, 7)]

    row = line(compare_runtimes(load_runs(runs_file(tmp_path, rows))), setting_a="A")

    assert (row["a_faster"], row["b_faster"]) == (5, 1)
    assert row["median_b"] == 60.0


def test_wilcoxon_reports_no_difference_when_all_times_are_equal(tmp_path):
    rows = [run_row(setting, i, "timeout", 60.0) for setting in ("A", "B") for i in range(1, 4)]

    row = line(compare_runtimes(load_runs(runs_file(tmp_path, rows))), setting_a="A")

    assert (row["pairs"], row["ties"]) == (3, 3)
    assert row["p_value"] == 1.0


def test_wilcoxon_pairs_only_instances_both_settings_ran_and_keeps_maps_apart(tmp_path):
    rows = [run_row("A", i, wall_s=1.0, map_name="m") for i in range(1, 5)]
    rows += [run_row("B", i, wall_s=2.0 + i, map_name="m") for i in range(1, 4)]   # B never ran scenario 4
    rows += [run_row("A", 1, wall_s=3.0, map_name="k"), run_row("B", 1, wall_s=1.0, map_name="k")]

    table = compare_runtimes(load_runs(runs_file(tmp_path, rows)))

    assert line(table, map="m")["pairs"] == 3
    assert line(table, map="k")["b_faster"] == 1
    assert len(table) == 2


def test_each_agent_count_is_tested_on_its_own(tmp_path):
    # The instances of one scenario file with 10 and with 20 agents share agents,
    # so they are not independent: they must not be pooled into one test.
    rows = []
    for agents, slower_by in ((10, 1.0), (20, 5.0)):
        rows += [run_row("A", i, wall_s=1.0, agents=agents) for i in range(1, 4)]
        rows += [run_row("B", i, wall_s=1.0 + slower_by + i, agents=agents) for i in range(1, 4)]

    table = compare_runtimes(load_runs(runs_file(tmp_path, rows)))

    assert list(table["agents"]) == [10, 20]
    assert list(table["pairs"]) == [3, 3]
    assert list(table["median_b"]) == [4.0, 8.0]


def test_every_pair_of_settings_is_compared_once(tmp_path):
    rows = [run_row(setting, i, wall_s=wall) for setting, wall in (("A", 1.0), ("B", 2.0), ("C", 3.0))
            for i in range(1, 3)]

    table = compare_runtimes(load_runs(runs_file(tmp_path, rows)))

    assert list(zip(table["setting_a"], table["setting_b"])) == [("A", "B"), ("A", "C"), ("B", "C")]


# ---- the command line

def test_the_command_writes_both_tables_next_to_the_runs(tmp_path):
    runs_file(tmp_path, [run_row("A", 1, soc=10, lb=10), run_row("B", 1, soc=12, lb=10)])

    done = subprocess.run([sys.executable, "-m", "M4.stats", str(tmp_path)], capture_output=True, text=True)

    assert done.returncode == 0, done.stderr
    summary = pd.read_csv(tmp_path / "summary.csv")
    assert list(summary["setting"]) == ["A", "B"]
    assert list(summary["soc_mean"]) == [10, 12]
    assert list(pd.read_csv(tmp_path / "wilcoxon.csv")["pairs"]) == [1]


def test_the_command_says_how_the_runs_ended_and_points_at_errors_and_invalid_solutions(tmp_path):
    runs_file(tmp_path, [run_row("A", 1, soc=10, lb=10), run_row("A", 2, "timeout", 60.0),
                         run_row("A", 3, "error", 0.1), run_row("A", 4, "invalid", 2.0)])

    done = subprocess.run([sys.executable, "-m", "M4.stats", str(tmp_path)], capture_output=True, text=True)

    assert done.returncode == 0, done.stderr
    for part in ("1 solved", "1 timeout", "1 error", "1 invalid"):
        assert part in done.stdout
    assert "warning" in done.stdout.lower()


def test_the_command_gives_no_warning_when_runs_are_only_solved_or_out_of_time(tmp_path):
    runs_file(tmp_path, [run_row("A", 1, soc=10, lb=10), run_row("A", 2, "timeout", 60.0),
                         run_row("A", 3, "skipped")])

    done = subprocess.run([sys.executable, "-m", "M4.stats", str(tmp_path)], capture_output=True, text=True)

    assert "warning" not in done.stdout.lower()


# ---- the gap to the optimum

def test_gap_to_the_optimum_uses_the_cost_of_a_run_whose_lower_bound_meets_its_cost(tmp_path):
    # A proves that 100 is optimal: its cost equals its lower bound. B found 104 and proved only 95.
    table = summary_of(tmp_path, [run_row("A", 1, soc=100, lb=100), run_row("B", 1, soc=104, lb=95)])

    a, b = line(table, setting="A"), line(table, setting="B")
    assert (a["opt_known"], b["opt_known"]) == (1, 1)
    assert a["soc_over_opt_mean"] == 1.0
    assert b["soc_over_opt_mean"] == pytest.approx(1.04)


def test_gap_to_the_optimum_is_empty_when_no_run_proved_its_cost_optimal(tmp_path):
    table = summary_of(tmp_path, [run_row("A", 1, soc=104, lb=95), run_row("B", 1, soc=106, lb=96)])

    a = line(table, setting="A")
    assert a["opt_known"] == 0
    assert pd.isna(a["soc_over_opt_mean"])


def test_gap_to_the_optimum_is_averaged_over_the_common_instances_whose_optimum_is_known(tmp_path):
    # Scenario 1: A proves the optimum 100. Scenario 2: nobody proves an optimum.
    # Scenario 3: A proves 300, but B did not solve it, so it is not compared.
    table = summary_of(tmp_path, [
        run_row("A", 1, soc=100, lb=100), run_row("B", 1, soc=110, lb=90),
        run_row("A", 2, soc=220, lb=200), run_row("B", 2, soc=260, lb=200),
        run_row("A", 3, soc=300, lb=300), run_row("B", 3, "timeout", 60.0, lb=250)])

    a, b = line(table, setting="A"), line(table, setting="B")
    assert (a["common_instances"], a["opt_known"]) == (2, 1)
    assert (b["common_instances"], b["opt_known"]) == (2, 1)
    assert b["soc_over_opt_mean"] == pytest.approx(1.10)


def test_an_optimum_that_a_cheaper_solution_refutes_is_dropped(tmp_path):
    # CBS claims that 101 is optimal, but X found a solution that costs 100.
    # The claim is wrong, so the instance has no known optimum (and the cross-check reports it).
    table = summary_of(tmp_path, [run_row("CBS", 1, soc=101, lb=101), run_row("X", 1, soc=100, lb=96)])

    x = line(table, setting="X")
    assert x["opt_known"] == 0
    assert pd.isna(x["soc_over_opt_mean"])


def test_a_lower_bound_within_rounding_of_the_cost_proves_the_optimum(tmp_path):
    # A lower bound that is a sum of floats can end a hair under the integer cost.
    table = summary_of(tmp_path, [run_row("A", 1, soc=100, lb=99.9999995), run_row("B", 1, soc=104, lb=95)])

    b = line(table, setting="B")
    assert b["opt_known"] == 1
    assert b["soc_over_opt_mean"] == pytest.approx(1.04)


def test_an_optimum_belongs_to_one_instance_only(tmp_path):
    # Proved with 10 agents. With 20 agents on the same scenario nobody proved anything.
    table = summary_of(tmp_path, [
        run_row("A", 1, soc=10, lb=10, agents=10), run_row("B", 1, soc=11, lb=10, agents=10),
        run_row("A", 1, soc=42, lb=40, agents=20), run_row("B", 1, soc=44, lb=40, agents=20)])

    assert line(table, setting="B", agents=10)["soc_over_opt_mean"] == pytest.approx(1.1)
    assert line(table, setting="B", agents=20)["opt_known"] == 0


def test_the_optimum_is_kept_when_the_setting_that_proved_it_is_left_out(tmp_path):
    # The figures choose their settings after loading the runs: an optimum that
    # CBS proved must still be there when only A and B are compared.
    runs = load_runs(runs_file(tmp_path, [
        run_row("CBS", 1, soc=100, lb=100), run_row("A", 1, soc=103, lb=98), run_row("B", 1, soc=106, lb=98)]))

    table = summarise(runs[runs["setting"].isin(["A", "B"])])

    assert line(table, setting="A")["soc_over_opt_mean"] == pytest.approx(1.03)
    assert line(table, setting="B")["soc_over_opt_mean"] == pytest.approx(1.06)


# ---- peak memory

def test_peak_memory_is_the_highest_of_the_runs_that_recorded_one(tmp_path):
    # The run that timed out used the most: unsolved runs count as well.
    rows = [run_row("A", 1), run_row("A", 2), run_row("A", 3, "timeout", 60.0), run_row("A", 4, "skipped")]
    for row, peak in zip(rows, (100.5, 300.25, 350.0, "")):
        row["peak_mem_mb"] = peak

    assert line(summary_of(tmp_path, rows), setting="A")["peak_mem_mb_max"] == 350.0


def test_peak_memory_is_empty_when_no_run_recorded_one(tmp_path):
    table = summary_of(tmp_path, [run_row("A", 1), run_row("A", 2)])

    assert pd.isna(line(table, setting="A")["peak_mem_mb_max"])


# ---- checking the solvers against each other

def test_cross_check_passes_when_every_lower_bound_is_at_most_every_cost(tmp_path):
    runs = load_runs(runs_file(tmp_path, [
        run_row("A", 1, soc=100, lb=100), run_row("B", 1, soc=104, lb=95),
        run_row("C", 1, "timeout", 60.0, lb=99)]))

    assert cross_check(runs).empty


def test_cross_check_reports_a_lower_bound_above_the_cost_another_setting_found(tmp_path):
    # On scenario 1, B claims that no solution costs less than 103, but A found one that costs 100.
    runs = load_runs(runs_file(tmp_path, [
        run_row("A", 1, soc=100, lb=100), run_row("B", 1, "timeout", 60.0, lb=103),
        run_row("A", 2, soc=50, lb=50), run_row("B", 2, soc=52, lb=50)]))

    found = cross_check(runs)

    assert len(found) == 1
    row = found.iloc[0]
    assert (row["scen_id"], row["highest_lb"], row["lb_setting"]) == (1, 103, "B")
    assert (row["lowest_soc"], row["soc_setting"]) == (100, "A")


def test_cross_check_reports_two_optimal_solvers_that_disagree_on_the_cost(tmp_path):
    runs = load_runs(runs_file(tmp_path, [
        run_row("CBS", 1, soc=100, lb=100), run_row("CBS+PC", 1, soc=101, lb=101)]))

    assert len(cross_check(runs)) == 1


def test_cross_check_leaves_out_the_numbers_of_runs_judged_invalid(tmp_path):
    # An invalid run is reported on its own; its lower bound proves nothing about the other settings.
    runs = load_runs(runs_file(tmp_path, [
        run_row("A", 1, soc=100, lb=100), run_row("B", 1, "invalid", 2.0, lb=150)]))

    assert cross_check(runs).empty


def test_cross_check_allows_a_lower_bound_within_rounding_of_the_cost(tmp_path):
    runs = load_runs(runs_file(tmp_path, [
        run_row("A", 1, soc=100, lb=100), run_row("B", 1, "timeout", 60.0, lb=100.0000005)]))

    assert cross_check(runs).empty


def test_cross_check_copes_with_a_solved_run_that_has_no_cost(tmp_path):
    # The runner always records a cost, but a file from elsewhere may not have one.
    runs = load_runs(runs_file(tmp_path, [run_row("A", 1), run_row("B", 1, "timeout", 60.0, lb=9)]))

    assert cross_check(runs).empty


def test_only_instances_with_a_cost_and_a_bound_from_two_settings_count_as_compared(tmp_path):
    runs = load_runs(runs_file(tmp_path, [
        run_row("A", 1, soc=10, lb=10), run_row("B", 1, "timeout", 60.0, lb=9),            # compared
        run_row("A", 2, soc=10, lb=10),                                                    # one setting only
        run_row("A", 3, soc=10), run_row("B", 3, "timeout", 60.0),                         # no lower bound
        run_row("A", 4, "timeout", 60.0, lb=9), run_row("B", 4, "timeout", 60.0, lb=9),    # no cost
        run_row("A", 5, soc=10), run_row("B", 5, soc=11, lb=10)]))                         # compared: A's cost, B's bound

    assert compared_instances(runs) == 2


def test_cross_check_keeps_instances_apart(tmp_path):
    # A lower bound for 20 agents says nothing about the cost with 10 agents.
    runs = load_runs(runs_file(tmp_path, [
        run_row("A", 1, soc=100, lb=100, agents=10), run_row("B", 1, "timeout", 60.0, lb=180, agents=20)]))

    assert cross_check(runs).empty


def test_the_command_warns_about_a_lower_bound_above_another_setting_s_cost(tmp_path):
    runs_file(tmp_path, [run_row("A", 1, soc=100, lb=100), run_row("Slow", 1, "timeout", 60.0, lb=103)])

    done = subprocess.run([sys.executable, "-m", "M4.stats", str(tmp_path)], capture_output=True, text=True)

    assert done.returncode == 0, done.stderr
    assert "warning" in done.stdout.lower()
    assert "Slow" in done.stdout and "103" in done.stdout   # which setting, and its bound


def test_the_command_says_how_many_instances_it_checked_across_settings(tmp_path):
    # Three instances have a solved run; the fourth has none, so there is no cost to check against.
    runs_file(tmp_path, [run_row("A", i, soc=10, lb=10) for i in (1, 2, 3)]
              + [run_row("B", i, soc=11, lb=10) for i in (1, 2, 3)]
              + [run_row("A", 4, "timeout", 60.0, lb=9), run_row("B", 4, "timeout", 60.0, lb=9)])

    done = subprocess.run([sys.executable, "-m", "M4.stats", str(tmp_path)], capture_output=True, text=True)

    assert "3 instances" in done.stdout
    assert "warning" not in done.stdout.lower()


def test_the_command_says_so_when_there_is_nothing_to_compare(tmp_path):
    # One setting only: its bounds were already checked against its own costs, run by run.
    runs_file(tmp_path, [run_row("A", 1, soc=10, lb=10), run_row("A", 2, soc=20, lb=20)])

    done = subprocess.run([sys.executable, "-m", "M4.stats", str(tmp_path)], capture_output=True, text=True)

    assert done.returncode == 0, done.stderr
    assert "nothing to compare" in done.stdout
    assert "2 instances" not in done.stdout
