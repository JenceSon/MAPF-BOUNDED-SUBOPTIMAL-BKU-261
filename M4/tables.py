"""Numbers behind the tables of report sections 5.2 (costs) to 5.6 (scaling).

    python -m M4.tables                     # reads M4/results/main
    python -m M4.tables M4/results/main ablation gap

Needs only the standard library. A run that was not solved counts as the full
time limit. Means of costs and node counts are taken over the instances that
every compared setting solved, as in M4/stats.py.
"""

import csv
import json
import math
import sys
from pathlib import Path
from statistics import mean, median

EPS = 1e-6
CBS, PC = "CBS", "CBS+PC"
RANDOM, WAREHOUSE = "random-32-32-20", "warehouse-10-20-10-2-1"
W_VALUES = ("1.01", "1.05", "1.1", "1.2")
BOUNDED = [f"{name} w={w}" for name in ("ECBS", "EECBS") for w in W_VALUES]


class Results:
    """runs.csv, indexed by (setting, map, agents, scenario)."""

    def __init__(self, folder):
        csv.field_size_limit(min(sys.maxsize, 2**31 - 1))  # sys.maxsize overflows a C long on Windows
        self.runs = {}
        with open(Path(folder) / "runs.csv", newline="") as file:
            for row in csv.DictReader(file):
                for column in ("soc", "makespan", "lb", "hl_expanded", "wall_s", "timeout",
                               "ll_expanded", "peak_mem_mb"):
                    row[column] = float(row[column]) if row[column] else None
                row["solver_stats"] = json.loads(row["solver_stats"] or "{}")
                key = row["setting"], row["map"], int(row["agents"]), int(row["scen_id"])
                self.runs[key] = row
        self.settings = list(dict.fromkeys(key[0] for key in self.runs))
        self.instances = list(dict.fromkeys(key[1:] for key in self.runs))
        self.maps = list(dict.fromkeys(key[0] for key in self.instances))

    def levels(self, map_name):
        return sorted({agents for name, agents, _ in self.instances if name == map_name})

    def at(self, map_name, agents=None):
        return [i for i in self.instances if i[0] == map_name and agents in (None, i[1])]

    def get(self, setting, instance, column):
        return self.runs[(setting, *instance)][column]

    def solved(self, setting, instance):
        return self.get(setting, instance, "status") == "solved"

    def common(self, settings, instances):
        return [i for i in instances if all(self.solved(s, i) for s in settings)]

    def seconds(self, setting, instance):
        column = "wall_s" if self.solved(setting, instance) else "timeout"
        return self.get(setting, instance, column)

    def optimum(self, instance):
        """The optimal cost, or None. It is known when the cheapest solution
        found equals the lower bound that one of the settings reports with it."""
        found = [self.runs[(s, *instance)] for s in self.settings if self.solved(s, instance)]
        if not found:
            return None
        best = min(run["soc"] for run in found)
        proven = any(run["soc"] == best and run["lb"] is not None and run["lb"] >= best - EPS
                     for run in found)
        return best if proven else None


def log_log_slope(xs, ys):
    """Least-squares slope of log(y) against log(x): the b of y = a * x^b."""
    xs, ys = [math.log(x) for x in xs], [math.log(y) for y in ys]
    mean_x, mean_y = mean(xs), mean(ys)
    return (sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
            / sum((x - mean_x) ** 2 for x in xs))


def costs(results):
    """5.2: mean sum-of-costs and makespan on the common instances."""
    settings = [CBS, "ECBS w=1.05", "EECBS w=1.05", "ECBS w=1.2", "EECBS w=1.2"]
    for group in (settings, settings[1:]):
        print("  common to", ", ".join(group))
        for name in results.maps:
            for agents in results.levels(name):
                shared = results.common(group, results.at(name, agents))
                if shared:
                    cells = [f"{mean(results.get(s, i, 'soc') for i in shared):.1f}/"
                             f"{mean(results.get(s, i, 'makespan') for i in shared):.1f}"
                             for s in group]
                    print(f"  {name:23} {agents:3} n={len(shared):2}", *cells)


def ablation(results):
    """5.3: CBS against CBS+PC."""
    for name in results.maps:
        for agents in results.levels(name):
            instances = results.at(name, agents)
            solved = [sum(results.solved(s, i) for i in instances) for s in (CBS, PC)]
            if not any(solved):
                continue
            both = results.common((CBS, PC), instances)
            nodes = [f"{mean(results.get(s, i, 'hl_expanded') for i in both):.1f}" if both else "-"
                     for s in (CBS, PC)]
            times = [f"{median(results.seconds(s, i) for i in instances):.3f}" for s in (CBS, PC)]
            print(f"  {name:23} {agents:3} solved {solved}  mean nodes {nodes} on {len(both)}"
                  f"  median time {times}")
    both = results.common((CBS, PC), results.instances)
    print("  solved by CBS only:", sum(results.solved(CBS, i) and not results.solved(PC, i)
                                       for i in results.instances),
          " by CBS+PC only:", sum(results.solved(PC, i) and not results.solved(CBS, i)
                                  for i in results.instances))
    for name in [*results.maps, None]:
        shared = [i for i in both if name in (None, i[0])]
        nodes = [(results.get(CBS, i, "hl_expanded"), results.get(PC, i, "hl_expanded"))
                 for i in shared]
        seconds = [sum(results.seconds(s, i) for i in shared) for s in (CBS, PC)]
        runs = [results.get(PC, i, "solver_stats") for i in results.instances
                if results.solved(PC, i) and name in (None, i[0])]
        kinds = [sum(run[f"pc_{kind}"] for run in runs)
                 for kind in ("cardinal", "semi_cardinal", "non_cardinal")]
        share = sum(run["pc_s"] for run in runs) / sum(run["runtime_s"] for run in runs)
        print(f"  {name or 'all maps':23} both {len(shared)}  nodes {sum(a for a, _ in nodes):.0f}"
              f" -> {sum(b for _, b in nodes):.0f}  fewer/same/more"
              f" {sum(b < a for a, b in nodes)}/{sum(b == a for a, b in nodes)}"
              f"/{sum(b > a for a, b in nodes)}  seconds {seconds[0]:.1f} -> {seconds[1]:.1f}"
              f"  conflicts split {[f'{100 * k / sum(kinds):.0f}%' for k in kinds]}"
              f"  extra work {100 * share:.1f}%")
    heavy = [i for i in results.instances if (results.get(PC, i, "peak_mem_mb") or 0) > 500]
    print("  CBS+PC runs above 500 MB:", len(heavy),
          " of them solved:", sum(results.solved(PC, i) for i in heavy))


def weights(results):
    """5.4: effect of w."""
    shared = results.common(BOUNDED, results.instances)
    print(f"  {len(shared)} instances solved by every setting with w > 1")
    for setting in results.settings:
        if "ECBS" not in setting:
            continue
        solved = [sum(results.solved(setting, i) for i in results.at(name))
                  for name in results.maps]
        text = f"  {setting:13} solved {solved} = {sum(solved)}"
        if setting in BOUNDED:
            ratio = mean(results.get(setting, i, "soc") / results.get(setting, i, "lb")
                         for i in shared)
            text += f"  mean cost/lb {ratio:.4f}"
        last = [f"{median(results.seconds(setting, i) for i in results.at(name, n)):.2f}"
                for name in results.maps for n in results.levels(name)[-1:]]
        print(text, " median time at the largest level", last)
    for name, agents in ((RANDOM, 40), (WAREHOUSE, 80)):
        for w in W_VALUES[1:]:
            shown, instances = f"ECBS w={w}", results.at(name, agents)
            solved = results.common([shown], instances)
            nodes = median(results.get(shown, i, "hl_expanded") for i in solved)
            states = median(results.get(shown, i, "ll_expanded")
                            / results.get(shown, i, "solver_stats")["ll_calls"] for i in solved)
            seconds = median(results.seconds(shown, i) for i in instances)
            print(f"  {name} {agents} agents, {shown}: {len(solved)} solved, median nodes {nodes:.0f},"
                  f" states per low-level call {states:.0f}, time {seconds:.2f}s")


def gap(results):
    """5.5: distance to the optimum."""
    optimum = {i: results.optimum(i) for i in results.instances}
    known = [i for i, cost in optimum.items() if cost is not None]
    print(f"  optimum known on {len(known)} instances:",
          {name: sum(i[0] == name for i in known) for name in results.maps})
    both = results.common((PC, "ECBS w=1.0"), results.instances)
    print(f"  CBS+PC and ECBS w=1.0 both solved {len(both)}, same cost on",
          sum(results.get(PC, i, "soc") == results.get("ECBS w=1.0", i, "soc") for i in both))
    for setting in BOUNDED:
        solved = [i for i in results.instances if results.solved(setting, i)]
        bound = [results.get(setting, i, "soc") / results.get(setting, i, "lb") for i in solved]
        both = [i for i in solved if optimum[i] is not None]
        true = [results.get(setting, i, "soc") / optimum[i] for i in both]
        loose = [optimum[i] / results.get(setting, i, "lb") for i in both]
        print(f"  {setting:13} cost/lb mean {mean(bound):.4f} max {max(bound):.4f} n={len(bound)}"
              f" | cost/optimum mean {mean(true):.4f} max {max(true):.4f}"
              f" optimal {100 * mean(x == 1 for x in true):.0f}% n={len(true)}"
              f" | optimum/lb mean {mean(loose):.4f}")
    for name in results.maps:
        agents = results.levels(name)[-1]
        ratio = mean(results.get("ECBS w=1.2", i, "soc") / results.get("ECBS w=1.2", i, "lb")
                     for i in results.common(["ECBS w=1.2"], results.at(name, agents)))
        print(f"  ECBS w=1.2 on {name} with {agents} agents: cost/lb mean {ratio:.4f}")


def scaling(results):
    """5.6: growth with the number of agents k, as exponents of k."""
    for setting in ("ECBS w=1.2", "EECBS w=1.2"):
        for name in results.maps:
            levels = results.levels(name)

            def medians(value):
                return [median(value(i) for i in results.at(name, k)) for k in levels]
            seconds = medians(lambda i: results.seconds(setting, i))
            calls = medians(lambda i: results.get(setting, i, "solver_stats")["ll_calls"])
            states = medians(lambda i: results.get(setting, i, "ll_expanded"))
            print(f"  {setting} {name}: first half {log_log_slope(levels[:5], seconds[:5]):.2f}"
                  f"  last half {log_log_slope(levels[-5:], seconds[-5:]):.2f}"
                  f"  low-level calls, last half {log_log_slope(levels[-5:], calls[-5:]):.2f}"
                  f"  low-level states {log_log_slope(levels, states):.2f}")
            print("    ", " ".join(f"{k}:{s:.4f}" for k, s in zip(levels, seconds)))
    for setting in (CBS, PC):
        for name in results.maps:
            row = []
            for k in results.levels(name):
                nodes = median(results.get(setting, i, "hl_expanded") if results.solved(setting, i)
                               else math.inf for i in results.at(name, k))
                if nodes < math.inf:
                    seconds = median(results.seconds(setting, i) for i in results.at(name, k))
                    row.append(f"{k}:{nodes:.0f} nodes {seconds:.3f}s")
            print(f"  {setting:6} {name}:", "  ".join(row))
        big = [i for i in results.instances
               if results.solved(setting, i) and results.get(setting, i, "hl_expanded") >= 100]
        slope = log_log_slope([results.get(setting, i, "hl_expanded") for i in big],
                              [results.seconds(setting, i) for i in big])
        print(f"  {setting:6} time against nodes, {len(big)} runs with 100 nodes or more: {slope:.2f}")


SECTIONS = {"costs": costs, "ablation": ablation, "weights": weights, "gap": gap,
            "scaling": scaling}


def main(arguments):
    folder = Path(__file__).parent / "results" / "main"
    if arguments and arguments[0] not in SECTIONS:
        folder, arguments = arguments[0], arguments[1:]
    results = Results(folder)
    for name in arguments or SECTIONS:
        print(SECTIONS[name].__doc__)
        SECTIONS[name](results)


if __name__ == "__main__":
    main(sys.argv[1:])
