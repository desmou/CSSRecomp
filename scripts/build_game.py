"""Build and exercise the Contra runner inside one player's installation.

On Windows, prepare_windows.ps1 runs it with the portable LLVM-MinGW tools on the PATH and the libraries come from
windows_libraries.py; on Linux, prepare_linux.sh runs it with the system's clang, CMake, Ninja and SDL2, and the graphics
library comes from the translator's own fetch_wgpu.sh. Both build the same game with the same compile flags."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # the launcher uses Python's isolated mode
from contra_entries import entries

WINDOWS = os.name == "nt"
EXE = ".exe" if WINDOWS else ""


def progress(fraction, message):
    print(f"progress {fraction:.2f} {message}", flush=True)


def run(*args, **kwargs):
    return subprocess.run([str(a) for a in args], check=True, **kwargs)


def recover_vectors(elf, game):
    """Reconstruct verified VU uploads for later missions from the player's own boot program."""
    source = elf.read_bytes()
    unit = None
    image = None
    recovered = 0
    for line in (HERE / 'contra-vu-layouts.txt').read_text(encoding='ascii').splitlines():
        fields = line.split()
        if not fields or fields[0].startswith('#'):
            continue
        if fields[0] in ('vu0', 'vu1'):
            unit, digest, *ranges = fields
            image = bytearray(4096 if unit == 'vu0' else 16384)
            for span in ranges:
                target, offset, size = (int(value, 16) for value in span.split(':'))
                if min(target, offset, size) < 0 or target + size > len(image) or offset + size > len(source):
                    raise ValueError('A known vector upload falls outside the boot program or vector memory.')
                image[target:target + size] = source[offset:offset + size]
            if hashlib.sha256(image).hexdigest() != digest:
                raise ValueError('The verified disc executable produced an unexpected vector program.')
        elif fields[0] == 'entries' and image is not None:
            for key in fields[1:]:
                if not re.fullmatch(r'[0-9A-F]{16}_[0-9A-F]{4}', key):
                    raise ValueError('Invalid vector entry identifier.')
                target = game / unit / (key + '.bin')
                if not target.exists():
                    target.write_bytes(image)
                recovered += 1
            image = None
        else:
            raise ValueError('Invalid vector upload layout.')
    print(f'Verified {recovered} vector entries against the retail boot executable.', flush=True)


def exercise(runner, game, directory, frames, *, capture=False):
    log = directory / "run.log"
    misses = directory / "misses.txt"
    env = dict(os.environ, SDL_AUDIODRIVER="dummy", CONTRA_NO_AUDIO="1", PS2_VU_RECORD=str(game / "vu1"),
               PS2_VU0_RECORD=str(game / "vu0"))
    args = ["--disc", game / "disc.iso", "--game-dir", game, "--memcard", directory / "probe.ps2",
            "--no-record", "--rtc", "1700000000", "--frames", frames, "--misses", misses]
    if capture:
        args += ["--frames-dir", directory, "--frame-every", 0, "--frame-at", 720, "--frame-at", 2700,
                 "--press", "600:start", "--press", "900:cross", "--press", "1650:cross",
                 "--press", "2430:right+square:200", "--press", "2670:up+square:160"]
    with log.open("wb") as output:
        result = subprocess.run([str(s) for s in [runner, *args]], cwd=directory, env=env,
                                stdout=output, stderr=subprocess.STDOUT)
    report = log.read_text(encoding="utf-8", errors="replace")
    found = set(misses.read_text().split()) if misses.is_file() else set()
    if not found:
        reached = f"[ee] stopped after {frames} frames" in report and "frame limit reached" in report
        drawing = re.search(r"\[gs\] [1-9]\d* primitives drawn", report)
        if result.returncode or not reached or not drawing:
            raise RuntimeError(f"The game stopped before the visual boot check passed. See {log}")
        if capture and not any(p.name.endswith("02700.ppm") for p in directory.glob("frame_*.ppm")):
            raise RuntimeError(f"The mission produced no frame at 2700. See {log}")
    return found


def compiler(tree):
    """The C++ compiler and the standard library flag it needs: the portable LLVM-MinGW clang++ on Windows; on Linux the
    clang the translator's cxx.sh picks (the newest with <format>, with libc++ when the system's libstdc++ is too old)."""
    if WINDOWS:
        cxx = shutil.which("clang++")
        if not cxx:
            raise ValueError("The installed LLVM-MinGW compiler is missing")
        return str(Path(cxx).resolve()), ""
    # cxx_tools=1: only the compiler and library are wanted, not the probe's AVX2 flags, so Linux builds what Windows does.
    probe = subprocess.run(["bash", "-c", 'cxx_tools=1; . scripts/cxx.sh > /dev/null && printf "%s\\n%s\\n" "$cxx_bin" "$cxx_stdlib"'],
                           cwd=tree, capture_output=True, text=True)
    lines = probe.stdout.splitlines()
    if probe.returncode or not lines or not lines[0]:
        raise ValueError(probe.stderr.strip() or "No clang C++ compiler with <format> was found. Install clang 17 or newer.")
    return lines[0], lines[1] if len(lines) > 1 else ""


def libraries(tree):
    """The graphics library (and on Windows the window library and shader compiler), each checked against its SHA-256."""
    if WINDOWS:
        from windows_libraries import install
        install(tree)
    elif not (tree / "third_party/wgpu-native/lib/libwgpu_native.a").is_file():
        run("bash", tree / "scripts/fetch_wgpu.sh")


def build(tree, explore=True):
    game = tree / "games/contra"
    tools = tree / "build/tools"
    generated = tree / "generated/contra"
    native = tree / "build/native-contra"
    for folder in (game / "vu0", game / "vu1", game / "disc", generated):
        folder.mkdir(parents=True, exist_ok=True)
    for name in ("widescreen-data", "hud", "buttons", "disc"):
        source = HERE / f"contra-{name}.txt"
        if source.is_file():
            shutil.copyfile(source, game / f"{name}.txt")
    parallel = int(os.environ.get("PS2_JOBS", min(16, os.cpu_count() or 1)))
    if parallel < 1:
        raise ValueError("PS2_JOBS must be positive")
    cxx, stdlib = compiler(tree)
    os.environ["PS2_VU_CXX"] = cxx
    configure = ["-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release", "-DCMAKE_CXX_COMPILER=" + Path(cxx).as_posix()]
    progress(.15, "Preparing the graphics and audio libraries")
    libraries(tree)
    progress(.22, "Compiling the EE and VU translators")
    run("cmake", "-S", tree, "-B", tools, *configure, *(["-DCMAKE_CXX_FLAGS=" + stdlib] if stdlib else []))
    run("cmake", "--build", tools, "--parallel", parallel, "--target", "eerecomp", "vurecomp")
    run(sys.executable, "-I", tree / "scripts/disc.py", "extract", game / "disc.iso", game / "disc",
        "SLUS_203.06", "SYSTEM.CNF")
    elf = game / "disc/SLUS_203.06"
    entry_file = game / "entries.txt"
    known = set(entry_file.read_text().split()) if entry_file.exists() else set()
    known.update(f"{a:x}" for a in entries(elf.read_bytes()))
    runner = native / ("ps2run" + EXE)

    def compile_runner():
        run("cmake", "-S", tree, "-B", native, *configure, "-DCMAKE_CXX_FLAGS=" + f"{stdlib} -ffp-contract=off".strip(),
            "-DPS2_GENERATED=" + generated.as_posix())
        run("cmake", "--build", native, "--parallel", parallel, "--target", "ps2run")

    for attempt in range(1, 9):
        progress(.30, "Translating Contra's EE program and mission callbacks")
        entry_file.write_text("".join(k + "\n" for k in sorted(known)), encoding="ascii")
        args = ["--entries", entry_file, "--toggles", HERE / "contra-widescreen.txt", "--out", generated]
        for option, folder in (("--programs", game / "programs"), ("--overlays", game / "overlays")):
            if folder.is_dir():
                args += [option, folder]
        run(tools / ("eerecomp" + EXE), elf, *args)
        if not explore:
            break
        compile_runner()
        progress(.60, f"Playing the opening and Fortress to record vector programs (pass {attempt})")
        check = Path(tempfile.mkdtemp(prefix="probe-", dir=game))
        missing = exercise(runner, game, check, 2900, capture=True)
        if not missing:
            shutil.rmtree(check)
            break
        if missing <= known:
            raise RuntimeError(f"A previously translated callback still cannot run. See {check / 'run.log'}")
        known.update(missing)
    else:
        raise RuntimeError("Mission callback discovery did not converge. See the private probe logs.")
    recover_vectors(elf, game)
    if not any((game / "vu1").glob("*.bin")) and not any((game / "vu0").glob("*.bin")):
        raise RuntimeError("No vector programs have been recorded. Rebuild with the mission probe enabled.")
    progress(.83, "Translating the recorded vector programs")
    run(tools / ("vurecomp" + EXE), game / "vu1", generated, "--vu0-dir", game / "vu0")
    progress(.92, "Linking the native game")
    compile_runner()
    progress(.98, "Checking disc boot and graphics in the finished executable")
    check = game / "build-check"
    check.mkdir(exist_ok=True)
    (check / "misses.txt").unlink(missing_ok=True)
    if exercise(runner, game, check, 720):
        raise RuntimeError(f"The finished game missed code during boot. See {check / 'run.log'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tree", type=Path)
    parser.add_argument("--no-explore", action="store_true", help="use vector programs previously recorded in this installation")
    args = parser.parse_args()
    try:
        build(args.tree.resolve(), not args.no_explore)
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
