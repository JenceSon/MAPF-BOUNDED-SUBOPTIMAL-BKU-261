import pytest

pytest.importorskip("matplotlib")
pytest.importorskip("PIL")

from PIL import Image

from M1 import solve_cbs
from M1.animate import DEMO, animate_cbs, animate_paths, cbs_steps, main, position, tree_layout


def test_position_moves_in_a_straight_line_between_time_steps():
    path = [(0, 0), (0, 1), (1, 1)]
    assert position(path, 0) == (0, 0)
    assert position(path, 0.5) == (0, 0.5)
    assert position(path, 1.25) == (0.25, 1)


def test_position_stays_on_the_last_cell_after_the_path_ends():
    path = [(0, 0), (0, 1)]
    assert position(path, 1) == (0, 1) and position(path, 7.5) == (0, 1)


def test_tree_layout_puts_leaves_left_to_right_and_parents_in_the_middle():
    place = tree_layout({0: None, 1: 0, 2: 0, 3: 1, 4: 1})
    assert place[3] == (0.0, 2) and place[4] == (1.0, 2) and place[2] == (2.0, 1)
    assert place[1] == (0.5, 1) and place[0] == (1.25, 0)


def test_tree_layout_of_a_single_node():
    assert tree_layout({0: None}) == {0: (0.0, 0)}


def test_cbs_steps_follow_the_search():
    _, stats = solve_cbs(*DEMO, trace=True)
    steps = cbs_steps(stats["trace"])
    assert len(steps) == stats["hl_expanded"] + 1
    assert steps[0]["node"] == 0 and steps[0]["done"] == [] and list(steps[0]["nodes"]) == [0]
    assert len(steps[0]["after"]) == 3  # the root and its two children
    assert steps[-1]["conflict"] is None and steps[-1]["nodes"][steps[-1]["node"]]["conflicts"] == []
    assert steps[-1]["done"] == [step["node"] for step in steps[:-1]]
    assert len(steps[-1]["after"]) == stats["hl_generated"]


def test_cbs_steps_with_bypass_keep_one_node_per_number():
    def bypass(node, child):
        return child.cost == node.cost and len(child.conflicts) < len(node.conflicts)

    grid, starts, goals = ["...", "...", "..."], [(0, 0), (0, 2)], [(2, 2), (2, 0)]
    _, stats = solve_cbs(grid, starts, goals, bypass=bypass, trace=True)
    assert any(event["event"] == "bypass" for event in stats["trace"])
    steps = cbs_steps(stats["trace"])
    final = steps[-1]["nodes"][steps[-1]["node"]]
    assert final["conflicts"] == [] and final["cost"] == stats["soc"]


def test_animate_paths_writes_a_gif(tmp_path):
    paths, _ = solve_cbs(*DEMO)
    out = tmp_path / "paths.gif"
    frames = animate_paths(DEMO[0], paths, out, title="test", fps=5, frames_per_step=2)
    assert frames == 4 * 2 + 1 + 5
    with Image.open(out) as image:
        assert image.n_frames > 1


def test_animate_cbs_writes_a_gif_and_a_picture(tmp_path):
    _, stats = solve_cbs(*DEMO, trace=True)
    assert animate_cbs(DEMO[0], stats["trace"], tmp_path / "cbs.gif", seconds_per_step=0.5) == 5
    assert animate_cbs(DEMO[0], stats["trace"], tmp_path / "cbs.png") == 1
    with Image.open(tmp_path / "cbs.gif") as image:
        assert image.n_frames == 5
    assert (tmp_path / "cbs.png").stat().st_size > 1000


def test_animate_cbs_needs_a_trace(tmp_path):
    with pytest.raises(ValueError):
        animate_cbs(DEMO[0], [], tmp_path / "cbs.gif")


def test_command_line(tmp_path, capsys):
    assert main(["paths", "--demo", "--out", str(tmp_path / "demo.gif")]) == 0
    assert "sum of costs 6" in capsys.readouterr().out
    assert (tmp_path / "demo.gif").exists()
    with pytest.raises(SystemExit):
        main(["paths", "--out", str(tmp_path / "x.gif")])  # neither --demo nor --map
