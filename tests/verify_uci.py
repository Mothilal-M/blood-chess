"""Exercise the Windows engine through a live UCI pipe."""

import argparse
from pathlib import Path
from queue import Empty, Queue
import subprocess
from threading import Thread
from time import monotonic

import chess

from .verify import verify_binary, verify_differential, verify_history, verify_perft


IDENTITY = ("id name Blood Chess Phase 2", "id author Blood Chess contributors", "uciok")
PHASE3_IDENTITY = (
    "id name Blood Chess Phase 3", "id author Blood Chess contributors",
    "option name Hash type spin default 16 min 0 max 128",
    "option name Clear Hash type button", "uciok",
)
CYCLE = "g1f3 g8f6 f3g1 f6g8"
CASTLING_CYCLE = "h1h2 h8h7 h2h1 h7h8"
EP_CYCLE = "g1f3 g8h8 f3g1 h8g8"
MATE_IN_ONE = "7k/5Q2/6K1/8/8/8/8/8 w - - 0 1"
CHECKMATE = "7k/6Q1/6K1/8/8/8/8/8 b - - 150 80"
STALEMATE = "7k/5Q2/6K1/8/8/8/8/8 b - - 0 1"
ROOK_ENDING = "7k/8/8/8/8/8/8/R3K3 w - -"


class UciProcess:
    def __init__(self, executable):
        self.process = subprocess.Popen(
            [str(executable)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, encoding="utf-8", bufsize=1,
        )
        self.lines = Queue()
        Thread(target=self.read_stdout, daemon=True).start()

    def __enter__(self):
        return self

    def __exit__(self, exception_type, *_):
        if self.process.poll() is None:
            if exception_type:
                self.process.kill()
            else:
                self.send("quit")
        try:
            code = self.process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
            raise
        finally:
            self.process.stdin.close()
            self.process.stdout.close()
        if exception_type is None:
            assert code == 0, code

    def read_stdout(self):
        for line in self.process.stdout:
            self.lines.put(line.rstrip())
        self.lines.put(None)

    def send(self, command):
        self.process.stdin.write(command + "\n")
        self.process.stdin.flush()

    def until(self, predicate, timeout=3):
        deadline = monotonic() + timeout
        seen = []
        while True:
            try:
                line = self.lines.get(timeout=max(0, deadline - monotonic()))
            except Empty:
                raise AssertionError(f"UCI timeout; received {seen[-15:]}") from None
            if line is None:
                raise AssertionError(f"UCI process closed; received {seen[-15:]}")
            seen.append(line)
            if predicate(line):
                return seen
            if line.startswith("bestmove "):
                raise AssertionError(f"Unexpected {line!r} while waiting; received {seen[-15:]}")
            if monotonic() >= deadline:
                raise AssertionError(f"UCI timeout; received {seen[-15:]}")

    def ready(self):
        self.send("isready")
        self.until(lambda line: line == "readyok")

    def status(self, position, expected):
        self.send(position)
        self.send("status")
        replies = self.until(lambda line: line.startswith("Status: "))
        assert replies == [f"Status: {expected}"], (position, replies)

    def bestmove(self):
        lines = self.until(lambda line: line.startswith("bestmove "))
        fields = lines[-1].split()
        assert len(fields) == 2, lines
        return fields[1], lines[:-1]

    def search(self, command):
        start = monotonic()
        self.send(command)
        move, lines = self.bestmove()
        elapsed = (monotonic() - start) * 1000
        self.ready()  # Reject a second bestmove from the same search.
        return move, lines, elapsed


def assert_move(board, move):
    assert move in {candidate.uci() for candidate in board.legal_moves}, (board.fen(), move)


def assert_pv(board, lines):
    for line in lines:
        if " pv " not in line:
            continue
        moves = line.split(" pv ", 1)[1].split()
        clone = board.copy()
        for move in moves:
            assert_move(clone, move)
            clone.push_uci(move)


def verify_search(executable, identity):
    with UciProcess(executable) as engine:
        engine.send("uci")
        assert tuple(engine.until(lambda line: line == "uciok")) == identity
        engine.ready()
        opening = chess.Board()
        engine.send("position startpos")
        move, info, _ = engine.search("go depth 4")
        assert_move(opening, move)
        assert any(line.startswith("info depth 4 score cp ") for line in info), info
        assert_pv(opening, info)

        move, info, _ = engine.search("go nodes 37")
        assert_move(opening, move)
        counts = [int(line.split("nodes ", 1)[1].split()[0]) for line in info if " nodes " in line]
        assert counts[-1] == 37, info
        move, _, _ = engine.search("go nodes 0")
        assert_move(opening, move)
        move, _, _ = engine.search("go searchmoves e2e4 depth 3")
        assert move == "e2e4", move

        board = chess.Board(MATE_IN_ONE)
        engine.send(f"position fen {MATE_IN_ONE}")
        move, info, _ = engine.search("go mate 1")
        board.push_uci(move)
        assert board.is_checkmate() and any("score mate 1" in line for line in info), (move, info)

        free_queen = "4k3/8/8/4q3/4R3/8/8/4K3 w - - 0 1"
        engine.send(f"position fen {free_queen}")
        move, _, _ = engine.search("go depth 1")
        assert move == "e4e5", move
        poisoned_rook = "4k3/8/2p5/3r4/4Q3/8/8/4K3 w - - 0 1"
        engine.send(f"position fen {poisoned_rook}")
        move, info, _ = engine.search("go depth 1")
        assert_move(chess.Board(poisoned_rook), move)
        assert move != "e4d5", (move, info)

        for fen, score in ((CHECKMATE, "mate 0"), (STALEMATE, "cp 0")):
            engine.send(f"position fen {fen}")
            move, info, _ = engine.search("go depth 2")
            assert move == "0000" and any(f"score {score}" in line for line in info), (move, info)

        engine.send("position startpos")
        for command in ("go movetime 25", "go movetime 100",
                        "go wtime 600 btime 1 winc 20 binc 0 movestogo 12"):
            move, info, elapsed = engine.search(command)
            assert_move(opening, move)
            assert_pv(opening, info)
            assert elapsed < 600, (command, elapsed, info)
            print(f"{command}: {move} in {elapsed:.1f} ms")

        engine.send("go ponder movetime 25")
        engine.until(lambda line: line.startswith("info depth "))
        engine.ready()
        engine.send("ponderhit")
        move, _ = engine.bestmove()
        assert_move(opening, move)
        engine.ready()

        for _ in range(3):
            engine.send("go infinite")
            info = engine.until(lambda line: line.startswith("info depth 2 "))
            assert " nodes " in info[-1], info
            engine.ready()
            engine.send("stop")
            move, _ = engine.bestmove()
            assert_move(opening, move)
            engine.ready()

        for _ in range(20):
            engine.send("go infinite")
            engine.send("stop")
            move, _ = engine.bestmove()
            assert_move(opening, move)
            engine.ready()

        engine.send("go infinite")
        engine.until(lambda line: line.startswith("info depth 1 "))
        engine.send("position startpos moves e2e4")
        move, _ = engine.bestmove()
        assert_move(opening, move)
        after_e4 = chess.Board()
        after_e4.push_uci("e2e4")
        move, _, _ = engine.search("go depth 2")
        assert_move(after_e4, move)

        for malformed in ("go depth", "go depth -1", "go searchmoves e2e5", "go wtime nope"):
            engine.send(malformed)
            assert engine.until(lambda line: line.startswith("info string "))[-1] == "info string invalid go parameters"
            engine.ready()

        engine.send("ucinewgame")
        engine.send("go infinite")
        engine.until(lambda line: line.startswith("info depth 1 "))
        engine.send("quit")
        assert engine.process.wait(timeout=3) == 0
    print("UCI search, timing, mate, quiescence, stop/restart, ponderhit, malformed input, and quit passed")


def move_history(start, cycle, repeats):
    return f"{start} moves {' '.join([cycle] * repeats)}"


def verify_draws(executable):
    with UciProcess(executable) as engine:
        engine.status(move_history("position startpos", CYCLE, 1), "ongoing")
        engine.status(move_history("position startpos", CYCLE, 2), "draw threefold repetition (claimable)")
        move, info, _ = engine.search("go depth 2")
        assert_move(chess.Board(), move)
        assert any("score cp 0" in line for line in info) and any("threefold" in line for line in info), info
        engine.status(move_history("position startpos", CYCLE, 4), "draw fivefold repetition")

        castle = "position fen r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1"
        engine.status(move_history(castle, CASTLING_CYCLE, 2), "ongoing")
        engine.status(move_history(castle, CASTLING_CYCLE, 3), "draw threefold repetition (claimable)")

        pinned_ep = "position fen 4r1k1/8/8/3pP3/8/8/8/4K1N1 w - d6 0 2"
        legal_ep = "position fen 6k1/8/8/3pP3/8/8/8/4K1N1 w - d6 0 2"
        engine.status(move_history(pinned_ep, EP_CYCLE, 2), "draw threefold repetition (claimable)")
        engine.status(move_history(legal_ep, EP_CYCLE, 2), "ongoing")
        engine.status(move_history(legal_ep, EP_CYCLE, 3), "draw threefold repetition (claimable)")
        engine.send("undo")
        engine.send("status")
        engine.until(lambda line: line == "Status: draw threefold repetition (claimable)")

        engine.status(f"position fen {ROOK_ENDING} 99 60", "ongoing")
        engine.status(f"position fen {ROOK_ENDING} 100 60", "draw fifty-move rule (claimable)")
        engine.status(f"position fen {ROOK_ENDING} 150 80", "draw seventy-five-move rule")
        engine.status(f"position fen {CHECKMATE}", "checkmate")
        engine.status(f"position fen {STALEMATE}", "stalemate")
        for fen in (
            "7k/8/8/8/8/8/8/4K3 w - - 0 1",
            "7k/8/8/8/8/8/8/2B1K3 w - - 0 1",
            "7k/8/8/8/8/8/8/1N2K3 w - - 0 1",
            "5b1k/8/8/8/8/8/8/2B1K3 w - - 0 1",
        ):
            assert chess.Board(fen).is_insufficient_material(), fen
            engine.status(f"position fen {fen}", "draw insufficient material")
        engine.status("position fen 6bk/8/8/8/8/8/8/2B1K3 w - - 0 1", "ongoing")
        engine.status("position fen 7k/8/8/8/8/8/8/1N2K1N1 w - - 0 1", "ongoing")
    print("Draw rules passed, including effective en passant, castling rights, and checkmate precedence")


def verify_hash(executable):
    with UciProcess(executable) as engine:
        engine.send("uci")
        assert tuple(engine.until(lambda line: line == "uciok")) == PHASE3_IDENTITY
        board = chess.Board()
        scores = []
        for size in (0, 1, 16):
            engine.send(f"setoption name Hash value {size}")
            engine.send("ucinewgame")
            engine.send("position startpos")
            engine.ready()
            move, info, _ = engine.search("go depth 4")
            assert_move(board, move)
            assert_pv(board, info)
            completed = [line for line in info if line.startswith("info depth 4 score ")]
            scores.append(completed[-1].split(" score ", 1)[1].split(" nodes ", 1)[0])
            if size == 0:
                assert "info string tt probes 0 hits 0 cutoffs 0" in info, info
            else:
                move, info, _ = engine.search("go depth 4")
                assert_move(board, move)
                stats = [line.split() for line in info if line.startswith("info string tt ")]
                assert stats and int(stats[-1][-1]) > 0, info
        assert len(set(scores)) == 1, scores
        engine.send("setoption name Clear Hash")
        engine.ready()
        move, info, _ = engine.search("go depth 1")
        assert_move(board, move)
        assert any(line.endswith("hits 0 cutoffs 0") for line in info), info
    print("TT off/on produced the same score; persistent cutoffs, resizing, and Clear Hash passed")


def verify_rustic_tactics(executable):
    fixtures = (Path(__file__).parent / "fixtures" / "rustic-tactics.epd").read_text(encoding="ascii")
    solved = 0
    with UciProcess(executable) as engine:
        engine.ready()
        for line in fixtures.splitlines():
            board, operations = chess.Board.from_epd(line)
            if "dm" not in operations:
                continue
            distance = operations["dm"]
            expected = {move.uci() for move in operations["bm"]}
            engine.send("ucinewgame")
            engine.send(f"position fen {board.fen(en_passant='fen')}")
            engine.ready()
            move, info, _ = engine.search(f"go mate {distance}")
            assert move in expected, (operations["id"], move, expected, info)
            assert any(f"score mate {distance} " in line for line in info), (operations["id"], info)
            assert_pv(board, info)
            solved += 1
    assert solved == 7
    print(f"Solved all {solved} mate-in-two fixtures from the Rustic losses")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", type=Path)
    parser.add_argument("--phase", type=int, choices=(2, 3), default=2)
    args = parser.parse_args()
    executable = args.engine.resolve(strict=True)
    identity = PHASE3_IDENTITY if args.phase == 3 else IDENTITY
    verify_binary(executable)
    verify_perft(executable)
    verify_differential(executable, identity)
    verify_history(executable)
    verify_search(executable, identity)
    verify_draws(executable)
    if args.phase == 3:
        verify_hash(executable)
        verify_rustic_tactics(executable)


if __name__ == "__main__":
    main()
