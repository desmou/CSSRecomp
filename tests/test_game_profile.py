"""The game's own facts in its launcher profile (release/game.json), its update feed and the keys.ini the launchers start
from. What every game shares is checked by tests/test_shared_launcher.py."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "release"))
import package  # noqa: E402  (the shared packager with this game's profile)
import update_tools  # noqa: E402


class GameProfile(unittest.TestCase):
    def test_profile_is_this_games(self):
        profile = package.GAME
        self.assertEqual((profile["app"], profile["serial"], profile["files"], profile["id"]),
                         ("Contra Shattered Soldier Recomp", "SLUS-20306", "Contra-Shattered-Soldier-Recomp",
                          "contra-shattered-soldier-recomp"))
        self.assertEqual(package.WINDOWS_EXE, "Contra-Shattered-Soldier-Recomp-Windows-x64.exe")
        self.assertEqual(package.LINUX_LAUNCHER, "contra-shattered-soldier-recomp")
        # The game draws whole 448-line pictures, has no ultrawide picture and no settings of its own.
        self.assertEqual((profile["picture"]["lines"], profile["picture"]["ultrawide"]), (448, False))
        self.assertEqual(profile["options"], [])
        # It is built from a CUE + BIN or an ISO, and its release archives carry the verification record and scripts.
        self.assertEqual(profile["disc_formats"], ["cue", "bin", "iso"])
        self.assertEqual(profile["documents"], ["VERIFICATION.md", "tests/verify_player.py", "tests/verify_campaign.py"])

    def test_updates_come_from_this_projects_releases(self):
        self.assertEqual(package.REPOSITORY, "desmou/CSSRecomp")
        self.assertEqual(update_tools.OFFICIAL_FEED,
                         "https://github.com/desmou/CSSRecomp/releases/latest/download/appcast.xml")

    def test_default_keys_describe_the_new_settings(self):
        text = (ROOT / "scripts/keys.ini").read_text(encoding="utf-8")
        lines = {line.split("=")[0].strip().lstrip("# ") for line in text.splitlines() if "=" in line}
        for name in ("vsync", "show_fps", "stick_deadzone", "widescreen"):
            self.assertIn(name, lines)
        self.assertIn("\nstick_deadzone = 0\n", text)


if __name__ == "__main__":
    unittest.main()
