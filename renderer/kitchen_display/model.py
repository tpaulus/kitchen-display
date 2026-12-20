"""Turn raw Home Assistant data into the view model the template renders.

Ported from the ESPHome lambda and home-assistant-calendar-package.yaml.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo


@dataclass
class Item:
    title: str
    prefix: str = ""
    icon: str | None = None


@dataclass
class AgendaDay:
    label: str
    items: list[Item] = field(default_factory=list)


@dataclass
class Hour:
    time: str
    icon: str
    temperature: str


# --- weather -----------------------------------------------------------------

def header_condition(condition: str) -> str:
    text = condition.replace("-", " ").replace("_", " ")
    text = text.replace("partlycloudy", "partly cloudy")
    return text[:1].upper() + text[1:]


def header_icon(condition: str, night: bool) -> str:
    c = header_condition(condition).lower()
    rules = [
        (("partly cloudy",), "cloud-sun", "cloud-moon"),
        (("pour",), "cloud-showers-heavy", "cloud-moon-rain"),
        (("rain",), "cloud-rain", "cloud-moon-rain"),
        (("lightning", "thunder"), "cloud-bolt", "cloud-bolt"),
        (("snow", "sleet"), "snowflake", "snowflake"),
        (("fog",), "smog", "smog"),
        (("wind",), "wind", "wind"),
        (("cloud", "overcast"), "cloud", "cloud-moon"),
        (("night",), "moon", "moon"),
    ]
    for needles, day_icon, night_icon in rules:
        if any(n in c for n in needles):
            return night_icon if night else day_icon
    return "moon" if night else "sun"


def forecast_icon(condition: str, night: bool) -> str:
    c = condition.lower()
    if any(n in c for n in ("partlycloudy", "partly_cloudy", "partly cloudy")):
        return "cloud-moon" if night else "cloud-sun"
    if "pour" in c:
        return "cloud-moon-rain" if night else "cloud-showers-heavy"
    if "rain" in c:
        return "cloud-moon-rain" if night else "cloud-rain"
    if "lightning" in c or "thunder" in c:
        return "cloud-bolt"
    if "snow" in c or "sleet" in c:
        return "snowflake"
    if "fog" in c:
        return "smog"
    if "wind" in c:
        return "wind"
    if "cloud" in c or "overcast" in c:
        return "cloud-moon" if night else "cloud"
    if "clear" in c or "night" in c:
        return "moon"
    return "moon" if night else "sun"


def _local(value: str, tz: ZoneInfo) -> datetime:
    return datetime.fromisoformat(value).astimezone(tz)


def _format_number(value) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    return str(int(number)) if number.is_integer() else str(number)


def header_weather(weather_state: dict | None, night: bool) -> dict | None:
    if not weather_state or weather_state.get("state") in (None, "unknown", "unavailable"):
        return None
    attrs = weather_state.get("attributes", {})
    if attrs.get("temperature") is None:
        return None
    condition = weather_state["state"]
    return {
        "text": f"{_format_number(attrs['temperature'])}{attrs.get('temperature_unit', '')}"
        f"  |  {header_condition(condition)}",
        "icon": header_icon(condition, night),
    }


def hourly(forecast: list[dict], sun_state: dict | None, tz: ZoneInfo) -> list[Hour]:
    attrs = (sun_state or {}).get("attributes", {})
    rise = _local(attrs["next_rising"], tz).strftime("%H%M") if attrs.get("next_rising") else "0600"
    sset = _local(attrs["next_setting"], tz).strftime("%H%M") if attrs.get("next_setting") else "1800"
    hours = []
    for entry in forecast[:8]:
        when = _local(entry["datetime"], tz)
        hhmm = when.strftime("%H%M")
        night = hhmm < rise or hhmm >= sset
        temp = entry.get("temperature")
        hours.append(
            Hour(
                time=when.strftime("%H:%M"),
                icon=forecast_icon(entry.get("condition") or "sunny", night),
                temperature=f"{round(float(temp))}°" if temp is not None else "--",
            )
        )
    return hours


# --- calendars ---------------------------------------------------------------

def _event_bound(value) -> str:
    """HA returns {"dateTime": ...} or {"date": ...}; normalize to a string."""
    if isinstance(value, dict):
        return value.get("dateTime") or value.get("date") or ""
    return value or ""


def _event_times(event: dict, tz: ZoneInfo) -> tuple[str, datetime | None, datetime | None]:
    """Return (local start-day ISO, start, end); start/end are None for all-day events."""
    start = _event_bound(event.get("start"))
    if "T" not in start:
        return start[:10], None, None
    s = _local(start, tz)
    end = _event_bound(event.get("end"))
    e = _local(end, tz) if "T" in end else s
    return s.date().isoformat(), s, e


def duration(minutes: int) -> str:
    text = ""
    if minutes >= 60:
        text += f"{minutes // 60}h "
    if minutes % 60:
        text += f"{minutes % 60}m"
    return text.strip()


def _event_item(event: dict, tz: ZoneInfo, icon: str, day: date) -> Item:
    _, start, end = _event_times(event, tz)
    prefix = ""
    if start is not None:
        last = max(start.date(), (end - timedelta(microseconds=1)).date())
        if start.date() == day and last == day:
            minutes = int((end - start).total_seconds() // 60)
            dur = duration(minutes)
            prefix = start.strftime("%H:%M") + (f" ({dur})" if dur else "")
        elif start.date() == day:
            prefix = f"starts {start.strftime('%I%p').lstrip('0').lower()}"
        elif last == day:
            prefix = f"ends {end.strftime('%I%p').lstrip('0').lower()}"
        else:
            prefix = "all day"
    return Item(title=event.get("summary") or "Untitled", prefix=prefix, icon=icon)


def day_label(offset: int, day: date) -> str:
    if offset == 0:
        return "Today"
    if offset == 1:
        return "Tomorrow"
    return f"{day:%a}. {day:%b} {day.day}"


def agenda(calendars: list[tuple[list[dict], str]], today: date, tz: ZoneInfo) -> list[AgendaDay]:
    days = [AgendaDay(day_label(n, today + timedelta(days=n))) for n in range(4)]
    for events, icon in calendars:
        for event in events:
            start_day, start, end = _event_times(event, tz)
            if not start_day:
                continue
            first = date.fromisoformat(start_day)
            if start is None:
                end_day = _event_bound(event.get("end"))
                last = date.fromisoformat(end_day[:10]) - timedelta(days=1) if end_day else first
            else:
                last = max(first, (end - timedelta(microseconds=1)).date())
            for offset, day in enumerate(days):
                current = today + timedelta(days=offset)
                if first <= current <= last:
                    day.items.append(_event_item(event, tz, icon, current))
    return days


def todos(events: list[dict], today: date, tz: ZoneInfo) -> dict[str, list[Item]]:
    dated: list[tuple[date, str]] = []
    for event in events:
        day, _, _ = _event_times(event, tz)
        if not day:
            continue
        dated.append((date.fromisoformat(day), event.get("summary") or "Untitled"))
    dated.sort(key=lambda pair: pair[0])

    overdue, today_items, upcoming = [], [], []
    for due, title in dated:
        if due < today:
            ago = (today - due).days
            overdue.append(Item(title, f"{ago} day{'s' if ago != 1 else ''} ago"))
        elif due == today:
            today_items.append(Item(title))
        elif due <= today + timedelta(days=3):
            upcoming.append(Item(title, f"{due:%a}"))
    return {"overdue": overdue, "today": today_items, "upcoming": upcoming}


def build_view(
    now: datetime,
    weather_state: dict | None,
    sun_state: dict | None,
    forecast: list[dict],
    calendars: list[tuple[list[dict], str]],
    todo_events: list[dict],
) -> dict:
    tz = now.tzinfo
    today = now.date()
    night = (sun_state or {}).get("state") == "below_horizon"
    return {
        "date": f"{now:%A, %B %d}",
        "updated": f"{now:%H:%M}",
        "weather": header_weather(weather_state, night),
        "hours": hourly(forecast, sun_state, tz),
        "todos": todos(todo_events, today, tz),
        "agenda": agenda(calendars, today, tz),
    }
