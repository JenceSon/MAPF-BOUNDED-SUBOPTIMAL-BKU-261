# Topic 9 — MAPF: CBS · ECBS · EECBS — Task Assignment

## Shared interface (agreed up front, so no one waits)
Everyone codes against these definitions from day 1. Until a teammate's part is ready, test your own part with small hand-made inputs.
- **Path:** list of cells, one per time step; an agent stays at its goal after arriving.
- **Constraint:** (agent, cell or edge, time).
- **CT node:** paths, constraints, cost.
- `find_conflicts(paths)` → list of (agent 1, agent 2, cell or edge, time).
- `solve(grid, starts, goals, timeout)` → paths + stats. Every solver provides it.
- CBS hooks: `choose_conflict(node)`, `heuristic(node)`, `bypass(node, child)`. Defaults until M3's versions are plugged in: first conflict, 0, no bypass.

## M1 — CBS (optimal solver)   Name: ____________
1. Implement space-time A* with vertex and edge constraints.
2. Implement `find_conflicts`.
3. Implement the CBS high level (constraint tree) with the three hooks.
4. Build the path animation for the video demo.
5. Write report: Introduction, Problem formulation & NP-hardness, proof that CBS is complete and optimal, complexity of space-time A* and CBS.
6. Present video part (6 min): problem, space-time A*, CBS step by step, demo.

## M2 — ECBS & EECBS (bounded-suboptimal solvers)   Name: ____________
1. Implement the focal-search low level.
2. Implement the ECBS high level.
3. Implement the EECBS high level.
4. Write report: focal search, proof that cost ≤ w × optimal, ECBS/EECBS complexity, why EECBS expands fewer nodes.
5. Present video part (6 min): focal search, ECBS vs EECBS, effect of w.

## M3 — CBS Improvements (bonus extension)   Name: ____________
1. Implement MDDs.
2. Implement prioritized conflicts (`choose_conflict`).
3. Implement the DG heuristic (`heuristic`).
4. Implement bypass (`bypass`).
5. Write report: the improvements as algorithm design techniques (Extension section).
6. Present video part (5 min): what each improvement does and why it speeds up CBS.

## M4 — Experiments & Results   Name: ____________
1. Download the MovingAI data (3 maps, 25 scenarios each) and write the map/scenario reader.
2. Implement a solution validator that checks every solution is collision-free. Write it separately from `find_conflicts`, so solver bugs can't hide.
3. Build the experiment runner (60 s timeout, results saved to CSV) and the statistics and plot scripts.
4. Run all experiments: CBS vs ECBS vs EECBS as the number of agents grows; CBS with and without each improvement; w = 1.01, 1.05, 1.1, 1.2.
5. Measure success rate, runtime, sum-of-costs and optimality gap; make the log–log runtime plot; profile the code to find the slowest parts.
6. Write the README and re-run everything from it on a clean machine.
7. Write report: Experiments, Conclusion & limitations.
8. Present video part (6 min): setup, results, conclusions.

## All members
1. Write unit tests for your own code.
