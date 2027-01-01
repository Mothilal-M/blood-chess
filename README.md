# Blood Chess

![Blood Chess wordmark beside a crimson glass chess knight](docs/images/blood-chess-hero.jpg)

**A fast, compact, open-source chess engine written in [Blood](https://github.com/anomalyco/blood).**

The Windows x64 executable fits in **497 KiB**. Add it to a UCI-compatible chess GUI and play a game.

**[Download v0.1.0 for Windows x64](https://github.com/Mothilal-M/blood-chess/releases/download/v0.1.0/blood-chess-v0.1.0-windows-x64.zip)** · [Release notes](https://github.com/Mothilal-M/blood-chess/releases/tag/v0.1.0) · [Benchmark results](benchmarks/README.md)

## Performance

| Metric | Blood Chess v0.1.0 |
| --- | --- |
| Download size | **252 KiB** ZIP, including license notices |
| Fixed-depth search | **45.6% less elapsed time** and **46.3% fewer nodes** than the previous PVS build, measured as median reductions across eight positions |
| Head-to-head against the previous PVS build | **43/64 points** at `10+0.1` |
| Move generation checks | **4,865,609** start-position nodes at depth 5 and **4,085,603** Kiwipete nodes at depth 4 |

The engine uses one search thread and defaults to a 16 MiB transposition table. See the [benchmark data and match records](benchmarks/README.md) for the hardware, opponents, and test settings.

## Play

1. Download and extract the Windows x64 ZIP.
2. Add `blood-chess.exe` as a UCI engine in a GUI such as [Cute Chess](https://github.com/cutechess/cutechess).
3. Start a human-versus-engine game and select Blood Chess.

## Build from source

Use Windows x64, Python 3, and Visual Studio 2022 Build Tools with MSVC, Clang, LLD, and a Windows SDK. Place `blood-0.0.26-windows-x86_64.zip` from the [Blood 0.0.26 release](https://github.com/anomalyco/blood/releases/tag/v0.0.26) in the repository root.

```powershell
python -m pip install -r .\tests\requirements.txt
.\scripts\build-windows.ps1
```

The script verifies the compiler archive before extraction, builds `build\blood-chess.exe`, and runs the native, perft, and UCI checks. Use `-BloodArchive` or `-VisualStudio` to point to a different location on your machine.

## Repository layout

| Folder | Contents |
| --- | --- |
| [engine/](engine/) | Blood source for the board, legal moves, evaluation, search, and UCI |
| [tests/](tests/) | Perft, UCI, and tactical regression checks |
| [benchmarks/](benchmarks/) | Benchmark runner, opening suites, and published results |
| [scripts/](scripts/) | Windows build and match commands |
| [docs/](docs/) | [Engine and UCI reference](docs/engine.md) and artwork |
| [examples/](examples/) | The minimal [native UCI smoke example](examples/native-uci-smoke/) |

## Artwork

<p>
  <img src="docs/images/crimson-pawn.jpg" width="49%" alt="A crimson glass pawn on a black and stone chessboard">
  <img src="docs/images/crimson-rook.jpg" width="49%" alt="A crimson glass rook and ivory king on a dark chessboard">
</p>

## License

Blood Chess is open source under the [MIT license](LICENSE).
