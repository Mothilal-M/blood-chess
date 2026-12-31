"""Benchmark Blood Chess with reproducible UCI subprocess measurements."""

import argparse
from importlib import import_module
import hashlib
import json
import math
import platform
from pathlib import Path
from statistics import median
from time import perf_counter

import chess

from verify import KIWIPETE

UciProcess = import_module("verify-phase2").UciProcess
POSITIONS = (
    ("Start", chess.STARTING_FEN, 5),
    ("Kiwipete", KIWIPETE, 4),
    ("Rook ending", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 5),
    ("Middlegame", "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10", 4),
)
PERFT = (("Start", chess.STARTING_FEN, 5, 4865609), ("Kiwipete", KIWIPETE, 4, 4085603))


def measure(engine, fen, command, finish):
    engine.send("ucinewgame")
    engine.send(f"position fen {fen}")
    engine.ready()
    started = perf_counter()
    engine.send(command)
    lines = engine.until(finish, timeout=30)
    elapsed = perf_counter() - started
    return lines, elapsed


def search_sample(engine, fen, depth):
    lines, elapsed = measure(engine, fen, f"go depth {depth}", lambda line: line.startswith("bestmove "))
    completed = [line for line in lines if line.startswith(f"info depth {depth} ")]
    assert completed, lines[-10:]
    fields = completed[-1].split()
    nodes = int(fields[fields.index("nodes") + 1])
    return {"nodes": nodes, "seconds": elapsed, "nodes_per_second": nodes / elapsed}


def perft_sample(engine, fen, depth, expected):
    lines, elapsed = measure(engine, fen, f"go perft {depth}", lambda line: line.startswith("Nodes searched: "))
    nodes = int(lines[-1].split(": ", 1)[1])
    assert nodes == expected, lines
    return {"nodes": nodes, "seconds": elapsed, "nodes_per_second": nodes / elapsed}


def describe_cpu():
    if platform.system() == "Windows":
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    return platform.processor() or platform.machine()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--hash", type=int)
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be positive")
    executable = args.engine.resolve(strict=True)
    report = {
        "engine": str(executable), "sha256": hashlib.sha256(executable.read_bytes()).hexdigest(),
        "cpu": describe_cpu(), "os": platform.platform(),
        "compiler": "Blood 0.0.26, Clang/LLD 19.1.5", "build": "Windows x64 release",
        "threads": 1, "hash_mib": args.hash, "runs": args.runs,
        "cache": "UCI new game before every sample", "perft": {}, "search": {}, "latency": {},
    }
    with UciProcess(executable) as engine:
        engine.send("uci")
        engine.until(lambda line: line == "uciok")
        if args.hash is not None:
            engine.send(f"setoption name Hash value {args.hash}")
        for name, fen, depth, expected in PERFT:
            perft_sample(engine, fen, depth, expected)
            samples = [perft_sample(engine, fen, depth, expected) for _ in range(args.runs)]
            throughput = median(sample["nodes_per_second"] for sample in samples)
            report["perft"][name] = {"depth": depth, "fen": fen, "samples": samples, "median_nps": throughput}
            print(f"perft {name} d{depth}: {throughput:,.0f} leaves/s", flush=True)
        for name, fen, depth in POSITIONS:
            search_sample(engine, fen, depth)
            samples = [search_sample(engine, fen, depth) for _ in range(args.runs)]
            throughput = median(sample["nodes_per_second"] for sample in samples)
            nodes = median(sample["nodes"] for sample in samples)
            elapsed = median(sample["seconds"] for sample in samples)
            report["search"][name] = {"depth": depth, "fen": fen, "samples": samples,
                                      "median_nps": throughput, "median_nodes": nodes,
                                      "median_seconds": elapsed}
            print(f"search {name} d{depth}: {nodes:,.0f} nodes, {elapsed:.3f} s, {throughput:,.0f} NPS", flush=True)
        for budget in (50, 250, 1000):
            measure(engine, POSITIONS[0][1], f"go movetime {budget}", lambda line: line.startswith("bestmove "))
            samples = []
            for trial in range(args.runs):
                _, fen, _ = POSITIONS[trial % len(POSITIONS)]
                _, elapsed = measure(engine, fen, f"go movetime {budget}", lambda line: line.startswith("bestmove "))
                samples.append(elapsed * 1000)
            p95 = sorted(samples)[math.ceil(len(samples) * 0.95) - 1]
            report["latency"][str(budget)] = {"samples_ms": samples, "median_ms": median(samples),
                                                "p95_ms": p95, "overshoots": sum(ms > budget for ms in samples)}
            print(f"movetime {budget}: median {median(samples):.1f} ms, p95 {p95:.1f} ms", flush=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
