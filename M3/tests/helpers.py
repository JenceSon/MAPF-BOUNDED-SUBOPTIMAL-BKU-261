"""Shared by the tests: cell names as in the report, and its example instances."""


def cell(name):
    """"b3" -> (2, 1): column b, row 3."""
    return int(name[1]) - 1, ord(name[0]) - ord("a")


def path(names):
    return [cell(name) for name in names.split()]


FOUR_AGENTS = (["@....", ".@...", "@....", "..@..", "...@."],
               path("e2 e4 e5 d3"), path("b4 b5 d1 e2"))


def crossing(k):
    """Two agents that cross in an open k x k area: one goes right and down,
    the other down and right, and every pair of shortest paths collides."""
    n = k + 2
    return ["." * n] * n, [(1, 0), (0, 1)], [(n - 2, n - 1), (n - 1, n - 2)]
