"""The Linux archive and setup worker, with synthetic files only. No test reads a real disc image."""
import hashlib
import importlib.util
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "release"))
sys.path.insert(0, str(ROOT / "tests"))
import package
import shared_launcher_files as shared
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

    def test_recomplaunchers_setup_step_hears_why_a_file_is_wrong(self):
        # RecompLauncher runs the launcher with --prepare-content --game=PATH and RECOMPLAUNCHER_DATA, reads the
        # wrong-input line and shows the last lines printed.
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / "other-game.iso"
            image.write_bytes(WRONG["other-game.iso"][0])
            data = Path(tmp) / "recompdata"
            data.mkdir()
            env = dict(os.environ, RECOMPLAUNCHER_DATA=str(data))
            with shared.in_checkout("launcher_linux.sh", shared.linux()) as launcher:
                result = subprocess.run(["bash", str(launcher), "--prepare-content", f"--game={image}"],
                                        capture_output=True, text=True, timeout=120, env=env)
                # Without the image (the launcher no longer has it) and no installation, it asks for the image again.
                again = subprocess.run(["bash", str(launcher), "--prepare-content"],
                                       capture_output=True, text=True, timeout=120, env=env)
            lines = result.stdout.strip().splitlines()
            self.assertEqual(result.returncode, 3, result.stdout + result.stderr)
            self.assertTrue(any(line.startswith("wrong-input game This disc is SLUS_123.45") for line in lines), lines)
            self.assertTrue(lines[-1].startswith("Linux setup: "), lines)
            self.assertTrue((data / "logs/setup.log").is_file())
            self.assertFalse((data / "Installations").exists())
            self.assertEqual(again.returncode, 1)
            self.assertIn("Choose your Contra Shattered Soldier (USA) disc image again", again.stdout)


class LinuxArchive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = package.approved_source(ROOT, worktree=True)
        cls.version = package.release_version(cls.source)[1]
        cls.files = package.linux_files(cls.source, cls.version, package.launcher_art(None)[0][0])

    def test_has_what_setup_runs(self):
        self.assertEqual(self.files[package.LINUX_LAUNCHER], (shared.linux().encode("utf-8"), 0o755))
        for name in package.SCRIPTS + package.LINUX_SCRIPTS:
            self.assertIn("Source/" + name, self.files)
        for name in ("port.sh", "setup.sh", "fetch_wgpu.sh", "fetch_lib.sh", "cxx.sh"):
            self.assertEqual(self.files[f"Source/ps2-native-recomp/scripts/{name}"][1], 0o755)
        self.assertIn("Source/ps2-native-recomp/scripts/disc.py", self.files)
        self.assertEqual(self.files["Source/scripts/prepare_linux.sh"][1], 0o755)
        self.assertEqual(self.files["icon.png"][0][:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(self.files["recomplauncher.json"][0], self.source["recomplauncher.json"])
        self.assertIn("Source/README.md", self.files)
        self.assertIn("Source/LICENSE", self.files)

    def test_no_game_data_or_built_files(self):
        for name in self.files:
            if name.startswith("Source/ps2-native-recomp/"):
                inner = name[len("Source/ps2-native-recomp/"):]
                self.assertTrue(package.allowed(inner) or inner == "assets/icon.ico", name)
            elif name != "icon.png":
                self.assertNotIn(Path(name).suffix.lower(), package.PRIVATE_SUFFIXES, name)

    def test_linux_scripts_leave_the_windows_build_folder_alone(self):
        icon = package.launcher_art(None)[0][0]
        before = package.runtime_revision(package.runtime_files(self.source, icon))
        changed = dict(self.source, **{name: self.source[name] + b"\n"
                                       for name in package.LINUX_SCRIPTS + (package.LAUNCHER_VENDOR + "/linux/launcher_linux.sh",)})
        self.assertEqual(package.runtime_revision(package.runtime_files(changed, icon)), before)

    def test_archive_is_the_same_bytes_each_time(self):
        with tempfile.TemporaryDirectory() as tmp:
            first, second = Path(tmp) / "a.tar.gz", Path(tmp) / "b.tar.gz"
            package.write_tarball(first, package.LINUX_DIR, self.files)
            package.write_tarball(second, package.LINUX_DIR, self.files)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            with tarfile.open(first) as archive:
                launcher = archive.getmember(f"{package.LINUX_DIR}/{package.LINUX_LAUNCHER}")
                self.assertEqual(launcher.mode, 0o755)
                self.assertTrue(all(m.name.startswith(package.LINUX_DIR + "/") or m.name == package.LINUX_DIR
                                    for m in archive.getmembers()))

    def test_existing_archive_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "a.tar.gz"
            files = {"x.sh": (b"echo\n", 0o755)}
            package.write_tarball(target, "top", files)
            with self.assertRaises(FileExistsError):
                package.write_tarball(target, "top", files)


@unittest.skipUnless(bash(), "needs bash")
class ShellScripts(unittest.TestCase):
    def test_scripts_parse(self):
        for name in ("scripts/prepare_linux.sh", "scripts/build_game.sh"):
            result = subprocess.run([bash(), "-n", str(ROOT / name)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, name + result.stderr)
        with shared.in_checkout("launcher_linux.sh", shared.linux()) as launcher:
            result = subprocess.run([bash(), "-n", str(launcher)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, "the Linux launcher" + result.stderr)

    def test_launcher_finds_its_files_in_a_checkout(self):
        with shared.in_checkout("launcher_linux.sh", shared.linux()) as launcher:
            result = subprocess.run([bash(), str(launcher), "help"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("setup <disc.cue|.bin|.iso>", result.stdout)
