"""Steps of build_mdd, recorded while the real function runs.

A trace function watches every line of M3/mdd.py, so the steps and the cells
shown in the demo are not written by hand.
"""

import linecache
import sys

from M1.grid import Grid
from M3.mdd import build_mdd

# (indent, text, note); the constants are line numbers of this pseudo-code.
CODE = [(0, "dựng_MDD(xuất phát, đích, c, constraint)", ""),
        (1, "L[0] ← {xuất phát}", ""),
        (1, "với t = 0 … c−1:", "lượt xuôi"),
        (2, "với mỗi ô u trong L[t]:", ""),
        (3, "với v là u hoặc ô kề u:", ""),
        (4, "nếu v kịp về đích và không bị cấm:", ""),
        (5, "lưu bước u→v, thêm v vào L[t+1]", ""),
        (1, "với t = c−1 … 0:", "lượt ngược"),
        (2, "bỏ bước u→v nếu v không còn", ""),
        (2, "bỏ ô u không còn bước nào", ""),
        (1, "trả về MDD", "")]
INIT, FOR_T, EACH_U, EACH_V, TEST, KEEP, BACK_T, DROP, SHRINK, DONE = 2, 3, 4, 5, 6, 7, 8, 9, 10, 11


def name(cell):
    """(1, 0) -> "a2": column a, row 2, as in the report."""
    return "abcdefgh"[cell[1]] + str(cell[0] + 1)


def cell(text):
    return int(text[1:]) - 1, ord(text[0]) - ord("a")


def watch(*args):
    """Run build_mdd(*args) and return (mdd, events). An event is
    ("test", t, u, v) when the forward pass tries the step u -> v, or
    (line, t, levels, moves) at a line of the backward pass."""
    events = []

    def on_line(frame, event, arg):
        if event == "line":
            text = linecache.getline(frame.f_code.co_filename, frame.f_lineno).strip()
            now = frame.f_locals
            if frame.f_code.co_name == "<listcomp>":
                if text.startswith("if dist[v]") and "v" in now:
                    events.append(("test", now["t"], now["u"], now["v"]))
            elif frame.f_code is build_mdd.__code__ and text.startswith(("moves[t] = [", "levels[t] = {", "for t in range(cost - 1", "return MDD")):
                events.append((text.split(" ")[0], now["t"], [set(level) for level in now["levels"]],
                               [list(steps) for steps in now["moves"]]))
        return on_line

    def on_call(frame, event, arg):
        return on_line if frame.f_code.co_filename == build_mdd.__code__.co_filename else None

    sys.settrace(on_call)
    try:
        mdd = build_mdd(*args)
    finally:
        sys.settrace(None)
    return mdd, events


def forward_steps(mdd, events, cost, dist, all_moves):
    """Two pictures per cell u: the cells v it can go to, then which of them are kept."""
    steps, levels, moves = [], [[] for _ in range(cost + 1)], []
    tests = [e for e in events if e[0] == "test"]
    levels[0] = [name(tests[0][2])]
    steps.append(dict(line=[INIT], levels=[list(x) for x in levels], moves=[],
                      say=f"Tầng 0 chỉ có ô xuất phát {levels[0][0]}."))
    for t in range(cost):
        left = cost - t - 1
        order = list(dict.fromkeys(e[2] for e in tests if e[1] == t))
        steps.append(dict(line=[FOR_T], t=t, left=left, levels=[list(x) for x in levels], moves=list(moves),
                          say=f"Từ tầng {t} sang tầng {t + 1}. Đi xong bước này agent còn {left} bước."))
        for u in order:
            tried = []
            for v in (e[3] for e in tests if e[1] == t and e[2] == u):
                ok = (u, v) in all_moves[t]
                tried.append(dict(v=name(v), need=dist[v], ok=ok, why="" if ok else "far" if dist[v] > left else "banned"))
            base = dict(t=t, u=name(u), left=left, tried=tried)
            steps.append(dict(base, line=[EACH_U, EACH_V], levels=[list(x) for x in levels], moves=list(moves),
                              say=f"Từ {name(u)}, agent đứng yên hoặc sang ô kề: " + ", ".join(x["v"] for x in tried) + "."))
            for x in tried:
                if x["ok"]:
                    moves.append([t, name(u), x["v"]])
                    if x["v"] not in levels[t + 1]:
                        levels[t + 1].append(x["v"])
            kept = [x["v"] for x in tried if x["ok"]]
            banned = [x["v"] for x in tried if x["why"] == "banned"]
            say = "Giữ " + " và ".join(kept) + "." if kept else f"Không giữ được ô nào từ {name(u)}."
            if banned:
                say += f" Bước {name(u)} → {banned[0]} bị constraint cấm."
            elif len(kept) < len(tried):
                say += f" Các ô còn lại cần nhiều hơn {left} bước mới về đích."
            steps.append(dict(base, line=[TEST, KEEP], judged=True, levels=[list(x) for x in levels], moves=list(moves), say=say))
    return steps


def backward_steps(events, cost, last):
    steps = []
    levels, moves = last["levels"], last["moves"]
    states = [e for e in events if e[0] != "test"]
    for i, (kind, t, lv, mv) in enumerate(states):
        if kind != "levels[t]":
            continue
        after = states[i + 1]  # the state once levels[t] has been set
        new_moves = [m for m in moves if m[0] != t or (cell(m[1]), cell(m[2])) in after[3][t]]
        new_levels = [[c for c in level if cell(c) in after[2][k]] for k, level in enumerate(levels)]
        cut = [m for m in moves if m not in new_moves]
        gone = [c for c in levels[t] if c not in new_levels[t]]
        if gone:
            say = f"Ô {', '.join(gone)} ở tầng {t} không còn bước nào đi tiếp, nên bị bỏ."
        else:
            say = f"Mọi ô ở tầng {t} vẫn đi tiếp được, không bỏ gì."
        steps.append(dict(line=[BACK_T, DROP, SHRINK], t=t, back=True, levels=levels, moves=moves, cut=cut,
                          gone=[[t, c] for c in gone], say=say))
        levels, moves = new_levels, new_moves
    return steps, levels, moves


def run(tab, title, rows, start, goal, cost, constraints=(), ban=None):
    grid = Grid(rows)
    dist = grid.distances_to(cell(goal))
    mdd, events = watch(grid, cell(start), cell(goal), cost, constraints)
    kept = [set() for _ in range(cost)]
    first_back = next(e for e in events if e[0] == "for" or e[0] == "moves[t]")
    for t, steps_t in enumerate(first_back[3]):
        kept[t] = set(steps_t)
    steps = forward_steps(mdd, events, cost, dist, kept)
    back, levels, moves = backward_steps(events, cost, steps[-1])
    assert [{cell(c) for c in level} for level in levels] == mdd.levels
    assert [{(cell(u), cell(v)) for k, u, v in moves if k == t} for t in range(cost)] == [set(m) for m in mdd.moves]
    widths = [mdd.width(t) for t in range(cost + 1)]
    forced = [t for t in range(1, cost) if widths[t] == 1]
    say = "Xong. Độ rộng các tầng: " + ", ".join(map(str, widths)) + ". "
    say += ("Tầng 1 và 2 chỉ còn một ô: agent bị ép." if len(forced) == cost - 1
            else "Tầng 1 và 2 có hai ô: agent còn lựa chọn.")
    done = dict(line=[DONE], levels=levels, moves=moves, widths=widths, say=say)
    return dict(scene="mdd", tab=tab, title=title, code=CODE, rows=rows, start=start, goal=goal, cost=cost, ban=ban,
                dist={name(c): d for c, d in dist.items()}, steps=steps + back + [done])
