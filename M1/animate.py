"""Animations for the demo: the agents moving along their paths, and CBS
working through its constraint tree one step at a time.

    python -m M1.animate paths --demo --out M1/figures/demo_paths.gif
    python -m M1.animate cbs   --demo --out M1/figures/demo_cbs.gif
    python -m M1.animate paths --map random-32-32-20 --scen-set even --scen-id 1 \\
        --agents 20 --solver M1:solve_cbs --out cbs_20.gif

The output format follows the file name: .gif (needs Pillow, which comes with
matplotlib) or .mp4 (needs ffmpeg on the PATH). With "cbs", a .png or .pdf
name saves one picture of the last step instead of an animation.
--map reads a benchmark instance with M4's reader, so M4's code must be there.

Needs matplotlib; the solver itself does not.
"""

import argparse
import importlib
import json
import sys

from matplotlib.animation import FFMpegWriter, PillowWriter
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import Circle, Rectangle

from .conflicts import is_edge
from .grid import as_grid

# Okabe-Ito colours: told apart with the common kinds of colour blindness.
# (Its yellow is left out: the white agent numbers cannot be read on it.)
COLOURS = ("#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00", "#666666")

# A small instance on which CBS needs a few steps: two agents swap the ends of
# the top row of a 2 x 3 map, and one of them must step down to let the other pass.
DEMO = (["...", "..."], [(0, 0), (0, 2)], [(0, 2), (0, 0)])


def colour_of(agent):
    return COLOURS[agent % len(COLOURS)]


def position(path, time):
    """Where the agent is at a time between two time steps, as (row, col)
    numbers: it moves in a straight line from path[t] to path[t + 1], and
    stands on its last cell after the path ends."""
    t = int(time)
    here = path[t] if t < len(path) else path[-1]
    there = path[t + 1] if t + 1 < len(path) else path[-1]
    part = time - t
    return (here[0] + (there[0] - here[0]) * part, here[1] + (there[1] - here[1]) * part)


def tree_layout(parents):
    """{node: (x, depth)} for a tree given as {node: parent}, the root having
    parent None. Leaves get x = 0, 1, 2, ... from left to right; a parent is
    centred over its children. Children keep the order of their numbers."""
    children = {node: [] for node in parents}
    root = None
    for node in sorted(parents):
        if parents[node] is None:
            root = node
        else:
            children[parents[node]].append(node)
    place = {}
    next_leaf = 0
    stack = [(root, 0, False)]
    while stack:
        node, depth, children_done = stack.pop()
        if not children[node]:
            place[node] = (float(next_leaf), depth)
            next_leaf += 1
        elif children_done:
            xs = [place[child][0] for child in children[node]]
            place[node] = ((xs[0] + xs[-1]) / 2, depth)
        else:
            stack.append((node, depth, True))
            for child in reversed(children[node]):
                stack.append((child, depth + 1, False))
    return place


def _draw_map(ax, grid):
    """The map: grey obstacles, thin lines between the cells; row 0 on top.
    The whole map is one image, so that a large map is as fast as a small one."""
    grid = as_grid(grid)
    cells = [[1.0 if grid.is_free((r, c)) else 0.27 for c in range(grid.width)]
             for r in range(grid.height)]
    ax.imshow(cells, cmap="gray", vmin=0, vmax=1, interpolation="nearest", zorder=0,
              extent=(-0.5, grid.width - 0.5, grid.height - 0.5, -0.5))
    if grid.width <= 40 and grid.height <= 40:
        ax.vlines([c - 0.5 for c in range(1, grid.width)], -0.5, grid.height - 0.5,
                  color="#cccccc", linewidth=0.5, zorder=0.5)
        ax.hlines([r - 0.5 for r in range(1, grid.height)], -0.5, grid.width - 0.5,
                  color="#cccccc", linewidth=0.5, zorder=0.5)
    ax.set_xlim(-0.5, grid.width - 0.5)
    ax.set_ylim(grid.height - 0.5, -0.5)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])


def _writer(out, fps):
    return FFMpegWriter(fps=fps) if str(out).lower().endswith(".mp4") else PillowWriter(fps=fps)


def _figure(width, height):
    figure = Figure(figsize=(width, height))
    FigureCanvasAgg(figure)
    return figure


def animate_paths(grid, paths, out, title="", fps=20, frames_per_step=None, dpi=110):
    """Save an animation of the agents following `paths`. A goal is a square
    outline in the agent's colour; an agent is a disc with its number.
    frames_per_step is chosen so that a long solution still gives a short
    animation (at most about 400 frames), unless it is given."""
    grid = as_grid(grid)
    scale = min(1.5, 9 / max(grid.width, grid.height))  # inches per cell
    figure = _figure(grid.width * scale + 0.4, grid.height * scale + 0.9)
    ax = figure.add_axes((0.02, 0.02, 0.96, 0.88))
    _draw_map(ax, grid)
    numbered = len(paths) <= 40 and scale >= 0.25
    discs, labels = [], []
    for agent, path in enumerate(paths):
        goal = path[-1]
        ax.add_patch(Rectangle((goal[1] - 0.4, goal[0] - 0.4), 0.8, 0.8, fill=False,
                               edgecolor=colour_of(agent), linewidth=1.6, zorder=1))
        disc = Circle((path[0][1], path[0][0]), 0.33, facecolor=colour_of(agent),
                      edgecolor="black", linewidth=0.6, zorder=2)
        ax.add_patch(disc)
        discs.append(disc)
        if numbered:
            labels.append(ax.text(path[0][1], path[0][0], str(agent), ha="center", va="center",
                                  fontsize=8, color="white", fontweight="bold", zorder=3))
    heading = figure.text(0.5, 0.95, "", ha="center", va="center", fontsize=11)
    last = max((len(path) - 1 for path in paths), default=0)
    if frames_per_step is None:
        frames_per_step = max(2, min(8, 400 // max(last, 1)))
    frames = last * frames_per_step + 1
    hold = fps  # stand still for one second at the end
    writer = _writer(out, fps)
    with writer.saving(figure, str(out), dpi):
        for frame in range(frames + hold):
            time = min(frame, frames - 1) / frames_per_step
            for agent, path in enumerate(paths):
                row, col = position(path, time)
                discs[agent].center = (col, row)
                if numbered:
                    labels[agent].set_position((col, row))
            heading.set_text(f"{title}   t = {int(time)} / {last}".strip())
            writer.grab_frame()
    return frames + hold


def cbs_steps(trace):
    """Turn stats["trace"] of solve_cbs into one entry per picture: the state
    of the constraint tree when a node is taken from OPEN.

    Each step is a dict: node (its number), conflict (the one being split, or
    None for the solution), nodes ({number: info} of every node generated so
    far, info having parent, constraint, cost, paths, conflicts) and done (the
    numbers of the nodes expanded before this step).
    """
    nodes, done, steps = {}, [], []
    for event in trace:
        kind = event["event"]
        if kind == "generate":
            nodes[event["node"]] = {key: event[key] for key in
                                    ("parent", "constraint", "cost", "paths", "conflicts")}
        elif kind == "bypass":
            child = nodes.pop(event["child"])
            nodes[event["node"]] = {**nodes[event["node"]], "cost": child["cost"],
                                    "paths": child["paths"], "conflicts": child["conflicts"]}
        else:
            if steps:  # the node of the step before has now been split into its children
                done.append(steps[-1]["node"])
                steps[-1]["after"] = {number: dict(info) for number, info in nodes.items()}
            steps.append({"node": event["node"], "conflict": event.get("conflict"),
                          "nodes": {number: dict(info) for number, info in nodes.items()},
                          "done": list(done)})
    if steps:
        steps[-1].setdefault("after", steps[-1]["nodes"])
    return steps


def _constraint_text(constraint):
    agent, loc, t = constraint
    if is_edge(loc):
        (r1, c1), (r2, c2) = loc
        return f"a{agent}: ({r1},{c1})→({r2},{c2}), t={t}"
    return f"a{agent}: ({loc[0]},{loc[1]}), t={t}"


def _draw_step(figure, grid, step, number, total):
    """One picture: on the left the paths of the node taken from OPEN with the
    conflict marked in red, on the right the constraint tree so far."""
    figure.clear()
    info = step["nodes"][step["node"]]
    conflict = step["conflict"]
    left = figure.add_axes((0.02, 0.05, 0.30, 0.78))
    _draw_map(left, grid)
    count = len(info["paths"])
    for agent, path in enumerate(info["paths"]):
        shift = (agent - (count - 1) / 2) * 0.12  # so that paths on the same cells stay visible
        xs = [cell[1] + shift for cell in path]
        ys = [cell[0] + shift for cell in path]
        left.plot(xs, ys, color=colour_of(agent), linewidth=2.2, zorder=2, solid_capstyle="round")
        left.add_patch(Circle((xs[0], ys[0]), 0.2, facecolor=colour_of(agent), edgecolor="black",
                              linewidth=0.6, zorder=3))
        left.text(xs[0], ys[0], str(agent), ha="center", va="center", fontsize=7, color="white",
                  fontweight="bold", zorder=4)
        left.add_patch(Rectangle((path[-1][1] - 0.4, path[-1][0] - 0.4), 0.8, 0.8, fill=False,
                                 edgecolor=colour_of(agent), linewidth=1.6, zorder=1))
    if conflict is None:
        text = f"Bước {number}/{total}: node N{step['node']} không còn conflict. " \
               f"Lời giải tối ưu, cost = {info['cost']}"
    else:
        a1, a2, loc, t = conflict
        if is_edge(loc):
            (r1, c1), (r2, c2) = loc
            left.plot([c1, c2], [r1, r2], color="red", linewidth=6, alpha=0.45, zorder=5)
            where = f"cạnh ({r1},{c1})–({r2},{c2})"
        else:
            left.add_patch(Circle((loc[1], loc[0]), 0.45, fill=False, edgecolor="red",
                                  linewidth=3, zorder=5))
            where = f"ô ({loc[0]},{loc[1]})"
        text = f"Bước {number}/{total}: mở node N{step['node']} (cost = {info['cost']}), " \
               f"tách conflict của a{a1} và a{a2} tại {where}, t = {t}"
    figure.text(0.5, 0.93, text, ha="center", va="center", fontsize=11)
    left.set_title(f"Đường đi của node N{step['node']}", fontsize=10)

    right = figure.add_axes((0.34, 0.05, 0.65, 0.78))
    right.set_title("Cây ràng buộc", fontsize=10)
    right.axis("off")
    shown = step["after"]
    place = tree_layout({node: shown[node]["parent"] for node in shown})
    width = max(x for x, _ in place.values()) + 1
    depth = max(d for _, d in place.values()) + 1
    right.set_xlim(-0.7, width - 0.3)
    right.set_ylim(depth - 0.5, -0.5)
    for node, (x, y) in place.items():
        parent = shown[node]["parent"]
        if parent is not None:
            px, py = place[parent]
            right.plot([px, x], [py, y], color="#888888", linewidth=1, zorder=1)
        if node == step["node"]:
            face = "#b7e4c7" if conflict is None else "#ffd166"
        elif node in step["done"]:
            face = "#dddddd"
        else:
            face = "white"
        added = shown[node]["constraint"]
        label = f"N{node}: cost {shown[node]['cost']}, {len(shown[node]['conflicts'])} conflict"
        if added is not None:
            label += "\ncấm " + _constraint_text(added)
        right.text(x, y, label, ha="center", va="center", fontsize=7, zorder=2,
                   bbox={"boxstyle": "round,pad=0.3", "facecolor": face, "edgecolor": "black"})


def animate_cbs(grid, trace, out, seconds_per_step=2.5, dpi=120):
    """Save CBS step by step, from stats["trace"] of solve_cbs(..., trace=True).

    Meant for small instances: the whole constraint tree is drawn. A .png or
    .pdf name saves only the picture of the last step.
    """
    steps = cbs_steps(trace)
    if not steps:
        raise ValueError("the trace has no steps; was the instance solved with trace=True?")
    figure = _figure(13, 5.2)
    if str(out).lower().endswith((".png", ".pdf")):
        _draw_step(figure, grid, steps[-1], len(steps), len(steps))
        figure.savefig(str(out), dpi=dpi)
        return 1
    writer = _writer(out, 2)
    with writer.saving(figure, str(out), dpi):
        for number, step in enumerate(steps, 1):
            _draw_step(figure, grid, step, number, len(steps))
            for _ in range(max(1, round(seconds_per_step * 2))):
                writer.grab_frame()
    return len(steps)


def _option(text):
    key, _, value = text.partition("=")
    try:
        return key, json.loads(value)
    except ValueError:
        return key, value


def main(argv=None):
    parser = argparse.ArgumentParser(description="Animate MAPF paths, or CBS step by step.")
    parser.add_argument("what", choices=("paths", "cbs"))
    parser.add_argument("--out", required=True, help="output file: .gif or .mp4 (cbs also: .png, .pdf)")
    parser.add_argument("--demo", action="store_true", help="use the small built-in instance")
    parser.add_argument("--map", help="benchmark map name, e.g. random-32-32-20 (needs M4)")
    parser.add_argument("--scen-set", default="even", choices=("random", "even"))
    parser.add_argument("--scen-id", type=int, default=1)
    parser.add_argument("--agents", type=int, default=10)
    parser.add_argument("--solver", default="M1:solve_cbs", help="module:function")
    parser.add_argument("--arg", action="append", default=[], metavar="KEY=VALUE",
                        help="an option for the solver, e.g. w=1.2 (repeatable)")
    parser.add_argument("--timeout", type=float, default=60.0)
    args = parser.parse_args(argv)

    if args.demo == bool(args.map):
        parser.error("give either --demo or --map")
    if args.demo:
        grid, starts, goals = DEMO
        name = "demo"
    else:
        from M4.benchmark import load_instance, map_path, scenario_path
        grid, starts, goals = load_instance(
            map_path(args.map), scenario_path(args.map, args.scen_set, args.scen_id), args.agents)
        name = f"{args.map}, {args.agents} agent"
    options = dict(_option(text) for text in args.arg)
    if args.what == "cbs":
        if args.solver != "M1:solve_cbs":
            parser.error("the step-by-step animation is only for M1:solve_cbs")
        options["trace"] = True
    module_name, _, function_name = args.solver.partition(":")
    solve = getattr(importlib.import_module(module_name), function_name)
    paths, stats = solve(grid, starts, goals, args.timeout, **options)
    if paths is None:
        print(f"not solved: {stats.get('status')}", file=sys.stderr)
        return 1
    if args.what == "cbs":
        count = animate_cbs(grid, stats["trace"], args.out)
        print(f"{args.out}: {count} steps, sum of costs {stats['soc']}")
    else:
        title = f"{stats.get('algorithm', args.solver)}, {name}, SoC = {stats.get('soc')}"
        count = animate_paths(grid, paths, args.out, title)
        print(f"{args.out}: {count} frames, sum of costs {stats.get('soc')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
