"""Write the demo page m3_demo.html.

    python -m M3.demo.record

Run from the root of the repo; needs the code of M1. The page replays what the
code of M3 did in real runs; see mdd_steps.py and search_steps.py.
"""

import json
from pathlib import Path

from M1.conflicts import Constraint

from .mdd_steps import cell, run as mdd_run
from .search_steps import choose_runs, tree_run

HERE = Path(__file__).parent


def main():
    rows = ["..."] * 3
    banned = Constraint(0, (cell("b2"), cell("c2")), 2)
    runs = [mdd_run("Dựng MDD", "Dựng MDD từng bước", rows, "a1", "c2", 3),
            mdd_run("Có constraint", "Dựng lại MDD ở node con", rows, "a1", "c2", 3, [banned], ban=["b2", "c2", 2]),
            *choose_runs(), tree_run()]
    page = (HERE / "page.template").read_text(encoding="utf-8")
    page = page.replace("/*FONTS*/", (HERE / "fonts.css").read_text()).replace("/*RUNS*/", json.dumps(runs, ensure_ascii=False))
    (HERE / "m3_demo.html").write_text(page, encoding="utf-8")
    for r in runs:
        print(f"{r['tab']}: {len(r['steps'])} steps")


if __name__ == "__main__":
    main()
