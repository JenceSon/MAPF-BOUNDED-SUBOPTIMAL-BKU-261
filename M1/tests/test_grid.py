import pytest

from M1.grid import Grid, as_grid


def test_reads_movingai_characters_and_numbers():
    grid = Grid([".G@", "ST."])
    assert grid.is_free((0, 0)) and grid.is_free((0, 1)) and grid.is_free((1, 0))
    assert not grid.is_free((0, 2)) and not grid.is_free((1, 1))
    assert grid.num_free == 4
    numbers = Grid([[0, 0, 1], [0, 1, 0]])
    assert [numbers.is_free((r, c)) for r in range(2) for c in range(3)] == \
           [grid.is_free((r, c)) for r in range(2) for c in range(3)]


def test_outside_the_map_is_not_free():
    grid = Grid(["..", ".."])
    assert not grid.is_free((-1, 0)) and not grid.is_free((0, 2)) and not grid.is_free((2, 0))


def test_neighbours_skip_obstacles_and_borders():
    grid = Grid(["...", ".@.", "..."])
    assert set(grid.neighbours((0, 0))) == {(0, 1), (1, 0)}
    assert set(grid.neighbours((0, 1))) == {(0, 0), (0, 2)}


def test_distances_go_around_obstacles():
    grid = Grid(["...", ".@.", "..."])
    dist = grid.distances_to((2, 1))
    assert dist[(2, 1)] == 0 and dist[(0, 1)] == 4 and dist[(1, 0)] == 2


def test_unreachable_cells_have_no_distance():
    grid = Grid([".@."])
    assert (0, 2) not in grid.distances_to((0, 0))


def test_bad_maps_are_refused():
    with pytest.raises(ValueError):
        Grid([])
    with pytest.raises(ValueError):
        Grid(["..", "."])


def test_as_grid_keeps_a_grid():
    grid = Grid(["."])
    assert as_grid(grid) is grid
