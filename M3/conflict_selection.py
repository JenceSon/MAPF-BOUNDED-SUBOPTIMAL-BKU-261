"""Prioritized Conflicts (Boyarski et al., IJCAI 2015): which conflict of a CT
node CBS should split.

An agent is forced at a conflict if its MDD has only one choice there: one cell
at that time for a vertex conflict, one step for an edge conflict. A child that
forbids the only choice of its agent costs more than the node. The number of
forced agents is the kind of the conflict:

    2  cardinal       both children cost more
    1  semi-cardinal  exactly one child costs more
    0  non-cardinal   no child costs more

Cardinal conflicts are split first, then semi-cardinal, then non-cardinal ones.
Which conflict is split never changes the cost of the solution CBS returns, only
the number of CT nodes it needs.
"""

import time

from M1.conflicts import is_edge, path_cost

from .mdd import MDDCache

NON_CARDINAL, SEMI_CARDINAL, CARDINAL = 0, 1, 2


def is_forced(mdd, conflict):
    """True if the agent of this MDD has only one choice at the conflict. An
    agent parked on its goal is always forced."""
    choices = mdd.num_moves(conflict.t) if is_edge(conflict.loc) else mdd.width(conflict.t)
    return choices == 1


def classify(conflict, mdd1, mdd2):
    """The kind of a conflict, from the MDDs of its agents a1 and a2."""
    return is_forced(mdd1, conflict) + is_forced(mdd2, conflict)


class PrioritizedConflicts:
    """The `choose_conflict` hook of M1's CBS. Use a new object for every call
    of the solver: it keeps the MDDs of that problem, and counts its own work."""

    def __init__(self):
        self.chosen = [0, 0, 0]  # number of conflicts chosen, by kind
        self.seconds = 0.0       # total time spent here, MDDs included
        self.mdds = None

    def __call__(self, node):
        began = time.perf_counter()
        conflict, kind = self._choose(node)
        self.chosen[kind] += 1
        self.seconds += time.perf_counter() - began
        return conflict

    def _choose(self, node):
        if self.mdds is None:
            problem = node.problem
            self.mdds = MDDCache(problem.grid, problem.starts, problem.goals)
        constraints = {}  # agent -> its constraints in this node
        for constraint in node.constraints():
            constraints.setdefault(constraint.agent, []).append(constraint)
        found = {}  # agent -> its MDD in this node

        def mdd_of(agent):
            if agent not in found:
                found[agent] = self.mdds.get(agent, path_cost(node.paths[agent]),
                                             constraints.get(agent, ()))
            return found[agent]

        # node.conflicts is in time order, so the first conflict of the best
        # kind wins, and ties are broken in the same way as in plain CBS.
        best, best_kind = None, -1
        for conflict in node.conflicts:
            kind = classify(conflict, mdd_of(conflict.a1), mdd_of(conflict.a2))
            if kind == CARDINAL:
                return conflict, kind
            if kind > best_kind:
                best, best_kind = conflict, kind
        return best, best_kind
