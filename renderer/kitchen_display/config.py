import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated

import yaml
from pydantic import BaseModel, ConfigDict, StringConstraints

ASSETS_DIR = Path(os.environ.get("KD_ASSETS_DIR", Path(__file__).resolve().parents[1] / "assets"))


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


CalendarEntity = Annotated[str, StringConstraints(pattern=r"^calendar\.[a-z0-9_]+$")]
IconName = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")]


class CalendarSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entity: CalendarEntity
    icon: IconName


class Sources(BaseModel):
    model_config = ConfigDict(extra="forbid")

    calendars: list[CalendarSpec]
    todos: list[CalendarEntity]


def load_sources() -> Sources:
    path = Path(_env("KD_SOURCES_FILE", "sources.yaml"))
    with path.open() as stream:
        return Sources.model_validate(yaml.safe_load(stream))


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
    sources: Sources = field(default_factory=load_sources)
