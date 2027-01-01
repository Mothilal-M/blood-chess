# Engine and UCI reference

Blood Chess evaluates positions with tapered material and piece-square scores. Its single search worker combines iterative deepening, alpha-beta negamax, quiescence with check evasions, Zobrist hashing, a transposition table, principal variation search (PVS), and late move reductions (LMR).

At eligible non-PV nodes, LMR searches late quiet moves one ply shallower and repeats a reduced search at full depth if the move beats alpha. The reduction skips captures, promotions, checking moves, check evasions, and explicit mate searches. See the [v0.1.0 search measurements](../benchmarks/README.md).

## UCI controls

| Command or option | Purpose |
| --- | --- |
| `uci`, `isready`, `ucinewgame`, `quit` | Set up or close a UCI session. |
| `position startpos [moves ...]` | Load the initial position and apply optional legal UCI moves. |
| `position fen <six FEN fields> [moves ...]` | Load a FEN and optional legal moves. |
| `go depth N`, `go nodes N`, `go movetime MS` | Search with a fixed depth, node count, or move time. |
| `go wtime ... btime ... winc ... binc ...` | Search using the GUI clocks. `movestogo` is also supported. |
| `searchmoves`, `mate`, `infinite`, `ponder` | Optional arguments to `go`. Use `ponderhit` after a predicted move. |
| `stop` | End the active search and report one `bestmove`. |
| `Hash`, `Clear Hash` | Adjust or clear the transposition table. `Hash` is 16 MiB by default and accepts 0–128 MiB. |
| `go perft <depth>`, `go divide <depth>` | Count legal leaves or print counts by root move. |
| `d`, `play <move>`, `undo`, `status` | Inspect the FEN, test a move, undo a move, or report the game state. |

A position with no legal move returns `bestmove 0000`. Invalid FENs and illegal moves in a `position` command leave the previous position intact.

The engine scores threefold repetition and fifty-move claims as draws. `status` also reports automatic fivefold repetition, the seventy-five-move rule, and standard insufficient-material cases. To retain repetition history, send `position ... moves`. A bare FEN supplies its halfmove clock and starts a fresh repetition history.

For timed games, the engine reserves part of the bank and uses the last two completed iterations to estimate the cost of the next depth. A hard deadline is enforced during search.

## Verify

From the repository root, run `.\scripts\build-windows.ps1` to build and verify the release engine. Use `-Phase 1` for the move-generation entry point or `-Phase 2` for the earlier playable entry point.

The Python tests compare legal moves, divide counts, and make/unmake behavior against [python-chess](https://python-chess.readthedocs.io/). They also check UCI timing, draw handling, transposition-table behavior, and seven confirmed mate-in-two fixtures. The other positions in the [tactical fixture file](../tests/fixtures/rustic-tactics.epd) are review positions for future experiments.
