# Blood Chess

![Blood Chess wordmark beside a crimson glass chess knight](docs/images/blood-chess-hero.jpg)

Blood Chess is a single-threaded UCI chess engine written in [Blood](https://github.com/anomalyco/blood). The first release targets Windows x64.

**[Download v0.1.0 for Windows x64](https://github.com/Mothilal-M/blood-chess/releases/download/v0.1.0/blood-chess-v0.1.0-windows-x64.zip)** · [Release notes](https://github.com/Mothilal-M/blood-chess/releases/tag/v0.1.0)

## Play

1. Extract the Windows x64 archive from [Releases](https://github.com/Mothilal-M/blood-chess/releases).
2. Add `blood-chess.exe` as a UCI engine in a chess GUI such as [Cute Chess](https://github.com/cutechess/cutechess).
3. Start a human-versus-engine game and select Blood Chess as the opponent.

The engine defaults to a 16 MiB transposition table. Set the UCI `Hash` option to change its size. The executable is the tested late move reductions (LMR) build.

## Build and test

Use Windows x64, the Visual Studio 2022 Build Tools with MSVC, Clang and LLD, and Python 3. Download the Windows x64 ZIP from the [Blood 0.0.26 release](https://github.com/anomalyco/blood/releases/tag/v0.0.26) into this repository's root. Run these commands in PowerShell from the repository root.

```powershell
$archive = '.\blood-0.0.26-windows-x86_64.zip'
$expected = '99CE754484151E748BB0A02D67C5E2889C25BA56F1B1A805A28BC4D96D3F3CBB'
if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $expected) {
    throw 'The Blood archive checksum does not match.'
}
$toolchain = '.\toolchain-downloads\blood-0.0.26'
if (!(Test-Path -LiteralPath (Join-Path $toolchain 'bin\blood.exe'))) {
    Expand-Archive -LiteralPath $archive -DestinationPath $toolchain
}
python -m pip install -r .\blood-chess-phase1\requirements-test.txt
.\blood-chess-phase1\run-phase1.ps1 -Phase 3
```

The runner creates `blood-chess-phase1\build\blood-chess-phase3.exe` and runs the native, perft, and live UCI checks. Expected perft counts include **4,865,609** for the starting position at depth 5 and **4,085,603** for Kiwipete at depth 4.

## Search and benchmarks

Blood Chess uses iterative deepening, alpha-beta negamax, quiescence, Zobrist hashing, a transposition table, principal variation search, and late move reductions. It handles draw claims using the position and the move history provided by the GUI.

At `10+0.1`, the LMR build scored **43/64** against the previous PVS build and **21/64** against Rustic Alpha 3.0.0. Both Fastchess matches used 32 openings with colors reversed for each pair. These are match scores at one time control.

See the [engine notes](blood-chess-phase1/README.md) for UCI commands, test details, and benchmark instructions.

## Artwork

<p>
  <img src="docs/images/crimson-pawn.jpg" width="49%" alt="A crimson glass pawn on a black and stone chessboard">
  <img src="docs/images/crimson-rook.jpg" width="49%" alt="A crimson glass rook and ivory king on a dark chessboard">
</p>

## License

[MIT](LICENSE).
