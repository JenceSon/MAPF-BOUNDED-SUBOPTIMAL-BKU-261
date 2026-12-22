"""Run a whole experiment: every solver setting on every map, scenario file
and agent count of a config file.

    python -m M4.run_batch M4/configs/smoke.json
    python -m M4.run_batch M4/configs/smoke.json --out M4/results/smoke --workers 4

How it works:
- Every run is a fresh process (python -m M4.run_one ...). A run that is still
  going `grace` seconds after the time limit is killed and counts as a timeout.
- `workers` runs go on at the same time.
- Each finished run is appended to <out>/runs.csv at once. Stopping the batch
  (Ctrl-C) and starting the same command again continues where it stopped.
- Skip rule: on one scenario file, agent counts go up from the smallest. After
  the first run that is not solved, the larger counts are not run; they are
  written with the status "skipped" and count as failures.
- <out>/environment.json records the machine and library versions of every session.

Config file (JSON):
    name       name of the experiment
    timeout    time limit of one run, in seconds
    grace      seconds a run may overstay before it is killed (default 10)
    workers    runs at the same time (default 1)
    scen_set   "random" or "even"
    scen_ids   scenario file numbers, e.g. [1, 2, ..., 25]
    maps       {map name: [agent counts]}
    settings   [{"name": ..., "solver": "module:function", "args": {...}}]
"""

import argparse
import csv
import datetime
import io
import json
import math
import os
import platform
import signal
import subprocess
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from importlib import metadata
from pathlib import Path

from .benchmark import DATA_DIR, load_instance, map_path, scenario_path
from .run_one import load_solver

REPO_ROOT = Path(__file__).resolve().parent.parent

KEY = ("setting", "map", "scen_set", "scen_id", "agents")  # what identifies a run
MEASURED = ("status", "success", "wall_s", "runtime_s", "soc", "makespan", "lb", "soc_over_lb",
            "hl_expanded", "hl_generated", "ll_expanded", "ll_generated", "peak_mem_mb",
            "detail", "solver_stats")
COLUMNS = ("experiment", "setting", "solver", "args", "w", "map", "scen_set", "scen_id", "agents",
           *MEASURED, "timeout", "workers", "finished_at")


class ConfigError(ValueError):
    """The config file, or the results folder it points at, cannot be used."""


# ---- the config

def load_config(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError) as error:
        raise ConfigError(f"cannot read {path}: {error}") from None


def check_config(config, data_dir):
    """Find mistakes now, not hours into the batch."""
    for key in ("name", "timeout", "scen_set", "scen_ids", "maps", "settings"):
        if key not in config:
            raise ConfigError(f"the config has no '{key}'")
    names = [setting["name"] for setting in config["settings"]]
    twice = sorted({name for name in names if names.count(name) > 1})
    if twice:
        raise ConfigError(f"setting names must differ; used twice: {', '.join(twice)}")
    problems = []
    for setting in config["settings"]:
        try:
            load_solver(setting["solver"])
        except LookupError as error:
            problems.append(str(error))
    for map_name, counts in config["maps"].items():
        for scen_id in config["scen_ids"]:
            try:  # the largest count is the one that may ask for too much
                load_instance(map_path(map_name, data_dir),
                              scenario_path(map_name, config["scen_set"], scen_id, data_dir), max(counts))
            except (OSError, ValueError) as error:
                problems.append(str(error))
    if problems:
        raise ConfigError("; ".join(problems))


def chains(config):
    """One chain per (map, scenario file, setting): its agent counts, smallest first."""
    return [(setting, map_name, scen_id, sorted(set(counts)))
            for map_name, counts in config["maps"].items()
            for scen_id in config["scen_ids"]
            for setting in config["settings"]]


# ---- the results file

def key_of(row):
    return tuple(str(row[column]) for column in KEY)


class ResultsFile:
    """runs.csv: one line per run, written as soon as the run is finished."""

    def __init__(self, path):
        self.path = Path(path)
        self.lock = threading.Lock()
        self.rows = {}  # key -> row, for every run already on file
        self.path.parent.mkdir(parents=True, exist_ok=True)
        text = self._read_text()
        if not text.endswith("\n"):
            # The batch died while writing a row: drop the unfinished last line.
            text = text[:text.rfind("\n") + 1]
            self._write_text(text)
        if not text:
            self._write_text(",".join(COLUMNS) + "\n")
            return
        reader = csv.DictReader(io.StringIO(text))
        if tuple(reader.fieldnames) != COLUMNS:
            raise ConfigError(f"{self.path} has other columns than this runner writes; use another --out folder")
        for row in reader:
            self.rows[key_of(row)] = row

    def _read_text(self):
        if not self.path.exists():
            return ""
        with open(self.path, newline="") as file:
            return file.read()

    def _write_text(self, text):
        with open(self.path, "w", newline="") as file:
            file.write(text)

    def get(self, key):
        with self.lock:
            return self.rows.get(key)

    def add(self, row):
        # Line breaks are removed so that one run is always exactly one line.
        row = {column: " ".join(str(row[column]).split()) for column in COLUMNS}
        with self.lock, open(self.path, "a", newline="") as file:
            csv.writer(file, lineterminator="\n").writerow(row[column] for column in COLUMNS)
            self.rows[key_of(row)] = row


def make_row(config, setting, map_name, scen_id, agents, result, workers):
    args = setting.get("args", {})
    row = dict.fromkeys(COLUMNS, "")
    row.update(experiment=config["name"], setting=setting["name"], solver=setting["solver"],
               args=json.dumps(args, sort_keys=True), w=args.get("w", ""), map=map_name,
               scen_set=config["scen_set"], scen_id=scen_id, agents=agents,
               timeout=config["timeout"], workers=workers,
               finished_at=datetime.datetime.now().isoformat(timespec="seconds"))
    for column in MEASURED:
        value = result.get(column)
        if isinstance(value, float):
            value = round(value, 6)
        if value is not None:
            row[column] = value
    row["success"] = 1 if result["status"] == "solved" else 0
    if result.get("solver_stats"):
        row["solver_stats"] = json.dumps(result["solver_stats"], sort_keys=True, default=str)
    return row


# ---- the machine

def cpu_model():
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


def memory_gb():
    try:
        return round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1)
    except (AttributeError, ValueError, OSError):
        return None


def git(*arguments):
    try:
        done = subprocess.run(["git", *arguments], cwd=REPO_ROOT, capture_output=True, text=True)
    except OSError:
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def library_version(name):
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def environment(config, workers):
    return {
        "started_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "experiment": config["name"], "timeout": config["timeout"], "workers": workers,
        "platform": platform.platform(), "cpu": cpu_model(), "cpu_count": os.cpu_count(),
        "memory_gb": memory_gb(), "python": platform.python_version(),
        "libraries": {name: library_version(name) for name in ("numpy", "pandas", "matplotlib", "scipy")},
        "git_commit": git("rev-parse", "HEAD"),
        "git_uncommitted_changes": bool(git("status", "--porcelain")),
    }


def record_environment(path, config, workers):
    sessions = json.loads(path.read_text()) if path.exists() else []
    sessions.append(environment(config, workers))
    path.write_text(json.dumps(sessions, indent=2) + "\n")


# ---- running

class Batch:
    def __init__(self, config, results, workers, data_dir, echo):
        self.config, self.results, self.workers = config, results, workers
        self.data_dir, self.echo = data_dir, echo
        self.grace = config.get("grace", 10)
        self.stop = threading.Event()   # set when the batch is interrupted
        self.running = set()            # the solver processes alive right now
        self.running_lock = threading.Lock()
        self.count_lock = threading.Lock()
        self.written = 0
        self.todo = sum(1 for setting, map_name, scen_id, counts in chains(config) for agents in counts
                        if results.get(self.key(setting, map_name, scen_id, agents)) is None)

    def key(self, setting, map_name, scen_id, agents):
        return key_of({"setting": setting["name"], "map": map_name, "scen_set": self.config["scen_set"],
                       "scen_id": scen_id, "agents": agents})

    def run_child(self, setting, map_name, scen_id, agents):
        """One run in a fresh process. None if the batch was interrupted."""
        timeout = self.config["timeout"]
        command = [sys.executable, "-m", "M4.run_one", "--solver", setting["solver"],
                   "--map", map_name, "--scen-set", self.config["scen_set"], "--scen-id", str(scen_id),
                   "--agents", str(agents), "--timeout", str(timeout), "--data-dir", self.data_dir,
                   "--kill-after", str(math.ceil(timeout + self.grace) + 5)]
        for name, value in setting.get("args", {}).items():
            command += ["--arg", f"{name}={json.dumps(value)}"]
        # A fixed hash seed makes every run of the same job behave the same.
        child_env = {**os.environ, "PYTHONHASHSEED": "0"}
        with self.running_lock:
            if self.stop.is_set():
                return None
            # Its own session: Ctrl-C in the terminal reaches this batch only,
            # which then stops the runs itself and records nothing for them.
            process = subprocess.Popen(command, cwd=REPO_ROOT, env=child_env, text=True,
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                       start_new_session=True)
            self.running.add(process)
        began = time.perf_counter()
        try:
            output, errors = process.communicate(timeout=timeout + self.grace)
            killed = False
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()
            killed = True
        finally:
            with self.running_lock:
                self.running.discard(process)
        if self.stop.is_set():
            return None
        if killed:
            return {"status": "timeout", "wall_s": time.perf_counter() - began,
                    "detail": f"killed: still running {self.grace} s after the time limit"}
        try:
            return json.loads(output.strip().splitlines()[-1])
        except (ValueError, IndexError):
            last_words = (errors.strip().splitlines() or ["no output"])[-1]
            return {"status": "error",
                    "detail": f"the run ended with exit code {process.returncode}: {last_words}"}

    def run_chain(self, setting, map_name, scen_id, counts):
        """One setting on one scenario file, agent counts from the smallest up."""
        failed_at = None
        for agents in counts:
            on_file = self.results.get(self.key(setting, map_name, scen_id, agents))
            if on_file is not None:
                status = on_file["status"]
            elif failed_at is not None:
                status = "skipped"
                self.write(setting, map_name, scen_id, agents, {
                    "status": status, "detail": f"not run: not solved with {failed_at} agents on this scenario"})
            else:
                result = self.run_child(setting, map_name, scen_id, agents)
                if result is None:
                    return
                status = result["status"]
                self.write(setting, map_name, scen_id, agents, result)
            if status != "solved" and failed_at is None:
                failed_at = agents

    def write(self, setting, map_name, scen_id, agents, result):
        self.results.add(make_row(self.config, setting, map_name, scen_id, agents, result, self.workers))
        with self.count_lock:
            self.written += 1
            took = f" in {result['wall_s']:.2f} s" if result.get("wall_s") is not None else ""
            self.echo(f"[{self.written}/{self.todo}] {setting['name']} | {map_name} "
                      f"{self.config['scen_set']}-{scen_id} | {agents} agents | {result['status']}{took}")

    def run(self):
        pool = ThreadPoolExecutor(max_workers=self.workers)
        futures = [pool.submit(self.run_chain, *chain) for chain in chains(self.config)]
        try:
            for future in futures:
                future.result()
        except BaseException:
            self.stop.set()
            with self.running_lock:
                for process in self.running:
                    process.kill()
            raise
        finally:
            pool.shutdown(wait=True, cancel_futures=True)


def say(line):
    """Print a progress line at once, also when the output goes to a file."""
    print(line, flush=True)


def run_batch(config, out_dir, workers=None, data_dir=None, echo=say):
    """Run every job of `config` that is not yet in <out_dir>/runs.csv."""
    out_dir = Path(out_dir)
    data_dir = str(Path(data_dir or DATA_DIR).resolve())
    check_config(config, data_dir)
    workers = int(workers or config.get("workers", 1))
    results = ResultsFile(out_dir / "runs.csv")
    for row in results.rows.values():
        if float(row["timeout"]) != float(config["timeout"]):
            raise ConfigError(f"{results.path} was made with a time limit of {row['timeout']} s, the config "
                              f"says {config['timeout']} s; use another --out folder")
    record_environment(out_dir / "environment.json", config, workers)
    batch = Batch(config, results, workers, data_dir, echo)
    echo(f"{batch.todo} runs to do, {workers} at a time; results in {results.path}")
    batch.run()
    statuses = Counter(results.get(batch.key(setting, map_name, scen_id, agents))["status"]
                       for setting, map_name, scen_id, counts in chains(config) for agents in counts)
    echo("done: " + ", ".join(f"{count} {status}" for status, count in sorted(statuses.items())))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run every job of an experiment config.")
    parser.add_argument("config", help="config file, e.g. M4/configs/smoke.json")
    parser.add_argument("--out", default=None, help="results folder (default: M4/results/<name>)")
    parser.add_argument("--workers", type=int, default=None, help="runs at the same time (default: from the config)")
    parser.add_argument("--data-dir", default=None, help="benchmark folder (default: M4/data)")
    args = parser.parse_args(argv)

    def interrupt(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupt)  # a plain `kill` stops the batch as cleanly as Ctrl-C
    try:
        config = load_config(args.config)
        out_dir = args.out or REPO_ROOT / "M4" / "results" / str(config.get("name", "experiment"))
        run_batch(config, out_dir, workers=args.workers, data_dir=args.data_dir)
    except ConfigError as error:
        print(f"cannot start: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("stopped; run the same command again to continue", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
