"""Run one solver on one benchmark instance and judge the result.

    python -m M4.run_one --solver M2:solve_eecbs --arg w=1.2 \\
        --map random-32-32-20 --scen-set random --scen-id 1 --agents 40

Prints one line of JSON: the status, the time and peak memory, the costs
(recomputed from the paths) and the solver's own counters. The batch runner
(run_batch.py) starts this command once per run, each time in a fresh process.

A solver is named "module:function", for example "M2:solve_eecbs". It must
have the team's shared signature
    solve(grid, starts, goals, timeout, **options) -> (paths, stats)

Status of a run:
    solved       a solution that passes every check, found within the time limit
    timeout      no solution within the time limit (or one that came too late)
    no_solution  the solver stopped early and reported that there is no solution
    error        the solver crashed, or the solver or instance could not be loaded
    invalid      the solver returned a solution, but it is wrong: agents collide,
                 a path is broken, the reported cost does not match the paths,
                 or the cost breaks the solver's own bound (soc <= w * lb)
"""

import argparse
import contextlib
import importlib
import json
import signal
import sys
import time

from .benchmark import DATA_DIR, load_instance, map_path, scenario_path
from .validator import makespan, sum_of_costs, validate

EPS = 1e-6
COUNTERS = ("runtime_s", "lb", "hl_expanded", "hl_generated", "ll_expanded", "ll_generated")
RESULT_FIELDS = ("status", "detail", "wall_s", "peak_mem_mb", "soc", "makespan", "soc_over_lb",
                 *COUNTERS, "solver_stats")


def load_solver(spec):
    """The function named by "module:function"."""
    module_name, _, function_name = spec.partition(":")
    try:
        if not function_name:
            raise ValueError("a solver is written as module:function")
        return getattr(importlib.import_module(module_name), function_name)
    except (ImportError, AttributeError, ValueError) as error:
        raise LookupError(f"cannot load solver {spec} ({error}); "
                          f"is that member's code on this branch?") from None


def peak_memory_mb():
    """Highest memory use of this process so far, in MB; None where the
    operating system does not report it (Windows)."""
    try:
        import resource
    except ImportError:
        return None
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / 2**20 if sys.platform == "darwin" else peak / 2**10  # bytes on macOS, KB on Linux


def run_job(job):
    """Run one job in this process. `job` has the keys solver, args, map,
    scen_set, scen_id, agents, timeout and, optionally, data_dir."""
    result = dict.fromkeys(RESULT_FIELDS)
    result["detail"] = ""
    data_dir = job.get("data_dir") or DATA_DIR
    try:
        solve = load_solver(job["solver"])
        grid, starts, goals = load_instance(
            map_path(job["map"], data_dir),
            scenario_path(job["map"], job["scen_set"], job["scen_id"], data_dir), job["agents"])
    except (LookupError, OSError, ValueError) as error:
        return {**result, "status": "error", "detail": str(error)}

    began = time.perf_counter()
    try:
        # The solver gets copies, and its prints go to stderr so that stdout
        # carries nothing but the result line.
        with contextlib.redirect_stdout(sys.stderr):
            answer = solve(list(grid), list(starts), list(goals), job["timeout"], **job.get("args", {}))
    except Exception as error:  # whatever the solver raises is a failed run, not a failed batch
        answer = error
    result["wall_s"] = time.perf_counter() - began
    result["peak_mem_mb"] = peak_memory_mb()

    if isinstance(answer, Exception):
        return {**result, "status": "error", "detail": f"{type(answer).__name__}: {answer}"}
    if not (isinstance(answer, tuple) and len(answer) == 2 and isinstance(answer[1], dict)):
        return {**result, "status": "error", "detail": "the solver must return a (paths, stats) pair"}
    paths, stats = answer
    result["solver_stats"] = stats
    for name in COUNTERS:
        result[name] = stats.get(name)

    status, detail = judge(grid, starts, goals, paths, stats, job, result)
    return {**result, "status": status, "detail": detail}


def judge(grid, starts, goals, paths, stats, job, result):
    """(status, detail) of a run whose solver returned normally. Fills in the
    costs in `result` when the solution is sound."""
    late = result["wall_s"] > job["timeout"]
    if paths is None:
        reported = stats.get("status")
        if reported in ("timeout", "no_solution"):
            return reported, ""
        return ("timeout" if late else "no_solution"), ""

    try:
        faults = validate(grid, starts, goals, paths)
        soc, longest = sum_of_costs(paths), makespan(paths)
    except (TypeError, ValueError, IndexError) as error:
        return "invalid", f"the solution could not be read ({type(error).__name__}: {error})"
    if faults:
        return "invalid", f"{len(faults)} fault(s) in the solution; first: {faults[0].text}"
    if stats.get("soc") is not None and stats["soc"] != soc:
        return "invalid", f"the solver reports sum-of-costs {stats['soc']}, but its paths cost {soc}"

    lb = stats.get("lb")
    w = job.get("args", {}).get("w", stats.get("w"))
    if lb is not None:
        if lb > soc + EPS:
            return "invalid", f"the reported lower bound {lb} is above the cost {soc}"
        if w is not None and soc > w * lb + EPS:
            return "invalid", f"cost {soc} is above w x lower bound = {w} x {lb}"
        result["soc_over_lb"] = soc / lb if lb > 0 else 1.0
    result["soc"], result["makespan"] = soc, longest
    if late:
        return "timeout", "a solution was found, but after the time limit"
    return "solved", ""


def parse_option(text):
    """"w=1.2" -> ("w", 1.2). Values are read as JSON where possible."""
    key, _, value = text.partition("=")
    try:
        return key, json.loads(value)
    except ValueError:
        return key, value


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run one solver on one benchmark instance.")
    parser.add_argument("--solver", required=True, help='module:function, e.g. "M2:solve_eecbs"')
    parser.add_argument("--arg", action="append", default=[], metavar="KEY=VALUE",
                        help="an option for the solver, e.g. w=1.2 (repeatable)")
    parser.add_argument("--map", required=True, help="map name, e.g. random-32-32-20")
    parser.add_argument("--scen-set", default="random", choices=("random", "even"))
    parser.add_argument("--scen-id", type=int, required=True, help="scenario file number, 1..25")
    parser.add_argument("--agents", type=int, required=True, help="use the first AGENTS lines of the file")
    parser.add_argument("--timeout", type=float, default=60.0, help="time limit in seconds")
    parser.add_argument("--data-dir", default=None, help="benchmark folder (default: M4/data)")
    parser.add_argument("--kill-after", type=int, default=None, metavar="SECONDS",
                        help="end this process after SECONDS, even if the solver ignores its time limit")
    args = parser.parse_args(argv)

    if args.kill_after and hasattr(signal, "SIGALRM"):
        signal.alarm(args.kill_after)  # the default action of the alarm signal ends the process
    result = run_job({"solver": args.solver, "args": dict(parse_option(a) for a in args.arg),
                      "map": args.map, "scen_set": args.scen_set, "scen_id": args.scen_id,
                      "agents": args.agents, "timeout": args.timeout, "data_dir": args.data_dir})
    print(json.dumps(result, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
