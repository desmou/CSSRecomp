"""The disc check and the Linux setup worker, with synthetic files only. No test reads a real disc image."""
import hashlib
import importlib.util
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "release"))
sys.path.insert(0, str(ROOT / "tests"))
import package
import recomp_profile
from test_disc_identity import iso

spec = importlib.util.spec_from_file_location("check_disc", ROOT / "scripts/check_disc.py")
check_disc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_disc)

BOOT_SIZE = 2612012
WRONG = {
    "zeros.iso": (bytes(64 * 2048), "not a PlayStation 2 disc image"),
    "short.iso": (b"CD001", "not a PlayStation 2 disc image"),
    "no-config.iso": (iso(), "no SYSTEM.CNF"),
    "other-game.iso": (iso("SLUS_123.45"), "This disc is SLUS_123.45"),
    "no-program.iso": (iso("SLUS_203.06"), "differs from the USA retail disc"),
    "changed-program.iso": (iso("SLUS_203.06", bytes(BOOT_SIZE)), "differs from the USA retail disc"),
}


def constant(script, name):
    return re.search(rf"^\${name} = '?([^'\r\n]+)'?$", script, re.M)[1]


def raw(image):
    """The image as a single-track Mode 2 BIN: each 2048-byte sector in a 2352-byte Form 1 sector."""
    out = bytearray()
    for at in range(0, len(image), 2048):
        out += b"\0" + b"\xff" * 10 + b"\0" + bytes(3) + b"\2" + bytes(8) + image[at:at + 2048] + bytes(280)
    return bytes(out)


def bash():
    """A bash that runs Linux shell scripts: not WSL's launcher in System32, which would need a distribution."""
    found = shutil.which("bash")
    return found if found and "system32" not in found.lower() else None


class DiscCheck(unittest.TestCase):
    def test_same_disc_as_the_windows_worker(self):
        worker = (ROOT / "scripts/prepare_windows.ps1").read_text(encoding="utf-8")
        self.assertEqual(check_disc.SERIAL, constant(worker, "Serial"))
        self.assertEqual(check_disc.BOOT_NAME, constant(worker, "BootName"))
        self.assertEqual(check_disc.BOOT_SIZE, int(constant(worker, "BootSize")))
        self.assertEqual(check_disc.BOOT_SHA256, constant(worker, "BootSha256"))
        self.assertEqual(check_disc.DISC_SIZE, int(constant(worker, "DiscSize")))

    def test_wrong_files_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, (data, reason) in WRONG.items():
                image = Path(tmp) / name
                image.write_bytes(data)
                with self.assertRaises(check_disc.WrongDisc, msg=name) as caught:
                    check_disc.check(image)
                self.assertIn(reason, str(caught.exception), name)
                result = subprocess.run([sys.executable, "-I", str(ROOT / "scripts/check_disc.py"), str(image)],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 3, name)
                self.assertIn(reason, result.stderr, name)
            missing = subprocess.run([sys.executable, "-I", str(ROOT / "scripts/check_disc.py"), str(Path(tmp) / "none.iso")],
                                     capture_output=True, text=True)
            self.assertEqual(missing.returncode, 1)

    def test_the_retail_program_is_accepted_as_iso_bin_and_cue(self):
        # The real program cannot be part of the tests, so the expected digest is the one of a made-up program.
        program = bytes(range(256)) * (BOOT_SIZE // 256) + bytes(BOOT_SIZE % 256)
        saved = check_disc.BOOT_SHA256
        check_disc.BOOT_SHA256 = hashlib.sha256(program).hexdigest()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                image = iso("SLUS_203.06", program)
                (Path(tmp) / "fixture.iso").write_bytes(image)
                (Path(tmp) / "Fixture Disc.bin").write_bytes(raw(image))
                cue = Path(tmp) / "fixture.cue"
                cue.write_text('FILE "Fixture Disc.bin" BINARY\r\n  TRACK 01 MODE2/2352\r\n    INDEX 01 00:00:00\r\n')
                for name in ("fixture.iso", "Fixture Disc.bin", "fixture.cue"):
                    self.assertIn("The game program matches", check_disc.check(Path(tmp) / name), name)
                self.assertEqual(check_disc.resolve(cue), Path(tmp) / "Fixture Disc.bin")
                # A CUE written on Windows may spell its BIN in another case.
                cue.write_text('FILE "FIXTURE DISC.BIN" BINARY\r\n  TRACK 01 MODE2/2352\r\n    INDEX 01 00:00:00\r\n')
                self.assertEqual(check_disc.resolve(cue).name.lower(), "fixture disc.bin")
                cue.write_text('FILE "a.bin" BINARY\r\n  TRACK 01 MODE2/2352\r\n    INDEX 01 00:00:00\r\n'
                               '  TRACK 02 AUDIO\r\n    INDEX 01 05:00:00\r\n')
                with self.assertRaises(check_disc.WrongDisc):
                    check_disc.check(cue)
                (Path(tmp) / "partial.bin").write_bytes(raw(image)[:-100])
                with self.assertRaisesRegex(check_disc.WrongDisc, "partial CD sector"):
                    check_disc.check(Path(tmp) / "partial.bin")
        finally:
            check_disc.BOOT_SHA256 = saved


@unittest.skipUnless(sys.platform.startswith("linux"), "the Linux setup worker runs on Linux")
class LinuxWorker(unittest.TestCase):
    def test_wrong_files_are_refused_before_anything_is_built(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, (data, reason) in WRONG.items():
                image = Path(tmp) / name
                image.write_bytes(data)
                root = Path(tmp) / "Installations" / name
                result = subprocess.run(["bash", str(ROOT / "scripts/prepare_linux.sh"), "--image", str(image),
                                         "--build-root", str(root)], capture_output=True, text=True, timeout=120)
                lines = result.stdout.strip().splitlines()
                self.assertEqual(result.returncode, 3, name + result.stdout + result.stderr)
                self.assertTrue(lines[-2].startswith("wrong-input game ") and reason in lines[-2], f"{name}: {lines}")
                self.assertTrue(lines[-1].startswith("Linux setup: "), f"{name}: {lines}")
                self.assertFalse(root.exists(), name)


class LinuxPayload(unittest.TestCase):
    def test_carries_what_the_workers_run_of_the_translator(self):
        # Both setup workers turn a BIN into the ISO the game reads with the translator's disc.py. The Linux worker keeps
        # the graphics library under the digest of fetch_wgpu.sh (which loads fetch_lib.sh); the build finds clang with
        # cxx.sh. The Linux program makes each .sh it unpacks executable.
        source = package.approved_source(ROOT, worktree=True)
        version = package.release_version(source)[1]
        icon = package.launcher_art(None)[0][0]
        linux = package.linux_payload(source, version, icon)
        for name in ("disc.py", "fetch_wgpu.sh", "fetch_lib.sh", "cxx.sh"):
            self.assertIn(f"{package.TRANSLATOR}/scripts/{name}", linux, name)
        self.assertIn(f"{package.TRANSLATOR}/scripts/disc.py", package.support_payload(source, version, icon)[0])


@unittest.skipUnless(bash(), "needs bash")
class ShellScripts(unittest.TestCase):
    def test_scripts_parse(self):
        for name in ("scripts/prepare_linux.sh", "scripts/build_game.sh"):
            result = subprocess.run([bash(), "-n", str(ROOT / name)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, name + result.stderr)

    def test_worker_and_profile_agree(self):
        worker = (ROOT / "scripts/prepare_linux.sh").read_text(encoding="utf-8")
        self.assertIn(f"Serial={package.SERIAL}", worker)
        self.assertIn("Game=contra", worker)
        # The launchers find the game where the worker builds it (game.json's build_dir and game_dir).
        self.assertEqual((package.GAME["game_dir"], package.GAME["build_dir"]), ("games/contra", "build/native-contra"))
        self.assertIn('"build/native-$Game/ps2run" "games/$Game/disc.iso"', worker)
        commands = recomp_profile.commands_header().decode()
        self.assertIn('"build/native-contra/ps2run"', commands)
        self.assertIn('"games/contra/disc.iso"', commands)
        # The Linux program's help and messages name the CUE, BIN or ISO of this disc.
        linux = recomp_profile.linux_header().decode()
        self.assertIn('disc_arg = "disc.cue|.bin|.iso";', linux)
        self.assertIn('#define GAME_DISC "Contra Shattered Soldier (USA)"', linux)
