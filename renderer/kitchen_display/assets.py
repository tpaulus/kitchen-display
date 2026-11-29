"""Download fonts (Google Fonts) and icons (Font Awesome) into the assets dir.

Run at Docker build time and once for local development: `uv run kd-fetch-assets`.
"""

import sys
import urllib.request
from pathlib import Path

from .config import ASSETS_DIR

FONT_BASE = "https://raw.githubusercontent.com/google/fonts/main/ofl/inter"
FONTS = {
    "Inter.ttf": f"{FONT_BASE}/Inter%5Bopsz,wght%5D.ttf",
    "Inter-Italic.ttf": f"{FONT_BASE}/Inter-Italic%5Bopsz,wght%5D.ttf",
    "OFL.txt": f"{FONT_BASE}/OFL.txt",
}

# Font Awesome Free 6.7.2 icons by Fonticons, Inc. are CC BY 4.0.
FA_BASE = "https://raw.githubusercontent.com/FortAwesome/Font-Awesome/6.7.2/svgs/solid"
FA_REGULAR_BASE = "https://raw.githubusercontent.com/FortAwesome/Font-Awesome/6.7.2/svgs/regular"
ICONS = [
    "sun", "cloud-sun", "moon", "cloud-moon", "cloud-moon-rain", "cloud-rain",
    "cloud-showers-heavy", "cloud-bolt", "snowflake", "cloud", "smog", "wind",
    "utensils", "calendar-days",
]
# Regular-style icons are saved as "<name>-regular.svg".
REGULAR_ICONS = ["square"]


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


def main() -> None:
    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else ASSETS_DIR
    for name, url in FONTS.items():
        _download(url, dest / "fonts" / name)
    for name in ICONS:
        _download(f"{FA_BASE}/{name}.svg", dest / "icons" / f"{name}.svg")
    for name in REGULAR_ICONS:
        _download(f"{FA_REGULAR_BASE}/{name}.svg", dest / "icons" / f"{name}-regular.svg")


if __name__ == "__main__":
    main()
