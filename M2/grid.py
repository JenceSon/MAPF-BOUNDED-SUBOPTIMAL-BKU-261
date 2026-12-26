"""Grid maps: free cells, 4-connected moves and BFS distances.

A grid is given row by row. A row is either a string in MovingAI format
('.', 'G' and 'S' are passable; anything else, such as '@' or 'T', is blocked)
or a sequence of numbers/booleans in which a truthy value means blocked.
A cell is a (row, col) tuple.
"""

from collections import deque

Cell = tuple[int, int]

PASSABLE = frozenset(".GS")
MOVES = ((-1, 0), (1, 0), (0, -1), (0, 1))


class Grid:
    def __init__(self, rows):
        blocked = [[(ch not in PASSABLE) if isinstance(ch, str) else bool(ch) for ch in row]
                   for row in rows]
        if not blocked or not blocked[0] or any(len(r) != len(blocked[0]) for r in blocked):
            raise ValueError("grid must be a non-empty rectangle")
        self.height = len(blocked)
        self.width = len(blocked[0])
        self._blocked = blocked
        self.num_free = sum(not b for row in blocked for b in row)
        self._neighbours = {
            (r, c): tuple((r + dr, c + dc) for dr, dc in MOVES if self.is_free((r + dr, c + dc)))
            for r in range(self.height) for c in range(self.width) if not blocked[r][c]
        }
        self._distances = {}

    def is_free(self, cell):
        r, c = cell
        return 0 <= r < self.height and 0 <= c < self.width and not self._blocked[r][c]

    def neighbours(self, cell):
        """Free cells one move away (up, down, left, right). Waiting is not included."""
        return self._neighbours[cell]

    def distances_to(self, goal):
        """Fewest moves from every free cell to `goal`, by BFS from the goal (cached).

        Cells that cannot reach the goal are absent from the returned dict.
        """
        if goal not in self._distances:
            dist = {goal: 0}
            queue = deque([goal])
            while queue:
                cell = queue.popleft()
                for nxt in self._neighbours[cell]:
                    if nxt not in dist:
                        dist[nxt] = dist[cell] + 1
                        queue.append(nxt)
            self._distances[goal] = dist
        return self._distances[goal]


def as_grid(grid):
    return grid if isinstance(grid, Grid) else Grid(grid)
