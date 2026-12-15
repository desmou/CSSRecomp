# Contra: Shattered Soldier Recomp v0.2.1

Play the USA PlayStation 2 edition of *Contra: Shattered Soldier* on Windows x64, and try it on Linux x64 (experimental). The launcher builds a native game on your PC from your own disc.

> **USA PlayStation 2 disc required.** Use a `.cue` with its `.bin`, the raw `.bin`, or an `.iso` image of your own disc (`SLUS-20306`).

### Fixed in this release

- **Setup on exFAT and FAT32 drives.** With the game folder on a drive formatted exFAT or FAT32 (common on external and secondary drives), Windows setup stopped at "The build tools could not be fetched" while unpacking Ninja. Windows' own unpacker gives these files a 1970 date, which those drives cannot store. Setup now unpacks them another way when that happens, and it builds the game on such drives.
- **A clearer message.** When the build tools cannot be set up, the message no longer blames the internet connection for every failure: the lines above it say what went wrong.

Nothing changes in the game itself, but the launcher builds the game again once from the disc image your installation kept: accept the update when it is offered, or click **Build & updates → Check for Updates…**. If setup failed for you before, simply run it again.

### Download

- **Windows x64.** Open the standalone EXE, click **Choose disc…**, choose Standard or Portable and select a writable folder. First setup needs internet and about 2 GB beyond your image. [Windows launcher](https://github.com/desmou/CSSRecomp/releases/download/v0.2.1/Contra-Shattered-Soldier-Recomp-Windows-x64.exe)
- **RecompLauncher.** Extract the ZIP to a library folder, keeping the EXE and `recomplauncher.json` together, then choose **Add a build**. [Windows x64 ZIP](https://github.com/desmou/CSSRecomp/releases/download/v0.2.1/Contra-Shattered-Soldier-Recomp-v0.2.1-Windows-x64.zip)
- **Linux x64 (experimental).** Unpack the archive and run `./contra-shattered-soldier-recomp setup` followed by the path of your image. [Linux archive](https://github.com/desmou/CSSRecomp/releases/download/v0.2.1/Contra-Shattered-Soldier-Recomp-v0.2.1-Linux-x64.tar.gz)
- **Source archives.** GitHub supplies the source for this tag. [Tagged source](https://github.com/desmou/CSSRecomp/tree/v0.2.1)

### Known limitations

The Linux version has been tested only on Ubuntu 24.04 under WSL2, which is too slow to play; see the [player guide](https://github.com/desmou/CSSRecomp/blob/v0.2.1/README.md#linux). HDR is not available on Linux. In widescreen the player still stops at the edges of the original 4:3 picture, and at 120 fps and above the "1P" status display can show faults in the pictures made between the game's own frames. [Component notices](https://github.com/desmou/CSSRecomp/blob/v0.2.1/THIRD_PARTY.md)
