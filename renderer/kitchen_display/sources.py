"""Gather raw data from Home Assistant (or sample data) and build the view."""

import asyncio
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from .config import Config
from .ha import HomeAssistant
from .model import build_view

log = logging.getLogger(__name__)


async def _safe(coro, default):
    try:
        return await coro
    except Exception:
        log.exception("Home Assistant request failed")
        return default


async def live_view(config: Config, ha: HomeAssistant) -> dict:
    tz = ZoneInfo(config.time_zone or await ha.time_zone())
    now = datetime.now(tz)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    agenda_end = midnight + timedelta(days=4)

    weather, sun, forecast, *event_lists = await asyncio.gather(
        _safe(ha.state(config.weather_entity), None),
        _safe(ha.state(config.sun_entity), None),
        _safe(ha.hourly_forecast(config.weather_entity), []),
        *(
            _safe(ha.events(cal.entity, midnight, agenda_end), [])
            for cal in config.sources.calendars
        ),
        *(
            _safe(ha.events(cal, midnight - timedelta(days=365), agenda_end), [])
            for cal in config.sources.todos
        ),
    )
    count = len(config.sources.calendars)
    calendars = [
        (events, cal.icon)
        for events, cal in zip(event_lists[:count], config.sources.calendars)
    ]
    todo_events = [event for events in event_lists[count:] for event in events]
    return build_view(now, weather, sun, forecast, calendars, todo_events)


def sample_view(time_zone: str = "America/Los_Angeles") -> dict:
    """Deliberately long data to exercise wrapping and overflow."""
    tz = ZoneInfo(time_zone)
    now = datetime.now(tz).replace(second=0, microsecond=0)
    today = now.date()

    def day(n: int) -> str:
        return (today + timedelta(days=n)).isoformat()

    def at(n: int, hour: int, minute: int = 0) -> str:
        return datetime.combine(today + timedelta(days=n), datetime.min.time(), tz).replace(
            hour=hour, minute=minute
        ).isoformat()

    conditions = ["sunny", "partlycloudy", "cloudy", "rainy", "pouring",
                  "lightning-rainy", "snowy", "clear-night"]
    forecast = [
        {"datetime": (now + timedelta(hours=i + 1)).replace(minute=0).isoformat(),
         "condition": conditions[i], "temperature": 58.4 + i}
        for i in range(8)
    ]
    sun = {
        "state": "above_horizon",
        "attributes": {"next_rising": at(1, 6, 45), "next_setting": at(0, 19, 30)},
    }
    weather = {
        "state": "partlycloudy",
        "attributes": {"temperature": 61, "temperature_unit": "°F"},
    }
    food = [
        {"summary": "Tacos", "start": {"date": day(0)}, "end": {"date": day(1)}},
        {"summary": "Leftover lasagna with an absurdly long description that must wrap",
         "start": {"date": day(1)}, "end": {"date": day(2)}},
        {"summary": "Pizza night", "start": {"date": day(3)}, "end": {"date": day(4)}},
    ]
    shared = [
        {"summary": "Dentist appointment for both of us downtown on Market Street",
         "start": {"dateTime": at(0, 9, 30)}, "end": {"dateTime": at(0, 10, 45)}},
        {"summary": "Pick up dry cleaning", "start": {"dateTime": at(0, 12)},
         "end": {"dateTime": at(0, 12, 30)}},
        {"summary": "Dinner with the neighbours", "start": {"dateTime": at(0, 18)},
         "end": {"dateTime": at(0, 21)}},
        {"summary": "Book club", "start": {"dateTime": at(0, 21, 30)},
         "end": {"dateTime": at(0, 22, 30)}},
        {"summary": "Supercalifragilisticexpialidocious-unbreakable-word-test-case",
         "start": {"dateTime": at(1, 8)}, "end": {"dateTime": at(1, 9)}},
    ]
    todos = [
        {"summary": "Renew car registration before the late fee kicks in next week",
         "start": {"date": day(-12)}},
        {"summary": "Call the plumber", "start": {"date": day(-1)}},
        {"summary": "Return library books", "start": {"date": day(-3)}},
        {"summary": "Schedule HVAC maintenance", "start": {"date": day(-5)}},
        {"summary": "Clean gutters", "start": {"date": day(-30)}},
        {"summary": "Fix squeaky door", "start": {"date": day(-2)}},
        {"summary": "Order new water filter", "start": {"date": day(-7)}},
        {"summary": "Sort mail", "start": {"date": day(-4)}},
        {"summary": "Water plants", "start": {"date": day(0)}},
        {"summary": "Take out recycling and compost bins to the curb", "start": {"date": day(0)}},
        {"summary": "Pay electricity bill", "start": {"date": day(0)}},
        {"summary": "Buy birthday card", "start": {"date": day(0)}},
        {"summary": "Grocery run", "start": {"date": day(1)}},
        {"summary": "Vacuum the stairs and hallway", "start": {"date": day(2)}},
        {"summary": "Change bed sheets", "start": {"date": day(3)}},
    ]
    on_call = [
        {"summary": "On call", "start": {"date": day(0)}, "end": {"date": day(1)}},
    ]
    return build_view(
        now, weather, sun, forecast,
        [(food, "utensils"), (shared, "calendar-days"), (on_call, "pager")], todos,
    )
