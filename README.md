# Blood Chess

![Blood Chess wordmark beside a crimson glass chess knight](docs/images/blood-chess-hero.jpg)

**A fast, compact, open-source chess engine written in [Blood](https://github.com/anomalyco/blood).**

One build command targets Windows, Linux, and Apple Silicon. The v0.1.0 Windows x64 executable fits in **497 KiB**.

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

1. Extract the Windows release or a native package from a successful [Native builds run](https://github.com/Mothilal-M/blood-chess/actions/workflows/native-builds.yml).
2. Add `blood-chess.exe` on Windows or `blood-chess` on Linux and macOS as a UCI engine in a GUI such as [Cute Chess](https://github.com/cutechess/cutechess).
3. Start a human-versus-engine game and select Blood Chess.

## Build from source

Use Python 3.12 or newer and install the native toolchain for your platform.

| Platform | Requirements |
| --- | --- |
| Windows x64 | Visual Studio 2022 Build Tools with MSVC, Clang, LLD, and a Windows SDK |
| Linux x64 and ARM64 | Clang 16 or newer and a Linux development toolchain with glibc |
| macOS 15+ (Apple Silicon) | Xcode Command Line Tools |

Windows x64 has passed the full test suite. Linux and macOS are awaiting their first successful native CI runs.

```sh
python -m pip install -r tests/requirements.txt
python scripts/build.py
```

The builder downloads and verifies the matching [Blood 0.0.26 compiler](https://github.com/anomalyco/blood/releases/tag/v0.0.26), builds the executable into `build/`, and runs the native, perft, and UCI checks. Use `python3` if your shell uses that name. Add `--package` for a ZIP on Windows or tar.gz on Linux and macOS. See [build and packaging options](docs/engine.md#build-and-verify).

## Repository layout

| Folder | Contents |
| --- | --- |
| [engine/](engine/) | Blood source for the board, legal moves, evaluation, search, and UCI |
| [tests/](tests/) | Perft, UCI, and tactical regression checks |
| [benchmarks/](benchmarks/) | Benchmark runner, opening suites, and published results |
| [scripts/](scripts/) | Native build, packaging, and Windows match commands |
| [docs/](docs/) | [Engine and UCI reference](docs/engine.md) and artwork |
| [examples/](examples/) | The minimal [native UCI smoke example](examples/native-uci-smoke/) |

## Artwork

<p>
  <img src="docs/images/crimson-pawn.jpg" width="49%" alt="A crimson glass pawn on a black and stone chessboard">
  <img src="docs/images/crimson-rook.jpg" width="49%" alt="A crimson glass rook and ivory king on a dark chessboard">
</p>

## License

Blood Chess is open source under the [MIT license](LICENSE).
