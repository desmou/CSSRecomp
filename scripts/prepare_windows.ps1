# Setup worker of the Windows launcher: builds Contra Shattered Soldier (USA) on this PC from the player's own disc image.
# The launcher starts it with stdout and stderr in setup.log. It prints "progress <0-1> <step>" lines, which the launcher
# shows on its status line and RecompLauncher on its setup bar.
#
#   -Image <file>      the player's CUE with its companion BIN, raw BIN, or ISO
#   -Reuse <folder>    build from the disc image an earlier installation kept, instead of -Image
#   -BuildRoot <dir>   where installations live: <dir>\SLUS-20306 is made and filled
#   -Managed           started by RecompLauncher: a wrong file is also named in a "wrong-input game <reason>" line
#   -Built             the launcher found a finished build: return at once when the same image is given again
#
# Steps: check that the image is the USA disc, copy the translator's source into the installation, link the image into
# it, fetch the portable build tools (ps2-native-recomp's scripts\portable.ps1: pinned files from their publishers,
# each checked against its SHA-256), then run scripts\build_game.sh there.
param([string]$Image, [string]$Reuse, [Parameter(Mandatory = $true)][string]$BuildRoot, [switch]$Managed, [switch]$Built)
$ErrorActionPreference = 'Stop'
# A parent PowerShell 7 process may pass a module path without the Windows PowerShell modules.
$env:PSModulePath = "$PSHOME\Modules;$env:PSModulePath"
$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)

$Serial = 'SLUS-20306'
$BootName = 'SLUS_203.06'
$BootSize = 2612012
$BootSha256 = '5a4d5eff9a63f4de2d968ca8ac71010ca17ee3d4688649f1c991562ffced8e03'
$DiscSize = 654794752
$Game = 'contra'

function Say([string]$text) { [Console]::Out.WriteLine($text); [Console]::Out.Flush() }
function Step([double]$fraction, [string]$label) {
    Say ('progress {0} {1}' -f $fraction.ToString([Globalization.CultureInfo]::InvariantCulture), $label)
}

# The wrong file is the player's to fix: RecompLauncher reopens the row of the input named after "wrong-input".
class WrongDisc : Exception { WrongDisc([string]$message) : base($message) {} }

function Read-Bytes([IO.Stream]$stream, [long]$offset, [int]$count) {
    $buffer = New-Object byte[] $count
    $stream.Position = $offset
    $done = 0
    while ($done -lt $count) {
        $read = $stream.Read($buffer, $done, $count - $done)
        if ($read -le 0) { throw [WrongDisc]::new('The disc image ends early. Make a complete image of your disc.') }
        $done += $read
    }
    , $buffer
}

# Reads the top folder of an ISO 9660 image (2048-byte sectors) and checks SYSTEM.CNF and the game's program.
function Resolve-DiscSource([string]$path) {
    if ([IO.Path]::GetExtension($path) -ne '.cue') { return $path }
    $cue = [IO.File]::ReadAllText($path)
    $files = [regex]::Matches($cue, '(?im)^\s*FILE[ \t]+(?:"([^"\r\n]+)"|([^ \t\r\n]+))[ \t]+BINARY[ \t]*\r?$')
    $tracks = [regex]::Matches($cue, '(?im)^\s*TRACK[ \t]+[^\r\n]+')
    if ($tracks.Count -ne 1 -or $tracks[0].Value.Trim() -notmatch '^TRACK\s+01\s+MODE2/2352$' -or
        $files.Count -ne 1 -or $cue -notmatch '(?im)^\s*INDEX[ \t]+01[ \t]+00:00:00[ \t]*\r?$') {
        throw [WrongDisc]::new('Select the USA Contra CUE with one MODE2/2352 track starting at 00:00:00.')
    }
    $name = $files[0].Groups[1].Value + $files[0].Groups[2].Value
    if ($name -ne [IO.Path]::GetFileName($name) -or [IO.Path]::GetExtension($name) -ne '.bin') {
        throw [WrongDisc]::new('The CUE must name its companion BIN in the same folder.')
    }
    $bin = Join-Path ([IO.Path]::GetDirectoryName($path)) $name
    if (![IO.File]::Exists($bin)) { throw [WrongDisc]::new("Missing companion BIN: $name. Put it beside the CUE and retry.") }
    return $bin
}

function Read-DiscBytes([IO.Stream]$stream, [long]$sector, [int]$count, [bool]$raw) {
    if (!$raw) { return ,(Read-Bytes $stream ($sector * 2048) $count) }
    $sectors = [int][Math]::Ceiling($count / 2048.0)
    $bytes = Read-Bytes $stream ($sector * 2352) ($sectors * 2352)
    $result = New-Object byte[] $count
    for ($i = 0; $i -lt $sectors; $i++) {
        $at = $i * 2352
        if ($bytes[$at] -ne 0 -or $bytes[$at + 1] -ne 255 -or $bytes[$at + 15] -ne 2 -or ($bytes[$at + 18] -band 32)) {
            throw [WrongDisc]::new('The BIN has an invalid Mode 2 data sector. Use the complete USA disc dump.')
        }
        [Array]::Copy($bytes, $at + 24, $result, $i * 2048, [Math]::Min(2048, $count - $i * 2048))
    }
    return ,$result
}

function Test-Disc([string]$path) {
    if (![IO.File]::Exists($path)) { throw "The disc image is not there: $path" }
    $notIso = 'This file is not a PlayStation 2 disc image. Select the USA Contra CUE with its BIN, or an equivalent ISO.'
    $raw = [IO.Path]::GetExtension($path) -eq '.bin'
    $stream = [IO.File]::Open($path, 'Open', 'Read', 'ReadWrite')
    try {
        if ($stream.Length -lt 20 * 2048) { throw [WrongDisc]::new($notIso) }
        if ($raw -and $stream.Length % 2352 -ne 0) { throw [WrongDisc]::new('The BIN ends in a partial CD sector. Use a complete disc dump.') }
        $volume = Read-DiscBytes $stream 16 2048 $raw
        if ($volume[0] -ne 1 -or [Text.Encoding]::ASCII.GetString($volume, 1, 5) -ne 'CD001') { throw [WrongDisc]::new($notIso) }
        $rootSector = [BitConverter]::ToUInt32($volume, 158)
        $rootBytes = [BitConverter]::ToUInt32($volume, 166)
        if ($rootBytes -eq 0 -or $rootBytes -gt 1MB) { throw [WrongDisc]::new($notIso) }
        $folder = Read-DiscBytes $stream $rootSector ([int]$rootBytes) $raw
        $files = @{}
        $at = 0
        while ($at -lt $folder.Length) {
            $length = $folder[$at]
            if ($length -eq 0) { $at = ([int][Math]::Floor($at / 2048) + 1) * 2048; continue }   # records never cross a sector
            if ($at + 33 + $folder[$at + 32] -gt $folder.Length) { break }
            if (($folder[$at + 25] -band 2) -eq 0) {
                $name = [Text.Encoding]::ASCII.GetString($folder, $at + 33, $folder[$at + 32]).ToUpperInvariant()
                $files[($name -replace ';\d+$', '')] = @([BitConverter]::ToUInt32($folder, $at + 2), [BitConverter]::ToUInt32($folder, $at + 10))
            }
            $at += $length
        }
        if (!$files.ContainsKey('SYSTEM.CNF') -or $files['SYSTEM.CNF'][1] -gt 4096) {
            throw [WrongDisc]::new('This image has no SYSTEM.CNF, so it is not a PlayStation 2 game disc.')
        }
        $config = [Text.Encoding]::ASCII.GetString((Read-DiscBytes $stream $files['SYSTEM.CNF'][0] ([int]$files['SYSTEM.CNF'][1]) $raw))
        $boot = ''
        if ($config -match '(?im)^\s*BOOT2\s*=\s*cdrom0:\\+([^;\s]+)') { $boot = $Matches[1].ToUpperInvariant() }
        if ($boot -ne $BootName) {
            $found = if ($boot) { $boot } else { 'another disc' }
            throw [WrongDisc]::new("This disc is $found. Select your Contra Shattered Soldier (USA) disc, $Serial.")
        }
        $modified = "The game program on this disc differs from the USA retail disc ($Serial). Use an unmodified image made from your own disc."
        if (!$files.ContainsKey($BootName) -or $files[$BootName][1] -ne $BootSize) { throw [WrongDisc]::new($modified) }
        $program = Read-DiscBytes $stream $files[$BootName][0] $BootSize $raw
        $sha = [Security.Cryptography.SHA256]::Create()
        try { $digest = -join ($sha.ComputeHash($program) | ForEach-Object { $_.ToString('x2') }) } finally { $sha.Dispose() }
        if ($digest -ne $BootSha256) { throw [WrongDisc]::new($modified) }
        $size = if ($raw) { [long]($stream.Length / 2352) * 2048 } else { $stream.Length }
        if ([long][BitConverter]::ToUInt32($volume, 80) * 2048 -gt $size) {
            throw [WrongDisc]::new('The disc image ends before the end of its data volume. Use a complete disc dump.')
        }
        if ($size -ne $DiscSize) {
            Say "Note: this image is $($stream.Length) bytes; the known good copy of the disc is $DiscSize. The game program matches, so setup goes on."
        }
    } finally { $stream.Dispose() }
}

Add-Type -Namespace Contra -Name Native -MemberDefinition @'
[DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
public static extern bool CreateHardLink(string newFile, string existingFile, IntPtr security);
'@

# The game reads its data from the image while it runs, so the installation keeps one: a hard link (no extra space, and it
# stays when the player's own file is moved or deleted), or a copy when the image is on another drive.
function Set-DiscImage([string]$from, [string]$to) {
    if ([IO.Path]::GetFullPath($from) -eq [IO.Path]::GetFullPath($to)) { return }
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($to))
    $pending = "$to.part"
    if ([IO.File]::Exists($pending)) { [IO.File]::Delete($pending) }
    if (![Contra.Native]::CreateHardLink($pending, $from, [IntPtr]::Zero)) {
        $needed = ([IO.FileInfo]$from).Length
        $drive = [IO.DriveInfo]::new([IO.Path]::GetPathRoot([IO.Path]::GetFullPath($to)))
        if ($drive.AvailableFreeSpace -lt $needed + 3GB) {
            throw ("Not enough free space on {0} to keep a copy of the disc image: {1:N1} GB free, about {2:N1} GB needed. Free some space, or put the image on the same drive as the game folder." -f $drive.Name, ($drive.AvailableFreeSpace / 1GB), (($needed + 3GB) / 1GB))
        }
        Say 'Copying the disc image into the game folder (it is on another drive)'
        [IO.File]::Copy($from, $pending, $true)
    }
    if ([IO.File]::Exists($to)) { [IO.File]::Delete($to) }
    [IO.File]::Move($pending, $to)
}

function Copy-Tree([string]$from, [string]$to) {
    $from = [IO.Path]::GetFullPath($from).TrimEnd('\')
    foreach ($file in [IO.Directory]::EnumerateFiles($from, '*', 'AllDirectories')) {
        $target = Join-Path $to $file.Substring($from.Length + 1)
        [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target))
        [IO.File]::Copy($file, $target, $true)
    }
}

function Get-TextDigest([string[]]$files) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        $all = New-Object IO.MemoryStream
        foreach ($file in $files) { $bytes = [IO.File]::ReadAllBytes($file); $all.Write($bytes, 0, $bytes.Length) }
        return (-join ($sha.ComputeHash($all.ToArray()) | ForEach-Object { $_.ToString('x2') })).Substring(0, 16)
    } finally { $sha.Dispose() }
}

$result = 1
$locks = @()
try {
    if (![Environment]::Is64BitOperatingSystem -or $env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { throw 'The build needs an x64 Windows PC.' }
    if ([Environment]::OSVersion.Version.Major -lt 10) { throw 'The build needs Windows 10 or newer.' }
    if (!$Image -and !$Reuse) { throw 'Give the disc image (-Image) or an installation to build from (-Reuse).' }

    $source = Split-Path -Parent $PSScriptRoot
    $translator = Join-Path $source 'ps2-native-recomp'
    if (![IO.Directory]::Exists($translator)) { $translator = Join-Path $source 'src\ps2-native-recomp' }
    if (![IO.File]::Exists((Join-Path $translator 'scripts\port.sh'))) { throw 'The launcher files are incomplete. Run the launcher again to restore them.' }
    $root = [IO.Path]::GetFullPath($BuildRoot)
    $region = Join-Path $root $Serial
    $gameFolder = Join-Path $region "games\$Game"
    $disc = Join-Path $gameFolder 'disc.iso'
    $marker = Join-Path $region 'ready'
    $stampFile = Join-Path $region 'verified-input.txt'

    Step 0.02 "Checking the disc image ($Serial)"
    $stamp = ''
    if ($Image) {
        $Image = [IO.Path]::GetFullPath($Image)
        if (![IO.File]::Exists($Image)) { throw "The disc image is not there: $Image" }
        $Image = Resolve-DiscSource $Image
        $info = [IO.FileInfo]$Image
        $stamp = "$Image|$($info.Length)|$($info.LastWriteTimeUtc.Ticks)"
        $same = [IO.File]::Exists($stampFile) -and [IO.File]::ReadAllText($stampFile) -eq $stamp
        Test-Disc $Image
        if ($Built -and $same -and [IO.File]::Exists($marker)) { Step 1 'Already built'; exit 0 }
    } else {
        $kept = Join-Path ([IO.Path]::GetFullPath($Reuse)) "games\$Game\disc.iso"
        if (![IO.File]::Exists($kept)) { throw 'That installation no longer has its disc image. Select your disc image again.' }
        Test-Disc $kept
    }
    Say "Identified $Serial, program SHA-256 $BootSha256"

    [void][IO.Directory]::CreateDirectory($region)
    $locks += [IO.File]::Open((Join-Path $region 'build.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
    if ([IO.File]::Exists($marker)) { [IO.File]::Delete($marker) }
    $drive = [IO.DriveInfo]::new([IO.Path]::GetPathRoot($region))
    if ($drive.AvailableFreeSpace -lt 1GB) {
        throw ("Not enough free space on {0}: {1:N1} GB free, about 1 GB needed for the game's build." -f $drive.Name, ($drive.AvailableFreeSpace / 1GB))
    }

    Step 0.03 'Preparing the game folder'
    Copy-Tree $translator $region
    if ($Image) {
        if ([IO.Path]::GetExtension($Image) -ne '.bin') { Set-DiscImage $Image $disc }
    }
    else {
        $earlier = Join-Path ([IO.Path]::GetFullPath($Reuse)) "games\$Game"
        Set-DiscImage (Join-Path $earlier 'disc.iso') $disc
        # Vector programs recorded while the earlier build was played are compiled into this one.
        foreach ($unit in 'vu1', 'vu0') {
            $recorded = Join-Path $earlier $unit
            if ([IO.Directory]::Exists($recorded) -and [IO.Path]::GetFullPath($earlier) -ne [IO.Path]::GetFullPath($gameFolder)) {
                Copy-Tree $recorded (Join-Path $gameFolder $unit)
            }
        }
    }

    $cache = $env:CONTRA_TOOL_CACHE
    if (!$cache) { $cache = Join-Path $env:LOCALAPPDATA 'Contra Shattered Soldier Recomp\Tools' }
    $cache = [IO.Path]::GetFullPath($cache)
    $portable = Join-Path $cache 'portable'
    [void][IO.Directory]::CreateDirectory($cache)
    # Files saved by hand, for a PC without internet: the tool and library downloads under their own names.
    $downloads = Join-Path $region 'downloads'
    if ($env:CONTRA_TOOL_ARCHIVES) {
        [void][IO.Directory]::CreateDirectory($downloads)
        foreach ($file in [IO.Directory]::EnumerateFiles([IO.Path]::GetFullPath($env:CONTRA_TOOL_ARCHIVES))) {
            [IO.File]::Copy($file, (Join-Path $downloads ([IO.Path]::GetFileName($file))), $true)
        }
    }

    Step 0.04 'Fetching the Windows build tools (compiler, CMake, Ninja and Python)'
    $toolsLock = $null
    for ($i = 0; !$toolsLock; $i++) {
        try { $toolsLock = [IO.File]::Open((Join-Path $cache 'tools.lock'), 'OpenOrCreate', 'ReadWrite', 'None') }
        catch [IO.IOException] {
            if ($i -eq 0) { Say 'Another setup is fetching the build tools. Waiting for it.' }
            Start-Sleep -Seconds 2
        }
    }
    $locks += $toolsLock
    $shell = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    & $shell -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File (Join-Path $region 'scripts\portable.ps1') -Dir $portable -NativeBuild
    if ($LASTEXITCODE -ne 0) { throw 'The build tools could not be fetched or unpacked: the lines above say why. After a failed download, check the internet connection and run setup again; it continues where it stopped.' }

    # The graphics and window libraries are fetched once and kept beside the tools for later builds.
    $libraries = Join-Path $cache ('libraries-' + (Get-TextDigest @((Join-Path $PSScriptRoot 'windows_libraries.py'))))
    $thirdParty = Join-Path $region 'third_party'
    if ([IO.Directory]::Exists($libraries) -and ![IO.Directory]::Exists($thirdParty)) { Copy-Tree $libraries $thirdParty }
    $toolsLock.Dispose()

    # Only the portable tools and Windows itself are on the PATH from here on (env.ps1 also clears compiler and Python
    # variables of the player's own setup, so they cannot change the build).
    & { . (Join-Path $portable 'env.ps1') -Quiet -Keep 'PS2_JOBS' }
    $python = Join-Path $portable 'python\python.exe'
    if ($Image -and [IO.Path]::GetExtension($Image) -eq '.bin') {
        Step 0.1 'Reading the Mode 2 CD data track'
        [void][IO.Directory]::CreateDirectory($gameFolder)
        & $python -I (Join-Path $region 'scripts\disc.py') iso $Image $disc --raw-crc32 9ddcf476 --data-crc32 726e73f4
        if ($LASTEXITCODE -eq 2) { throw [WrongDisc]::new('The BIN did not match the USA data track. See the CRC or sector error above. Choose the matching CUE and BIN or an equivalent ISO.') }
        if ($LASTEXITCODE -ne 0) { throw 'Reading the CD track failed. Check the BIN and available disk space.' }
        Test-Disc $disc
    }
    & $python -I (Join-Path $PSScriptRoot 'build_game.py') $region
    if ($LASTEXITCODE -ne 0) { throw 'The build stopped. The lines above say where.' }

    foreach ($needed in "build\native-$Game\ps2run.exe", "build\native-$Game\SDL2.dll", "games\$Game\disc.iso") {
        if (![IO.File]::Exists((Join-Path $region $needed))) { throw "The build ended without $needed." }
    }
    if (![IO.Directory]::Exists($libraries) -and [IO.Directory]::Exists($thirdParty)) {
        $pending = "$libraries.$PID.tmp"
        try { Copy-Tree $thirdParty $pending; [IO.Directory]::Move($pending, $libraries) }
        catch { if ([IO.Directory]::Exists($pending)) { Remove-Item -LiteralPath $pending -Recurse -Force } }
    }
    if ([IO.Directory]::Exists($downloads)) { Remove-Item -LiteralPath $downloads -Recurse -Force }

    [IO.File]::WriteAllText("$marker.tmp", "$Serial`n")
    if ($stamp) { [IO.File]::WriteAllText($stampFile, $stamp) }
    [IO.File]::Move("$marker.tmp", $marker)
    Step 1 'Ready to play'
    $result = 0
} catch {
    $reason = $_.Exception.Message
    if ($_.Exception -is [WrongDisc] -or $_.Exception.InnerException -is [WrongDisc]) {
        if ($_.Exception.InnerException -is [WrongDisc]) { $reason = $_.Exception.InnerException.Message }
        if ($Managed) { Say "wrong-input game $reason" }
    }
    Say "Windows setup: $reason"
    $result = 1
} finally {
    foreach ($lock in $locks) { try { $lock.Dispose() } catch {} }
}
exit $result
