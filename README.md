# Contra: Shattered Soldier Recomp

<a href="https://recomplauncher.com"><picture><source media="(prefers-color-scheme: dark)" srcset="https://recomplauncher.com/assets/press/launcher/badge-light.svg"><img alt="Get it on RecompLauncher" src="https://recomplauncher.com/assets/press/launcher/badge-dark.svg" height="48"></picture></a>

Build the USA PlayStation 2 release, SLUS-20306, on Windows 10 or 11 x64 with a Direct3D 12 GPU. Setup compiles the game on your PC from your disc. Once installed, Play works offline.

## Play

1. Open **Contra-Shattered-Soldier-Recomp-Windows-x64.exe**. Click **Choose disc…** and select the USA CUE with its BIN beside it. A raw Mode 2 BIN or an equivalent ISO with the retail executable also works.
2. Choose **Standard** for a Start menu shortcut and account saves, or **Portable** to keep everything in one folder. Select a writable installation folder. Setup obtains SHA-256-verified build tools, reads the disc, and runs a muted Fortress test. It compiles the vector programs observed during that test and recovers the known later uploads from your disc. **Build & updates → Open Log** shows the current step. You can retry setup after an interruption.
3. Press **Play**. For two-player co-op, connect two controllers and choose **2 Players** at the title. The first controller and the keyboard drive port one. The second controller drives port two.

For **RecompLauncher**, extract the ZIP and keep the EXE alongside **recomplauncher.json**. Use **Add a build** with that folder, select your disc in Easy Setup, then press **Play**. The release is for Windows only: its setup step runs Windows PowerShell, and it has not been tried on Linux or the Steam Deck through Proton.

**F1** or **Select + Start** opens the paused quick menu. **F2** cycles picture filters, **F5/F8** saves/loads a quick state, **F9** captures a private diagnostics report and **F11** or **Alt+Enter** toggles fullscreen. Use the game's memory card menu to save normally. The launcher and quick menu share the settings in **keys.ini**. Graphics offers resolution, widescreen, HDR, interpolation, VSync and frame-time display. Interpolation adds display frames while the game runs at its original rate.

| Installation | Saves and settings |
| --- | --- |
| Portable | **Data** in the installed launcher folder |
| Standard | **%APPDATA%\Contra Shattered Soldier Recomp** |
| RecompLauncher | **recompdata** in the library folder |

Back up **Memory Cards\contra.ps2**, **keys.ini**, and **states** with the game closed. Rebuild uses the retained disc and recorded vector programs. Private captures, translated code, caches and saves stay on the player's PC.

## Build the launcher

From the project folder on Windows with Python 3.11 or newer, run

~~~powershell
python release/package.py --fetch-windows-tools
~~~

The packager creates the standalone EXE, the RecompLauncher ZIP and **SHA256SUMS** under **dist**. Both packages contain the build tools' source and launcher support files. Install a package and select your disc to produce the local native game. Developers with an installed x64 LLVM-MinGW toolchain can pass **--windows-cxx** with the full compiler path instead. **--update-tools** selects a cache containing the pinned WinSparkle SDK archive.

After source changes, run **python release/package.py --write-manifest** and **python release/package.py --check** before packaging. Run **python -m unittest discover -s tests** for launcher and setup tests.

The tested hardware, routes and settings, remaining coverage, and commands for a muted offline play test are in [VERIFICATION.md](VERIFICATION.md).

The code derives from [Mega Man X8 Recomp](https://github.com/desmou/MMX8Recomp). Component credits and license notices are in [THIRD_PARTY.md](THIRD_PARTY.md). Contra and its trademarks belong to their respective owners.
