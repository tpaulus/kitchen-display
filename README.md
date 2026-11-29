# kitchen-display

A kitchen dashboard for a Seeed reTerminal E1003 (1872×1404, 16-level grayscale e-ink). A small Python service on the cluster renders the whole screen as a PNG, and the ESP32 downloads it and draws it as-is. The device only draws the battery icon itself.

The layout used to be drawn in ESPHome, which has no way to wrap or shrink text that doesn't fit. Rendering in a headless browser lets CSS handle wrapping and clipping. A little JavaScript (`fit.js`) hides list items that still don't fit and adds a "+N more" line, and it gives up upcoming to-dos before cutting today's.

## Layout

| Path | What it is |
| --- | --- |
| `renderer/` | FastAPI + Jinja2 + Playwright service that pulls data from Home Assistant and renders the PNG |
| `k8s/` | Kustomize manifests for the K3s cluster |
| `esp-home/` | ESPHome config for the reTerminal |
| `.github/workflows/renderer.yaml` | Runs the tests, then builds and pushes the image to GHCR |
| `renovate.json` | Keeps the image digest in `k8s/deployment.yaml` current |

## Renderer

Endpoints:

- `/` returns the HTML page, which is handy for tweaking the layout in a desktop browser.
- `/display.png` returns the quantized screenshot the display fetches. It's cached for `KD_CACHE_SECONDS` (60 by default).
- `/healthz` is the liveness probe.

The service reads the weather, sun, and calendar entities straight from the Home Assistant REST API. Entity IDs and other settings are environment variables; `renderer/.env.example` lists them with their defaults.

### Running locally

```sh
cd renderer
cp .env.example .env               # set HA_URL and HA_TOKEN, or KD_SAMPLE=1
uv sync
uv run playwright install chromium
uv run kd-fetch-assets             # downloads the Google Fonts and Font Awesome glyphs
uv run --env-file .env uvicorn kitchen_display.app:app --reload
```

To render a single frame without the server:

```sh
uv run --env-file .env kd-snapshot /tmp/display.png
```

Tests: `uv run pytest -q`.

Fonts and icons are downloaded into `renderer/assets/` at build time and are not committed. The `playwright` version in `pyproject.toml` must match the Playwright base image tag in the `Dockerfile`.

## Deploying

Pushing to `main` builds `ghcr.io/tpaulus/kitchen-display-renderer` for amd64 and arm64. Renovate then opens a PR that bumps the `@sha256` digest in `k8s/deployment.yaml` and merges it automatically.

The first time:

1. Create the Home Assistant secret. `k8s/secret.example.yaml` has the command; it needs a long-lived access token.
2. `kubectl apply -k k8s`
3. Point `kitchen-display.home.arpa` at the ingress. It is plain HTTP so the ESP32 doesn't have to do TLS.

## Display

`esp-home/kitchen-display.yaml` wakes the device, downloads `/display.png` with `online_image`, does a full GC16 refresh, and goes back to deep sleep. It sleeps through the night between 22:00 and 05:00. Change the `renderer_url` substitution if the hostname differs.

The `it8951` display component needs ESPHome 2026.7 or later.
