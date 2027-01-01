"""Run the Phase 0 checks against a native UCI executable."""

import argparse
from pathlib import Path
from queue import Empty, Queue
import subprocess
from tempfile import TemporaryFile
from threading import Thread
from time import monotonic


PERFT = {0: 1, 1: 20, 2: 400}
START_MOVES = {
    f"{file}2{file}{rank}" for file in "abcdefgh" for rank in "34"
} | {"b1a3", "b1c3", "g1f3", "g1h3"}


class Engine:
    def __init__(self, process, timeout):
        self.process = process
        self.timeout = timeout
        self.lines = Queue()
        Thread(target=self.read_stdout, daemon=True).start()

    def read_stdout(self):
        for line in self.process.stdout:
            self.lines.put(line.strip())
        self.lines.put(None)

    def send(self, command):
        self.process.stdin.write(f"{command}\n")
        self.process.stdin.flush()

    def wait_for(self, prefix, *, require_before=None):
        deadline = monotonic() + self.timeout
        while True:
            try:
                line = self.lines.get(timeout=max(0, deadline - monotonic()))
            except Empty:
                raise RuntimeError(f"Timed out waiting for {prefix!r}") from None
            if line is None:
                raise RuntimeError(f"Engine stdout closed while waiting for {prefix!r}")
            if line.startswith(prefix):
                if require_before is not None:
                    raise RuntimeError(f"Missing {require_before!r} before {line!r}")
                return line
            if require_before is not None and line.startswith(require_before):
                require_before = None
            if line == "bestmove" or line.startswith("bestmove "):
                raise RuntimeError(f"Unexpected {line!r} while waiting for {prefix!r}")
            if monotonic() >= deadline:
                raise RuntimeError(f"Timed out waiting for {prefix!r}")


def smoke(engine):
    engine.send("uci")
    if engine.wait_for("uciok", require_before="id name ") != "uciok":
        raise RuntimeError("Invalid UCI handshake")
    print("UCI handshake passed")

    engine.send("position startpos")
    for depth, expected in PERFT.items():
        engine.send(f"go perft {depth}")
        actual = int(engine.wait_for("Nodes searched:").split(":", 1)[1])
        if actual != expected:
            raise RuntimeError(f"Perft({depth}): expected {expected}, got {actual}")
        print(f"Start position perft({depth}): {actual}")

    for attempt in (1, 2):
        engine.send("go infinite")
        info = engine.wait_for("info depth ")
        fields = info.split()
        node_index = fields.index("nodes") + 1 if "nodes" in fields else len(fields)
        if node_index >= len(fields) or int(fields[node_index]) < 1:
            raise RuntimeError(f"No search work reported: {info}")

        start = monotonic()
        engine.send("isready")
        if engine.wait_for("readyok") != "readyok":
            raise RuntimeError("Invalid readiness response")
        ready_ms = 1000 * (monotonic() - start)

        start = monotonic()
        engine.send("stop")
        response = engine.wait_for("bestmove ").split()
        stop_ms = 1000 * (monotonic() - start)
        if len(response) != 2 or response[1] not in START_MOVES:
            raise RuntimeError(f"Invalid starting bestmove: {' '.join(response)}")
        bestmove = response[1]

        engine.send("isready")
        if engine.wait_for("readyok") != "readyok":
            raise RuntimeError("Invalid readiness response after stop")
        print(
            f"Search {attempt} ({fields[node_index]} nodes): readyok while searching ({ready_ms:.1f} ms); "
            f"bestmove {bestmove} after stop ({stop_ms:.1f} ms)"
        )

    engine.send("go infinite")
    engine.wait_for("info depth ")
    engine.send("quit")
    exit_code = engine.process.wait(timeout=engine.timeout)
    if exit_code != 0:
        raise RuntimeError(f"Engine exit code was {exit_code}")
    print("Quit during search passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", type=Path)
    parser.add_argument("--timeout", type=float, default=5)
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error("--timeout must be positive")

    with TemporaryFile(mode="w+t", encoding="utf-8") as stderr:
        with subprocess.Popen(
            [str(args.engine.resolve())],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=stderr,
            text=True,
            encoding="utf-8",
        ) as process:
            try:
                smoke(Engine(process, args.timeout))
            except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as error:
                stderr.seek(0)
                details = stderr.read().strip()
                if details:
                    print(details)
                raise SystemExit(str(error)) from None
            finally:
                if process.poll() is None:
                    process.kill()


if __name__ == "__main__":
    main()
