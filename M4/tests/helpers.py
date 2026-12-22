"""A tiny benchmark folder for runner tests.

Map "lanes" is 3 rows by 6 columns with no obstacles.
- lanes-random-1.scen and lanes-random-3.scen: four agents whose straight
  paths never collide (see PARALLEL below).
- lanes-random-2.scen: two agents head-on in row 1; their straight paths swap cells.
"""

LANES_MAP = "type octile\nheight 3\nwidth 6\nmap\n......\n......\n......\n"

# (start x, start y, goal x, goal y) per agent. Straight-path costs: 3, 3, 2, 1.
PARALLEL = [(0, 0, 3, 0),   # row 0, columns 0 -> 3
            (0, 2, 3, 2),   # row 2, columns 0 -> 3
            (0, 1, 2, 1),   # row 1, columns 0 -> 2
            (4, 1, 5, 1)]   # row 1, columns 4 -> 5
HEAD_ON = [(0, 1, 3, 1), (3, 1, 0, 1)]


def scen_text(agents):
    lines = ["version 1"]
    lines += [f"0\tlanes.map\t6\t3\t{sx}\t{sy}\t{gx}\t{gy}\t1.00000000" for sx, sy, gx, gy in agents]
    return "\n".join(lines) + "\n"


def make_data_dir(tmp_path):
    data_dir = tmp_path / "data"
    (data_dir / "maps").mkdir(parents=True)
    (data_dir / "scen-random").mkdir()
    (data_dir / "maps" / "lanes.map").write_text(LANES_MAP)
    (data_dir / "scen-random" / "lanes-random-1.scen").write_text(scen_text(PARALLEL))
    (data_dir / "scen-random" / "lanes-random-2.scen").write_text(scen_text(HEAD_ON))
    (data_dir / "scen-random" / "lanes-random-3.scen").write_text(scen_text(PARALLEL))
    (data_dir / "scen-even").mkdir()
    (data_dir / "scen-even" / "lanes-even-1.scen").write_text(scen_text(PARALLEL))
    return data_dir


def fake(name):
    return f"M4.tests.fake_solvers:{name}"
