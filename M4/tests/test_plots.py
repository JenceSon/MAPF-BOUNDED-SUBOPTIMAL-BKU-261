import subprocess
import sys

import pandas as pd
import pytest

from M4.plots import (TEXTS, draw_figures, make_figures, plot_by_w, plot_maps, plot_nodes, plot_runtime,
                      plot_success, plot_suboptimality)
from M4.stats import load_runs, summarise
from .helpers import make_data_dir
from .test_stats import run_row, runs_file


def rows_for(setting, solver, w, map_name, outcomes):
    """outcomes: {agents: [(status, wall_s, soc, lb), ...]} with one entry per scenario."""
    rows = []
    for agents, results in outcomes.items():
        for scen_id, (status, wall_s, soc, lb) in enumerate(results, start=1):
            row = run_row(setting, scen_id, status, wall_s, soc=soc, lb=lb, agents=agents, map_name=map_name)
            row.update(solver=solver, w=w)
            rows.append(row)
    return rows


OK, FAIL = "solved", "timeout"


@pytest.fixture
def folder(tmp_path):
    """Two solvers at w = 1.1 and 1.2 on two maps; two scenarios per point."""
    rows = []
    for map_name in ("alpha", "beta"):
        rows += rows_for("ECBS w=1.1", "M2:solve_ecbs", 1.1, map_name, {
            10: [(OK, 1.0, 110, 100), (OK, 3.0, 105, 100)],
            20: [(OK, 8.0, 220, 200), (FAIL, 60.0, "", 190)]})
        rows += rows_for("ECBS w=1.2", "M2:solve_ecbs", 1.2, map_name, {
            10: [(OK, 0.5, 120, 100), (OK, 1.5, 110, 100)],
            20: [(OK, 2.0, 240, 200), (OK, 4.0, 230, 200)]})
        rows += rows_for("EECBS w=1.1", "M2:solve_eecbs", 1.1, map_name, {
            10: [(OK, 0.4, 108, 100), (OK, 0.6, 104, 100)],
            20: [(OK, 1.0, 216, 200), (OK, 3.0, 212, 200)]})
        rows += rows_for("EECBS w=1.2", "M2:solve_eecbs", 1.2, map_name, {
            10: [(OK, 0.2, 115, 100), (OK, 0.4, 111, 100)],
            20: [(FAIL, 60.0, "", 200), (FAIL, 60.0, "", 200)]})
    runs_file(tmp_path, rows)
    return tmp_path


def tables(folder):
    runs = load_runs(folder / "runs.csv")
    return runs, summarise(runs)


def line(axes, label):
    found = [artist for artist in axes.get_lines() if artist.get_label() == label]
    assert len(found) == 1, [artist.get_label() for artist in axes.get_lines()]
    return found[0]


def points(axes, label):
    """The (x values, y values) of a line, after checking the panel really shows them."""
    artist = line(axes, label)
    xs, ys = list(artist.get_xdata()), [round(float(y), 6) for y in artist.get_ydata()]
    (left, right), (bottom, top) = axes.get_xlim(), axes.get_ylim()
    assert all(left <= x <= right for x in xs), (label, xs, (left, right))
    assert all(bottom <= y <= top for y in ys), (label, ys, (bottom, top))
    return xs, ys


SETTINGS = ["ECBS w=1.1", "ECBS w=1.2", "EECBS w=1.1", "EECBS w=1.2"]


# ---- what each figure shows

def test_success_figure_has_a_panel_per_map_and_a_line_per_setting(folder):
    figure = plot_success(tables(folder)[1], SETTINGS)

    assert [axes.get_title(loc="left") for axes in figure.axes] == ["alpha", "beta"]
    for axes in figure.axes:
        assert points(axes, "ECBS w=1.1") == ([10, 20], [100.0, 50.0])     # percent solved
        assert points(axes, "EECBS w=1.2") == ([10, 20], [100.0, 0.0])
        assert axes.get_ylim() == (-5.0, 105.0)


def test_runtime_figure_shows_the_median_time_on_log_log_axes(folder):
    figure = plot_runtime(tables(folder)[1], SETTINGS, time_limit=60)

    axes = figure.axes[0]
    assert (axes.get_xscale(), axes.get_yscale()) == ("log", "log")
    assert points(axes, "ECBS w=1.1") == ([10, 20], [2.0, 34.0])   # medians of (1, 3) and (8, 60)
    assert points(axes, "EECBS w=1.2") == ([10, 20], [0.3, 60.0])


def test_runtime_figure_marks_the_time_limit(folder):
    figure = plot_runtime(tables(folder)[1], SETTINGS, time_limit=60)

    limit = line(figure.axes[0], "_time limit")
    assert set(limit.get_ydata()) == {60}
    assert limit.get_linestyle() != "-"
    assert "time limit 60 s" in [text.get_text() for text in figure.axes[0].texts]


def test_suboptimality_figure_shows_mean_cost_over_lower_bound_on_common_instances(folder):
    figure = plot_suboptimality(tables(folder)[1], SETTINGS)

    # With 10 agents every setting solved both scenarios; with 20 agents no
    # scenario was solved by all four settings, so there is nothing to plot there.
    assert points(figure.axes[0], "ECBS w=1.1") == ([10], [1.075])      # mean of 1.10 and 1.05
    assert points(figure.axes[0], "EECBS w=1.2") == ([10], [1.13])      # mean of 1.15 and 1.11
    assert figure.axes[0].get_ylim()[0] == 1.0                           # the axis starts at "optimal"


def test_by_w_figure_has_a_line_per_solver_over_the_w_values(folder):
    figure = plot_by_w(tables(folder)[0], SETTINGS)

    success, cost = figure.axes[0], figure.axes[2]   # top row: success; bottom row: cost; first map
    assert points(success, "ECBS") == ([1.1, 1.2], [75.0, 100.0])   # 3 of 4 runs, then 4 of 4
    assert points(success, "EECBS") == ([1.1, 1.2], [100.0, 50.0])
    assert points(cost, "ECBS") == ([1.1, 1.2], [1.075, 1.15])
    assert points(cost, "EECBS") == ([1.1, 1.2], [1.06, 1.13])
    assert points(cost, "_bound") == ([1.1, 1.2], [1.1, 1.2])      # the guarantee: cost <= w x lower bound
    assert cost.get_ylim()[0] == 1.0


def test_by_w_figure_is_left_out_when_no_setting_has_a_w(tmp_path):
    runs_file(tmp_path, [run_row("CBS", 1, soc=10, lb=10), run_row("CBS+PC", 1, soc=10, lb=10)])

    assert plot_by_w(load_runs(tmp_path / "runs.csv"), ["CBS", "CBS+PC"]) is None
    assert sorted(p.name for p in make_figures(tmp_path) if p.suffix == ".png") == [
        "runtime.png", "suboptimality.png", "success_rate.png"]


def test_nodes_figure_shows_mean_ct_nodes_expanded_on_common_instances(tmp_path):
    # 10 agents: A expands 1 and 3 nodes, B 5 and 7. 20 agents: B fails on
    # scenario 2, so only scenario 1 is compared there (A: 0 nodes, B: 40).
    rows = [run_row("A", 1, soc=10, lb=10, hl_expanded=1), run_row("A", 2, soc=10, lb=10, hl_expanded=3),
            run_row("B", 1, soc=10, lb=10, hl_expanded=5), run_row("B", 2, soc=10, lb=10, hl_expanded=7),
            run_row("A", 1, soc=10, lb=10, hl_expanded=0, agents=20),
            run_row("A", 2, soc=10, lb=10, hl_expanded=90, agents=20),
            run_row("B", 1, soc=10, lb=10, hl_expanded=40, agents=20),
            run_row("B", 2, "timeout", 60.0, agents=20)]
    runs_file(tmp_path, rows)

    figure = plot_nodes(tables(tmp_path)[1], ["A", "B"])

    axes = figure.axes[0]
    assert points(axes, "A") == ([10, 20], [2.0, 0.0])   # a mean of 0 nodes is drawn too
    assert points(axes, "B") == ([10, 20], [6.0, 40.0])
    assert axes.get_yscale() == "symlog"                  # a log scale that can show 0
    assert list(axes.get_xticks()) == [10, 20]


def test_nodes_axis_ends_on_a_labelled_tick_at_or_above_the_highest_point(tmp_path):
    # Means of 7.5 and 20 nodes: the axis must run up to the ticks 10 and 100,
    # or the highest points could not be read off it.
    rows = [run_row("A", 1, soc=10, lb=10, hl_expanded=7), run_row("A", 2, soc=10, lb=10, hl_expanded=8),
            run_row("A", 1, soc=10, lb=10, hl_expanded=20, map_name="k")]
    runs_file(tmp_path, rows)

    figure = plot_nodes(tables(tmp_path)[1], ["A"])

    for axes, top in zip(figure.axes, (100.0, 10.0)):   # panels are in alphabetical order: k, m
        assert axes.get_ylim() == (0.0, top)
        assert top in list(axes.get_yticks())


def test_nodes_figure_is_left_out_when_no_run_reports_node_counts(folder):
    assert plot_nodes(tables(folder)[1], SETTINGS) is None


def test_make_figures_writes_the_nodes_figure_when_runs_report_node_counts(tmp_path):
    runs_file(tmp_path, [run_row("A", 1, soc=10, lb=10, hl_expanded=4)])

    names = [path.name for path in make_figures(tmp_path)]

    assert "nodes.png" in names and "nodes.pdf" in names


# ---- which settings are drawn, and how

def test_only_the_chosen_settings_are_drawn_in_the_order_given(folder):
    figure = plot_success(tables(folder)[1], ["EECBS w=1.1", "ECBS w=1.1"])

    labels = [artist.get_label() for artist in figure.axes[0].get_lines()]
    assert labels == ["EECBS w=1.1", "ECBS w=1.1"]
    assert [text.get_text() for text in figure.legends[0].get_texts()] == ["EECBS w=1.1", "ECBS w=1.1"]


def test_a_setting_keeps_its_colour_and_marker_in_every_panel_and_figure(folder):
    runs, summary = tables(folder)
    figures = [plot_success(summary, SETTINGS), plot_runtime(summary, SETTINGS, 60),
               plot_suboptimality(summary, SETTINGS)]

    def look(axes, label):
        return line(axes, label).get_color(), line(axes, label).get_marker()

    first = look(figures[0].axes[0], "ECBS w=1.2")
    for figure in figures:
        for axes in figure.axes:
            assert look(axes, "ECBS w=1.2") == first
    looks = [look(figures[0].axes[0], setting) for setting in SETTINGS]
    assert len(set(looks)) == 4                                  # four settings, four looks
    assert len({marker for colour, marker in looks}) == 4       # told apart without colour too


def test_markers_on_the_same_value_sit_side_by_side_instead_of_hiding_each_other(folder):
    # With 10 agents every setting solves 100%: four markers on one data point.
    figure = plot_success(tables(folder)[1], SETTINGS)
    figure.canvas.draw()
    axes = figure.axes[0]

    def on_page(label):
        artist = line(axes, label)
        return artist.get_transform().transform((artist.get_xdata()[0], artist.get_ydata()[0]))

    spots = [on_page(setting) for setting in SETTINGS]
    across = [x for x, y in spots]
    assert all(right - left >= 5 for left, right in zip(across, across[1:]))   # pixels apart, in legend order
    assert len({round(y, 3) for x, y in spots}) == 1                             # the value itself is not moved
    assert all(points(axes, setting)[0] == [10, 20] for setting in SETTINGS)    # nor are the data


def test_lines_are_set_side_by_side_in_every_figure(folder):
    runs, summary = tables(folder)
    figures = [plot_runtime(summary, SETTINGS, 60), plot_suboptimality(summary, SETTINGS)]

    for figure in figures:
        axes = figure.axes[0]
        across = [float(line(axes, setting).get_transform().transform((10, 1.0))[0]) for setting in SETTINGS]
        assert all(right - left >= 5 for left, right in zip(across, across[1:]))
    by_w = plot_by_w(runs, SETTINGS).axes[2]
    assert (line(by_w, "EECBS").get_transform().transform((1.1, 1.0))[0]
            - line(by_w, "ECBS").get_transform().transform((1.1, 1.0))[0]) >= 5


def test_agent_axes_are_ticked_at_the_agent_counts_that_were_run(folder):
    runs, summary = tables(folder)

    for figure in (plot_success(summary, SETTINGS), plot_suboptimality(summary, SETTINGS)):
        assert list(figure.axes[0].get_xticks()) == [10, 20]


def test_markers_stay_nearer_to_their_own_agent_count_than_to_the_next(tmp_path):
    # Ten agent counts: on a log axis the gaps between them shrink to the right,
    # and a marker pushed too far sideways would seem to belong to the next count.
    counts, names = list(range(10, 101, 10)), ["A", "B", "C", "D"]
    rows = []
    for name in names:
        rows += rows_for(name, "x:solve", "", "m", {agents: [(OK, 1.0, 10, 10)] for agents in counts})
    runs_file(tmp_path, rows)
    summary = tables(tmp_path)[1]

    for figure in (plot_runtime(summary, names, time_limit=60), plot_success(summary, names),
                   plot_suboptimality(summary, names)):
        figure.draw_without_rendering()   # settles the final layout
        axes = figure.axes[0]
        ticks = [axes.transData.transform((agents, 1.0))[0] for agents in counts]
        smallest_gap = min(right - left for left, right in zip(ticks, ticks[1:]))
        for name in names:
            to_page = line(axes, name).get_transform()
            for agents, tick in zip(counts, ticks):
                assert abs(to_page.transform((agents, 1.0))[0] - tick) < smallest_gap / 2, (name, agents)


def test_each_map_has_its_own_agent_axis(tmp_path):
    rows = rows_for("A", "x:solve", "", "small", {10: [(OK, 1.0, 10, 10)], 20: [(OK, 1.0, 20, 20)]})
    rows += rows_for("A", "x:solve", "", "large", {100: [(OK, 1.0, 10, 10)], 200: [(OK, 1.0, 20, 20)]})
    runs_file(tmp_path, rows)

    figure = plot_runtime(tables(tmp_path)[1], ["A"], time_limit=60)

    large, small = figure.axes   # panels are in alphabetical order
    assert list(small.get_xticks()) == [10, 20]
    assert list(large.get_xticks()) == [100, 200]
    assert small.get_xlim()[1] < 100


def test_more_than_eight_settings_in_one_figure_is_refused(tmp_path):
    names = [f"S{i}" for i in range(9)]
    runs_file(tmp_path, [run_row(name, 1, soc=10, lb=10) for name in names])

    with pytest.raises(ValueError, match="8"):
        make_figures(tmp_path)
    assert len(make_figures(tmp_path, settings=names[:8])) > 0


def test_an_unknown_setting_name_is_refused(folder):
    with pytest.raises(ValueError, match="CBS w=9"):
        make_figures(folder, settings=["ECBS w=1.1", "CBS w=9"])


# ---- files

def test_make_figures_writes_every_figure_as_png_and_pdf(folder):
    written = make_figures(folder, tag="trial")

    assert sorted(path.name for path in written) == sorted(
        [f"trial_{name}.{kind}" for name in ("success_rate", "runtime", "suboptimality", "by_w")
         for kind in ("png", "pdf")] + ["trial_summary.csv"])
    for path in written:
        assert path.parent == folder / "figures"
        if path.suffix != ".csv":
            assert path.read_bytes()[:4] == (b"\x89PNG" if path.suffix == ".png" else b"%PDF")


def test_the_table_behind_the_figures_is_written_next_to_them(folder):
    # Over all four settings no 20-agent scenario was solved by everyone. Over
    # these two, both scenarios were, so the figure has a point there: the
    # table beside the figures must show that same number.
    chosen = ["ECBS w=1.2", "EECBS w=1.1"]
    make_figures(folder, settings=chosen, tag="pair")

    table = pd.read_csv(folder / "figures" / "pair_summary.csv")
    assert sorted(table["setting"].unique()) == chosen
    at_20 = table[(table["map"] == "alpha") & (table["agents"] == 20)].set_index("setting")
    assert at_20.loc["ECBS w=1.2", "common_instances"] == 2
    assert at_20.loc["ECBS w=1.2", "soc_over_lb_mean"] == pytest.approx(1.175)   # mean of 1.20 and 1.15
    assert at_20.loc["EECBS w=1.1", "soc_over_lb_mean"] == pytest.approx(1.07)   # mean of 1.08 and 1.06


def test_the_command_writes_the_figures(folder):
    done = subprocess.run([sys.executable, "-m", "M4.plots", str(folder), "--settings", "ECBS w=1.2",
                           "EECBS w=1.2"], capture_output=True, text=True)

    assert done.returncode == 0, done.stderr
    assert (folder / "figures" / "success_rate.png").stat().st_size > 1000
    assert done.stderr == ""


# ---- the language of the labels

def title_of(figure):
    """The title above the panels, on one line."""
    return " ".join(figure._suptitle.get_text().split())


def labels_of(axes):
    return axes.get_xlabel(), axes.get_ylabel()


def test_labels_are_in_english_unless_another_language_is_asked_for(folder):
    figure = plot_success(tables(folder)[1], SETTINGS)

    assert labels_of(figure.axes[0]) == ("Agents", "Solved")
    assert title_of(figure) == "Share of scenarios solved within the time limit (2 scenarios per point)"


def test_every_figure_can_be_labelled_in_vietnamese(folder):
    runs, summary = tables(folder)

    success = plot_success(summary, SETTINGS, language="vi")
    assert labels_of(success.axes[0]) == ("Số agent", "Giải được")
    assert title_of(success) == "Tỉ lệ scenario giải được trong giới hạn thời gian (2 scenario mỗi điểm)"

    runtime = plot_runtime(summary, SETTINGS, time_limit=60, language="vi")
    assert labels_of(runtime.axes[0]) == ("Số agent (thang log)", "Giây (thang log)")
    assert "giới hạn 60 giây" in [text.get_text() for text in runtime.axes[0].texts]
    assert title_of(runtime).startswith("Trung vị thời gian giải")

    cost = plot_suboptimality(summary, SETTINGS, language="vi")
    assert labels_of(cost.axes[0]) == ("Số agent", "Sum-of-costs / cận dưới")
    assert title_of(cost).startswith("Trung bình sum-of-costs / cận dưới")

    by_w = plot_by_w(runs, SETTINGS, language="vi")
    assert (by_w.axes[0].get_ylabel(), by_w.axes[2].get_ylabel()) == ("Giải được", "Sum-of-costs / cận dưới")
    assert "cận: w" in [text.get_text() for text in by_w.axes[2].texts]
    assert title_of(by_w).startswith("Ảnh hưởng của hệ số w")


def test_the_nodes_figure_can_be_labelled_in_vietnamese(tmp_path):
    runs_file(tmp_path, [run_row("A", 1, soc=10, lb=10, hl_expanded=4)])

    figure = plot_nodes(tables(tmp_path)[1], ["A"], language="vi")

    assert labels_of(figure.axes[0]) == ("Số agent", "Số node CT được mở rộng (thang log)")
    assert title_of(figure).startswith("Số node của cây ràng buộc được mở rộng")


def test_every_text_exists_in_every_language():
    assert set(TEXTS) == {"en", "vi"}
    assert TEXTS["en"].keys() == TEXTS["vi"].keys()
    for key in TEXTS["en"]:   # a text with a gap to fill in has the same gaps in both languages
        assert TEXTS["en"][key].count("{") == TEXTS["vi"][key].count("{"), key


def test_the_language_reaches_every_figure(folder):
    runs, summary = tables(folder)

    figures = draw_figures(runs, summary, SETTINGS, language="vi")

    drawn = {name: figure for name, figure in figures.items() if figure is not None}
    assert set(drawn) == {"success_rate", "runtime", "suboptimality", "by_w"}
    for name, figure in drawn.items():
        assert not title_of(figure).isascii(), name   # every Vietnamese title has accented letters


def test_an_unknown_language_is_refused(folder):
    with pytest.raises(ValueError, match="de"):
        make_figures(folder, language="de")


def test_the_command_takes_the_language(folder):
    def command(language):
        return subprocess.run([sys.executable, "-m", "M4.plots", str(folder), "--language", language],
                              capture_output=True, text=True)

    assert command("vi").returncode == 0
    assert (folder / "figures" / "success_rate.png").stat().st_size > 1000
    refused = command("de")
    assert refused.returncode == 2 and "de" in refused.stderr


# ---- the maps

def test_maps_figure_has_a_panel_per_map_that_shows_its_obstacles():
    figure = plot_maps({"lanes": ["..@", "...", "..."], "wall": ["@@@@", "...."]})

    lanes, wall = figure.axes
    assert lanes.get_title(loc="left") == "lanes · 3×3 · 11% obstacles"   # width × height
    assert wall.get_title(loc="left") == "wall · 4×2 · 50% obstacles"
    cells = lanes.images[0].get_array()
    assert cells.shape == (3, 3)
    assert cells[0][2] == 1 and cells.sum() == 1   # the one blocked cell, and no other
    assert wall.images[0].get_array().tolist() == [[1, 1, 1, 1], [0, 0, 0, 0]]
    assert lanes.get_aspect() == 1.0               # cells are drawn square


def test_maps_figure_can_be_labelled_in_vietnamese():
    figure = plot_maps({"wall": ["@@@@", "...."]}, language="vi")

    assert figure.axes[0].get_title(loc="left") == "wall · 4×2 · 50% vật cản"
    assert not title_of(figure).isascii()


def test_make_figures_draws_the_maps_whose_files_are_in_the_data_folder(tmp_path):
    data_dir = make_data_dir(tmp_path)   # holds the map "lanes"
    runs_file(tmp_path, [run_row("CBS", 1, soc=10, lb=10, map_name="lanes")])

    written = make_figures(tmp_path, tag="t", data_dir=data_dir)

    assert {"t_maps.png", "t_maps.pdf"} <= {path.name for path in written}


# ---- tick labels and the size of the text

def drawn_labels(axes):
    """The x tick labels that are shown, as (text, left edge, right edge) on the page."""
    axes.figure.draw_without_rendering()   # settles the final layout
    shown = [label for label in axes.get_xticklabels() if label.get_text()]
    return [(label.get_text(), label.get_window_extent().x0, label.get_window_extent().x1) for label in shown]


CLOSE_COUNTS = [10, 15, 20, 25, 30, 40, 50, 60, 80, 100, 120]   # as in the main experiment: the first five sit close


@pytest.fixture
def close_counts(tmp_path):
    """Three maps, as in the main experiment: its panels are the narrowest that are drawn."""
    rows = []
    for map_name in ("a", "b", "c"):
        rows += rows_for("A", "x:solve", "", map_name, {agents: [(OK, 1.0, 10, 10)] for agents in CLOSE_COUNTS})
    runs_file(tmp_path, rows)
    return tables(tmp_path)[1]


@pytest.mark.parametrize("text_scale", [1.0, 1.5])
def test_agent_labels_do_not_run_into_each_other(close_counts, text_scale):
    for figure in (plot_success(close_counts, ["A"], text_scale=text_scale),
                   plot_runtime(close_counts, ["A"], time_limit=60, text_scale=text_scale),
                   plot_suboptimality(close_counts, ["A"], text_scale=text_scale)):
        for axes in figure.axes:
            labels = drawn_labels(axes)
            for (_, _, right), (text, left, _) in zip(labels, labels[1:]):
                assert left - right >= 3, (text, labels)       # a clear gap (3 pixels) to the label before it
            assert list(axes.get_xticks()) == CLOSE_COUNTS     # every agent count keeps its tick
            assert (labels[0][0], labels[-1][0]) == ("10", "120")   # both ends of the axis are labelled
            assert len(labels) >= 5                            # and labels are dropped only where they collide


def test_labels_that_have_room_are_all_shown(folder):
    figure = plot_success(tables(folder)[1], SETTINGS)

    assert [text for text, _, _ in drawn_labels(figure.axes[0])] == ["10", "20"]


def test_text_can_be_drawn_larger_for_slides(folder):
    summary = tables(folder)[1]
    normal, large = plot_success(summary, SETTINGS), plot_success(summary, SETTINGS, text_scale=2)

    # The same font sizes on a figure half as wide and half as high: in the
    # picture the text is twice as large.
    assert large.get_figwidth() == pytest.approx(normal.get_figwidth() / 2)
    assert large.get_figheight() == pytest.approx(normal.get_figheight() / 2)
    assert large.axes[0].xaxis.label.get_fontsize() == normal.axes[0].xaxis.label.get_fontsize()


def test_the_text_scale_reaches_every_figure(folder):
    runs, summary = tables(folder)
    normal = draw_figures(runs, summary, SETTINGS)
    large = draw_figures(runs, summary, SETTINGS, text_scale=2)

    for name in ("success_rate", "runtime", "suboptimality", "by_w"):
        assert large[name].get_figwidth() == pytest.approx(normal[name].get_figwidth() / 2), name


def test_larger_text_keeps_the_pixels_of_the_picture(folder):
    from PIL import Image   # comes with matplotlib

    make_figures(folder, tag="normal")
    make_figures(folder, tag="large", text_scale=2)

    sizes = [Image.open(folder / "figures" / f"{tag}_success_rate.png").size for tag in ("normal", "large")]
    assert sizes[1] == pytest.approx(sizes[0], abs=2)   # as sharp on a slide as the normal figure


def test_a_text_scale_of_zero_or_less_is_refused(folder):
    with pytest.raises(ValueError, match="text scale"):
        make_figures(folder, text_scale=0)


def test_the_command_takes_the_text_scale(folder):
    done = subprocess.run([sys.executable, "-m", "M4.plots", str(folder), "--text-scale", "1.5"],
                          capture_output=True, text=True)

    assert done.returncode == 0, done.stderr
    assert (folder / "figures" / "success_rate.png").stat().st_size > 1000


def test_the_bound_is_named_at_its_high_end_away_from_the_costs(folder):
    # Costs lie just above 1, where the bound line starts. Its name goes to the
    # other end of the line, where nothing else is drawn.
    figure = plot_by_w(tables(folder)[0], SETTINGS)

    name = [text for text in figure.axes[2].texts if text.get_text() == "bound: w"][0]
    assert tuple(name.xy) == (1.2, 1.2)
    assert name.get_horizontalalignment() == "right"   # the text ends before the end of the line

