# Contra: Shattered Soldier Recomp v0.2.0 — experimental Linux version

Play the USA PlayStation 2 edition of *Contra: Shattered Soldier* on Windows x64, and now try it on Linux x64. The launcher builds a native game on your PC from your own disc.

> **USA PlayStation 2 disc required.** Use a `.cue` with its `.bin`, the raw `.bin`, or an `.iso` image of your own disc (`SLUS-20306`).

### New in this release

- **Experimental Linux version.** Unpack the Linux archive and run `./contra-shattered-soldier-recomp setup` with your disc image. Setup checks the disc as on Windows, lists any package that is missing with the command that installs it, builds the game with your distribution's own clang, and adds **Contra Shattered Soldier Recomp** to the applications menu. It needs an x64 PC with a Vulkan graphics driver, clang 17 or newer, CMake, Ninja and SDL2. The README lists the packages for Ubuntu, Debian, Fedora and Arch.
- **Saves and settings on Linux.** Saves, quick saves and `keys.ini` go in `~/.local/share/contra-shattered-soldier-recomp`, or in a `Data` folder beside the launcher with `--portable`. The quick menu (**F1**) works as on Windows, and the Windows launcher's setting arguments, such as `--scale=4`, `--fps=120` or `--aspect=16:9`, are kept in `keys.ini`.
- **RecompLauncher.** The Linux archive carries `recomplauncher.json`, so RecompLauncher on Linux can set the game up and start it. Under RecompLauncher, on both systems, a new release's build now removes the build of the release before it, instead of keeping about 1 GB more with every update.

Nothing changes in the game on Windows, but the launcher builds the game again once from the disc image your installation kept: accept the update when it is offered, or click **Build & updates → Check for Updates…**.

### Download

- **Windows x64.** Open the standalone EXE, click **Choose disc…**, choose Standard or Portable and select a writable folder. First setup needs internet and about 2 GB beyond your image. [Windows launcher](https://github.com/desmou/CSSRecomp/releases/download/v0.2.0/Contra-Shattered-Soldier-Recomp-Windows-x64.exe)
- **RecompLauncher.** Extract the ZIP to a library folder, keeping the EXE and `recomplauncher.json` together, then choose **Add a build**. [Windows x64 ZIP](https://github.com/desmou/CSSRecomp/releases/download/v0.2.0/Contra-Shattered-Soldier-Recomp-v0.2.0-Windows-x64.zip)
- **Linux x64 (experimental).** Unpack the archive and run `./contra-shattered-soldier-recomp setup` followed by the path of your image. First setup needs internet and about 2 GB beyond your image. [Linux archive](https://github.com/desmou/CSSRecomp/releases/download/v0.2.0/Contra-Shattered-Soldier-Recomp-v0.2.0-Linux-x64.tar.gz)
- **Source archives.** GitHub supplies the source for this tag. [Tagged source](https://github.com/desmou/CSSRecomp/tree/v0.2.0)

### Known limitations

The Linux version was tested only on Ubuntu 24.04 under WSL2: setup from the CUE and BIN, the opening, and the first mission, where it draws the same pictures as the Windows build, and setup and Play as RecompLauncher runs them. WSL2 renders on the CPU, which is too slow to play, so speed on a native Linux PC, graphics drivers, controllers, saving to the memory card and other distributions have not been checked. It has no window of its own yet, and HDR is not available on Linux. RecompLauncher itself has not been tried with the Linux archive. In widescreen the player still stops at the edges of the original 4:3 picture, and at 120 fps and above the "1P" status display can show faults in the pictures made between the game's own frames. [Player guide](https://github.com/desmou/CSSRecomp/blob/v0.2.0/README.md#linux) · [Component notices](https://github.com/desmou/CSSRecomp/blob/v0.2.0/THIRD_PARTY.md)
