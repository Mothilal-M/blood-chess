# Blood Chess Phase 1

This package implements standard-chess positions, legal move generation, and perft in Blood 0.0.26. The Phase 0 package remains available as a separate native build and UCI smoke test.

## Build and verify on Windows

Run these commands from the project root after setting up the verified Phase 0 compiler and the Visual Studio x64 C++ and Clang tools.

```powershell
python -m pip install -r .\blood-chess-phase1\requirements-test.txt
.\blood-chess-phase1\run-phase1.ps1
```

The runner discovers Visual Studio with `vswhere`. Pass `-VisualStudio 'D:\VisualStudio\2022\BuildTools'` to select a specific installation. It runs the Blood native tests, builds `blood-chess-phase1\build\blood-chess-phase1.exe` in release mode, verifies the Windows x64 PE header, and runs the Python checks over redirected stdin and stdout.

## Engine commands

| Command | Result |
| --- | --- |
| `position startpos [moves ...]` | Load the starting position and apply the listed legal UCI moves. |
| `position fen <six FEN fields> [moves ...]` | Load a FEN and apply optional legal moves. |
| `go perft <depth>` | Count legal leaf positions. Depth zero counts the current position. |
| `go divide <depth>` | Print a node count per legal root move and the total. |
| `d` | Print the current position as FEN. |
| `play <move>`, `undo` | Apply one legal UCI move or undo the last move in the current position history. |
| `status` | Report ongoing play, check, checkmate, or stalemate. |

FEN output includes the en passant target after every double pawn push, even when the other side has no legal en passant reply. An invalid FEN or illegal move in a position command leaves the previous game intact. The Phase 2 entry point adds search and draw adjudication to this package.

The verification suite checks the [published perft positions](https://www.chessprogramming.org/Perft_Results) and compares seeded move sets, root divide counts, and FENs before and after make/unmake with the pinned `chess` library.

## Phase 2 playable engine

```powershell
.\blood-chess-phase1\run-phase1.ps1 -Phase 2
```

The Phase 2 runner writes `build\blood-chess-phase2.exe` and verifies it over a live UCI pipe. It runs one search worker while the command loop reads stdin. Search uses iterative deepening, alpha-beta negamax, capture and promotion ordering, and quiescence with check evasions. Evaluation tapers material and piece-square scores between middlegame and endgame.

Use `go depth N`, `go nodes N`, `go movetime MS`, or normal UCI clock fields (`wtime`, `btime`, `winc`, `binc`, `movestogo`). The engine also accepts `searchmoves`, `mate`, `infinite`, and `ponder` with `ponderhit`. Search ends on `stop` or the active limits and reports one `bestmove`; positions with no legal moves report `0000`.

Search scores threefold and fifty-move claims as draws. `status` also reports automatic fivefold and seventy-five-move draws, plus standard insufficient-material cases. `position ... moves` supplies the history used for repetition. A bare FEN supplies its halfmove clock and starts a new repetition history.

To run a two-game, color-reversed smoke match with [Fastchess](https://github.com/Disservin/fastchess/releases/tag/v1.8.3-alpha), use a Windows x64 release of the runner:

```powershell
$engine = (Resolve-Path '.\blood-chess-phase1\build\blood-chess-phase2.exe').Path
$pgn = Join-Path (Split-Path -Parent $engine) 'fastchess-smoke.pgn'
& fastchess.exe -engine "cmd=$engine" name=Blood-A -engine "cmd=$engine" name=Blood-B `
    -each proto=uci tc=2+0.05 -rounds 1 -games 2 -repeat -concurrency 1 `
    -pgnout "file=$pgn" append=false
```

## Phase 3 optimized engine

```powershell
.\blood-chess-phase1\run-phase1.ps1 -Phase 3
python .\blood-chess-phase1\benchmark.py .\blood-chess-phase1\build\blood-chess-phase3.exe .\blood-chess-phase1\build\my-benchmark.json --hash 16
```

Phase 3 adds incremental Zobrist keys, a bounded transposition table, and transposition, capture, promotion, killer, and history move ordering. The transposition table reuses score bounds when the position, reversible history, and halfmove clock agree. UCI `Hash` accepts 0–128 MiB and defaults to 16 MiB. Set it to zero to benchmark the new ordering with the table disabled. `Clear Hash` resets the table, and `ucinewgame` starts with an empty table.

The benchmark takes five measured runs after a warm-up for each position or time control. The JSON records the binary digest, hardware, build, search depth, node counts, elapsed time, and go-to-bestmove measurements. Each sample starts with a new game so the transposition table is empty at the start of search. Compare elapsed time at the same depth alongside nodes per second, since better move ordering can reduce the number of nodes searched.

```powershell
.\blood-chess-phase1\run-phase3-match.ps1 -Opponent <path-to-opponent.exe> -OpponentName <name>
```

The match runner uses Fastchess 1.8.3-alpha, four paired opening positions, 10 seconds plus 0.1 seconds per move, two concurrent games, and 16 MiB of hash for Blood Chess. The players swap colors for each opening. PGNs and logs go in `build\`. The first Pulse opponent is [Pulse 1.6.1 C++](https://github.com/fluxroot/pulse/tree/1.6.1), built with MSVC 14.44 in release mode and the standard `<exception>` header supplied by the compiler command line.


### Phase 3 clock tuning

For ordinary UCI clock commands, the engine budgets three quarters of the increment and uses a horizon that drops from 30 to 18 moves when the GUI does not supply `movestogo`. The engine still reserves part of the bank for the end of the game. It uses the previous two completed iterations to estimate the cost of the next depth. An iteration can start before the soft deadline if the estimate fits within the hard deadline, which is enforced during search. Fixed movetime and fixed-depth commands keep their existing behavior.

The A/B match uses the preserved `build\blood-chess-phase3-before-time.exe` as the opponent. The Rustic retest uses the same four openings, reversed colors, and `10+0.1` control as the original match. Each clock comparison uses the time left after a player's own move, among games that reached that move.

`rustic-tactics.epd` records two types of positions from the first Rustic match. Entries with `dm` and `bm` are verified mate puzzles run by the Phase 3 verifier. Entries with `c0` are positions for further analysis, selected from changes in Rustic's reported evaluation. They have no enforced best move.

The 24-game clock comparison uses `build/blood-chess-phase3-time-conservative.exe` as the A/B baseline. Each match uses the 12 distinct positions in `phase3-clock-openings.epd`, with both colors played from each position at `10+0.1`.

```powershell
$book = '.\blood-chess-phase1\phase3-clock-openings.epd'
$baseline = '.\blood-chess-phase1\build\blood-chess-phase3-time-conservative.exe'
.\blood-chess-phase1\run-phase3-match.ps1 -Rounds 12 -Openings $book -Opponent $baseline -OpponentName Phase3-Time-Conservative-24
```

### Principal variation search

In the Phase 3 executable, the first ordered move at each node gets a full-window search. Later moves get a null-window search. If a later move improves alpha without reaching beta, it is searched again with the full window to establish its score and principal variation. The root uses the same rule, and quiescence keeps its existing search.

The PVS comparison uses `build/blood-chess-phase3-before-pvs.exe`, the Windows executable with the same clock settings and the previous full-window search. Both matches reuse the 12 openings and `10+0.1` time control from the clock comparison.

### Late move reductions

At non-PV nodes with at least three plies left, the fifth and later moves can be searched one ply shallower. The reduction applies only to quiet moves that give no check, with the side to move out of check. Explicit mate searches and windows in the mate range use full depth. A reduced search that beats alpha is repeated at the original depth.

The LMR comparison uses the saved `build/blood-chess-phase3-before-lmr.exe` as its PVS baseline. Both 64-game matches use `phase3-lmr-openings.epd` with colors reversed at each of 32 positions and a `10+0.1` time control. The benchmark in `build/phase3-lmr-benchmark.json` records fixed-depth nodes, scores and elapsed times, and completed depths at fixed time limits, with three runs per position and setting.
