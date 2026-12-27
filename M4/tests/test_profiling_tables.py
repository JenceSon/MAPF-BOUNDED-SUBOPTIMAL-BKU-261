"""Tests of the two scripts behind the last report sections. Standard library only."""

import csv

import pytest

from M4 import profiling
from M4.profiling import OTHER, Stopwatch, shares
from M4.tables import Results, log_log_slope

COLUMNS = ["setting", "map", "agents", "scen_id", "status", "soc", "makespan", "lb", "hl_expanded",
           "wall_s", "timeout", "ll_expanded", "peak_mem_mb", "solver_stats"]


def results(tmp_path, *runs):
    """Results of runs given as (setting, scen_id, status, soc, lb)."""
    with open(tmp_path / "runs.csv", "w", newline="") as file:
        writer = csv.DictWriter(file, COLUMNS, restval="")
        writer.writeheader()
        for setting, scen_id, status, soc, lb in runs:
            writer.writerow({"setting": setting, "map": "m", "agents": 5, "scen_id": scen_id,
                             "status": status, "soc": soc, "lb": lb, "wall_s": 1, "timeout": 60})
    return Results(tmp_path)


@pytest.mark.parametrize("runs, expected", [
    ([("A", 1, "solved", 10, 10)], 10),                                  # proven by its own bound
    ([("A", 1, "solved", 11, 10)], None),                                # the bound leaves a gap
    ([("A", 1, "solved", 11, 11), ("B", 1, "solved", 10, 9)], None),     # refuted by a cheaper one
    ([("A", 1, "timeout", "", 10)], None),
])
def test_optimum(tmp_path, runs, expected):
    assert results(tmp_path, *runs).optimum(("m", 5, 1)) == expected


def test_unsolved_run_counts_as_the_time_limit(tmp_path):
    table = results(tmp_path, ("A", 1, "solved", 10, 10), ("A", 2, "skipped", "", ""))
    assert [table.seconds("A", instance) for instance in table.at("m")] == [1, 60]
    assert table.common(["A"], table.at("m")) == [("m", 5, 1)]


def test_log_log_slope_recovers_the_exponent():
    ks = [10, 20, 50, 100]
    assert log_log_slope(ks, [3 * k ** 2.5 for k in ks]) == pytest.approx(2.5)


def test_stopwatch_gives_time_to_the_innermost_part():
    now = [0.0]

    def spend(seconds):
        now[0] += seconds

    watch = Stopwatch(clock=lambda: now[0])
    inner = watch.wrap("inner", lambda: spend(2))

    def outer():
        spend(1)
        inner()
        spend(1)

    spend(5)
    watch.wrap("outer", outer)()
    watch.stop()
    assert dict(watch.seconds) == {OTHER: 5, "outer": 2, "inner": 2}
    assert dict(watch.calls) == {"outer": 1, "inner": 1}


def test_stopwatch_goes_back_after_an_exception():
    now = [0.0]
    watch = Stopwatch(clock=lambda: now[0])

    def fail():
        now[0] += 1
        raise ValueError

    with pytest.raises(ValueError):
        watch.wrap("part", fail)()
    now[0] += 3
    watch.stop()
    assert dict(watch.seconds) == {OTHER: 3, "part": 1}


def test_shares_leave_out_unsolved_runs(tmp_path):
    path = tmp_path / "parts.csv"
    with open(path, "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(profiling.FIELDS)
        for scen_id, status, low, rest in [(1, "solved", 3, 1), (2, "timeout", 0, 60)]:
            for part, seconds in (("low_level", low), (OTHER, rest)):
                writer.writerow(["CBS", "m", 5, scen_id, status, low + rest, 0, 0, 0, part, seconds, 1])
    assert shares(path) == {("CBS", "m", 5): (1, 4.0, {"low_level": 0.75, OTHER: 0.25})}
