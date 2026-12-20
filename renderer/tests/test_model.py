from datetime import date
from zoneinfo import ZoneInfo

from kitchen_display.model import agenda, duration, forecast_icon, header_icon, hourly, todos

TZ = ZoneInfo("America/Los_Angeles")
TODAY = date(2026, 11, 29)


def test_duration():
    assert duration(30) == "30m"
    assert duration(60) == "1h"
    assert duration(75) == "1h 15m"


def test_todo_buckets_and_prefixes():
    events = [
        {"summary": "a", "start": {"date": "2026-11-28"}},
        {"summary": "b", "start": {"date": "2026-11-26"}},
        {"summary": "c", "start": {"date": "2026-11-29"}},
        {"summary": "d", "start": {"date": "2026-12-02"}},
        {"summary": "too far", "start": {"date": "2026-12-03"}},
    ]
    result = todos(events, TODAY, TZ)
    assert [(i.title, i.prefix) for i in result["overdue"]] == [("b", "3 days ago"), ("a", "1 day ago")]
    assert [i.title for i in result["today"]] == ["c"]
    assert [(i.title, i.prefix) for i in result["upcoming"]] == [("d", "Wed")]


def test_agenda_timed_prefix_food_first():
    food = [{"summary": "Tacos", "start": {"date": "2026-11-29"}, "end": {"date": "2026-11-30"}}]
    shared = [{
        "summary": None,
        "start": {"dateTime": "2026-11-30T09:30:00-08:00"},
        "end": {"dateTime": "2026-11-30T10:45:00-08:00"},
    }]
    days = agenda([(food, "utensils"), (shared, "calendar-days")], TODAY, TZ)
    assert [d.label for d in days] == ["Today", "Tomorrow", "Tue. Dec 1", "Wed. Dec 2"]
    assert days[0].items[0].icon == "utensils"
    assert (days[1].items[0].prefix, days[1].items[0].title) == ("09:30 (1h 15m)", "Untitled")


def test_agenda_multiday_events_appear_on_each_day():
    events = [
        {
            "summary": "Trip",
            "start": {"dateTime": "2026-11-29T06:00:00-08:00"},
            "end": {"dateTime": "2026-12-01T18:00:00-08:00"},
        },
        {
            "summary": "Conference",
            "start": {"date": "2026-11-30"},
            "end": {"date": "2026-12-02"},
        },
    ]

    days = agenda([(events, "calendar-days")], TODAY, TZ)

    assert [[(item.title, item.prefix) for item in day.items] for day in days] == [
        [("Trip", "starts 6am")],
        [("Trip", "all day"), ("Conference", "")],
        [("Trip", "ends 6pm"), ("Conference", "")],
        [],
    ]


def test_hourly_night_uses_sun_times():
    sun = {"attributes": {"next_rising": "2026-11-30T06:45:00-08:00",
                          "next_setting": "2026-11-29T16:50:00-08:00"}}
    forecast = [
        {"datetime": "2026-11-29T12:00:00-08:00", "condition": "cloudy", "temperature": 58.6},
        {"datetime": "2026-11-29T17:00:00-08:00", "condition": "cloudy", "temperature": 51.2},
    ]
    hours = hourly(forecast, sun, TZ)
    assert [(h.time, h.icon, h.temperature) for h in hours] == [
        ("12:00", "cloud", "59°"), ("17:00", "cloud-moon", "51°")]


def test_icon_rules_differ_for_clear():
    assert header_icon("clear", night=False) == "sun"
    assert forecast_icon("clear", night=False) == "moon"
    assert header_icon("partlycloudy", night=True) == "cloud-moon"
