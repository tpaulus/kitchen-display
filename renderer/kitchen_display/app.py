import asyncio
import logging
import sys
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles

from .config import ASSETS_DIR, Config
from .ha import HomeAssistant
from .render import STATIC_DIR, Renderer, render_html
from .sources import live_view, sample_view

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

config = Config()
renderer = Renderer()
ha: HomeAssistant | None = None
_lock = asyncio.Lock()
_cache: tuple[float, bytes] | None = None


async def current_view() -> dict:
    if config.sample:
        return sample_view(config.time_zone or "America/Los_Angeles")
    if ha is None:
        raise HTTPException(503, "HA_URL/HA_TOKEN not configured (or set KD_SAMPLE=1)")
    return await live_view(config, ha)


@asynccontextmanager
async def lifespan(_: FastAPI):
    global ha
    if not config.sample and config.ha_url and config.ha_token:
        ha = HomeAssistant(config.ha_url, config.ha_token)
    await renderer.start()
    yield
    await renderer.stop()
    if ha:
        await ha.close()


app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.mount("/assets", StaticFiles(directory=ASSETS_DIR, check_dir=False), name="assets")


@app.get("/", response_class=HTMLResponse)
async def preview() -> str:
    return render_html(await current_view())


@app.get("/display.png")
async def display_png() -> Response:
    global _cache
    async with _lock:
        if _cache is None or time.monotonic() - _cache[0] > config.cache_seconds:
            png = await renderer.render(render_html(await current_view()))
            _cache = (time.monotonic(), png)
        return Response(_cache[1], media_type="image/png", headers={"Cache-Control": "no-store"})


@app.get("/healthz")
async def healthz() -> dict:
    return {"ok": True}


def snapshot() -> None:
    """CLI: render once to a file. `uv run --env-file .env kd-snapshot out.png`"""
    out = sys.argv[1] if len(sys.argv) > 1 else "display.png"

    async def run() -> None:
        global ha
        if not config.sample:
            ha = HomeAssistant(config.ha_url, config.ha_token)
        await renderer.start()
        try:
            html = render_html(await current_view())
            with open(out, "wb") as f:
                f.write(await renderer.render(html))
        finally:
            await renderer.stop()
            if ha:
                await ha.close()

    asyncio.run(run())
    print(f"wrote {out}")
