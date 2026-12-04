"""Download fonts (Google Fonts) and icons (Font Awesome) into the assets dir.

Run at Docker build time and once for local development: `uv run kd-fetch-assets`.
"""

import io
import sys
import urllib.request
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

from .config import ASSETS_DIR

FONT_BASE = "https://raw.githubusercontent.com/google/fonts/main/ofl/inter"
FONTS = {
    "Inter.ttf": f"{FONT_BASE}/Inter%5Bopsz,wght%5D.ttf",
    "Inter-Italic.ttf": f"{FONT_BASE}/Inter-Italic%5Bopsz,wght%5D.ttf",
    "OFL.txt": f"{FONT_BASE}/OFL.txt",
}

# Font Awesome Free icons by Fonticons, Inc. are CC BY 4.0.
FA_URL = "https://use.fontawesome.com/releases/v7.3.1/fontawesome-free-7.3.1-web.zip"


def _download(url: str, dest: Path) -> None:
    if dest.exists():
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=30) as response:
        data = response.read()
    tmp = dest.with_suffix(dest.suffix + ".tmp")
    tmp.write_bytes(data)
    tmp.rename(dest)
    print(f"fetched {dest}")


def _fetch_icons(dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(FA_URL, headers={"User-Agent": "kitchen-display-assets"})
    with urllib.request.urlopen(request, timeout=30) as response:
        with ZipFile(io.BytesIO(response.read())) as archive:
            for entry in archive.infolist():
                path = PurePosixPath(entry.filename)
                if len(path.parts) == 2 and path.name == "LICENSE.txt":
                    target = dest / "LICENSE.txt"
                elif (
                    len(path.parts) == 4
                    and path.parts[1] == "svgs"
                    and path.parts[2] in ("solid", "regular", "brands")
                    and path.suffix == ".svg"
                ):
                    style = path.parts[2]
                    suffix = "" if style == "solid" else f"-{style}"
                    target = dest / f"{path.stem}{suffix}.svg"
                else:
                    continue
                target.write_bytes(archive.read(entry))
    print(f"fetched Font Awesome icons into {dest}")


def main() -> None:
    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else ASSETS_DIR
    for name, url in FONTS.items():
        _download(url, dest / "fonts" / name)
    _fetch_icons(dest / "icons")


if __name__ == "__main__":
    main()
