# Benchmark results

Blood Chess v0.1.0 searched **46.3% fewer nodes** and ran in **45.6% less time** than its previous principal variation search (PVS) build at fixed depth. These are median reductions across eight positions from the same engine before and after late move reductions (LMR).

The comparison used Windows 11 on an Intel Core i3-12100 with one search thread and 16 MiB of hash. Each build ran three times per position and time budget. The benchmark alternated build order and started each search with an empty transposition table. At a one-second budget, the release reached a higher depth in five of eight positions and matched depth in the other three. [Search data](results/v0.1.0-lmr-vs-pvs.json)

## Fastchess matches

| Opponent | Wins | Draws | Losses | Blood Chess score |
| --- | ---: | ---: | ---: | ---: |
| [Previous PVS build](results/v0.1.0-vs-pvs.pgn) | 40 | 6 | 18 | **43/64** |
| [Rustic Alpha 3.0.0](results/v0.1.0-vs-rustic.pgn) | 17 | 8 | 39 | **21/64** |

Both matches used 32 openings with reversed colors at `10+0.1`. Match scores describe performance under those conditions.

## Run your own tests

Build the engine from the repository root, then use the benchmark runner to record perft throughput, fixed-depth node counts and timing, and fixed-movetime response latency.

```powershell
.\scripts\build-windows.ps1
python -B -m benchmarks.run .\build\blood-chess.exe .\build\benchmark.json --hash 16
```

To run a 64-game comparison against another UCI engine, provide the [Fastchess 1.8.3-alpha](https://github.com/Disservin/fastchess/releases/tag/v1.8.3-alpha) executable and the opponent executable.

```powershell
.\scripts\run-match.ps1 -Fastchess 'C:\path\to\fastchess.exe' -Opponent 'C:\path\to\engine.exe' -OpponentName Opponent -Rounds 32 -Concurrency 4 -Openings .\benchmarks\openings\lmr-comparison.epd
```

Match logs and PGNs are saved under `build\matches\`. By default the runner uses the four-position [smoke opening suite](openings/smoke.epd).
