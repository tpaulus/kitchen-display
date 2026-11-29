"""Minimal Home Assistant REST client."""

from datetime import datetime

import httpx


class HomeAssistant:
    def __init__(self, url: str, token: str, timeout: float = 15.0):
        self._client = httpx.AsyncClient(
            base_url=url,
            headers={"Authorization": f"Bearer {token}"},
            timeout=timeout,
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def _get(self, path: str, **params):
        response = await self._client.get(path, params=params or None)
        response.raise_for_status()
        return response.json()

    async def time_zone(self) -> str:
        return (await self._get("/api/config"))["time_zone"]

    async def state(self, entity_id: str) -> dict:
        return await self._get(f"/api/states/{entity_id}")

    async def events(self, calendar: str, start: datetime, end: datetime) -> list[dict]:
        return await self._get(
            f"/api/calendars/{calendar}", start=start.isoformat(), end=end.isoformat()
        )

    async def hourly_forecast(self, entity_id: str) -> list[dict]:
        response = await self._client.post(
            "/api/services/weather/get_forecasts?return_response",
            json={"entity_id": entity_id, "type": "hourly"},
        )
        response.raise_for_status()
        return response.json()["service_response"][entity_id].get("forecast", [])
