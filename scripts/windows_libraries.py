"""Prepare the same pinned SDKs as the upstream shell build using native Windows tooling."""
import hashlib
from pathlib import Path
import shutil
import tempfile
import urllib.request
import zipfile


LIBRARIES = (
    ("wgpu-native", "https://github.com/gfx-rs/wgpu-native/releases/download/v29.0.1.1/wgpu-windows-x86_64-gnu-release.zip",
     "d471e3614733c1d4ddd61bfd19868356477d0d37bf531bf8c6cb64a7f579bd2a", "lib/libwgpu_native.a"),
    ("sdl2", "https://github.com/libsdl-org/SDL/releases/download/release-2.32.10/SDL2-devel-2.32.10-mingw.zip",
     "f15cff5fca62ec9381a016ef1d42a95c638cd72d2f226ba5781c76fe43dbd1ac", "lib/libSDL2.dll.a"),
    ("dxc", "https://github.com/microsoft/DirectXShaderCompiler/releases/download/v1.9.2609/dxc_2026_09_29.zip",
     "ad31b1fc8443175d204f77a611fdb3ef2ec42759bdc2f1167368de24a4a7e7f1", "dxcompiler.dll"),
)


def install(tree):
    dest = tree / "third_party"
    dest.mkdir(exist_ok=True)
    for name, url, expected, probe in LIBRARIES:
        target = dest / name
        if (target / probe).is_file():
            continue
        print(f"Preparing {name}", flush=True)
        with tempfile.TemporaryDirectory(dir=dest) as tmp:
            stage = Path(tmp)
            archive = tree / "downloads" / url.rsplit("/", 1)[1]
            if not archive.exists():
                archive = stage / "download.zip"
                with urllib.request.urlopen(url, timeout=90) as response, archive.open("wb") as out:
                    shutil.copyfileobj(response, out)
            with archive.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                    raise ValueError(f"The {name} archive failed its SHA-256 check. Re-download it and retry.")
            unpack = stage / "sdk"
            with zipfile.ZipFile(archive) as bundle:
                bundle.extractall(unpack)
            if name == "sdl2":
                unpack = unpack / "SDL2-2.32.10/x86_64-w64-mingw32"
            elif name == "dxc":
                parts = stage / "x64"
                parts.mkdir()
                for dll in ("dxcompiler.dll", "dxil.dll"):
                    source = next(p for p in unpack.rglob(dll) if "x64" in p.parts)
                    shutil.copyfile(source, parts / dll)
                for notice in unpack.glob("LICEN?E*.txt"):
                    shutil.copyfile(notice, parts / notice.name)
                unpack = parts
            if not (unpack / probe).is_file():
                raise ValueError(f"{name} archive is missing {probe}")
            # The setup worker serializes builds for this region. A failed extraction never replaces a valid library.
            if target.exists():
                target.rename(stage / "incomplete")
            unpack.rename(target)
