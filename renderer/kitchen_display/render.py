"""HTML templating and Playwright rasterization to a 16-level grayscale PNG."""

import io
import logging
from functools import cache
from pathlib import Path
from urllib.parse import urlparse

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup
from PIL import Image
from playwright.async_api import Browser, Playwright, Route, async_playwright

from .config import ASSETS_DIR

log = logging.getLogger(__name__)

WIDTH, HEIGHT = 1872, 1404
PACKAGE_DIR = Path(__file__).parent
STATIC_DIR = PACKAGE_DIR / "static"
# Fake origin served entirely from page.route, so Chromium never touches the network.
ORIGIN = "http://render.local"
ROOTS = {"/static/": STATIC_DIR, "/assets/": ASSETS_DIR}


@cache
def _icon_svg(name: str) -> str:
    path = ASSETS_DIR / "icons" / f"{name}.svg"
    if not path.exists():
        log.warning("missing icon %s (run kd-fetch-assets)", name)
        return ""
    return path.read_text()


def icon(name: str) -> Markup:
    return Markup(_icon_svg(name))


_env = Environment(
    loader=FileSystemLoader(PACKAGE_DIR / "templates"),
    autoescape=select_autoescape(["html", "j2"]),
)
_env.globals["icon"] = icon


def render_html(view: dict) -> str:
    return _env.get_template("display.html.j2").render(**view)


def resolve_static(url_path: str) -> Path | None:
    for prefix, root in ROOTS.items():
        if url_path.startswith(prefix):
            candidate = (root / url_path[len(prefix):]).resolve()
            if candidate.is_file() and candidate.is_relative_to(root.resolve()):
                return candidate
    return None


def quantize(png: bytes) -> bytes:
    """Map to the IT8951's 16 gray levels so the panel doesn't dither unpredictably."""
    image = Image.open(io.BytesIO(png)).convert("L")
    image = image.point(lambda v: round(v * 15 / 255) * 17)
    out = io.BytesIO()
    image.save(out, format="PNG", optimize=True)
    return out.getvalue()


class Renderer:
    def __init__(self) -> None:
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None

    async def start(self) -> None:
        if not (ASSETS_DIR / "fonts" / "Inter.ttf").exists():
            log.warning("fonts missing in %s; run kd-fetch-assets", ASSETS_DIR)
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            args=["--font-render-hinting=none"]
        )

    async def stop(self) -> None:
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    async def render(self, html: str) -> bytes:
        assert self._browser, "Renderer.start() not called"
        page = await self._browser.new_page(
            viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1
        )

        async def serve(route: Route) -> None:
            path = urlparse(route.request.url).path
            if path == "/":
                await route.fulfill(body=html, content_type="text/html; charset=utf-8")
            elif file := resolve_static(path):
                await route.fulfill(path=file)
            else:
                await route.fulfill(status=404)

        try:
            await page.route("**/*", lambda route: route.abort())
            await page.route(f"{ORIGIN}/**", serve)
            await page.goto(f"{ORIGIN}/")
            await page.wait_for_selector("body[data-ready]", state="attached", timeout=10_000)
            png = await page.screenshot(type="png")
        finally:
            await page.close()
        return quantize(png)
