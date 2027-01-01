# Native UCI smoke example

This small, standalone Blood package demonstrates a piped UCI session and a cancellable background search. It verifies the starting position through two plies. Use the full [Blood Chess engine](../../README.md) to play a game.

From the repository root, run in an x64 Visual Studio developer shell with Clang and LLD available. Use the Windows x64 ZIP from the [Blood 0.0.26 release](https://github.com/anomalyco/blood/releases/tag/v0.0.26).

```powershell
.\scripts\run-native-smoke.ps1 -BloodArchive .\blood-0.0.26-windows-x86_64.zip
```

Pass `-Clang` with the path to `clang.exe` if needed. The runner verifies the compiler archive, builds `build\blood-chess-phase0.exe`, and checks UCI readiness, search cancellation, and legal opening moves.
