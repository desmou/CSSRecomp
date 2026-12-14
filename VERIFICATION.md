# Windows player verification

## Reproduce

Extract the RecompLauncher ZIP into an empty folder. From PowerShell in this project, set `$package` to that folder and run the following. The data folder below is local to the test. The SDL dummy audio device keeps the test muted while the sound chip continues to produce PCM.

```powershell
$package = (Resolve-Path '.\player-package').Path
$exe = Join-Path $package 'Contra-Shattered-Soldier-Recomp-Windows-x64.exe'
$cue = (Get-Item -LiteralPath '.\Contra - Shattered Soldier (USA) (En,Fr,Es).cue').FullName
$env:RECOMPLAUNCHER_DATA = Join-Path $package 'recompdata'
$env:CONTRA_NO_AUDIO = '1'
$env:SDL_AUDIODRIVER = 'dummy'
& $exe --prepare-content "--game=$cue" | Out-Host
if ($LASTEXITCODE) { throw 'Disc setup failed. See recompdata\logs\setup.log.' }
$region = Get-ChildItem (Join-Path $env:RECOMPLAUNCHER_DATA 'Installations') -Directory |
    ForEach-Object { Join-Path $_.FullName 'SLUS-20306' } |
    Where-Object { Test-Path (Join-Path $_ 'ready') } | Select-Object -First 1
python -B tests/verify_player.py $region
& $exe --play --windowed --scale=1 --aspect=4:3 --fps=off | Out-Host
```

`verify_player.py` boots Fortress, drives both controller ports, compares the same gameplay frame before and after a quick-state load, formats and writes a test card in the game's Save menu, then reads it in a fresh process. Every invocation creates its own folder under `work/verification`. Each log records the controller events and video fields. The runner can also be started directly in the installed region with `build\native-contra\ps2run.exe --disc games/contra/disc.iso --game-dir games/contra --window`.

On the development PC, `python -B tests/verify_player.py $region --fortress-recording .\work\fortress-normal.inputs` also replays the full first mission from power-on. It checks the boss and post-mission map against reference frame hashes. The controller recording and private checkpoints stay under `work`.

`python -B tests/verify_campaign.py $region .\work\campaign-normal.json` replays the local campaign recording. It checks the mission, grades, hit rate, score and spare lives after each of 51 segments. It also checks for the ending movie and compares selected frames, including the credits, with their recorded hashes. The fixture identifies where spare lives were added. `python -B .\work\rank_replay.py $region` repeats the separate results-screen tests with private checkpoints. These commands require local test files that stay outside the packages.

## Recorded results

| Area | Observation |
| --- | --- |
| Disc | USA single-track Mode 2 BIN, 751,990,848 bytes, CRC32 `9ddcf476`. Setup checks the track and its normalized data during the copy, including the release's XA Form 2 sectors. The ISO has 654,794,752 bytes and CRC32 `726e73f4`. Both boot `SLUS_203.06`, SHA-256 `5a4d5eff9a63f4de2d968ca8ac71010ca17ee3d4688649f1c991562ffced8e03`. A missing sibling, another game's serial, a changed boot executable and damaged track data produce actionable errors. |
| Local setup | The Portable launcher built from the CUE. RecompLauncher 0.95.0-beta.1 also accepted the ZIP profile, ran Easy Setup from the CUE and launched the game through Play for 660 fields. A separate managed install accepted the normalized ISO. These tests reused verified compiler and SDK caches. Standard installation, existing-install detection, shortcuts and repair were exercised with an isolated registry and Start menu. |
| Native execution | The EE translator emitted 9,450 functions covering 587,740 instructions. The build probes Fortress and reconstructs 18 VU upload layouts from the verified ELF, covering 46 observed entries and ten further dispatch entries. It registers 35 VU1 and 17 VU0 programs, including two jump targets, and compiles six VU0 subroutines into their callers. All 20,900 sampled City VU1 calls matched the reference. The comparison harness finished 18,252 calls in the interpreter after control left the sampled function. The player can chain compiled targets and retains an interpreter fallback. A scan found no separate ELF signature in FILEDATA.BIN. No campaign segment reported a missing EE entry. |
| Normal campaign | The cold-boot controller recording used the retail 30-lives code, defeated both forms of the Fortress boss and returned to the map with a 51% hit rate. A separate Train test exhausted the stock and continued. The longer run used private checkpoints to replenish spare lives after Fortress. It cleared Train at 44%, City at 40%, Seabed at 52% and Archipelago at 78%. The game awarded five C grades, played END3.PSS and rolled the staff credits. The run exercised switching, charged shots, aim lock and deaths. The extra lives were test inputs only. |
| Rank branches | A second run from the Archipelago boss changed only the four earlier grades from C to S. The same controller sequence gave the same 78% hit rate and C mission grade. This time the game advanced to mission six on the aircraft. Additional isolated results tests supplied mission numbers, grades and results at a post-boss checkpoint. A mission-five S total also opened mission six. After mission six, five A grades and a C led to END1.PSS and the Training unlock. Six S grades led to mission seven. |
| Sound and movies | Every test ran on mute. Music and firing produced distinct SPU2 output in Fortress. The opening, three endings and bonus movie were compared with independent MPEG-2 decodes and the disc's 48 kHz stereo PCM. At nine opening samples and five per other movie, picture and muted audio timing agreed within 35 ms on the test PC. The diagnostic selected each ending clip directly. The opening and endings run at 30 fps. The bonus runs at 30000/1001 fps, and gameplay runs at 60000/1001 fields per second. |
| Storage | A formatted 8,650,752-byte memory card recorded 1,254 page writes. A new process read the card from the game's Load menu. The uninterrupted and restored Fortress captures at field 2,760 had identical bytes. Windows F5 wrote a state, F8 restored it and F9 produced a local diagnostic report. |
| Launcher and updates | All launcher pages opened. Changing settings through the launcher affected the game process. WinSparkle fetched a private loopback appcast and signed EXE, ran the installer and upgraded a Portable copy from 0.1.0 to 0.1.1. The hashes of a real card, quick state and keys.ini matched before and after. The production feed and its signing key are separate from the test channel. |
| Display | Windows build 26300, Core i9-12900K, GeForce RTX 5080, D3D12 with DXC, desktop 3840×2160 at 120 Hz. All six internal scales ran. Windowed and fullscreen, 4:3 and 16:9, and the 120/180/240 interpolation settings were exercised. The 1× gameplay sample averaged 16.66 ms per game field. The display accepted HDR with 160-nit paper white and a 1,000-nit highlight setting. Physical 180/240 Hz displays were unavailable. |
| Controls | F1 paused and resumed gameplay and F2 changed the saved filter. F11 and Alt+Enter entered and left fullscreen. A remapped keyboard key and mouse wheel reached port one. All 65 SDL virtual-controller checks passed, including Select + Start, Guide and independent rumble. Two-player gameplay used separate input streams on both ports. Original, PlayStation, Xbox and Switch prompts were captured, and Automatic selected Original without a gamepad. Windows reported zero physical XInput controllers. |

Matched 4:3 and 16:9 samples from all seven missions show the wider camera view. The extra area can reveal scenery edges in the Seabed boss room and during a mission-seven effect. The campaign through credits used spare-life assistance. Missions six and seven were sampled through controlled rank tests. A full unassisted clear and full high-rank route remain unverified. Disc images, translated code, states, audio and captures stay outside the packages.
