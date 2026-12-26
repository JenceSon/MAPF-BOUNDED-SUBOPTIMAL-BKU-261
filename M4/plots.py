"""Draw the figures of an experiment from its runs.

    python -m M4.plots M4/results/smoke
    python -m M4.plots M4/results/main --settings "CBS" "ECBS w=1.2" "EECBS w=1.2" --tag solvers

Reads <folder>/runs.csv and writes PNG and PDF files to <folder>/figures/:

    success_rate    share of scenarios solved, by number of agents
    runtime         median time with its quartile band, on log-log axes
    suboptimality   mean sum-of-costs / lower bound, by number of agents
    nodes           mean constraint-tree nodes expanded, by number of agents
    by_w            success and sum-of-costs / lower bound against w, one line per solver

Each figure has one panel per map and one line per setting. A figure holds at
most 8 settings: choose them, and their order, with --settings.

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

from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter, NullFormatter
from matplotlib.transforms import ScaledTranslation

from .stats import common_runs, load_runs, summarise

# Colours, in this fixed order, and one marker shape per line so that lines
# can be told apart in a grey print as well.
SERIES_COLOURS = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")
MARKERS = ("o", "s", "^", "D", "v", "P", "X", "*")
SURFACE, INK, MUTED, GRID, AXIS = "#ffffff", "#191919", "#666666", "#e7e7e7", "#c2c2c2"
DASHED = (0, (4, 2.7))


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


def panels(title, maps, rows=1):
    """A figure with one column of panels per map. Returns (figure, grid of axes)."""
    figure = Figure(figsize=(1.2 + 3.6 * len(maps), 1.3 + 2.6 * rows), layout="constrained",
                    facecolor=SURFACE)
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
    figure.legend(handles, labels, loc="outside lower center", ncols=min(len(labels), 4),
                  frameon=False, fontsize=8, labelcolor=MUTED)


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


def subtitle(summary):
    return f"{int(summary['runs'].max())} scenarios per point"


def plot_success(summary, settings):
    maps = sorted(summary["map"].unique())
    look = looks(settings)
    figure, grid = panels(f"Share of scenarios solved within the time limit ({subtitle(summary)})", maps)
    for axes, map_name in zip(grid[0], maps):
        for setting, lines, step in per_setting(axes, summary, map_name, settings):
            draw(axes, lines["agents"], lines["success_rate"] * 100, setting, look[setting], step)
        percent(axes)
    label_axes(grid, "Agents", "Solved")
    add_legend(figure, grid[0][0])
    return figure


def plot_runtime(summary, settings, time_limit):
    maps = sorted(summary["map"].unique())
    look = looks(settings)
    figure, grid = panels(f"Median time to solve, with the middle half of the scenarios shaded "
                          f"({subtitle(summary)}; an unsolved run counts as the time limit)", maps)
    for axes, map_name in zip(grid[0], maps):
        axes.set_xscale("log")  # before the lines are drawn: setting a scale resets the ticks
        axes.set_yscale("log")
        for setting, lines, step in per_setting(axes, summary, map_name, settings):
            axes.fill_between(lines["agents"], lines["time_q1"], lines["time_q3"],
                              color=look[setting][0], alpha=0.12, linewidth=0)
            draw(axes, lines["agents"], lines["time_median"], setting, look[setting], step)
        axes.axhline(time_limit, color=MUTED, linewidth=1.5, linestyle=DASHED, label="_time limit")
        axes.annotate(f"time limit {time_limit:g} s", xy=(0, time_limit), xycoords=("axes fraction", "data"),
                      xytext=(4, 3), textcoords="offset points", ha="left", fontsize=7, color=MUTED)
        axes.xaxis.set_major_formatter(FuncFormatter(lambda value, position: f"{value:g}"))
        axes.xaxis.set_minor_formatter(NullFormatter())
        axes.yaxis.set_major_formatter(FuncFormatter(lambda value, position: f"{value:g}"))
    label_axes(grid, "Agents (log scale)", "Seconds (log scale)")
    add_legend(figure, grid[0][0])
    return figure


def plot_suboptimality(summary, settings):
    maps = sorted(summary["map"].unique())
    look = looks(settings)
    figure, grid = panels("Mean sum-of-costs / lower bound, over the scenarios every setting solved "
                          "(1 = optimal)", maps)
    for axes, map_name in zip(grid[0], maps):
        for setting, lines, step in per_setting(axes, summary, map_name, settings):
            lines = lines.dropna(subset=["soc_over_lb_mean"])
            draw(axes, lines["agents"], lines["soc_over_lb_mean"], setting, look[setting], step)
        axes.set_ylim(bottom=1.0)
    label_axes(grid, "Agents", "Sum-of-costs / lower bound")
    add_legend(figure, grid[0][0])
    return figure


def plot_nodes(summary, settings):
    """Constraint-tree nodes expanded against the number of agents. None if
    there is nothing to draw: no chosen setting reports node counts, or no
    instance was solved by every chosen setting."""
    if summary["hl_expanded_mean"].isna().all():
        return None
    maps = sorted(summary["map"].unique())
    look = looks(settings)
    figure, grid = panels("Mean number of constraint-tree nodes expanded, over the scenarios every "
                          "setting solved", maps)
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
    label_axes(grid, "Agents", "CT nodes expanded (log scale)")
    add_legend(figure, grid[0][0])
    return figure


def solver_label(solver):
    """"M2:solve_eecbs" -> "EECBS"; "M1:solve" -> "M1"."""
    module, _, function = solver.partition(":")
    name = function.removeprefix("solve").strip("_")
    return name.upper() if name else module


def plot_by_w(runs, settings):
    """Success and cost against w, one line per solver. None if no chosen setting has a w."""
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
    figure, grid = panels("Effect of the suboptimality factor w: scenarios solved (top) and "
                          "sum-of-costs / lower bound on scenarios every setting solved (bottom)", maps, rows=2)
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
        grid[1][column].annotate("bound: w", xy=(w_values[0], w_values[0]), xytext=(8, -3),
                                 textcoords="offset points", ha="left", va="top", fontsize=7, color=MUTED)
        grid[1][column].set_xticks(w_values)
        grid[1][column].set_ylim(bottom=1.0)
    label_axes(grid, "w", "Solved")
    label_axes(grid, "w", "Sum-of-costs / lower bound", row=1)
    add_legend(figure, grid[0][0])
    return figure


def make_figures(folder, settings=None, tag=""):
    """Write every figure for <folder>/runs.csv. Returns the files written."""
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
    figures = {
        "success_rate": plot_success(summary, settings),
        "runtime": plot_runtime(summary, settings, float(chosen["timeout"].max())),
        "suboptimality": plot_suboptimality(summary, settings),
        "nodes": plot_nodes(summary, settings),
        "by_w": plot_by_w(chosen, settings),
    }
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
            figure.savefig(path, dpi=200)
            written.append(path)
    return written


def main(argv=None):
    parser = argparse.ArgumentParser(description="Draw the figures of an experiment.")
    parser.add_argument("folder", type=Path, help="results folder that holds runs.csv")
    parser.add_argument("--settings", nargs="+", metavar="NAME",
                        help="the settings to draw, in legend order (default: all; at most 8)")
    parser.add_argument("--tag", default="", help="prefix for the file names, to keep several sets of figures")
    args = parser.parse_args(argv)
    try:
        written = make_figures(args.folder, args.settings, args.tag)
    except ValueError as error:
        print(f"cannot draw: {error}", file=sys.stderr)
        return 2
    for path in written:
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
