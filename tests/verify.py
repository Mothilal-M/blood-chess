"""Verify a native engine against published perft and python-chess."""

import argparse
from importlib.metadata import version
from pathlib import Path
import platform
import random
import re
import struct
import subprocess
from time import perf_counter

import chess

KIWIPETE = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"
PERFT_CASES = (
    ("Start position", chess.STARTING_FEN, (1, 20, 400, 8902, 197281, 4865609)),
    ("Kiwipete", KIWIPETE, (1, 48, 2039, 97862, 4085603)),
    ("Position 3", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", (1, 14, 191, 2812, 43238)),
    (
        "Position 4",
        "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
        (1, 6, 264, 9467, 422333),
    ),
    (
        "Position 5",
        "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
        (1, 44, 1486, 62379),
    ),
    (
        "Position 6",
        "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
        (1, 46, 2079, 89890),
    ),
)
SPECIAL_POSITIONS = (
    ("castling rights on both sides", "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", ("e1g1", "e1c1", "a1a8", "h1h8")),
    ("castling transit is attacked", "r3k2r/8/8/8/2b5/8/8/R3K2R w KQkq - 0 1", ("e1c1",)),
    ("en passant is legal", "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 2", ("e5d6",)),
    ("en passant exposes the king", "4r1k1/8/8/3pP3/8/8/8/4K3 w - d6 0 2", ()),
    (
        "all promotion choices",
        "r1r1k3/1P6/8/8/8/8/8/4K3 w - - 0 1",
        tuple(f"b7{target}8{piece}" for target in "abc" for piece in "nbrq"),
    ),
    ("absolute pin", "4r1k1/8/8/8/8/8/4R3/4K3 w - - 0 1", ()),
    ("double check", "4r1k1/8/8/8/1b6/8/8/4K3 w - - 0 1", ()),
    ("checkmate", "7k/6Q1/6K1/8/8/8/8/8 b - - 0 1", ()),
    ("stalemate", "7k/5Q2/6K1/8/8/8/8/8 b - - 0 1", ()),
)
MOVE_LINE = re.compile(r"([a-h][1-8][a-h][1-8][nbrq]?): ([0-9]+)")
NODE_LINE = "Nodes searched: "


def verify_binary(executable):
    system = platform.system()
    machine = platform.machine().lower()
    with executable.open("rb") as stream:
        header = stream.read(64)
        assert len(header) == 64, "Incomplete executable header"
        if system == "Windows":
            assert header[:2] == b"MZ", "Expected a Windows executable"
            stream.seek(struct.unpack_from("<I", header, 0x3C)[0])
            pe = stream.read(26)
            assert pe[:6] == b"PE\0\0\x64\x86", "Expected a Windows x64 PE executable"
            assert struct.unpack_from("<H", pe, 24)[0] == 0x20B, "Expected PE32+"
        elif system == "Linux":
            assert header[:6] == b"\x7fELF\x02\x01", "Expected a little-endian ELF64 executable"
            kind, cpu = struct.unpack_from("<HH", header, 16)
            assert kind in (2, 3), "Expected an ELF executable or position-independent executable"
            expected_cpu = {"x86_64": 62, "aarch64": 183, "arm64": 183}.get(machine)
            assert cpu == expected_cpu, f"ELF CPU {cpu} does not match {machine}"
        elif system == "Darwin":
            assert header[:4] == b"\xcf\xfa\xed\xfe", "Expected a 64-bit Mach-O executable"
            cpu, _, kind = struct.unpack_from("<III", header, 4)
            assert machine == "arm64" and cpu == 0x0100000C and kind == 2, "Expected an Apple Silicon executable"
        else:
            raise ValueError(f"Unsupported test platform: {system} {machine}")
    print(f"Native executable verified for {system} {machine}")


def run_engine(executable, commands, timeout=120):
    result = subprocess.run(
        [str(executable)],
        input="\n".join((*commands, "quit", "")),
        text=True,
        encoding="utf-8",
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(
            f"Engine exited with {result.returncode}\n"
            f"stderr: {result.stderr}\nstdout: {result.stdout[-2000:]}"
        )
    return result.stdout.splitlines()


def verify_perft(executable):
    for name, fen, expected in PERFT_CASES:
        setup = "position startpos" if fen == chess.STARTING_FEN else f"position fen {fen}"
        commands = [setup, *(f"go perft {depth}" for depth in range(len(expected))), "d"]
        started = perf_counter()
        lines = run_engine(executable, commands)
        elapsed = perf_counter() - started
        assert lines and lines[-1] == f"Fen: {fen}", (name, lines)
        actual = tuple(int(line.removeprefix(NODE_LINE)) for line in lines[:-1] if line.startswith(NODE_LINE))
        assert actual == expected, f"{name}: expected {expected}, got {actual}"
        print(f"{name}, depths 0 through {len(expected) - 1}: {', '.join(f'{count:,}' for count in actual)} ({elapsed:.3f} s)")

    lines = run_engine(executable, [f"position fen {KIWIPETE}", "go divide 2", "d"])
    board = chess.Board(KIWIPETE)
    expected = {}
    for move in list(board.legal_moves):
        board.push(move)
        expected[move.uci()] = board.legal_moves.count()
        board.pop()
    assert lines[-2:] == ["Nodes searched: 2039", f"Fen: {KIWIPETE}"], lines[-2:]
    actual = dict(parse_divide(lines[:-2]))
    assert len(lines) - 2 == len(actual), "Duplicate divide entries"
    assert actual == expected, (actual, expected)
    print("Kiwipete depth-2 divide matched all 48 independent root counts")


def parse_divide(lines):
    for line in lines:
        match = MOVE_LINE.fullmatch(line)
        assert match, f"Invalid divide output: {line!r}"
        yield match[1], int(match[2])


def reference_fen(board):
    return board.fen(en_passant="fen")


def chess_status(board):
    if board.is_checkmate():
        return "checkmate"
    if board.is_stalemate():
        return "stalemate"
    return "check" if board.is_check() else "ongoing"


def verification_cases():
    for label, fen, moves in SPECIAL_POSITIONS:
        yield label, chess.Board(fen), moves
        mirror = chess.Board(fen).mirror()
        mirrored = tuple(chess.Move(chess.square_mirror(move.from_square),
                                    chess.square_mirror(move.to_square), promotion=move.promotion).uci()
                         for move in map(chess.Move.from_uci, moves))
        yield f"{label} (mirrored)", mirror, mirrored

    rng = random.Random(26100)
    for game in range(12):
        board = chess.Board()
        for ply in range(40):
            choices = sorted(move.uci() for move in board.legal_moves)
            move = rng.choice(choices) if choices else None
            yield f"seeded game {game + 1}, ply {ply}", board.copy(stack=False), (move,) if move else ()
            if not move:
                break
            board.push_uci(move)


def verify_differential(executable, identity=("id name Blood Chess Phase 1", "uciok")):
    commands = ["uci", "isready"]
    expected = []
    for label, board, moves in verification_cases():
        fen = reference_fen(board)
        legal = {move.uci() for move in board.legal_moves}
        expected_status = chess_status(board)
        commands.extend([f"position fen {fen}", "go divide 1", "d", "status"])
        transitions = []
        for move in moves:
            board.push_uci(move)
            transitions.extend((f"Fen: {reference_fen(board)}", f"Fen: {fen}"))
            board.pop()
            commands.extend((f"play {move}", "d", "undo", "d"))
        commands.append("isready")
        expected.append((label, legal, fen, expected_status, transitions))

    lines = run_engine(executable, commands)
    expected_intro = [*identity, "readyok"]
    cursor = len(expected_intro)
    assert lines[:cursor] == expected_intro, lines[:cursor]
    for label, legal, fen, status, transitions in expected:
        end = lines.index("readyok", cursor)
        block = lines[cursor:end]
        cursor = end + 1
        pairs = list(parse_divide(block[: len(legal)]))
        actual_moves = {move for move, _ in pairs}
        assert actual_moves == legal, f"{label}, {fen}: missing {legal - actual_moves}, extra {actual_moves - legal}"
        assert all(count == 1 for _, count in pairs), (label, pairs)
        expected_output = [f"{NODE_LINE}{len(legal)}", f"Fen: {fen}", f"Status: {status}", *transitions]
        assert block[len(legal):] == expected_output, (label, fen, block[len(legal):], expected_output)
    assert cursor == len(lines), lines[cursor:]
    print(f"Differential checks passed for {len(expected)} positions and "
          f"{sum(len(case[4]) // 2 for case in expected)} make/unmake transitions (chess {version('chess')})")


def verify_history(executable):
    moves = ("e2e4", "d7d5", "e4d5", "d8d5", "b1c3")
    board = chess.Board()
    for move in moves:
        board.push_uci(move)
    fen = reference_fen(board)
    commands = [
        f"position startpos moves {' '.join(moves)}",
        "d",
        "position startpos moves e2e4 e7e5 e1e3",
        "d",
        "position fen 8/8/8/8/8/8/8/8 w - - 0 1",
        "d",
    ]
    expected = [
        f"Fen: {fen}",
        "info string invalid position or illegal move",
        f"Fen: {fen}",
        "info string invalid position or illegal move",
        f"Fen: {fen}",
    ]
    for _ in moves:
        commands.extend(("undo", "d"))
        board.pop()
        expected.append(f"Fen: {reference_fen(board)}")
    commands.extend(("undo", "d"))
    expected.append(f"Fen: {chess.STARTING_FEN}")
    assert run_engine(executable, commands) == expected
    print("UCI position history, invalid-command recovery, and undo passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", type=Path)
    executable = parser.parse_args().engine.resolve(strict=True)
    verify_binary(executable)
    verify_perft(executable)
    verify_differential(executable)
    verify_history(executable)


if __name__ == "__main__":
    main()
