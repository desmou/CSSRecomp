# Contra: Shattered Soldier Recomp

<a href="https://recomplauncher.com"><picture><source media="(prefers-color-scheme: dark)" srcset="https://recomplauncher.com/assets/press/launcher/badge-light.svg"><img alt="Get it on RecompLauncher" src="https://recomplauncher.com/assets/press/launcher/badge-dark.svg" height="48"></picture></a>

Build the USA PlayStation 2 release, SLUS-20306, on Windows 10 or 11 x64 with a Direct3D 12 GPU. Setup compiles the game on your PC from your disc. Once installed, Play works offline.

## Play

1. Open **Contra-Shattered-Soldier-Recomp-Windows-x64.exe**. Click **Choose disc…** and select the USA CUE with its BIN beside it. A raw Mode 2 BIN or an equivalent ISO with the retail executable also works.
2. Choose **Standard** for a Start menu shortcut and account saves, or **Portable** to keep everything in one folder. Select a writable installation folder. Setup obtains SHA-256-verified build tools, reads the disc, and runs a muted Fortress test. It compiles the vector programs observed during that test and recovers the known later uploads from your disc. **Build & updates → Open Log** shows the current step. You can retry setup after an interruption.
3. Press **Play**. For two-player co-op, connect two controllers and choose **2 Players** at the title. The first controller and the keyboard drive port one. The second controller drives port two.

For **RecompLauncher**, extract the ZIP and keep the EXE alongside **recomplauncher.json**. Use **Add a build** with that folder, select your disc in Easy Setup, then press **Play**. On Linux, RecompLauncher uses the Linux archive below; the Windows ZIP's setup step needs Windows PowerShell, so it does not set up under Proton.

**F1** or **Select + Start** opens the paused quick menu. **F2** cycles picture filters, **F5/F8** saves/loads a quick state, **F9** captures a private diagnostics report and **F11** or **Alt+Enter** toggles fullscreen. Use the game's memory card menu to save normally. The launcher and quick menu share the settings in **keys.ini**. Graphics offers resolution, widescreen, HDR, interpolation, VSync and frame-time display. Interpolation adds display frames while the game runs at its original rate.

| Installation | Saves and settings | Built game, tools and logs |
| --- | --- | --- |
| Portable | **Data** in the installed launcher folder | the same |
| Standard | **%APPDATA%\Contra Shattered Soldier Recomp** | **%LOCALAPPDATA%\Contra Shattered Soldier Recomp** (or **Data** in a folder you chose) |
| RecompLauncher | **recompdata** in the library folder | the same |
| Linux | **~/.local/share/contra-shattered-soldier-recomp**, or **Data** beside the launcher (**Keep it here** or `--portable`) | the same |

A Portable folder holds the launcher, **portable.txt**, which marks the folder as Portable, and **Data**: the built game (**Installations**), the compiler and build tools (**Tools**), the launcher's own files unpacked from it (**Source**), **Memory Cards\contra.ps2**, **keys.ini**, **launcher.ini** (the launcher's window setting), quick saves (**states**) and the launcher's and the game's **logs**.

Back up **Memory Cards\contra.ps2**, **keys.ini**, and **states** with the game closed. Rebuild uses the retained disc and recorded vector programs. Private captures, translated code, caches and saves stay on the player's PC. To uninstall a Standard installation, delete its folder (**%LOCALAPPDATA%\Programs\Contra Shattered Soldier Recomp** unless you chose another), **%LOCALAPPDATA%\Contra Shattered Soldier Recomp** and the Start menu shortcut; your account keeps the saves and settings.

The first start after an update from 0.2.1 or earlier tidies a Standard installation in the default folder: the built game and its tools move from **%LOCALAPPDATA%\Programs\Contra Shattered Soldier Recomp\Data** to **%LOCALAPPDATA%\Contra Shattered Soldier Recomp**, and a link is left in their place for the earlier launcher. Your saves do not move. The launcher says once where things went, and **logs\moved.log** lists each step.

## Linux

The Linux version is experimental. Its launcher is one program with the same pages and settings as the Windows launcher, which also answers commands in a terminal. It needs an x64 PC with glibc 2.35 or newer, an X11 desktop (or Wayland with XWayland), a Vulkan graphics driver, about 2 GB free beyond your disc image, and these packages for building the game:

| Distribution | Install command |
| --- | --- |
| Ubuntu 24.04, Debian 13 | `sudo apt install clang cmake ninja-build python3 libsdl2-dev pkg-config curl unzip libvulkan1 mesa-vulkan-drivers` |
| Fedora | `sudo dnf install clang cmake ninja-build python3 SDL2-devel pkgconf curl unzip vulkan-loader mesa-vulkan-drivers` |
| Arch | `sudo pacman -S --needed clang cmake ninja python sdl2 pkgconf curl unzip vulkan-icd-loader` |

The compiler must be clang 17 or newer; Ubuntu 22.04 and Debian 12 need clang-18 and libc++-18-dev from apt.llvm.org. Then unpack **Contra-Shattered-Soldier-Recomp-vX.Y.Z-Linux-x64.tar.gz** and open **contra-shattered-soldier-recomp** in the unpacked folder. Choose the CUE with its BIN beside it, the raw BIN or an ISO, then **Install** (the launcher goes to **~/.local/bin** and the applications menu, the game and saves to **~/.local/share/contra-shattered-soldier-recomp**) or **Keep it here** (a **Data** folder beside the launcher). In a terminal the same is:

```sh
./contra-shattered-soldier-recomp setup ~/Games/"Contra - Shattered Soldier (USA).cue"   # add --portable to keep it here
./contra-shattered-soldier-recomp play
```

Setup checks the disc as on Windows (the CUE with its BIN, the raw BIN or an ISO), lists any missing package with the command that installs it and builds the game with your distribution's own compiler (the only download is the pinned wgpu-native graphics library, about 20 MB). `./contra-shattered-soldier-recomp help` lists the other commands: `rebuild`, `verify`, `check`, `keys`, `folders` and `shortcut`.

Settings are changed on the launcher's pages, in the quick menu (**F1**) or in **keys.ini**; the first start picks the resolution that fills the screen. A setting given to `play` is kept: `--fullscreen` in **launcher.ini**, and the other setting arguments, such as `--scale=4`, `--fps=120` or `--aspect=16:9`, in **keys.ini**. To update, unpack the new archive and open the program: it offers to update the installation for this user, keeps your saves and settings, and builds the game again once from the disc image the installation kept if the new version changes the game itself. HDR is not available on Linux.

The archive also carries **recomplauncher.json**, so RecompLauncher on Linux can set the game up and start it with the same disc check, in its own data folder.

The Linux version was tested on Ubuntu 24.04 under WSL2 with the earlier launcher, a shell script: setup from the CUE and BIN, the opening and the first mission, where it draws the same pictures as the Windows build, and setup and Play as RecompLauncher runs them. The Linux program that replaced that script was tried there as well: it updated an installation that 0.2.1's script had set up, built the game again from the disc image that installation kept, kept the memory card and `keys.ini`, and the game ran its first 600 pictures. WSL2 offers the game only CPU rendering, which is too slow to play, so a native Linux PC with a Vulkan graphics driver is needed to play; speed, controllers, other distributions and RecompLauncher itself have not been checked there yet.

## Build the launcher

From the project folder on Windows with Python 3.11 or newer, run

~~~powershell
python release/package.py --fetch-windows-tools
~~~

The packager creates the standalone EXE, the RecompLauncher ZIP, the Linux archive and **SHA256SUMS** under **dist**; `--linux-only` writes only the Linux archive. Both packages contain the build tools' source and launcher support files. Install a package and select your disc to produce the local native game. Developers with an installed x64 LLVM-MinGW toolchain can pass **--windows-cxx** with the full compiler path instead. **--update-tools** selects a cache containing the pinned WinSparkle SDK archive. The launcher itself, its installer, the Linux launcher and the release tools are the shared launcher in `src/recomp-launcher` (the version `src/recomp-launcher.txt` names), with this game's names and artwork from `release/game.json`.

After source changes, run **python release/package.py --write-manifest** and **python release/package.py --check** before packaging. Run **python -m unittest discover -s tests** for launcher and setup tests.

The tested hardware, routes and settings, remaining coverage, and commands for a muted offline play test are in [VERIFICATION.md](VERIFICATION.md).

The code derives from [Mega Man X8 Recomp](https://github.com/desmou/MMX8Recomp). Component credits and license notices are in [THIRD_PARTY.md](THIRD_PARTY.md). Contra and its trademarks belong to their respective owners.
