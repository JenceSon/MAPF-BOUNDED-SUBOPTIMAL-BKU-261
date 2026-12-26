"""EECBS (Li, Ruml & Koenig, AAAI 2021): ECBS whose high level uses Explicit
Estimation Search (EES) instead of focal search. The low level is the same.

High level keeps three views of the open CT nodes:
    CLEANUP ordered by lb                            (admissible: lower bound)
    OPEN    ordered by f_hat = cost + h_hat          (h_hat: learned estimate of the cost still to add)
    FOCAL   = {N in OPEN : f_hat(N) <= w * f_hat_min}, ordered by h_c
Each iteration picks, with lb_min = lb(best CLEANUP node):
    1. best FOCAL node  if its cost <= w * lb_min
    2. else best OPEN node if its cost <= w * lb_min
    3. else best CLEANUP node (this is what raises lb_min)
Every selected node has cost <= w * lb_min, so a conflict-free one is a
solution of cost <= w * optimal cost.

h_hat is learned online from one-step errors (Thayer, Dionne & Ruml 2011):
after expanding N, with bc its best child,
    eps_d = h_c(bc) - (h_c(N) - 1)       how far the conflict count failed to drop by 1
    eps_h = cost(bc) - cost(N)           how much the cost rose
and   h_hat(N) = h_c(N) / (1 - avg eps_d) * avg eps_h.
"""

import heapq
from bisect import bisect_left, bisect_right
from itertools import count
from math import inf

from .ct import SearchContext
from .focal_low_level import EPS, SearchTimeout


class OneStepErrors:
    """Running averages of the one-step errors, and the h_hat they predict."""

    def __init__(self):
        self.sum_d = 0.0
        self.sum_h = 0.0
        self.count = 0

    def averages(self):
        if self.count == 0:
            return 0.0, 0.0
        return self.sum_d / self.count, self.sum_h / self.count

    def h_hat(self, h_c):
        eps_d, eps_h = self.averages()
        if h_c == 0 or eps_h <= 0:
            # No conflicts left, or the cost is not expected to rise.
            # (A negative estimate is clamped to 0: it would let w * f_hat_min
            # drop below f_hat_min and leave FOCAL empty.)
            return 0.0
        if eps_d >= 1:
            # On average an expansion does not remove a conflict: the model
            # predicts the conflicts never reach 0, i.e. unbounded cost to go.
            return inf
        return h_c / (1 - eps_d) * eps_h

    def update(self, parent, children):
        if not children:
            return
        best = min(children, key=lambda c: (c.f_hat, c.h_c))
        self.sum_d += best.h_c - (parent.h_c - 1)
        self.sum_h += best.cost - parent.cost
        self.count += 1


def solve(grid, starts, goals, timeout=60.0, w=1.2):
    """Return (paths, stats). paths is None unless stats["status"] == "solved".

    status is "solved", "timeout" or "no_solution" (some agent cannot reach its goal).
    stats["lb"] is a lower bound on the optimal sum of costs.
    """
    ctx = SearchContext("EECBS", grid, starts, goals, w, timeout)
    w = ctx.w
    ctx.stats.update(selected_focal=0, selected_open=0, selected_cleanup=0)
    errors = OneStepErrors()
    tie = count()
    cleanup_heap = []  # (lb, tie, node)
    open_heap = []     # (f_hat, h_c, tie, node)
    focal_heap = []    # (h_c, cost, tie, node); may hold entries above the threshold, dropped lazily
    by_f_hat = []      # (f_hat, tie, node) sorted: finds the nodes that enter FOCAL when the threshold rises
    threshold = -inf   # w * f_hat_min
    lb_min = 0

    def push(node):
        node.seq = next(tie)
        node.h_hat = errors.h_hat(node.h_c)  # computed once, with the errors known now
        node.f_hat = node.cost + node.h_hat
        heapq.heappush(cleanup_heap, (node.lb, node.seq, node))
        heapq.heappush(open_heap, (node.f_hat, node.h_c, node.seq, node))
        entry = (node.f_hat, node.seq, node)
        by_f_hat.insert(bisect_left(by_f_hat, entry[:2]), entry)
        if node.f_hat <= threshold + EPS:
            node.in_focal = True
            heapq.heappush(focal_heap, (node.h_c, node.cost, node.seq, node))

    def finish(status, node=None, lb=None):
        ctx.stats["eps_d_avg"], ctx.stats["eps_h_avg"] = errors.averages()
        return ctx.result(status, node, lb)

    def top(heap, index):
        while heap and heap[0][index].expanded:
            heapq.heappop(heap)
        return heap[0][index] if heap else None

    try:
        root = ctx.root()
        if root is None:
            return finish("no_solution")
        push(root)
        while True:
            ctx.check_time()
            best_lb = top(cleanup_heap, 2)
            if best_lb is None:
                return finish("no_solution", lb=lb_min)
            best_open = top(open_heap, 3)
            lb_min = best_lb.lb

            # Keep the invariant: every open node with f_hat <= threshold is in FOCAL.
            # f_hat_min can go down as well as up. When the threshold rises,
            # add the nodes in the new range; when it falls, nodes above it are
            # dropped lazily when they reach the top of FOCAL.
            new_threshold = w * best_open.f_hat
            if new_threshold > threshold:
                i = bisect_right(by_f_hat, (threshold, inf))
                while i < len(by_f_hat) and by_f_hat[i][0] <= new_threshold + EPS:
                    node = by_f_hat[i][2]
                    if not node.in_focal:
                        node.in_focal = True
                        heapq.heappush(focal_heap, (node.h_c, node.cost, node.seq, node))
                    i += 1
            threshold = new_threshold
            while focal_heap[0][3].expanded or focal_heap[0][3].f_hat > threshold + EPS:
                heapq.heappop(focal_heap)[3].in_focal = False
            best_focal = focal_heap[0][3]

            bound = w * lb_min + EPS
            if best_focal.cost <= bound:
                node = best_focal
                ctx.stats["selected_focal"] += 1
            elif best_open.cost <= bound:
                node = best_open
                ctx.stats["selected_open"] += 1
            else:
                node = best_lb  # cost(N) <= w * lb(N) holds for every node
                ctx.stats["selected_cleanup"] += 1

            if node.h_c == 0:
                return finish("solved", node, lb_min)
            del by_f_hat[bisect_left(by_f_hat, (node.f_hat, node.seq))]
            children = ctx.expand(node)
            for child in children:
                push(child)
            errors.update(node, children)
    except SearchTimeout:
        return finish("timeout", lb=lb_min)
