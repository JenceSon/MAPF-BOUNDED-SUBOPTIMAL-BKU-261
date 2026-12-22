"""Turn the runs of an experiment into tables.

    python -m M4.stats M4/results/smoke

Reads <folder>/runs.csv (written by run_batch) and writes next to it:

summary.csv   one line per map, setting and agent count:
    runs, solved, success_rate
    time_median, time_q1, time_q3   seconds; a run that was not solved counts
                                    as the time limit
    common_instances                instances of this map and agent count that
                                    every setting solved
    soc_mean, soc_over_lb_mean,     averages over those common instances only,
    hl_expanded_mean                so that settings are compared on the same problems

wilcoxon.csv  one line per map and pair of settings: the Wilcoxon signed-rank
    test on their paired times (same instance, both settings). A small
    p_value means the difference in time is unlikely to be chance. The
    p-values are not corrected for the number of pairs tested.
"""

import argparse
import itertools
import sys
from pathlib import Path

import pandas as pd
from scipy.stats import wilcoxon

INSTANCE = ["map", "scen_id", "agents"]


def load_runs(path):
    runs = pd.read_csv(path)
    runs["solved"] = runs["status"] == "solved"
    # Time used for statistics: a failed run (timeout, skipped, error, invalid,
    # no_solution) counts as the full time limit.
    runs["time_s"] = runs["wall_s"].where(runs["solved"], runs["timeout"])
    return runs


def common_runs(runs):
    """The solved runs on instances that every setting of that map solved."""
    solved = runs[runs["solved"]]
    settings_of_map = runs.groupby("map")["setting"].nunique()
    solved_by = solved.groupby(INSTANCE)["setting"].transform("nunique")
    return solved[solved_by == solved["map"].map(settings_of_map)]


def summarise(runs):
    by = ["map", "setting", "agents"]
    table = runs.groupby(by).agg(
        runs=("solved", "size"),
        solved=("solved", "sum"),
        success_rate=("solved", "mean"),
        time_median=("time_s", "median"),
        time_q1=("time_s", lambda times: times.quantile(0.25)),
        time_q3=("time_s", lambda times: times.quantile(0.75)),
    )
    costs = common_runs(runs).groupby(by).agg(
        common_instances=("soc", "size"),
        soc_mean=("soc", "mean"),
        soc_over_lb_mean=("soc_over_lb", "mean"),
        hl_expanded_mean=("hl_expanded", "mean"),
    )
    table = table.join(costs).reset_index()
    table["common_instances"] = table["common_instances"].fillna(0).astype(int)
    return table


def compare_runtimes(runs):
    """Wilcoxon signed-rank test on the times of every pair of settings, per map."""
    columns = ["map", "setting_a", "setting_b", "pairs", "a_faster", "b_faster", "ties",
               "median_a", "median_b", "statistic", "p_value"]
    lines = []
    for map_name, of_map in runs.groupby("map"):
        times = of_map.pivot(index=["scen_id", "agents"], columns="setting", values="time_s")
        for a, b in itertools.combinations(sorted(times.columns), 2):
            both = times[[a, b]].dropna()  # instances that both settings have a row for
            if both.empty:
                continue
            x, y = both[a], both[b]
            if (x == y).all():
                statistic, p_value = float("nan"), 1.0  # no difference at all: nothing to test
            else:
                statistic, p_value = wilcoxon(x, y)
            lines.append([map_name, a, b, len(both), int((x < y).sum()), int((y < x).sum()),
                          int((x == y).sum()), x.median(), y.median(), statistic, p_value])
    return pd.DataFrame(lines, columns=columns)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Write summary.csv and wilcoxon.csv for an experiment.")
    parser.add_argument("folder", type=Path, help="results folder that holds runs.csv")
    args = parser.parse_args(argv)

    runs = load_runs(args.folder / "runs.csv")
    summarise(runs).to_csv(args.folder / "summary.csv", index=False)
    compare_runtimes(runs).to_csv(args.folder / "wilcoxon.csv", index=False)
    print(f"{len(runs)} runs -> {args.folder / 'summary.csv'} and {args.folder / 'wilcoxon.csv'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
