import io
from zipfile import ZipFile

import pytest

from kitchen_display import assets


def test_fetch_all_icon_styles_without_configuration(tmp_path, monkeypatch):
    data = io.BytesIO()
    with ZipFile(data, "w") as archive:
        archive.writestr("fontawesome/LICENSE.txt", "license")
        archive.writestr("fontawesome/svgs/solid/square.svg", "<svg>solid</svg>")
        archive.writestr("fontawesome/svgs/solid/bell.svg", "<svg>bell</svg>")
        archive.writestr("fontawesome/svgs/regular/square.svg", "<svg>regular</svg>")
        archive.writestr("fontawesome/svgs/brands/github.svg", "<svg>brand</svg>")
        archive.writestr("fontawesome/css/all.css", "ignored")
        archive.writestr("fontawesome/svgs/solid/../../outside.svg", "ignored")
    monkeypatch.setenv("KD_SOURCES_FILE", str(tmp_path / "missing.yaml"))
    monkeypatch.setattr("sys.argv", ["kd-fetch-assets", str(tmp_path)])
    monkeypatch.setattr(assets, "_download", lambda url, dest: None)
    monkeypatch.setattr(
        assets.urllib.request, "urlopen", lambda url, timeout: io.BytesIO(data.getvalue())
    )

    assets.main()

    icons = tmp_path / "icons"
    assert {path.name: path.read_text() for path in icons.iterdir()} == {
        "LICENSE.txt": "license",
        "square.svg": "<svg>solid</svg>",
        "bell.svg": "<svg>bell</svg>",
        "square-regular.svg": "<svg>regular</svg>",
        "github-brands.svg": "<svg>brand</svg>",
    }


def test_icon_download_failure_is_reported(tmp_path, monkeypatch):
    def fail(url, timeout):
        raise OSError("download failed")

    monkeypatch.setattr(assets.urllib.request, "urlopen", fail)
    with pytest.raises(OSError, match="download failed"):
        assets._fetch_icons(tmp_path / "icons")
