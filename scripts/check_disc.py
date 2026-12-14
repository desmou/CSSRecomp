#!/usr/bin/env python3
"""Checks that a disc image is Contra: Shattered Soldier (USA) with its retail game program, as scripts/prepare_windows.ps1
does (Resolve-DiscSource and Test-Disc).

    check_disc.py <image>             check a .cue (with its .bin beside it), a raw Mode 2 .bin or an .iso
    check_disc.py --resolve <image>   print the file that holds the disc's data: a .cue's .bin, otherwise the image itself

Exit code 0: the disc is right (a note about an unusual size may be printed). Exit code 3: the file is the wrong disc, and
the reason is printed on stderr. Exit code 1: the file could not be read at all.
"""
import hashlib
from pathlib import Path
import re
import struct
import sys

SERIAL = "SLUS-20306"
BOOT_NAME = "SLUS_203.06"
BOOT_SIZE = 2612012
BOOT_SHA256 = "5a4d5eff9a63f4de2d968ca8ac71010ca17ee3d4688649f1c991562ffced8e03"
DISC_SIZE = 654794752
SECTOR = 2048
RAW_SECTOR = 2352

NOT_ISO = "This file is not a PlayStation 2 disc image. Select the USA Contra CUE with its BIN, or an equivalent ISO."
MODIFIED = (f"The game program on this disc differs from the USA retail disc ({SERIAL}). "
            "Use an unmodified image made from your own disc.")


class WrongDisc(Exception):
    pass


def resolve(path):
    """A .cue's single Mode 2 data track (its .bin beside it); any other file as it is."""
    path = Path(path)
    if path.suffix.lower() != ".cue":
        return path
    cue = path.read_text(encoding="utf-8", errors="replace")
    files = re.findall(r'(?im)^\s*FILE[ \t]+(?:"([^"\r\n]+)"|([^ \t\r\n]+))[ \t]+BINARY[ \t]*\r?$', cue)
    tracks = re.findall(r"(?im)^\s*TRACK[ \t]+[^\r\n]+", cue)
    if (len(tracks) != 1 or not re.fullmatch(r"TRACK\s+01\s+MODE2/2352", tracks[0].strip(), re.IGNORECASE)
            or len(files) != 1 or not re.search(r"(?im)^\s*INDEX[ \t]+01[ \t]+00:00:00[ \t]*\r?$", cue)):
        raise WrongDisc("Select the USA Contra CUE with one MODE2/2352 track starting at 00:00:00.")
    name = files[0][0] or files[0][1]
    if name != Path(name).name or Path(name).suffix.lower() != ".bin":
        raise WrongDisc("The CUE must name its companion BIN in the same folder.")
    binary = path.parent / name
    if not binary.is_file():
        # Linux file names are case-sensitive; a CUE written on Windows may spell its BIN differently.
        matches = [p for p in path.parent.iterdir() if p.name.lower() == name.lower()]
        if len(matches) != 1:
            raise WrongDisc(f"Missing companion BIN: {name}. Put it beside the CUE and retry.")
        binary = matches[0]
    return binary


class Disc:
    def __init__(self, stream, raw):
        self.stream, self.raw = stream, raw

    def read(self, sector, count):
        """`count` bytes of the disc's data from `sector` on: 2048-byte sectors, or the user data of raw Mode 2 sectors."""
        if not self.raw:
            self.stream.seek(sector * SECTOR)
            data = self.stream.read(count)
            if len(data) != count:
                raise WrongDisc("The disc image ends early. Make a complete image of your disc.")
            return data
        sectors = -(-count // SECTOR)
        self.stream.seek(sector * RAW_SECTOR)
        data = self.stream.read(sectors * RAW_SECTOR)
        if len(data) != sectors * RAW_SECTOR:
            raise WrongDisc("The disc image ends early. Make a complete image of your disc.")
        out = bytearray()
        for i in range(sectors):
            at = i * RAW_SECTOR
            if data[at] != 0 or data[at + 1] != 255 or data[at + 15] != 2 or data[at + 18] & 32:
                raise WrongDisc("The BIN has an invalid Mode 2 data sector. Use the complete USA disc dump.")
            out += data[at + 24:at + 24 + SECTOR]
        return bytes(out[:count])


def root_files(disc):
    """The files in the top folder of an ISO 9660 image: name -> (sector, size), and the volume descriptor."""
    volume = disc.read(16, SECTOR)
    if volume[0] != 1 or volume[1:6] != b"CD001":
        raise WrongDisc(NOT_ISO)
    root_sector, = struct.unpack_from("<I", volume, 158)
    root_bytes, = struct.unpack_from("<I", volume, 166)
    if root_bytes == 0 or root_bytes > 1 << 20:
        raise WrongDisc(NOT_ISO)
    folder = disc.read(root_sector, root_bytes)
    files = {}
    at = 0
    while at < len(folder):
        length = folder[at]
        if length == 0:  # records never cross a sector
            at = (at // SECTOR + 1) * SECTOR
            continue
        if at + 33 + folder[at + 32] > len(folder):
            break
        if not folder[at + 25] & 2:
            name = folder[at + 33:at + 33 + folder[at + 32]].decode("ascii", "replace").upper().split(";")[0]
            files[name] = struct.unpack_from("<I", folder, at + 2)[0], struct.unpack_from("<I", folder, at + 10)[0]
        at += length
    return files, volume


def check(path):
    """Raises WrongDisc with the player's reason; returns a note, or an empty string, when the disc is right."""
    path = resolve(path)
    raw = path.suffix.lower() == ".bin"
    with open(path, "rb") as stream:
        stream.seek(0, 2)
        length = stream.tell()
        if length < 20 * SECTOR:
            raise WrongDisc(NOT_ISO)
        if raw and length % RAW_SECTOR:
            raise WrongDisc("The BIN ends in a partial CD sector. Use a complete disc dump.")
        disc = Disc(stream, raw)
        files, volume = root_files(disc)
        if "SYSTEM.CNF" not in files or files["SYSTEM.CNF"][1] > 4096:
            raise WrongDisc("This image has no SYSTEM.CNF, so it is not a PlayStation 2 game disc.")
        config = disc.read(*files["SYSTEM.CNF"]).decode("ascii", "replace")
        match = re.search(r"^\s*BOOT2\s*=\s*cdrom0:\\+([^;\s]+)", config, re.IGNORECASE | re.MULTILINE)
        boot = match[1].upper() if match else ""
        if boot != BOOT_NAME:
            raise WrongDisc(f"This disc is {boot or 'another disc'}. Select your Contra Shattered Soldier (USA) disc, {SERIAL}.")
        if BOOT_NAME not in files or files[BOOT_NAME][1] != BOOT_SIZE:
            raise WrongDisc(MODIFIED)
        if hashlib.sha256(disc.read(files[BOOT_NAME][0], BOOT_SIZE)).hexdigest() != BOOT_SHA256:
            raise WrongDisc(MODIFIED)
    size = length // RAW_SECTOR * SECTOR if raw else length
    if struct.unpack_from("<I", volume, 80)[0] * SECTOR > size:
        raise WrongDisc("The disc image ends before the end of its data volume. Use a complete disc dump.")
    if size != DISC_SIZE:
        return (f"Note: this image is {length} bytes; the known good copy of the disc is {DISC_SIZE}. "
                "The game program matches, so setup goes on.")
    return ""


def main(argv):
    try:
        if len(argv) == 3 and argv[1] == "--resolve":
            print(resolve(argv[2]))
            return 0
        if len(argv) != 2:
            print(__doc__.strip(), file=sys.stderr)
            return 2
        note = check(argv[1])
    except WrongDisc as exc:
        print(exc, file=sys.stderr)
        return 3
    except OSError as exc:
        print(f"The disc image cannot be read: {exc.strerror or exc}", file=sys.stderr)
        return 1
    if note:
        print(note)
    print(f"Identified {SERIAL}, program SHA-256 {BOOT_SHA256}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
