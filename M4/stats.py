"""Turn the runs of an experiment into tables.

    python -m M4.stats M4/results/smoke

Reads <folder>/runs.csv (written by run_batch) and writes next to it:

summary.csv   one line per map, setting and agent count:
    runs, solved, success_rate
    time_median, time_q1, time_q3   seconds; a run that was not solved counts
                                    as the time limit
    peak_mem_mb_max                 highest memory use of a run, in MB
    common_instances                instances of this map and agent count that
                                    every setting solved
    soc_mean, soc_over_lb_mean,     averages over those common instances only,
    hl_expanded_mean                so that settings are compared on the same problems
    opt_known, soc_over_opt_mean    the common instances whose optimum is known,
                                    and the mean sum-of-costs / optimum over them

The optimum of an instance is known when some run, of any setting in the file,
solved it with a sum-of-costs equal to its own lower bound. CBS always does; a
bounded-suboptimal solver sometimes does. It rests on the bound the solver
reports, and is dropped when another setting found a cheaper solution.

wilcoxon.csv  one line per map, agent count and pair of settings: the Wilcoxon
    signed-rank test on their paired times (same scenario file, both
    settings). A small p_value means the difference in time is unlikely to be
    chance. Each agent count is tested on its own, because the instances of
    one scenario file with 20 and with 40 agents share agents and are not
    independent. The p-values are not corrected for the number of tests.

The command also prints how the runs ended, and warns about "error" and
"invalid" runs: in the tables they count as failures like a timeout does.
It then checks the settings against each other (see cross_check) and warns
when two of them contradict each other.
"""

import argparse
import itertools
import sys
from pathlib import Path

import pandas as pd
from scipy.stats import wilcoxon

from .run_one import EPS  # costs and bounds are compared with the tolerance the runner judges them with

INSTANCE = ["map", "scen_set", "scen_id", "agents"]


def load_runs(path):
    runs = pd.read_csv(path)
    runs["solved"] = runs["status"] == "solved"
    # Time used for statistics: a failed run (timeout, skipped, error, invalid,
    # no_solution) counts as the full time limit.
    runs["time_s"] = runs["wall_s"].where(runs["solved"], runs["timeout"])
    # The optimum of an instance: the cost of a run that proved it, by solving
    # the instance at a cost equal to its own lower bound. It is looked up here,
    # over every setting in the file, so that it is still known when only some
    # of the settings are compared. A "proof" that a cheaper solution of another
    # setting refutes is dropped: that instance has no known optimum.
    solved = runs[runs["solved"]]
    cheapest = solved.groupby(INSTANCE)["soc"].min()
    proved = solved[solved["soc"] <= solved["lb"] + EPS].groupby(INSTANCE)["soc"].min()
    optimal = proved[proved <= cheapest.reindex(proved.index) + EPS].rename("optimal")
    runs = runs.join(optimal, on=INSTANCE)
    runs["soc_over_opt"] = (runs["soc"] / runs["optimal"]).where(runs["solved"])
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
        peak_mem_mb_max=("peak_mem_mb", "max"),
    )
    costs = common_runs(runs).groupby(by).agg(
        common_instances=("soc", "size"),
        soc_mean=("soc", "mean"),
        soc_over_lb_mean=("soc_over_lb", "mean"),
        hl_expanded_mean=("hl_expanded", "mean"),
        opt_known=("soc_over_opt", "count"),
        soc_over_opt_mean=("soc_over_opt", "mean"),
    )
    table = table.join(costs).reset_index()
    for count in ("common_instances", "opt_known"):
        table[count] = table[count].fillna(0).astype(int)
    return table


def compare_runtimes(runs):
    """Wilcoxon signed-rank test on the times of every pair of settings, for
    each map and agent count. A pair is one scenario file run by both settings."""
    columns = ["map", "agents", "setting_a", "setting_b", "pairs", "a_faster", "b_faster", "ties",
               "median_a", "median_b", "statistic", "p_value"]
    lines = []
    for (map_name, agents), group in runs.groupby(["map", "agents"]):
        times = group.pivot(index=["scen_set", "scen_id"], columns="setting", values="time_s")
        for a, b in itertools.combinations(sorted(times.columns), 2):
            both = times[[a, b]].dropna()  # scenario files that both settings have a row for
            if both.empty:
                continue
            x, y = both[a], both[b]
            if (x == y).all():
                statistic, p_value = float("nan"), 1.0  # no difference at all: nothing to test
            else:
                statistic, p_value = wilcoxon(x, y)
            lines.append([map_name, agents, a, b, len(both), int((x < y).sum()), int((y < x).sum()),
                          int((x == y).sum()), x.median(), y.median(), statistic, p_value])
    return pd.DataFrame(lines, columns=columns)


def costs_and_bounds(runs):
    """For each instance: (instance, its solved runs that have a cost, its
    runs that have a lower bound). Runs judged "error" or "invalid" are left
    out: they are reported on their own."""
    for instance, group in runs[runs["status"].isin(["solved", "timeout"])].groupby(INSTANCE):
        yield instance, group[group["solved"]].dropna(subset=["soc"]), group.dropna(subset=["lb"])


def compared_instances(runs):
    """The number of instances cross_check can say something about: those with
    a cost from one setting and a lower bound from another."""
    return sum(1 for _, solved, bounded in costs_and_bounds(runs)
               if not solved.empty and not bounded.empty
               and len(set(solved["setting"]) | set(bounded["setting"])) > 1)


def cross_check(runs):
    """The instances on which two settings contradict each other: one reports
    a lower bound that is above the cost of a solution the other one found.

    A lower bound holds for every solution of the instance, so this cannot
    happen unless one of the two solvers is wrong. Two optimal solvers that
    disagree on the cost are caught as well, because each one's cost is also
    its lower bound.
    """
    columns = INSTANCE + ["highest_lb", "lb_setting", "lowest_soc", "soc_setting"]
    lines = []
    for instance, solved, bounded in costs_and_bounds(runs):
        if solved.empty or bounded.empty:
            continue
        cheapest, highest = solved.loc[solved["soc"].idxmin()], bounded.loc[bounded["lb"].idxmax()]
        if highest["lb"] > cheapest["soc"] + EPS:
            lines.append([*instance, highest["lb"], highest["setting"], cheapest["soc"], cheapest["setting"]])
    return pd.DataFrame(lines, columns=columns)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Write summary.csv and wilcoxon.csv for an experiment.")
    parser.add_argument("folder", type=Path, help="results folder that holds runs.csv")
    args = parser.parse_args(argv)

    runs = load_runs(args.folder / "runs.csv")
    summarise(runs).to_csv(args.folder / "summary.csv", index=False)
    compare_runtimes(runs).to_csv(args.folder / "wilcoxon.csv", index=False)
    print(f"{len(runs)} runs -> {args.folder / 'summary.csv'} and {args.folder / 'wilcoxon.csv'}")
    ended = runs["status"].value_counts().sort_index()
    print("runs ended as: " + ", ".join(f"{count} {status}" for status, count in ended.items()))
    suspect = int(ended.get("error", 0) + ended.get("invalid", 0))
    if suspect:
        print(f"WARNING: {suspect} runs ended as error or invalid. The tables count them as failures, "
              f"but they point at a crash or a wrong solution, not at a slow solver: read their "
              f"'detail' in runs.csv.")
    compared = compared_instances(runs)
    instances = f"{compared} instance{'' if compared == 1 else 's'}"
    contradictions = cross_check(runs)
    if not contradictions.empty:
        print(f"WARNING: on {len(contradictions)} of {instances}, a setting reports a lower bound above "
              f"the cost of a solution another setting found. One of the two solvers is wrong:")
        for row in contradictions.itertuples():
            print(f"  {row.map} {row.scen_set}-{row.scen_id}, {row.agents} agents: lower bound "
                  f"{row.highest_lb:.10g} from {row.lb_setting}, cost {row.lowest_soc:.10g} from {row.soc_setting}")
    elif compared == 0:
        print("cross-check: nothing to compare. It needs a cost from one setting and a lower bound "
              "from another setting on the same instance.")
    else:
        print(f"cross-check: on {instances}, no setting reports a lower bound above a cost another setting found")
    return 0


if __name__ == "__main__":
    sys.exit(main())
