"""Steps of the conflict choice and of the two constraint trees, recorded from
real runs of M1's CBS on the 4-agent example of the report.

An agent often has several shortest paths. To get the paths drawn on the slides,
the demo replaces the low level of CBS by `slide_path`, which breaks ties in
another way than M1's A*. Everything else is the code of M1 and M3.
"""

import linecache
import sys
from unittest import mock

import M1.cbs
from M1.conflicts import is_edge, path_cost
from M1.low_level import LowLevelResult
from M3.conflict_selection import PrioritizedConflicts, classify
from M3.mdd import MDDCache
from M3.tests.helpers import FOUR_AGENTS

from .mdd_steps import name

AGENTS = "ABCD"
KINDS = ("non-cardinal", "semi-cardinal", "cardinal")

CHOOSE = [(0, "chọn_conflict(node)", ""),
          (1, "nhớ ← rỗng", ""),
          (1, "với mỗi conflict f, theo thời gian:", ""),
          (2, "lấy MDD của hai agent", "cache"),
          (2, "q ← số agent bị ép tại f", ""),
          (2, "nếu q = 2: trả về f", "cardinal"),
          (2, "nếu q lớn hơn của conflict đang nhớ:", ""),
          (3, "nhớ ← f", ""),
          (1, "trả về conflict đang nhớ", "")]
EACH_F, GET_MDD, COUNT, IS_CARDINAL, BETTER, REMEMBER, GIVE_BACK = 3, 4, 5, 6, 7, 8, 9

SEARCH = [(0, "CBS(bài toán)", ""),
          (1, "hàng đợi ← {node gốc}", ""),
          (1, "lặp:", ""),
          (2, "lấy node cost nhỏ nhất", ""),
          (2, "nếu hết conflict: xong", ""),
          (2, "chọn một conflict", "khác nhau"),
          (2, "tách thành hai node con", ""),
          (2, "đưa hai node con vào hàng đợi", "")]
QUEUE, POP, SOLVED, PICK, SPLIT, PUSH = 2, 4, 5, 6, 7, 8


def slide_path(grid, start, goal, constraints=(), deadline=None):
    """A shortest path that obeys the constraints, by breadth-first search in
    time. Neighbours are tried in the order right, down, left, up, wait."""
    banned = {(c.loc, c.t) for c in constraints}
    stop = max((c.t + 1 for c in constraints if c.loc == goal), default=0)
    layers = [{start: None}]
    for t in range(grid.num_free * 4 + stop):
        if goal in layers[t] and t >= stop:
            path = [goal]
            for k in range(t, 0, -1):
                path.append(layers[k][path[-1]])
            return LowLevelResult(path[::-1], 0, 0)
        layer = {}
        for u in layers[t]:
            for step in ((0, 1), (1, 0), (0, -1), (-1, 0), (0, 0)):
                v = (u[0] + step[0], u[1] + step[1])
                if grid.is_free(v) and v not in layer and (v, t + 1) not in banned and ((u, v), t) not in banned:
                    layer[v] = u
        layers.append(layer)
    return LowLevelResult(None, 0, 0)


class LoggedCache(MDDCache):
    """An MDDCache that notes which MDDs it had to build."""

    def __init__(self, problem, log):
        super().__init__(problem.grid, problem.starts, problem.goals)
        self.log = log

    def get(self, agent, cost, constraints=()):
        before = self.built
        mdd = super().get(agent, cost, constraints)
        self.log.append(("mdd", agent, self.built > before, mdd))
        return mdd


class WatchedChoice(PrioritizedConflicts):
    """The real hook, with a trace of the lines it runs. visits[i] holds the
    i-th node CBS expanded and the events seen while choosing its conflict."""

    WATCHED = {"kind = classify(": "look", "if kind == CARDINAL": "kind", "return conflict, kind": "cardinal",
               "best, best_kind = conflict, kind": "better", "return best, best_kind": "end"}

    def __init__(self):
        super().__init__()
        self.visits = []

    def __call__(self, node):
        log = []
        if self.mdds is None:
            self.mdds = LoggedCache(node.problem, log)
        self.mdds.log = log

        def on_line(frame, event, arg):
            if event == "line":
                text = linecache.getline(frame.f_code.co_filename, frame.f_lineno).strip()
                for start, what in self.WATCHED.items():
                    if text.startswith(start):
                        log.append((what, frame.f_locals["conflict"], frame.f_locals.get("kind")))
            return on_line

        code = PrioritizedConflicts._choose.__code__
        sys.settrace(lambda frame, event, arg: on_line if frame.f_code is code else None)
        try:
            chosen = super().__call__(node)
        finally:
            sys.settrace(None)
        self.visits.append((node, log, chosen))
        return chosen


def solve_on_slide_paths(choose):
    with mock.patch.object(M1.cbs, "space_time_astar", slide_path):
        return M1.cbs.solve(*FOUR_AGENTS, choose_conflict=choose, trace=True)[1]


def where(conflict):
    if is_edge(conflict.loc):
        u, v = map(name, conflict.loc)
        return f"{u} ↔ {v}"
    return name(conflict.loc)


def what(conflict):
    a, b = AGENTS[conflict.a1], AGENTS[conflict.a2]
    if is_edge(conflict.loc):
        return f"{a} và {b} đổi chỗ {where(conflict)} từ t = {conflict.t}"
    return f"{a} và {b} cùng ở {where(conflict)} lúc t = {conflict.t}"


def choose_run(tab, title, note, visit):
    node, log, chosen = visit
    listed = [dict(who=f"{AGENTS[c.a1]}, {AGENTS[c.a2]}", at=where(c), t=c.t, edge=is_edge(c.loc),
                   agents=[c.a1, c.a2], cells=[name(x) for x in (c.loc if is_edge(c.loc) else [c.loc])]) for c in node.conflicts]
    mdds, seen, kept, steps = {}, {}, None, []

    def add(line, say, **more):
        steps.append(dict(line=line, say=say, kinds=dict(seen), kept=kept, **more))

    add([1, 2], f"Node này có {len(listed)} conflict, xếp theo thời gian. Chưa biết loại nào cả.")
    for i, conflict in enumerate(node.conflicts):
        start = next((k for k, e in enumerate(log) if e[0] == "look" and e[1] == conflict), None)
        if start is None:
            break  # the real code stopped before this one
        events = []
        for e in log[start + 1:]:
            if e[0] == "look":
                break
            events.append(e)
        pair = [conflict.a1, conflict.a2]
        add([EACH_F], f"Xét conflict {i + 1}: {what(conflict)}.", now=i)
        built = [e[1] for e in events if e[0] == "mdd" and e[2]]
        for e in events:
            if e[0] == "mdd":
                mdds[e[1]] = e[3]
        ready = [a for a in pair if a not in built]
        names = lambda agents: " và ".join(AGENTS[a] for a in agents)
        if not ready:
            say = f"Chưa có MDD của {names(built)}: dựng rồi lưu vào cache."
        elif built:
            say = f"MDD của {names(ready)} đã có trong cache. Chỉ dựng thêm MDD của {names(built)}."
        else:
            say = f"MDD của {names(ready)} đều đã có trong cache, không phải dựng."
        view = [dict(agent=a, new=a in built, levels=[sorted(map(name, l)) for l in mdds[a].levels],
                     moves=[[t, name(u), name(v)] for t, m in enumerate(mdds[a].moves) for u, v in m],
                     n=(mdds[a].num_moves if is_edge(conflict.loc) else mdds[a].width)(conflict.t)) for a in pair]
        add([GET_MDD], say, now=i, mdds=view)
        kind = next(e[2] for e in events if e[0] == "kind")
        assert kind == sum(m["n"] == 1 for m in view)
        unit = "bước đi" if is_edge(conflict.loc) else "ô"
        forced = {0: "Không agent nào bị ép", 1: f"Chỉ {AGENTS[pair[view[1]['n'] == 1]]} bị ép", 2: "Cả hai bị ép"}[kind]
        add([COUNT], f"Lúc t = {conflict.t}: {AGENTS[pair[0]]} có {view[0]['n']} {unit}, {AGENTS[pair[1]]} có {view[1]['n']} {unit}. {forced}, q = {kind}.",
            now=i, mdds=view, count=True, q=kind)
        seen[i] = kind
        ends = {e[0] for e in events}
        if "cardinal" in ends:
            left = len(listed) - i - 1
            add([IS_CARDINAL], "Đây là cardinal: tách ngay" + (f", không cần xem {left} conflict còn lại." if left else "."),
                now=i, mdds=view, count=True, q=kind, chosen=i)
        elif "better" in ends:
            old, kept = kept, i
            add([BETTER, REMEMBER], f"Đây là {KINDS[kind]}" + (": ghi nhớ" if old is None else ", tốt hơn cái đang nhớ: thay vào") + ", rồi xem tiếp.",
                now=i, mdds=view, count=True, q=kind)
        else:
            add([BETTER], f"Đây là {KINDS[kind]}, không hơn cái đang nhớ, nên bỏ qua.", now=i, mdds=view, count=True, q=kind)
        if "end" in ends:
            add([GIVE_BACK], f"Đã xem hết, không có cardinal. Tách cái đang nhớ: {what(chosen)}.", chosen=kept)
    assert steps[-1]["chosen"] == node.conflicts.index(chosen)
    return dict(scene="choose", tab=tab, title=title, code=CHOOSE, note=note, rows=FOUR_AGENTS[0], conflicts=listed, steps=steps,
                cost=node.cost, paths=[[name(c) for c in p] for p in node.paths])


def choose_runs():
    watched = WatchedChoice()
    solve_on_slide_paths(watched)
    return [choose_run("Chọn conflict", "Chọn conflict để tách", "Node gốc của bài toán 4 agent", watched.visits[0]),
            choose_run("Không có cardinal", "Khi node không có cardinal", "Node mở thứ hai trong cây", watched.visits[1])]


def tree(choose, kind_of):
    """The constraint tree of one run, as nodes in order of creation, and the
    order in which CBS took them out of the queue."""
    events = solve_on_slide_paths(choose)["trace"]
    nodes, order = {}, []
    for e in events:
        if e["event"] == "generate":
            nodes[e["node"]] = dict(id=e["node"], parent=e["parent"], cost=e["cost"], conflicts=len(e["conflicts"]), kids=[])
            if e["parent"] is not None:
                nodes[e["parent"]]["kids"].append(e["node"])
        else:
            order.append(e["node"])
            if e["event"] == "expand":
                nodes[e["node"]]["kind"] = KINDS[kind_of[len(order) - 1]]
    leaf = iter(range(len(nodes)))

    def place(i, depth):
        node = nodes[i]
        node["y"] = depth
        xs = [place(k, depth + 1) for k in node["kids"]]
        node["x"] = sum(xs) / len(xs) if xs else next(leaf)
        return node["x"]

    place(0, 0)
    return list(nodes.values()), order


def tree_run():
    kinds = []

    def first(node):  # plain CBS: the first conflict; its kind is only noted for the picture
        cache = MDDCache(node.problem.grid, node.problem.starts, node.problem.goals)
        c = node.conflicts[0]
        kinds.append(classify(c, *(cache.get(a, path_cost(node.paths[a]), node.constraints_for(a)) for a in (c.a1, c.a2))))
        return c

    watched = WatchedChoice()
    plain_nodes, plain_order = tree(first, kinds)

    class Kinds:
        def __getitem__(self, i):
            node, _, chosen = watched.visits[i]
            return next(e[2] for e in watched.visits[i][1] if e[0] in ("cardinal", "kind") and e[1] == chosen)

    pc_nodes, pc_order = tree(watched, Kinds())
    trees = [dict(name="CBS gốc", rule="tách conflict sớm nhất", nodes=plain_nodes, order=plain_order),
             dict(name="CBS + Prioritized Conflicts", rule="tách cardinal trước", nodes=pc_nodes, order=pc_order)]
    best = plain_nodes[plain_order[-1]]["cost"]
    assert best == pc_nodes[pc_order[-1]]["cost"]

    def taken(T, i):
        """Why this node: say what else was waiting with the same cost."""
        node = T["nodes"][T["order"][i]]
        done = T["order"][:i]
        waiting = [n for n in T["nodes"] if n["id"] != node["id"] and n["id"] not in done and n["parent"] in done]
        same = sorted(n["conflicts"] for n in waiting if n["cost"] == node["cost"])
        text = f"cost {node['cost']}"
        if same and same[0] > node["conflicts"]:
            text += f", ít conflict nhất ({node['conflicts']} so với {same[0]})"
        return text

    steps = [dict(line=[QUEUE], pops=[0, 0], done=[0, 0], say="Hai cách bắt đầu từ cùng một node gốc: cost 18, 5 conflict.")]
    for i in range(max(len(T["order"]) for T in trees)):
        live = [i < len(T["order"]) for T in trees]
        pops = [min(i + 1, len(T["order"])) for T in trees]
        say = [f"{short}: mở node {taken(T, i)}." for short, T, on in zip(("CBS gốc", "CBS+PC"), trees, live) if on]
        steps.append(dict(line=[POP], pops=pops, done=[min(i, len(T["order"])) for T in trees], say=" ".join(say)))
        ends = [on and i == len(T["order"]) - 1 for T, on in zip(trees, live)]
        say = []
        for short, T, on, end in zip(("CBS gốc", "CBS+PC"), trees, live, ends):
            if not on:
                continue
            node = T["nodes"][T["order"][i]]
            if end:
                say.append(f"{short}: node hết conflict, đây là lời giải cost {node['cost']}.")
            else:
                kids = [T["nodes"][k]["cost"] for k in node["kids"]]
                say.append(f"{short}: tách {node['kind']}, hai node con cost {' và '.join(map(str, kids))}.")
        line = ([PICK, SPLIT, PUSH] if any(on and not end for on, end in zip(live, ends)) else []) + ([SOLVED] if any(ends) else [])
        steps.append(dict(line=line, pops=pops, done=pops, say=" ".join(say)))
    counts = [len(T["order"]) for T in trees]
    steps.append(dict(line=[SOLVED], pops=counts, done=counts, end=True,
                      say=f"Cùng cost {best}: CBS gốc mở {counts[0]} node, CBS+PC mở {counts[1]} node. "
                          f"Node còn lại đều có cost từ {best} trở lên, không thể rẻ hơn."))
    real = [M1.cbs.solve(*FOUR_AGENTS, choose_conflict=c)[1]["hl_expanded"] + 1 for c in (None, PrioritizedConflicts())]
    return dict(scene="tree", tab="Hai cây", title="CBS và CBS+PC trên cùng bài toán", code=SEARCH, trees=trees, best=best, steps=steps,
                foot=f"Demo dùng đúng các đường đi trong slide. Khi để A* của nhóm tự chọn đường, hai con số là {real[0]} và {real[1]} node.")
