# Contra: Shattered Soldier Recomp v0.1.2

Play the USA PlayStation 2 edition of *Contra: Shattered Soldier* on Windows x64. The launcher builds a native game on your PC from your own disc.

> **USA PlayStation 2 disc required.** Use a `.cue` with its `.bin`, the raw `.bin`, or an `.iso` image of your own disc (`SLUS-20306`).

### Fixed in this release

- **Aiming in widescreen.** Shots leave the gun's muzzle again instead of a point beside the player.
- **Opening film.** The opening no longer shows coloured blocks for a moment every few seconds at 120 fps and higher resolutions.
- **Flicker at 120 fps and above.** The background no longer flickers when an enemy flashes from being hit.
- **Doubled shots.** At 120 fps and above, the machine gun no longer shows a second stream of bullets and a second muzzle, most visibly on the ski slope in the first mission.
- **Mission select in widescreen.** The scrolling tiles now fill the whole width of the screen instead of vanishing early at the right and appearing late at the left.

The game is built again once from your disc after this update.

### Download

- **Windows x64.** Open the standalone EXE, click **Choose disc…**, choose Standard or Portable and select a writable folder. First setup needs internet and about 2 GB beyond your image. [Windows launcher](https://github.com/desmou/CSSRecomp/releases/download/v0.1.2/Contra-Shattered-Soldier-Recomp-Windows-x64.exe)
- **RecompLauncher.** Extract the ZIP to a library folder, keeping the EXE and `recomplauncher.json` together, then choose **Add a build**. [Windows x64 ZIP](https://github.com/desmou/CSSRecomp/releases/download/v0.1.2/Contra-Shattered-Soldier-Recomp-v0.1.2-Windows-x64.zip)
- **Source archives.** GitHub supplies the source for this tag. [Tagged source](https://github.com/desmou/CSSRecomp/tree/v0.1.2)

### Known limitations

In widescreen the player still stops at the edges of the original 4:3 picture: the stages, their walls and enemy appearances were made for that view. At 120 fps and above, the "1P" status display can show faults in the pictures made between the game's own frames. A complete playthrough, hands-on controller testing, AMD and Intel graphics cards and Windows 10 remain open. [Player guide](https://github.com/desmou/CSSRecomp/blob/v0.1.2/README.md) · [Component notices](https://github.com/desmou/CSSRecomp/blob/v0.1.2/THIRD_PARTY.md)
