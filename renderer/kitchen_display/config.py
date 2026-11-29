import os
from dataclasses import dataclass, field
from pathlib import Path

ASSETS_DIR = Path(os.environ.get("KD_ASSETS_DIR", Path(__file__).resolve().parents[1] / "assets"))


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def _list(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


@dataclass(frozen=True)
class Config:
    ha_url: str = field(default_factory=lambda: _env("HA_URL").rstrip("/"))
    ha_token: str = field(default_factory=lambda: _env("HA_TOKEN"))
    sample: bool = field(default_factory=lambda: _env("KD_SAMPLE") not in ("", "0", "false"))
    # Empty means use Home Assistant's configured time zone.
    time_zone: str = field(default_factory=lambda: _env("KD_TIME_ZONE"))
    cache_seconds: int = field(default_factory=lambda: int(_env("KD_CACHE_SECONDS", "60")))
    weather_entity: str = field(default_factory=lambda: _env("KD_WEATHER_ENTITY", "weather.pirateweather"))
    sun_entity: str = field(default_factory=lambda: _env("KD_SUN_ENTITY", "sun.sun"))
    food_calendar: str = field(default_factory=lambda: _env("KD_FOOD_CALENDAR", "calendar.what_s_to_eat"))
    shared_calendar: str = field(default_factory=lambda: _env("KD_SHARED_CALENDAR", "calendar.moose_n_deer"))
    todo_calendars: list[str] = field(
        default_factory=lambda: _list(_env("KD_TODO_CALENDARS", "calendar.home,calendar.team_inbox"))
    )
