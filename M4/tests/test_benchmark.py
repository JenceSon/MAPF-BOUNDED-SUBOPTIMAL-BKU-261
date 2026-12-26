import pytest

from M4.benchmark import (BenchmarkError, Scenario, load_instance, load_map, load_scenario,
                          map_path, scenario_path)

TINY_MAP = """type octile
height 3
width 4
map
..@.
.T..
GS.W
"""


def write(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text)
    return path


def scen_text(*agents, map_name="tiny.map", width=4, height=3):
    """One line per agent; an agent is (start x, start y, goal x, goal y)."""
    lines = ["version 1"]
    for sx, sy, gx, gy in agents:
        lines.append(f"0\t{map_name}\t{width}\t{height}\t{sx}\t{sy}\t{gx}\t{gy}\t1.00000000")
    return "\n".join(lines) + "\n"


def tiny_instance(tmp_path, *agents, **scen_options):
    return (write(tmp_path, "tiny.map", TINY_MAP),
            write(tmp_path, "tiny-random-1.scen", scen_text(*agents, **scen_options)))


# ---- maps

def test_load_map_marks_every_cell_as_free_or_blocked(tmp_path):
    # '.', 'G' and 'S' can be walked on; '@', 'T' and 'W' cannot.
    assert load_map(write(tmp_path, "tiny.map", TINY_MAP)) == ["..@.",
                                                             ".@..",
                                                             "...@"]


def test_load_map_rejects_a_map_with_too_few_rows(tmp_path):
    text = TINY_MAP.replace("GS.W\n", "")
    with pytest.raises(BenchmarkError, match="rows"):
        load_map(write(tmp_path, "tiny.map", text))


def test_load_map_rejects_a_row_of_the_wrong_width(tmp_path):
    text = TINY_MAP.replace(".T..", ".T.")
    with pytest.raises(BenchmarkError, match="row 1"):
        load_map(write(tmp_path, "tiny.map", text))


@pytest.mark.parametrize("broken", [
    TINY_MAP.replace("height 3", "height three"),
    TINY_MAP.replace("width 4\n", ""),
    TINY_MAP.replace("map\n", ""),
])
def test_load_map_rejects_a_broken_header(tmp_path, broken):
    with pytest.raises(BenchmarkError):
        load_map(write(tmp_path, "tiny.map", broken))


# ---- scenario files

def test_load_scenario_turns_x_y_into_row_col(tmp_path):
    # The file says: start x=3, y=0 and goal x=0, y=2; map width 4, height 3.
    path = write(tmp_path, "tiny-random-1.scen", scen_text((3, 0, 0, 2)))

    assert load_scenario(path) == Scenario(map_name="tiny.map", width=4, height=3,
                                           tasks=[((0, 3), (2, 0))])


def test_load_scenario_keeps_the_agents_in_file_order(tmp_path):
    path = write(tmp_path, "tiny-random-1.scen", scen_text((0, 0, 1, 0), (3, 0, 3, 1), (0, 1, 0, 2)))

    assert load_scenario(path).tasks == [((0, 0), (0, 1)), ((0, 3), (1, 3)), ((1, 0), (2, 0))]


def test_load_scenario_rejects_a_line_with_a_missing_field(tmp_path):
    text = "version 1\n0\ttiny.map\t4\t3\t3\t0\t0\n"
    with pytest.raises(BenchmarkError, match="line 2"):
        load_scenario(write(tmp_path, "tiny-random-1.scen", text))


def test_load_scenario_rejects_a_file_without_the_version_line(tmp_path):
    text = scen_text((3, 0, 0, 2)).replace("version 1\n", "")
    with pytest.raises(BenchmarkError, match="version"):
        load_scenario(write(tmp_path, "tiny-random-1.scen", text))


# ---- instances

def test_load_instance_takes_the_first_k_agents(tmp_path):
    map_file, scen_file = tiny_instance(tmp_path, (0, 0, 1, 0), (3, 0, 3, 1), (0, 1, 0, 2))

    grid, starts, goals = load_instance(map_file, scen_file, 2)

    assert grid == ["..@.", ".@..", "...@"]
    assert starts == [(0, 0), (0, 3)]
    assert goals == [(0, 1), (1, 3)]


@pytest.mark.parametrize("agents", [0, 4])
def test_load_instance_rejects_an_agent_count_the_file_cannot_give(tmp_path, agents):
    map_file, scen_file = tiny_instance(tmp_path, (0, 0, 1, 0), (3, 0, 3, 1), (0, 1, 0, 2))
    with pytest.raises(BenchmarkError, match="agents"):
        load_instance(map_file, scen_file, agents)


@pytest.mark.parametrize("agent, problem", [
    ((2, 0, 0, 0), "start"),   # x=2, y=0 is '@'
    ((0, 0, 1, 1), "goal"),    # x=1, y=1 is 'T'
    ((0, 0, 4, 0), "goal"),    # x=4 is outside a map of width 4
    ((0, 3, 0, 0), "start"),   # y=3 is outside a map of height 3
])
def test_load_instance_rejects_a_start_or_goal_that_is_not_a_free_cell(tmp_path, agent, problem):
    map_file, scen_file = tiny_instance(tmp_path, agent)
    with pytest.raises(BenchmarkError, match=problem):
        load_instance(map_file, scen_file, 1)


def test_load_instance_rejects_a_scenario_made_for_another_map(tmp_path):
    map_file, scen_file = tiny_instance(tmp_path, (0, 0, 1, 0), map_name="other.map")
    with pytest.raises(BenchmarkError, match="other.map"):
        load_instance(map_file, scen_file, 1)


def test_load_instance_rejects_a_scenario_made_for_another_map_size(tmp_path):
    map_file, scen_file = tiny_instance(tmp_path, (0, 0, 1, 0), width=3, height=4)
    with pytest.raises(BenchmarkError, match="size"):
        load_instance(map_file, scen_file, 1)


def test_load_instance_rejects_two_agents_with_the_same_start(tmp_path):
    map_file, scen_file = tiny_instance(tmp_path, (0, 0, 1, 0), (0, 0, 3, 1))
    with pytest.raises(BenchmarkError, match="start"):
        load_instance(map_file, scen_file, 2)


def test_load_instance_rejects_two_agents_with_the_same_goal(tmp_path):
    map_file, scen_file = tiny_instance(tmp_path, (0, 0, 1, 0), (3, 0, 1, 0))
    with pytest.raises(BenchmarkError, match="goal"):
        load_instance(map_file, scen_file, 2)


def test_load_instance_only_checks_the_agents_it_takes(tmp_path):
    # The second agent is unusable (same start as the first), but it is not asked for.
    map_file, scen_file = tiny_instance(tmp_path, (0, 0, 1, 0), (0, 0, 3, 1))

    assert load_instance(map_file, scen_file, 1)[1] == [(0, 0)]


def test_load_instance_accepts_an_agent_that_starts_on_its_goal(tmp_path):
    map_file, scen_file = tiny_instance(tmp_path, (3, 1, 3, 1))

    assert load_instance(map_file, scen_file, 1) == (["..@.", ".@..", "...@"], [(1, 3)], [(1, 3)])


# ---- the committed benchmark files

REAL_MAPS = [
    # name, height, width, free cells, agents in each "random" file (figures from the MovingAI site)
    ("empty-32-32", 32, 32, 1024, 512),
    ("random-32-32-20", 32, 32, 819, 409),
    ("warehouse-10-20-10-2-1", 63, 161, 5699, 1000),
]


@pytest.mark.parametrize("name, height, width, free, per_file", REAL_MAPS)
def test_real_map_has_the_size_and_free_cells_the_site_lists(name, height, width, free, per_file):
    grid = load_map(map_path(name))

    assert (len(grid), len(grid[0])) == (height, width)
    assert sum(row.count(".") for row in grid) == free
    assert set("".join(grid)) <= {".", "@"}


@pytest.mark.parametrize("name, height, width, free, per_file", REAL_MAPS)
def test_every_real_scenario_file_gives_a_usable_instance(name, height, width, free, per_file):
    for scen_set in ("random", "even"):
        for scen_id in range(1, 26):
            path = scenario_path(name, scen_set, scen_id)
            agents = len(load_scenario(path).tasks)
            if scen_set == "random":
                assert agents == per_file, path.name
            # Loading with every agent checks all starts and goals against the map.
            grid, starts, goals = load_instance(map_path(name), path, agents)
            assert len(starts) == len(goals) == agents


def test_scenario_path_follows_the_benchmark_file_names():
    path = scenario_path("empty-32-32", "even", 7)

    assert path.name == "empty-32-32-even-7.scen"
    assert path.parent.name == "scen-even"
    assert path.exists()
