"""ECBS (Barer et al., SoCS 2014): bounded-suboptimal CBS with focal search on
both levels.

High level:
    OPEN  = CT nodes not yet expanded, ordered by lb
    FOCAL = nodes in OPEN with cost <= w * lb_min, ordered by h_c (number of conflicts)
Expand the best FOCAL node; stop when it has no conflicts. Its cost is then
<= w * lb_min <= w * optimal cost.
"""

import heapq
from itertools import count
from math import inf

from .ct import SearchContext
from .focal_low_level import EPS, SearchTimeout


def solve(grid, starts, goals, timeout=60.0, w=1.2):
    """Return (paths, stats). paths is None unless stats["status"] == "solved".

    status is "solved", "timeout" or "no_solution" (some agent cannot reach its goal).
    stats["lb"] is a lower bound on the optimal sum of costs.
    """
    ctx = SearchContext("ECBS", grid, starts, goals, w, timeout)
    w = ctx.w
    tie = count()
    open_heap = []    # (lb, tie, node): every open node, to read lb_min
    wait_heap = []    # (cost, tie, node): open nodes with cost above the FOCAL threshold
    focal_heap = []   # (h_c, cost, tie, node): FOCAL
    threshold = -inf  # w * lb_min
    lb_min = 0

    def push(node):
        node.seq = next(tie)
        heapq.heappush(open_heap, (node.lb, node.seq, node))
        if node.cost <= threshold + EPS:
            heapq.heappush(focal_heap, (node.h_c, node.cost, node.seq, node))
        else:
            heapq.heappush(wait_heap, (node.cost, node.seq, node))

    try:
        root = ctx.root()
        if root is None:
            return ctx.result("no_solution")
        push(root)
        while True:
            ctx.check_time()
            while open_heap and open_heap[0][2].expanded:
                heapq.heappop(open_heap)
            if not open_heap:
                return ctx.result("no_solution", lb=lb_min)
            lb_min = open_heap[0][0]
            # lb_min never decreases (children have lb >= parent's lb), so the
            # threshold only rises and nodes only move from WAIT into FOCAL.
            if w * lb_min > threshold:
                threshold = w * lb_min
                while wait_heap and wait_heap[0][0] <= threshold + EPS:
                    node = heapq.heappop(wait_heap)[2]
                    heapq.heappush(focal_heap, (node.h_c, node.cost, node.seq, node))
            node = heapq.heappop(focal_heap)[3]
            if node.h_c == 0:
                return ctx.result("solved", node, lb_min)
            for child in ctx.expand(node):
                push(child)
    except SearchTimeout:
        return ctx.result("timeout", lb=lb_min)
