"""Build and test Blood Chess on a supported native host."""

import argparse
import hashlib
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from urllib.request import urlopen


VERSION = "0.0.26"
ROOT = Path(__file__).resolve().parent.parent
DOWNLOADS = ROOT / "toolchain-downloads"
BUILD = ROOT / "build"
RELEASE = f"https://github.com/anomalyco/blood/releases/download/v{VERSION}"
TARGETS = {
    ("Windows", "x64"): ("windows-x86_64", "99ce754484151e748bb0a02d67c5e2889c25ba56f1b1a805a28bc4d96d3f3cbb"),
    ("Linux", "x64"): ("linux-x86_64", "48d8559540831112ae35d5699db990eec5176566eee8e3ac29505fd34e62c1e6"),
    ("Linux", "arm64"): ("linux-arm64", "5dfb7513c951b806aa32caf6c2bfedefd07e509571634624f5f27062ad219870"),
    ("Darwin", "arm64"): ("macos-arm64", "d057a989731a975d68da322a5cee546b72dff5a0553ae9a7df0bf3cdbe2bf028"),
}


def verify_archive(path, expected):
    with path.open("rb") as archive:
        digest = hashlib.file_digest(archive, "sha256").hexdigest()
    if digest != expected:
        raise ValueError(f"{path} does not match the official Blood {VERSION} SHA-256")


def compiler_archive(filename, digest, local_archive):
    if local_archive is not None:
        archive = local_archive.resolve(strict=True)
    else:
        archive = DOWNLOADS / filename
        if not archive.is_file():
            print(f"Downloading {filename}", flush=True)
            with tempfile.TemporaryDirectory(dir=DOWNLOADS) as temporary_dir:
                pending = Path(temporary_dir) / filename
                with urlopen(f"{RELEASE}/{filename}", timeout=60) as response, pending.open("wb") as file:
                    shutil.copyfileobj(response, file)
                verify_archive(pending, digest)
                pending.replace(archive)
            return archive
    verify_archive(archive, digest)
    return archive


def build_windows(archive, visual_studio):
    shell = shutil.which("pwsh") or shutil.which("powershell")
    if not shell:
        raise ValueError("PowerShell is required on Windows")
    command = [
        shell, "-NoProfile", "-File", str(ROOT / "scripts" / "build-windows.ps1"),
        "-Python", sys.executable,
    ]
    if archive is not None:
        command.extend(("-BloodArchive", str(archive)))
    if visual_studio is not None:
        command.extend(("-VisualStudio", str(visual_studio)))
    subprocess.run(command, cwd=ROOT, check=True)


def build_unix(toolchain, archive, platform_asset):
    compiler = toolchain / "bin" / "blood"
    if not compiler.is_file():
        with tempfile.TemporaryDirectory(dir=DOWNLOADS) as temporary_dir:
            extracted = Path(temporary_dir) / "payload"
            extracted.mkdir()
            with tarfile.open(archive, "r:gz") as release:
                release.extractall(extracted, filter="data")
            candidates = [path.parent.parent for path in extracted.rglob("bin/blood") if path.is_file()]
            if len(candidates) != 1:
                raise ValueError("The official archive did not contain exactly one bin/blood compiler")
            candidates[0].rename(toolchain)

    env = os.environ.copy()
    env.update(BLOOD_TOOLCHAIN="local", BLOOD_DB=str(DOWNLOADS / f"store-{VERSION}-{platform_asset}"))
    version = subprocess.check_output([compiler, "--version"], cwd=ROOT, env=env, text=True)
    if not re.search(rf"(?<![\d.]){re.escape(VERSION)}(?![\d.])", version):
        raise ValueError(f"Expected Blood {VERSION}, received {version.strip()}")
    print(version.strip(), flush=True)
    subprocess.run([compiler, "test", "--engine", "native"], cwd=ROOT / "engine", env=env, check=True)
    binary = BUILD / "blood-chess"
    subprocess.run(
        [compiler, "build", "bloodchess.optimized.main", "--release", "-o", binary],
        cwd=ROOT / "engine", env=env, check=True,
    )
    subprocess.run(
        [sys.executable, "-B", "-m", "tests.verify_uci", binary, "--phase", "3"],
        cwd=ROOT, check=True,
    )
    print(f"Native binary: {binary}", flush=True)


def package_binary(binary, toolchain, label, archive_format):
    label = f"blood-chess-{label}"
    with tempfile.TemporaryDirectory(dir=BUILD) as temporary_dir:
        staging = Path(temporary_dir) / label
        staging.mkdir()
        shutil.copy2(binary, staging / binary.name)
        shutil.copyfile(ROOT / "LICENSE", staging / "LICENSE.txt")
        for original, packaged in (
            ("LICENSE", "BLOOD-LICENSE.txt"),
            ("THIRD-PARTY-NOTICES.md", "BLOOD-THIRD-PARTY-NOTICES.md"),
            ("UNICODE-LICENSE.txt", "UNICODE-LICENSE.txt"),
        ):
            shutil.copyfile(toolchain / original, staging / packaged)
        result = shutil.make_archive(str(BUILD / label), archive_format, root_dir=temporary_dir, base_dir=label)
    print(f"Package: {result}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blood-archive", type=Path, help="Use a verified Blood archive already on disk")
    parser.add_argument("--visual-studio", type=Path, help="Visual Studio Build Tools path on Windows")
    parser.add_argument("--package", action="store_true", help="Package the tested executable and license notices")
    args = parser.parse_args()
    if sys.version_info < (3, 12):
        parser.error("Python 3.12 or newer is required")
    system = platform.system()
    machine = platform.machine().lower()
    architecture = {"amd64": "x64", "x86_64": "x64", "aarch64": "arm64", "arm64": "arm64"}.get(machine)
    target = TARGETS.get((system, architecture))
    if target is None:
        parser.error(f"no pinned native Blood toolchain for {system} {machine}")
    if args.visual_studio is not None and system != "Windows":
        parser.error("--visual-studio is Windows-only")

    platform_asset, digest = target
    windows = system == "Windows"
    toolchain = DOWNLOADS / (f"blood-{VERSION}" if windows else f"blood-{VERSION}-{platform_asset}")
    compiler = toolchain / "bin" / ("blood.exe" if windows else "blood")
    binary = BUILD / ("blood-chess.exe" if windows else "blood-chess")
    suffix = "zip" if windows else "tar.gz"
    try:
        DOWNLOADS.mkdir(exist_ok=True)
        archive = None
        if args.blood_archive is not None or not compiler.is_file():
            archive = compiler_archive(f"blood-{VERSION}-{platform_asset}.{suffix}", digest, args.blood_archive)
        BUILD.mkdir(exist_ok=True)
        if windows:
            build_windows(archive, args.visual_studio)
        else:
            build_unix(toolchain, archive, platform_asset)
        if args.package:
            label = f"{'macos' if system == 'Darwin' else system.lower()}-{architecture}"
            package_binary(binary, toolchain, label, "zip" if windows else "gztar")
    except (OSError, ValueError, tarfile.TarError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Build failed: {error}\n")


if __name__ == "__main__":
    main()

