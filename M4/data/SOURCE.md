# Benchmark data

These files come from the MovingAI MAPF benchmark and are unchanged copies of the originals.

- Source: <https://movingai.com/benchmarks/mapf.html> (files under <https://movingai.com/benchmarks/mapf/>)
- Downloaded: 2026-12-22, with `python -m M4.download_data`
- Licence: Open Data Commons Attribution License (ODC-By) 1.0, <https://opendatacommons.org/licenses/by/1-0/>

## What is here

| Folder | Content |
|---|---|
| `maps/` | `empty-32-32`, `random-32-32-20`, `warehouse-10-20-10-2-1` |
| `scen-random/` | 25 "random" scenario files per map: start and goal cells chosen at random |
| `scen-even/` | 25 "even" scenario files per map: an even mix of short and long trips |
| `SHA256SUMS` | checksum of every file above; `python -m M4.download_data --check` compares them |

## Citation

The benchmark's authors ask that work using it cite:

> Roni Stern, Nathan R. Sturtevant, Ariel Felner, Sven Koenig, Hang Ma, Thayne T. Walker, Jiaoyang Li,
> Dor Atzmon, Liron Cohen, T. K. Satish Kumar, Eli Boyarski and Roman Barták.
> *Multi-Agent Pathfinding: Definitions, Variants, and Benchmarks.*
> Symposium on Combinatorial Search (SoCS), 2019, pages 151–158.
