"""Draw the figures of an experiment from its runs.

    python -m M4.plots M4/results/smoke
    python -m M4.plots M4/results/main --settings "CBS" "ECBS w=1.2" "EECBS w=1.2" --tag solvers

Reads <folder>/runs.csv and writes PNG and PDF files to <folder>/figures/:

    success_rate    share of scenarios solved, by number of agents
    runtime         median time with its quartile band, on log-log axes
    suboptimality   mean sum-of-costs / lower bound, by number of agents
    nodes           mean constraint-tree nodes expanded, by number of agents
    by_w            success and sum-of-costs / lower bound against w, one line per solver
    maps            the maps of the experiment, obstacles dark

Each figure has one panel per map and one line per setting. A figure holds at
most 8 settings: choose them, and their order, with --settings. The titles and
axis labels are in English, or in Vietnamese with --language vi.

The numbers are computed as in stats.py, over the chosen settings, and are
written next to the figures as summary.csv: that file is the table behind the
figures. With --settings it differs from <folder>/summary.csv, because
"scenarios every setting solved" then means every chosen setting.
"""

import argparse
import math
import sys
import textwrap
from pathlib import Path

from matplotlib.colors import ListedColormap
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter, NullFormatter
from matplotlib.transforms import ScaledTranslation

from .benchmark import BLOCKED, DATA_DIR, load_map, map_path
from .stats import common_runs, load_runs, summarise

# Colours, in this fixed order, and one marker shape per line so that lines
# can be told apart in a grey print as well.
SERIES_COLOURS = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")
MARKERS = ("o", "s", "^", "D", "v", "P", "X", "*")
SURFACE, INK, MUTED, GRID, AXIS = "#ffffff", "#191919", "#666666", "#e7e7e7", "#c2c2c2"
OBSTACLE = "#2b2f3a"
DASHED = (0, (4, 2.7))

# Every title and label, by language. Setting names and numbers are not
# translated: they are shown as the config and the data give them.
TEXTS = {
    "en": {
        "success_title": "Share of scenarios solved within the time limit ({runs} scenarios per point)",
        "runtime_title": "Median time to solve, with the middle half of the scenarios shaded "
                         "({runs} scenarios per point; an unsolved run counts as the time limit)",
        "cost_title": "Mean sum-of-costs / lower bound, over the scenarios every setting solved (1 = optimal)",
        "nodes_title": "Mean number of constraint-tree nodes expanded, over the scenarios every setting solved",
        "by_w_title": "Effect of the suboptimality factor w: scenarios solved (top) and "
                      "sum-of-costs / lower bound on scenarios every setting solved (bottom)",
        "maps_title": "The maps: free cells are white, obstacles are dark",
        "map_panel": "{name} · {width}×{height} · {share:.0f}% obstacles",
        "agents": "Agents",
        "agents_log": "Agents (log scale)",
        "solved": "Solved",
        "seconds_log": "Seconds (log scale)",
        "cost_over_bound": "Sum-of-costs / lower bound",
        "nodes_log": "CT nodes expanded (log scale)",
        "time_limit": "time limit {limit:g} s",
        "bound": "bound: w",
    },
    "vi": {
        "success_title": "Tỉ lệ scenario giải được trong giới hạn thời gian ({runs} scenario mỗi điểm)",
        "runtime_title": "Trung vị thời gian giải, vùng tô là nửa giữa của các scenario "
                         "({runs} scenario mỗi điểm; lần chạy không giải được tính bằng giới hạn thời gian)",
        "cost_title": "Trung bình sum-of-costs / cận dưới, trên các scenario mọi cấu hình đều giải được "
                      "(1 = tối ưu)",
        "nodes_title": "Số node của cây ràng buộc được mở rộng, trung bình trên các scenario mọi cấu hình "
                       "đều giải được",
        "by_w_title": "Ảnh hưởng của hệ số w: tỉ lệ scenario giải được (trên) và sum-of-costs / cận dưới "
                      "trên các scenario mọi cấu hình đều giải được (dưới)",
        "maps_title": "Các bản đồ: ô đi được màu trắng, vật cản màu sẫm",
        "map_panel": "{name} · {width}×{height} · {share:.0f}% vật cản",
        "agents": "Số agent",
        "agents_log": "Số agent (thang log)",
        "solved": "Giải được",
        "seconds_log": "Giây (thang log)",
        "cost_over_bound": "Sum-of-costs / cận dưới",
        "nodes_log": "Số node CT được mở rộng (thang log)",
        "time_limit": "giới hạn {limit:g} giây",
        "bound": "cận: w",
    },
}


def words(language):
    """The titles and labels in one language."""
    if language not in TEXTS:
        raise ValueError(f"no labels in the language {language!r}; choose one of: {', '.join(sorted(TEXTS))}")
    return TEXTS[language]


def looks(names):
    """{name: (colour, marker, place)}, by position in `names`.

    Lines often have exactly the same values (every setting solves 100%) and
    would then hide each other. So the lines are drawn side by side, in legend
    order: `place` counts steps to the side of the true position (-1.5, -0.5,
    0.5, 1.5 for four lines) and side_step gives the size of a step. A line
    moves as a whole: its shape and its data are unchanged.
    """
    if len(names) > len(SERIES_COLOURS):
        raise ValueError(f"{len(names)} lines in one figure, but 8 is the most that can be told apart; "
                         f"choose settings with --settings")
    return {name: (SERIES_COLOURS[i], MARKERS[i], i - (len(names) - 1) / 2) for i, name in enumerate(names)}


def side_step(axes, x_values, lines):
    """Points between neighbouring lines in this panel: 5 at most, and so few
    that the lines of one x value together take up less than half of the
    smallest gap to the next x value. A marker is then always nearest to the
    tick it belongs to, also where a log axis squeezes the ticks together."""
    places = sorted({math.log10(x) if axes.get_xscale() == "log" else float(x) for x in x_values})
    if lines < 2 or len(places) < 2:
        return 5.0
    smallest_gap = min(right - left for left, right in zip(places, places[1:])) / (places[-1] - places[0])
    panel_width = axes.get_position().width * axes.figure.get_figwidth() * 72  # in points, before final layout
    return min(5.0, 0.4 * smallest_gap * panel_width / (lines - 1))


def panels(title, maps, rows=1, text_scale=1.0):
    """A figure with one column of panels per map. Returns (figure, grid of axes).

    Font sizes are fixed, so text is made larger in the picture by making the
    figure smaller: with text_scale 2 it is half as wide and half as high.
    make_figures then saves it with twice the dots per inch, so the picture
    keeps its pixels."""
    if text_scale <= 0:
        raise ValueError(f"the text scale must be above 0, not {text_scale}")
    figure = Figure(figsize=((1.2 + 3.6 * len(maps)) / text_scale, (1.3 + 2.6 * rows) / text_scale),
                    layout="constrained", facecolor=SURFACE)
    grid = figure.subplots(rows, len(maps), squeeze=False, sharex="col")
    figure.suptitle(textwrap.fill(title, width=int(figure.get_figwidth() * 10)),
                    x=0.01, ha="left", fontsize=11, color=INK)
    for axes in grid.flat:
        axes.set_facecolor(SURFACE)
        axes.grid(True, color=GRID, linewidth=0.8)
        axes.set_axisbelow(True)
        for side in ("top", "right"):
            axes.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            axes.spines[side].set_color(AXIS)
        axes.tick_params(colors=MUTED, labelsize=8, length=3, color=AXIS, which="both")
    for axes, map_name in zip(grid[0], maps):
        axes.set_title(map_name, loc="left", fontsize=9, color=INK)
    return figure, grid


def draw(axes, x, y, name, look, step):
    """One line with its markers, drawn `place` steps of `step` points to the side (see looks)."""
    colour, marker, place = look
    x, y = list(x), list(y)
    moved = axes.transData + ScaledTranslation(place * step / 72, 0, axes.figure.dpi_scale_trans)
    line, = axes.plot(x, y, label=name, color=colour, linewidth=2, marker=marker, markersize=7,
                      markeredgecolor=SURFACE, markeredgewidth=1.5, solid_capstyle="round", transform=moved,
                      clip_on=False)   # a marker on the edge of the plot is drawn whole
    line.set_in_layout(False)          # ... and does not push the panels around
    # A line with its own transform does not set the axis range by itself.
    axes.update_datalim(list(zip(x, y)))
    axes.autoscale_view()


def add_legend(figure, axes):
    handles, labels = axes.get_legend_handles_labels()
    columns = min(len(labels), 4, max(1, int(figure.get_figwidth() / 1.4)))   # as many as the width has room for
    figure.legend(handles, labels, loc="outside lower center", ncols=columns,
                  frameon=False, fontsize=8, labelcolor=MUTED)


def thin_tick_labels(figure):
    """Hide the x tick labels that would touch a neighbour. Every tick stays;
    the first and the last label of an axis are always shown."""
    figure.draw_without_rendering()   # settles the layout, so that the labels can be measured
    for axes in figure.axes:
        labels = [label for label in axes.get_xticklabels() if label.get_text()]
        if len(labels) < 3:
            continue
        spans = [(label.get_window_extent().x0, label.get_window_extent().x1) for label in labels]
        gap = 0.5 * labels[0].get_fontsize() * figure.dpi / 72   # half the height of the text
        kept = [0]
        for index in range(1, len(labels)):
            if spans[index][0] - spans[kept[-1]][1] >= gap:
                kept.append(index)
        last = len(labels) - 1
        while kept[-1] != last and len(kept) > 1 and spans[last][0] - spans[kept[-1]][1] < gap:
            kept.pop()                # make room for the last label
        if kept[-1] != last:
            kept.append(last)
        shown = {round(float(labels[index].get_position()[0]), 9): labels[index].get_text() for index in kept}
        axes.xaxis.set_major_formatter(
            FuncFormatter(lambda value, position, shown=shown: shown.get(round(float(value), 9), "")))


def label_axes(grid, x_label, y_label, row=0):
    grid[row][0].set_ylabel(y_label, fontsize=8, color=MUTED)
    for axes in grid[-1]:
        axes.set_xlabel(x_label, fontsize=8, color=MUTED)


def percent(axes):
    axes.set_ylim(-5, 105)
    axes.set_yticks([0, 25, 50, 75, 100])
    axes.yaxis.set_major_formatter(FuncFormatter(lambda value, position: f"{value:g}%"))


def per_setting(axes, summary, map_name, settings):
    """(setting, its lines of the summary for this map by agent count, the
    sideways step for this panel). Also puts the ticks of the agent axis on
    this map's agent counts."""
    of_map = summary[summary["map"] == map_name]
    axes.set_xticks(sorted(of_map["agents"].unique()))
    step = side_step(axes, of_map["agents"], len(settings))
    for setting in settings:
        yield setting, of_map[of_map["setting"] == setting].sort_values("agents"), step


def scenarios_per_point(summary):
    return int(summary["runs"].max())


def plot_success(summary, settings, language="en", text_scale=1.0):
    text = words(language)
    maps = sorted(summary["map"].unique())
    look = looks(settings)
    figure, grid = panels(text["success_title"].format(runs=scenarios_per_point(summary)), maps,
                          text_scale=text_scale)
    for axes, map_name in zip(grid[0], maps):
        for setting, lines, step in per_setting(axes, summary, map_name, settings):
            draw(axes, lines["agents"], lines["success_rate"] * 100, setting, look[setting], step)
        percent(axes)
    label_axes(grid, text["agents"], text["solved"])
    add_legend(figure, grid[0][0])
    thin_tick_labels(figure)
    return figure


def plot_runtime(summary, settings, time_limit, language="en", text_scale=1.0):
    text = words(language)
    maps = sorted(summary["map"].unique())
    look = looks(settings)
    figure, grid = panels(text["runtime_title"].format(runs=scenarios_per_point(summary)), maps,
                          text_scale=text_scale)
    for axes, map_name in zip(grid[0], maps):
        axes.set_xscale("log")  # before the lines are drawn: setting a scale resets the ticks
        axes.set_yscale("log")
        for setting, lines, step in per_setting(axes, summary, map_name, settings):
            axes.fill_between(lines["agents"], lines["time_q1"], lines["time_q3"],
                              color=look[setting][0], alpha=0.12, linewidth=0)
            draw(axes, lines["agents"], lines["time_median"], setting, look[setting], step)
        axes.axhline(time_limit, color=MUTED, linewidth=1.5, linestyle=DASHED, label="_time limit")
        axes.annotate(text["time_limit"].format(limit=time_limit), xy=(0, time_limit),
                      xycoords=("axes fraction", "data"),
                      xytext=(4, 3), textcoords="offset points", ha="left", fontsize=7, color=MUTED)
        axes.xaxis.set_major_formatter(FuncFormatter(lambda value, position: f"{value:g}"))
        axes.xaxis.set_minor_formatter(NullFormatter())
        axes.yaxis.set_major_formatter(FuncFormatter(lambda value, position: f"{value:g}"))
    label_axes(grid, text["agents_log"], text["seconds_log"])
    add_legend(figure, grid[0][0])
    thin_tick_labels(figure)
    return figure


def plot_suboptimality(summary, settings, language="en", text_scale=1.0):
    text = words(language)
    maps = sorted(summary["map"].unique())
    look = looks(settings)
    figure, grid = panels(text["cost_title"], maps, text_scale=text_scale)
    for axes, map_name in zip(grid[0], maps):
        for setting, lines, step in per_setting(axes, summary, map_name, settings):
            lines = lines.dropna(subset=["soc_over_lb_mean"])
            draw(axes, lines["agents"], lines["soc_over_lb_mean"], setting, look[setting], step)
        axes.set_ylim(bottom=1.0)
    label_axes(grid, text["agents"], text["cost_over_bound"])
    add_legend(figure, grid[0][0])
    thin_tick_labels(figure)
    return figure


def plot_nodes(summary, settings, language="en", text_scale=1.0):
    """Constraint-tree nodes expanded against the number of agents. None if
    there is nothing to draw: no chosen setting reports node counts, or no
    instance was solved by every chosen setting."""
    if summary["hl_expanded_mean"].isna().all():
        return None
    text = words(language)
    maps = sorted(summary["map"].unique())
    look = looks(settings)
    figure, grid = panels(text["nodes_title"], maps, text_scale=text_scale)
    for axes, map_name in zip(grid[0], maps):
        axes.set_yscale("symlog", linthresh=1)  # a log scale that can also show 0 nodes
        for setting, lines, step in per_setting(axes, summary, map_name, settings):
            lines = lines.dropna(subset=["hl_expanded_mean"])
            draw(axes, lines["agents"], lines["hl_expanded_mean"], setting, look[setting], step)
        # End the axis on the power of ten at or above the highest point: only
        # powers of ten are labelled, and the highest point must be readable.
        shown = summary[(summary["map"] == map_name) & summary["setting"].isin(settings)]
        highest = shown["hl_expanded_mean"].max()
        axes.set_ylim(0, 10 ** math.ceil(math.log10(highest)) if highest > 1 else 1)
        axes.yaxis.set_major_formatter(FuncFormatter(lambda value, position: f"{value:g}"))
    label_axes(grid, text["agents"], text["nodes_log"])
    add_legend(figure, grid[0][0])
    thin_tick_labels(figure)
    return figure


def solver_label(solver):
    """"M2:solve_eecbs" -> "EECBS"; "M1:solve" -> "M1"."""
    module, _, function = solver.partition(":")
    name = function.removeprefix("solve").strip("_")
    return name.upper() if name else module


def plot_by_w(runs, settings, language="en", text_scale=1.0):
    """Success and cost against w, one line per solver. None if no chosen setting has a w."""
    text = words(language)
    runs = runs[runs["setting"].isin(settings) & runs["w"].notna()]
    if runs.empty:
        return None
    runs = runs.assign(solver_name=runs["solver"].map(solver_label))
    by = ["map", "solver_name", "w"]
    success = (runs.groupby(by)["solved"].mean() * 100).reset_index()
    cost = common_runs(runs).groupby(by)["soc_over_lb"].mean().reset_index()
    maps = sorted(runs["map"].unique())
    solvers = sorted(runs["solver_name"].unique())
    look = looks(solvers)
    figure, grid = panels(text["by_w_title"], maps, rows=2, text_scale=text_scale)
    w_values = sorted(runs["w"].unique())
    for column, map_name in enumerate(maps):
        for table, value, axes in ((success, "solved", grid[0][column]), (cost, "soc_over_lb", grid[1][column])):
            of_map = table[table["map"] == map_name]
            step = side_step(axes, w_values, len(solvers))
            for solver in solvers:
                lines = of_map[of_map["solver_name"] == solver].sort_values("w")
                draw(axes, lines["w"], lines[value], solver, look[solver], step)
        percent(grid[0][column])
        # The guarantee of a bounded-suboptimal solver: sum-of-costs <= w x lower bound.
        grid[1][column].plot(w_values, w_values, color=MUTED, linewidth=1.5, linestyle=DASHED, label="_bound")
        # Named at its high end: the costs lie near 1, where the line starts.
        grid[1][column].annotate(text["bound"], xy=(w_values[-1], w_values[-1]), xytext=(-10, 0),
                                 textcoords="offset points", ha="right", va="center", fontsize=7, color=MUTED)
        grid[1][column].set_xticks(w_values)
        grid[1][column].set_ylim(bottom=1.0)
    label_axes(grid, "w", text["solved"])
    label_axes(grid, "w", text["cost_over_bound"], row=1)
    add_legend(figure, grid[0][0])
    thin_tick_labels(figure)
    return figure


def plot_maps(grids, language="en", text_scale=1.0):
    """One panel per map, obstacles dark. `grids` is {map name: rows of '.' and
    '@'}, as benchmark.load_map gives them."""
    text = words(language)
    names = list(grids)
    figure, grid = panels(text["maps_title"], names, text_scale=text_scale)
    for axes, name in zip(grid[0], names):
        cells = [[int(cell == BLOCKED) for cell in row] for row in grids[name]]
        height, width = len(cells), len(cells[0])
        axes.imshow(cells, cmap=ListedColormap([SURFACE, OBSTACLE]), vmin=0, vmax=1,
                    interpolation="nearest", aspect="equal")
        blocked = 100 * sum(map(sum, cells)) / (width * height)
        axes.set_title(text["map_panel"].format(name=name, width=width, height=height, share=blocked),
                       loc="left", fontsize=9, color=INK)
        axes.grid(False)
        axes.set_xticks([])
        axes.set_yticks([])
        for spine in axes.spines.values():   # a frame, so that a map without obstacles shows its size
            spine.set_visible(True)
            spine.set_color(AXIS)
    return figure


def load_grids(map_names, data_dir):
    """{map name: grid} for the maps of an experiment. None when one of them
    is not a file of the data folder: the maps figure is then left out."""
    files = {name: map_path(name, data_dir) for name in map_names}
    if not all(path.is_file() for path in files.values()):
        return None
    return {name: load_map(path) for name, path in files.items()}


def draw_figures(runs, summary, settings, language="en", text_scale=1.0):
    """{name: figure} of the figures that are drawn from the runs. A figure
    with nothing to show is None."""
    return {
        "success_rate": plot_success(summary, settings, language, text_scale),
        "runtime": plot_runtime(summary, settings, float(runs["timeout"].max()), language, text_scale),
        "suboptimality": plot_suboptimality(summary, settings, language, text_scale),
        "nodes": plot_nodes(summary, settings, language, text_scale),
        "by_w": plot_by_w(runs, settings, language, text_scale),
    }


def make_figures(folder, settings=None, tag="", language="en", data_dir=None, text_scale=1.0):
    """Write every figure for <folder>/runs.csv. Returns the files written."""
    words(language)  # fails here, before any work, when the language is not known
    if text_scale <= 0:
        raise ValueError(f"the text scale must be above 0, not {text_scale}")
    folder = Path(folder)
    runs = load_runs(folder / "runs.csv")
    known = sorted(runs["setting"].unique())
    settings = list(settings) if settings else known
    unknown = [name for name in settings if name not in known]
    if unknown:
        raise ValueError(f"no runs for setting {', '.join(unknown)}; the file has: {', '.join(known)}")
    looks(settings)  # fails here, before any drawing, when there are too many
    chosen = runs[runs["setting"].isin(settings)]
    summary = summarise(chosen)  # "common" now means: solved by every chosen setting
    figures = draw_figures(chosen, summary, settings, language, text_scale)
    grids = load_grids(sorted(chosen["map"].unique()), data_dir or DATA_DIR)
    figures["maps"] = plot_maps(grids, language, text_scale) if grids else None
    out_dir = folder / "figures"
    out_dir.mkdir(exist_ok=True)
    prefix = tag + "_" if tag else ""
    summary.to_csv(out_dir / f"{prefix}summary.csv", index=False)  # the numbers these figures show
    written = [out_dir / f"{prefix}summary.csv"]
    for name, figure in figures.items():
        if figure is None:
            continue
        for kind in ("png", "pdf"):
            path = out_dir / f"{prefix}{name}.{kind}"
            figure.savefig(path, dpi=200 * text_scale)   # a smaller figure, the same number of pixels
            written.append(path)
    return written


def main(argv=None):
    parser = argparse.ArgumentParser(description="Draw the figures of an experiment.")
    parser.add_argument("folder", type=Path, help="results folder that holds runs.csv")
    parser.add_argument("--settings", nargs="+", metavar="NAME",
                        help="the settings to draw, in legend order (default: all; at most 8)")
    parser.add_argument("--tag", default="", help="prefix for the file names, to keep several sets of figures")
    parser.add_argument("--language", default="en", choices=sorted(TEXTS),
                        help="language of the titles and axis labels (default: en)")
    parser.add_argument("--text-scale", type=float, default=1.0, metavar="FACTOR",
                        help="draw the text this many times larger, for slides (default: 1)")
    args = parser.parse_args(argv)
    try:
        written = make_figures(args.folder, args.settings, args.tag, args.language, text_scale=args.text_scale)
    except ValueError as error:
        print(f"cannot draw: {error}", file=sys.stderr)
        return 2
    for path in written:
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
