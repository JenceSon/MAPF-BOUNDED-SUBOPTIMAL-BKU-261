"""Grid map for MAPF: free cells, 4-neighbour moves, BFS distances to a goal.

A cell is a (row, col) tuple. A map is a list of rows. A row is a string in
MovingAI format ('.', 'G', 'S' are free; every other character is an obstacle)
or a sequence of numbers in which a non-zero value is an obstacle.
"""

from collections import deque

FREE_CHARS = frozenset(".GS")
STEPS = ((-1, 0), (1, 0), (0, -1), (0, 1))  # up, down, left, right


class Grid:
    def __init__(self, rows):
        free = [[(ch in FREE_CHARS) if isinstance(ch, str) else not ch for ch in row]
                for row in rows]
        if not free or not free[0] or any(len(row) != len(free[0]) for row in free):
            raise ValueError("the map must be a non-empty rectangle")
        self.height = len(free)
        self.width = len(free[0])
        self._free = free
        self.num_free = sum(map(sum, free))
        self._neighbours = {}  # cell -> tuple of free cells one move away
        for r in range(self.height):
            for c in range(self.width):
                if free[r][c]:
                    self._neighbours[(r, c)] = tuple(
                        (r + dr, c + dc) for dr, dc in STEPS if self.is_free((r + dr, c + dc)))
        self._distances = {}  # goal -> {cell: distance}

    def is_free(self, cell):
        r, c = cell
        return 0 <= r < self.height and 0 <= c < self.width and self._free[r][c]

    def neighbours(self, cell):
        """Free cells one move away. Waiting in place is not included."""
        return self._neighbours[cell]

    def distances_to(self, goal):
        """{cell: fewest moves from cell to goal}, by BFS from the goal.
        Cells that cannot reach the goal are not in the dict. Cached per goal."""
        dist = self._distances.get(goal)
        if dist is None:
            dist = {goal: 0}
            queue = deque([goal])
            while queue:
                cell = queue.popleft()
                for nxt in self._neighbours[cell]:
                    if nxt not in dist:
                        dist[nxt] = dist[cell] + 1
                        queue.append(nxt)
            self._distances[goal] = dist
        return dist


def as_grid(grid):
    return grid if isinstance(grid, Grid) else Grid(grid)
