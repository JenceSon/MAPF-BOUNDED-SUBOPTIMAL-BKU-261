"""Reader for the MovingAI MAPF benchmark: maps, scenario files and instances.

What the solvers get (the team's shared interface):
- grid: a list of strings, one per row, using only '.' (free) and '@' (blocked);
- a cell is (row, col), with row 0 at the top and col 0 on the left;
- starts and goals: one cell per agent.

A scenario file lists (start, goal) pairs. The instance with k agents is the
first k lines of the file, so one file gives one instance per agent count.

Careful: the files give positions as x then y, i.e. (col, row), and the map
size as width then height. This reader turns them into (row, col).
"""

from pathlib import Path
from typing import NamedTuple

DATA_DIR = Path(__file__).resolve().parent / "data"

FREE, BLOCKED = ".", "@"
# MovingAI map characters that can be walked on: '.' and 'G' are plain ground,
# 'S' is swamp. Everything else ('@', 'O', 'T' trees, 'W' water) is blocked.
PASSABLE = frozenset(".GS")

Cell = tuple[int, int]


class BenchmarkError(ValueError):
    """A benchmark file is malformed, or does not fit what was asked of it."""


class Scenario(NamedTuple):
    map_name: str   # file name of the map the scenario was made for
    width: int
    height: int
    tasks: list     # one (start, goal) pair per agent, in file order; cells are (row, col)


def map_path(map_name, data_dir=DATA_DIR):
    return Path(data_dir) / "maps" / f"{map_name}.map"


def scenario_path(map_name, scen_set, scen_id, data_dir=DATA_DIR):
    """scen_set is "random" or "even"; scen_id is 1..25."""
    return Path(data_dir) / f"scen-{scen_set}" / f"{map_name}-{scen_set}-{scen_id}.scen"


def load_map(path):
    """The map as a list of row strings made of '.' (free) and '@' (blocked)."""
    path = Path(path)
    lines = path.read_text().splitlines()
    while lines and not lines[-1].strip():
        lines.pop()
    header = {}
    for line in lines[:4]:
        key, _, value = line.strip().partition(" ")
        header[key] = value
    try:
        height, width = int(header["height"]), int(header["width"])
    except (KeyError, ValueError):
        raise BenchmarkError(f"{path.name}: the header must give 'height N' and 'width N'") from None
    if "type" not in header or len(lines) < 4 or lines[3].strip() != "map":
        raise BenchmarkError(f"{path.name}: the header must be 4 lines: type, height, width, map")
    rows = lines[4:]
    if len(rows) != height:
        raise BenchmarkError(f"{path.name}: expected {height} rows, found {len(rows)}")
    for r, row in enumerate(rows):
        if len(row) != width:
            raise BenchmarkError(f"{path.name}: row {r} has {len(row)} cells, expected {width}")
    return ["".join(FREE if ch in PASSABLE else BLOCKED for ch in row) for row in rows]


def load_scenario(path):
    """All (start, goal) pairs of a scenario file, as (row, col) cells."""
    path = Path(path)
    lines = path.read_text().splitlines()
    if not lines or not lines[0].startswith("version"):
        raise BenchmarkError(f"{path.name}: the first line must be 'version 1'")
    described = None  # (map name, width, height), the same on every line
    tasks = []
    for number, line in enumerate(lines[1:], start=2):
        if not line.strip():
            continue
        fields = line.split()
        if len(fields) != 9:
            raise BenchmarkError(f"{path.name} line {number}: expected 9 fields, found {len(fields)}")
        # bucket, map, width, height, start x, start y, goal x, goal y, optimal length.
        # The last field is a path length with diagonal moves: of no use for 4-direction moves.
        try:
            width, height, sx, sy, gx, gy = (int(f) for f in fields[2:8])
        except ValueError:
            raise BenchmarkError(f"{path.name} line {number}: sizes and positions must be whole numbers") from None
        if described is None:
            described = (fields[1], width, height)
        elif described != (fields[1], width, height):
            raise BenchmarkError(f"{path.name} line {number}: names a different map than the lines before")
        tasks.append(((sy, sx), (gy, gx)))  # (x, y) in the file -> (row, col)
    if described is None:
        raise BenchmarkError(f"{path.name}: the file lists no agents")
    return Scenario(*described, tasks)


def load_instance(map_file, scen_file, agents):
    """(grid, starts, goals) for the first `agents` lines of a scenario file."""
    map_file, scen_file = Path(map_file), Path(scen_file)
    grid = load_map(map_file)
    scenario = load_scenario(scen_file)
    if scenario.map_name != map_file.name:
        raise BenchmarkError(f"{scen_file.name} was made for {scenario.map_name}, not {map_file.name}")
    if (scenario.height, scenario.width) != (len(grid), len(grid[0])):
        raise BenchmarkError(f"{scen_file.name}: map size {scenario.width}x{scenario.height} "
                             f"does not match {map_file.name} ({len(grid[0])}x{len(grid)})")
    if not 1 <= agents <= len(scenario.tasks):
        raise BenchmarkError(f"asked for {agents} agents, but {scen_file.name} gives 1 to {len(scenario.tasks)}")

    def is_free(cell):
        row, col = cell
        return 0 <= row < len(grid) and 0 <= col < len(grid[0]) and grid[row][col] == FREE

    starts = [start for start, _ in scenario.tasks[:agents]]
    goals = [goal for _, goal in scenario.tasks[:agents]]
    for what, cells in (("start", starts), ("goal", goals)):
        seen = {}
        for agent, cell in enumerate(cells):
            if not is_free(cell):
                raise BenchmarkError(f"{scen_file.name} agent {agent}: {what} {cell} is not a free cell")
            if cell in seen:
                raise BenchmarkError(f"{scen_file.name}: agents {seen[cell]} and {agent} have the same {what} {cell}")
            seen[cell] = agent
    return grid, starts, goals
