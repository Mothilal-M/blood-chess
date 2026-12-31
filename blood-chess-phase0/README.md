# Blood chess phase 0

This Windows x64 prototype checks a native Blood build, a piped UCI session, an asynchronous search worker, and the published start-position perft results through each side's first move.

## Run on Windows

Use the official [Blood 0.0.26 release](https://github.com/anomalyco/blood/releases/tag/v0.0.26) asset named `blood-0.0.26-windows-x86_64.zip`. Windows builds also require Clang 16 or newer with `lld-link.exe`, the MSVC C++ Build Tools, and a Windows SDK. See the [Blood Windows requirements](https://github.com/anomalyco/blood/blob/v0.0.26/docs/windows-bootstrap.md).

```powershell
.\run-phase0.ps1 -BloodArchive "$env:USERPROFILE\Downloads\blood-0.0.26-windows-x86_64.zip"
```

Pass `-Clang 'C:\path\to\clang.exe'` if needed. The script verifies the archive digest, extracts the compiler and its standard library into `build\`, runs the Blood tests, confirms the output is a Windows x64 executable, and runs the Python smoke test. The runner extracts the compiler and creates the Blood cache in the sibling toolchain-downloads/ directory. This keeps the bundled compiler sources and cache outside the engine package. The executable goes under build/. Set BLOOD_DB to an absolute path outside the checkout to choose a different location.

## What to expect

| Test | Expected result |
| --- | --- |
| UCI handshake | `uciok` |
| Start position perft at depths 0, 1, 2 | 1, 20, 400 nodes |
| `isready` during `go infinite` | `readyok` after reported search work and before `stop` |
| `stop` | One legal opening `bestmove`. The check is repeated in the same process. |
| `quit` during search | Exit code 0 |

The position code covers the start position for two plies. Each side can move a pawn or knight and no captures or checks are possible in that restricted tree. Phase 1 will implement general move generation. The worker uses this bounded tree to exercise command handling and cancellation, with a simple deterministic opening preference.

Perft counts come from the [published initial-position table](https://chessprogramming.org/Perft_Results#Initial_Position).
