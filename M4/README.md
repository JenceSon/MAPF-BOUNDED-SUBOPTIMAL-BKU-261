# M4: experiments and results

Tools to run the MAPF solvers on the MovingAI benchmark, check every solution, and turn the results into tables and figures.

| File | What it does |
|---|---|
| `benchmark.py` | Reads MovingAI maps and scenario files; builds the instance with k agents |
| `validator.py` | Checks a solution independently of the solvers; recomputes sum-of-costs and makespan |
| `run_one.py` | Runs one solver on one instance and judges the result |
| `run_batch.py` | Runs a whole experiment from a config file, with resume and the skip rule |
| `stats.py` | Writes `summary.csv` and `wilcoxon.csv` from the runs |
| `plots.py` | Draws the figures |
| `tables.py` | Prints the numbers behind the tables of report sections 5.2 to 5.6 (standard library only) |
| `profiling.py` | Measures which part of each solver takes the time (report section 5.6) |
| `download_data.py` | Downloads the benchmark files again and checks them |
| `data/` | The benchmark files (3 maps, 150 scenario files), see `data/SOURCE.md` |
| `configs/` | Experiment configs |
| `tests/` | Unit tests |

All commands below are run from the root of the repo.

## Setup

Python 3.10 or newer. The reader, the checker and the runner use only the standard library; the tests, statistics and plots need the packages in `requirements.txt`.

```
python -m venv .venv
.venv/bin/pip install -r M4/requirements.txt
```

On Windows the second line is `.venv\Scripts\pip install -r M4/requirements.txt`. The commands below assume the environment is active (`source .venv/bin/activate`, on Windows `.venv\Scripts\activate`).

Everything here was run and tested on Linux, with Python 3.10 and 3.14. The Windows-specific parts (keeping Ctrl-C away from the solver processes) are written but have not been tried on a Windows machine.

## Check that everything is in place

```
python -m M4.download_data --check
python -m pytest M4/tests -q
```

The first line compares the 153 benchmark files with their recorded checksums and needs no network. Without `--check` it downloads the files again from MovingAI.

## Run one job

```
python -m M4.run_one --solver M2:solve_eecbs --arg w=1.2 --map random-32-32-20 --scen-set random --scen-id 1 --agents 40
```

It prints one line of JSON. This is the command to use for debugging one instance and for profiling:

```
python -m cProfile -s cumtime -m M4.run_one --solver M2:solve_eecbs --arg w=1.2 --map random-32-32-20 --scen-id 1 --agents 40
```

A solver is named `module:function`. It must have the team's shared signature `solve(grid, starts, goals, timeout, **options) -> (paths, stats)`. A new solver needs no change in M4: name it in the command or in a config file.

What M4 expects from a solver:

- `paths` is `None` when there is no solution, and `stats["status"]` then says `"timeout"` or `"no_solution"`.
- `paths[i][t]` is the cell `(row, col)` of agent i at time t.
- If `stats` has `soc`, it must be the sum over agents of the time each one reaches its goal for the last time. A solver that pads its paths with waits on the goal and reports `soc` as the sum of `len(path) - 1` is marked `invalid`.
- If `stats` has `lb`, then `lb <= soc`, and `soc <= w * lb` when the solver has a `w`.

## Run an experiment

```
python -m M4.run_batch M4/configs/smoke.json
python -m M4.stats M4/results/smoke
python -m M4.plots M4/results/smoke
```

`smoke.json` is a small test of the whole pipeline: ECBS and EECBS on the three maps, 36 runs, a few seconds. It needs M2's code on the branch.

The results go to `M4/results/<name>/` (or to `--out`):

| File | Content |
|---|---|
| `runs.csv` | one line per run |
| `environment.json` | machine, library versions and git commit of every session |
| `summary.csv` | success rate, time and cost per map, setting and agent count |
| `wilcoxon.csv` | Wilcoxon signed-rank test for every pair of settings, per map and agent count |
| `figures/` | `success_rate`, `runtime`, `suboptimality`, `nodes`, `by_w` and `maps`, each as PNG and PDF, and the `summary.csv` behind them |

### How a batch runs

- **Instances.** The instance with k agents is the first k lines of a scenario file. One file gives one instance per agent count, so 25 files give 25 instances per count.
- **Fresh process.** Every run is its own process, started with a fixed hash seed (`PYTHONHASHSEED=0`). `workers` runs go on at the same time.
- **Time limit.** The solver is given `timeout` seconds. A run still going `grace` seconds later is killed and counts as a timeout.
- **Resume.** Each finished run is appended to `runs.csv` at once. Stop the batch with Ctrl-C and start the same command again: it continues and runs nothing twice.
- **Skip rule.** On one scenario file, agent counts go up from the smallest. After the first run that is not solved, the larger counts are not run. They are written with the status `skipped` and count as failures.
- **Timing.** Running several at once makes times a little noisier. `runs.csv` records `workers` on every line; use `--workers 1` for the cleanest times.
- **One config per folder.** A results folder belongs to one config. Rows made with another time limit, another scenario set, or another solver or options under the same setting name are refused: use another `--out` folder. Adding maps, agent counts or settings to a config is fine.

### When a run failed for a reason that is not the solver's

A run whose process died without a result gets the status `error`, and the larger agent counts on that scenario are `skipped`. This happens when the system kills a process, for example because several runs at once used up the memory. Such rows stay as they are on a normal restart. To run them again:

```
python -m M4.run_batch M4/configs/smoke.json --retry-errors
```

This drops the `error` rows and the `skipped` rows after them, then continues as usual. Timeouts and invalid solutions are not run again. `python -m M4.stats` prints how many runs ended in each status and warns when there are `error` or `invalid` runs.

### Config file

```json
{
  "name": "smoke",
  "timeout": 30,
  "grace": 10,
  "workers": 2,
  "scen_set": "even",
  "scen_ids": [1, 2],
  "maps": {"random-32-32-20": [5, 10, 20]},
  "settings": [
    {"name": "EECBS w=1.2", "solver": "M2:solve_eecbs", "args": {"w": 1.2}}
  ]
}
```

`maps` gives the agent counts for each map. `scen_set` is `random` or `even`. A setting is a solver with its options; its `name` is what the tables and figures show. Mistakes in a config (a solver that cannot be loaded, an agent count a scenario file cannot give) stop the batch before it starts.

### Status of a run

| Status | Meaning |
|---|---|
| `solved` | a solution that passes every check, found within the time limit |
| `timeout` | no solution within the time limit, or one that came too late |
| `no_solution` | the solver stopped early and reported that there is no solution |
| `error` | the solver crashed, or the solver or instance could not be loaded |
| `invalid` | the solver returned a wrong solution: agents collide, a path is broken, the reported cost does not match the paths, or `lb <= soc <= w * lb` does not hold |
| `skipped` | not run, because a smaller agent count on the same scenario was not solved |

Only `solved` counts as a success.

### Columns of `runs.csv`

| Column | Meaning |
|---|---|
| `experiment`, `setting`, `solver`, `args`, `w` | what was run; `w` is copied from `args` when present |
| `map`, `scen_set`, `scen_id`, `agents` | the instance |
| `status`, `success`, `detail` | the outcome; `success` is 1 for `solved`; `detail` explains errors and invalid solutions |
| `wall_s` | seconds around the call of the solver, measured by M4 (for a run that was killed: seconds until it was killed) |
| `runtime_s` | seconds as reported by the solver |
| `soc`, `makespan` | sum-of-costs and makespan, recomputed by M4 from the paths |
| `lb`, `soc_over_lb` | the solver's lower bound, and `soc / lb` |
| `hl_expanded`, `hl_generated`, `ll_expanded`, `ll_generated` | node counts reported by the solver |
| `peak_mem_mb` | highest memory use of the run's process (empty on Windows) |
| `solver_stats` | everything the solver reported, as JSON |
| `timeout`, `workers`, `finished_at` | time limit, runs at the same time, and when the run ended |

The cost of an agent is the time step at which it reaches its goal for the last time. Waiting on the goal at the end of a path costs nothing.

### Statistics

- `time_median`, `time_q1`, `time_q3`: a run that was not solved counts as the full time limit.
- `soc_mean`, `soc_over_lb_mean`, `hl_expanded_mean`: averaged only over the instances that every setting solved (`common_instances`), so settings are compared on the same problems.
- `opt_known`, `soc_over_opt_mean`: the gap to the optimum. The optimum of an instance is known when some run, of any setting in the folder, solved it with a sum-of-costs equal to its own lower bound. CBS always does; a bounded-suboptimal solver sometimes does. `soc_over_opt_mean` is the mean of sum-of-costs / optimum over the common instances whose optimum is known, and `opt_known` is how many those are. The optimum rests on the lower bound the solver reports: M4 cannot prove a bound, it can only compare it with costs. An optimum that a cheaper solution of another setting refutes is dropped.
- `peak_mem_mb_max`: the highest memory use of one run, per map, setting and agent count. Runs with no recorded value are left out: runs the batch had to kill, and every run on Windows.
- `wilcoxon.csv`: one two-sided test per map, agent count and pair of settings, paired by scenario file. It is computed with `scipy.stats.wilcoxon` and its default arguments, so a pair with no difference in time (both settings failed) is left out of the test. Each agent count is tested on its own, because the instances of one scenario file with 20 and with 40 agents share agents and are not independent. The p-values are not corrected for the number of tests.
- `error` and `invalid` runs count as failures at the time limit, like timeouts. Check the warning the command prints.
- Cross-check: `python -m M4.stats` also compares the settings with each other on every instance. It warns when one setting reports a lower bound above the cost of a solution another setting found, because one of the two solvers is then wrong. Two optimal solvers that disagree on the cost are caught in the same way. The command prints on how many instances it could compare a cost from one setting with a bound from another.

### Figures

A figure holds at most 8 settings. Choose them, and their order in the legend, with `--settings`; `--tag` keeps several sets of figures apart:

```
python -m M4.plots M4/results/main --settings "CBS" "ECBS w=1.2" "EECBS w=1.2" --tag solvers
```

`figures/summary.csv` (or `figures/<tag>_summary.csv`) is the table behind the figures. With `--settings` it differs from the `summary.csv` of the whole folder: "instances every setting solved" then means every chosen setting.

The `nodes` figure shows the mean number of constraint-tree nodes expanded on the instances every chosen setting solved, on a log scale that can also show 0. Its axis ends on the power of ten at or above the highest point. It is left out when there is nothing to draw: no chosen setting reports node counts, or no instance was solved by every chosen setting.

The `maps` figure shows the maps of the experiment, obstacles dark, each with its size (width × height) and its share of blocked cells. It is left out when a map of the runs is not a file of the data folder.

Titles and axis labels are in English. `--language vi` writes them in Vietnamese, for the report and the slides; setting names and numbers stay as they are:

```
python -m M4.plots M4/results/main --language vi
```

`--text-scale 1.5` draws the text 1.5 times larger, for slides: the figure is made that much smaller and saved with that many more dots per inch, so the picture keeps its pixels.

A tick label on the horizontal axis that would touch its neighbour is not shown; the tick itself stays. The first and the last label of an axis are always shown.

Lines are drawn a few points to the side of each other, in legend order, so that lines with equal values do not hide each other. The step is small enough that a marker is always nearest to the agent count it belongs to. The data are not changed.

## The main experiment of the report

The report describes this experiment in words (section "Thiết lập thực nghiệm"); the commands and settings are here.

| Setting | Value |
|---|---|
| Config | `M4/configs/main.json` |
| Scenario files | the 25 `random` files of each map (`scen_set` = `random`, `scen_ids` = 1 to 25) |
| `empty-32-32` | 10, 20, 30, 40, 50, 60, 80, 100, 120, 150 agents |
| `random-32-32-20` | 10, 15, 20, 25, 30, 40, 50, 60, 80, 100, 120 agents |
| `warehouse-10-20-10-2-1` | 10, 20, 30, 40, 50, 60, 80, 100, 120, 150 agents |
| Time limit | `timeout` = 60 s, `grace` = 10 s |
| Runs at the same time | `workers` = 3 |
| Runs | 775 instances × 11 settings = 8525 |

| Setting name | Solver | Options |
|---|---|---|
| `CBS` | `M1:solve_cbs` | none |
| `CBS+PC` | `M3:solve_cbs_pc` | none |
| `ECBS w=1.0`, `w=1.01`, `w=1.05`, `w=1.1`, `w=1.2` | `M2:solve_ecbs` | `w` |
| `EECBS w=1.01`, `w=1.05`, `w=1.1`, `w=1.2` | `M2:solve_eecbs` | `w` |

It needs the code of M1, M2 and M3 on the branch. To run it again and draw every table and figure:

```
python -m M4.download_data --check
python -m M4.run_batch M4/configs/main.json
python -m M4.stats M4/results/main
python -m M4.plots M4/results/main --settings "CBS" "ECBS w=1.2" "EECBS w=1.2" --tag solvers --language vi
python -m M4.plots M4/results/main --settings "ECBS w=1.01" "ECBS w=1.05" "ECBS w=1.1" "ECBS w=1.2" "EECBS w=1.01" "EECBS w=1.05" "EECBS w=1.1" "EECBS w=1.2" --tag w --language vi
python -m M4.plots M4/results/main --settings "CBS" "CBS+PC" --tag ablation --language vi
```

The results of this run are in the repo: `M4/results/main/` holds `runs.csv`, `environment.json`, `summary.csv` and `wilcoxon.csv`, so the tables and figures can be made again without running the experiment. The run took 3 h 31 min. `M4/figures/` holds the PDF figures the report uses; they are copies of the files the `plots` commands above write to `M4/results/main/figures/` (`maps.pdf` is `solvers_maps.pdf`).

The agent counts and the number of workers were chosen on other scenario files than the ones reported: `M4/configs/pilot.json` runs the same 11 settings on the `even` files 1 to 3, and `M4/configs/pilot_one_worker.json` repeats 60 of those runs one at a time, to measure what running three at once does to the times.

## The solution checker

`validator.py` replays a solution one time step at a time and reports the faults it finds: wrong start or goal, a move of more than one cell, a cell that is not free, two agents in one cell, two agents swapping cells. A solution is valid exactly when the list is empty; when three agents meet in one cell, not every pair is listed. An agent stays on its goal after its path ends, so walking through a parked agent is caught. It shares no code with the solvers and does not use `find_conflicts`.

```python
from M4.benchmark import load_instance, map_path, scenario_path
from M4.validator import validate, sum_of_costs

grid, starts, goals = load_instance(map_path("empty-32-32"), scenario_path("empty-32-32", "random", 1), 10)
faults = validate(grid, starts, goals, paths)   # an empty list means the solution is valid
```
