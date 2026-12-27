"""Where the solvers spend their time (report, section "Khả năng mở rộng và profiling").

    python -m M4.profiling run   [--workers 3]   # writes M4/results/profiling/parts.csv
    python -m M4.profiling table                 # prints the shares used in the report

The solvers are not changed. A few of their functions are wrapped, in this
process only, by a stopwatch that gives every moment to the innermost wrapped
function. These functions are called a few times per constraint-tree node, not
per low-level state, so the stopwatch itself costs almost nothing. This is why it
is used instead of cProfile, which slows small functions down much more than
large ones and so distorts the shares.
"""

import argparse
import csv
import json
import multiprocessing
import os
import platform
import time
from collections import defaultdict
from pathlib import Path

from M4.benchmark import load_instance, map_path, scenario_path

OUT = Path(__file__).parent / "results" / "profiling"
TIMEOUT = 60
OTHER = "other"

# part of the solver -> the places (module, name) its functions are looked up in
M1_PARTS = {
    "read_map": [("M1.cbs", "as_grid")],
    "low_level": [("M1.cbs", "space_time_astar")],
    "bfs": [("M1.grid.Grid", "distances_to")],
    "conflicts": [("M1.cbs", "find_conflicts"), ("M1.cbs", "conflicts_of_agent")],
    "constraints": [("M1.cbs.CTNode", "constraints_for")],
}
M3_PARTS = {**M1_PARTS,
            "choose": [("M3.conflict_selection.PrioritizedConflicts", "__call__")],
            "mdd": [("M3.mdd", "build_mdd")]}
M2_PARTS = {
    "read_map": [("M2.ct", "as_grid")],
    "low_level": [("M2.ct", "focal_search")],
    "bfs": [("M2.grid.Grid", "distances_to")],
    "avoidance_table": [("M2.ct", "ConflictAvoidanceTable")],
    "conflicts": [("M2.ct", "find_conflicts")],
    "constraints": [("M2.ct.CTNode", "constraints_for")],
}
SOLVERS = {
    "CBS": ("M1", "solve_cbs", {}, M1_PARTS),
    "CBS+PC": ("M3", "solve_cbs_pc", {}, M3_PARTS),
    "ECBS w=1.2": ("M2", "solve_ecbs", {"w": 1.2}, M2_PARTS),
    "EECBS w=1.2": ("M2", "solve_eecbs", {"w": 1.2}, M2_PARTS),
}
EMPTY, RANDOM, WAREHOUSE = "empty-32-32", "random-32-32-20", "warehouse-10-20-10-2-1"
# The two optimal solvers are profiled at a level where CBS still solves more
# than half of the instances, the two others at the largest level.
LEVELS = {"CBS": {EMPTY: [30], RANDOM: [20], WAREHOUSE: [30]},
          "CBS+PC": {EMPTY: [30], RANDOM: [20], WAREHOUSE: [30]},
          "ECBS w=1.2": {EMPTY: [150], RANDOM: [20, 40, 60, 80, 100, 120], WAREHOUSE: [150]},
          "EECBS w=1.2": {EMPTY: [150], RANDOM: [120], WAREHOUSE: [150]}}
SCEN_IDS = range(1, 11)
FIELDS = ["setting", "map", "agents", "scen_id", "status", "total_s", "hl_expanded", "ll_calls",
          "ll_expanded", "part", "part_s", "calls"]


class Stopwatch:
    """Splits elapsed time between nested parts; each moment counts once, for
    the innermost part that is running."""

    def __init__(self, clock=time.perf_counter):
        self.clock = clock
        self.seconds = defaultdict(float)
        self.calls = defaultdict(int)
        self._stack = [OTHER]
        self._since = clock()

    def _switch(self):
        now = self.clock()
        self.seconds[self._stack[-1]] += now - self._since
        self._since = now

    def wrap(self, part, function):
        def timed(*args, **kwargs):
            self._switch()
            self._stack.append(part)
            self.calls[part] += 1
            try:
                return function(*args, **kwargs)
            finally:
                self._switch()
                self._stack.pop()
        return timed

    def stop(self):
        self._switch()


def _resolve(dotted):
    """The module or the class with this dotted name."""
    try:
        return __import__(dotted, fromlist=["_"])
    except ImportError:
        module, _, name = dotted.rpartition(".")
        return getattr(__import__(module, fromlist=["_"]), name)


def profile(job):
    """Run one job in a fresh process and return one row per part."""
    setting, map_name, agents, scen_id = job
    module, function, options, parts = SOLVERS[setting]
    solve = getattr(__import__(module), function)
    grid, starts, goals = load_instance(map_path(map_name),
                                        scenario_path(map_name, "random", scen_id), agents)
    watch = Stopwatch()
    for part, places in parts.items():
        for owner, name in places:
            owner = _resolve(owner)
            setattr(owner, name, watch.wrap(part, getattr(owner, name)))
    watch.seconds.clear()
    watch._since = began = watch.clock()
    _, stats = solve(grid, starts, goals, TIMEOUT, **options)
    watch.stop()
    total = watch.clock() - began
    common = [setting, map_name, agents, scen_id, stats["status"], round(total, 6),
              stats["hl_expanded"], stats["ll_calls"], stats["ll_expanded"]]
    return [common + [part, round(watch.seconds[part], 6), watch.calls[part]]
            for part in [*parts, OTHER]]


def jobs():
    return [(setting, map_name, agents, scen_id)
            for setting, levels in LEVELS.items() for map_name, counts in levels.items()
            for agents in counts for scen_id in SCEN_IDS]


def run(workers):
    OUT.mkdir(parents=True, exist_ok=True)
    context = multiprocessing.get_context("spawn")  # a fresh interpreter for every job
    began = time.perf_counter()
    with context.Pool(workers, maxtasksperchild=1) as pool, \
            open(OUT / "parts.csv", "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(FIELDS)
        for rows in pool.imap(profile, jobs(), chunksize=1):
            writer.writerows(rows)
            file.flush()
    cpu = platform.processor()
    if os.path.exists("/proc/cpuinfo"):
        with open("/proc/cpuinfo") as info:
            cpu = next((line.split(":", 1)[1].strip() for line in info
                        if line.startswith("model name")), cpu)
    with open(OUT / "environment.json", "w") as file:
        json.dump({"cpu": cpu, "cpu_count": os.cpu_count(), "python": platform.python_version(),
                   "platform": platform.platform(), "timeout": TIMEOUT, "workers": workers,
                   "elapsed_s": round(time.perf_counter() - began, 1)}, file, indent=2)
        file.write("\n")


def shares(path=OUT / "parts.csv", status="solved"):
    """{(setting, map, agents): (runs, total seconds, {part: share})}.

    Shares are taken of the time summed over the runs with this status."""
    seconds, runs = defaultdict(lambda: defaultdict(float)), defaultdict(dict)
    with open(path, newline="") as file:
        for row in csv.DictReader(file):
            if row["status"] == status:
                key = row["setting"], row["map"], int(row["agents"])
                seconds[key][row["part"]] += float(row["part_s"])
                runs[key][row["scen_id"]] = float(row["total_s"])
    return {key: (len(runs[key]), sum(runs[key].values()),
                  {part: value / sum(parts.values()) for part, value in parts.items()})
            for key, parts in seconds.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["run", "table"])
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    if args.command == "run":
        run(args.workers)
    for status in ("solved", "timeout"):
        for (setting, map_name, agents), (runs, total, parts) in shares(status=status).items():
            text = "  ".join(f"{part} {100 * share:.1f}%" for part, share in parts.items())
            print(f"{setting:12} {map_name:23} {agents:3} agents  {runs:2} {status}  {total:7.2f} s  {text}")


if __name__ == "__main__":
    main()
