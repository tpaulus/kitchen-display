import asyncio
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock
from zoneinfo import ZoneInfo

import pytest
import yaml
from pydantic import ValidationError

from kitchen_display.config import Config, load_sources
from kitchen_display.sources import live_view


def test_yaml_sources_reach_agenda_and_todos(tmp_path, monkeypatch):
    path = tmp_path / "sources.yaml"
    path.write_text(
        "calendars:\n"
        "  - entity: calendar.custom_on_call\n"
        "    icon: pager\n"
        "  - entity: calendar.other\n"
        "    icon: calendar-days\n"
        "todos:\n"
        "  - calendar.tasks\n"
    )
    monkeypatch.setenv("KD_SOURCES_FILE", str(path))
    config = Config(time_zone="America/Los_Angeles")
    today = datetime.now(ZoneInfo(config.time_zone)).date()
    ha = AsyncMock()
    ha.state.return_value = None
    ha.hourly_forecast.return_value = []
    ha.events.side_effect = [
        [{"summary": "On call", "start": {"date": today.isoformat()}}],
        [{"summary": "Meeting", "start": {"date": today.isoformat()}}],
        [{"summary": "Task", "start": {"date": (today - timedelta(days=2)).isoformat()}}],
    ]

    view = asyncio.run(live_view(config, ha))

    assert [(i.title, i.icon) for i in view["agenda"][0].items] == [
        ("On call", "pager"), ("Meeting", "calendar-days"),
    ]
    assert [(i.title, i.prefix) for i in view["todos"]["overdue"]] == [
        ("Task", "2 days ago"),
    ]
    calls = ha.events.call_args_list
    assert [call.args[0] for call in calls] == [
        "calendar.custom_on_call", "calendar.other", "calendar.tasks",
    ]
    assert calls[0].args[1].date() == today
    assert calls[0].args[2].date() == today + timedelta(days=4)
    assert calls[2].args[1].date() == today - timedelta(days=365)


def test_empty_source_lists(tmp_path, monkeypatch):
    path = tmp_path / "sources.yaml"
    path.write_text("calendars: []\ntodos: []\n")
    monkeypatch.setenv("KD_SOURCES_FILE", str(path))
    ha = AsyncMock()
    ha.state.return_value = None
    ha.hourly_forecast.return_value = []

    view = asyncio.run(live_view(Config(time_zone="UTC"), ha))

    ha.events.assert_not_called()
    assert all(not day.items for day in view["agenda"])
    assert view["todos"] == {"overdue": [], "today": [], "upcoming": []}


@pytest.mark.parametrize("text", [
    "",
    "calendars: []\ntodo: []",
    "calendars: [{entity: sensor.wrong, icon: pager}]\ntodos: []",
    "calendars: [{entity: calendar.valid, icon: ../pager}]\ntodos: []",
    "calendars: [{entity: calendar.valid}]\ntodos: []",
    "calendars: []\ntodos: [todo.wrong]",
    "calendars: [",
])
def test_invalid_sources_fail(tmp_path, monkeypatch, text):
    path = tmp_path / "sources.yaml"
    path.write_text(text)
    monkeypatch.setenv("KD_SOURCES_FILE", str(path))
    with pytest.raises((ValidationError, yaml.YAMLError)):
        load_sources()


def test_missing_sources_fail(tmp_path, monkeypatch):
    monkeypatch.setenv("KD_SOURCES_FILE", str(tmp_path / "missing.yaml"))
    with pytest.raises(FileNotFoundError):
        load_sources()


def test_configmap_is_mounted_and_valid(tmp_path, monkeypatch):
    root = Path(__file__).resolve().parents[2]
    manifest = yaml.safe_load((root / "k8s/configmap.yaml").read_text())
    deployment = yaml.safe_load((root / "k8s/deployment.yaml").read_text())
    path = tmp_path / "sources.yaml"
    path.write_text(manifest["data"]["sources.yaml"])
    monkeypatch.setenv("KD_SOURCES_FILE", str(path))

    sources = load_sources()
    assert any(
        cal.entity == "calendar.tom_s_on_call_schedule" and cal.icon == "pager"
        for cal in sources.calendars
    )
    pod = deployment["spec"]["template"]["spec"]
    container = pod["containers"][0]
    config_path = next(env["value"] for env in container["env"] if env["name"] == "KD_SOURCES_FILE")
    mount = next(
        mount for mount in container["volumeMounts"]
        if Path(config_path).parent == Path(mount["mountPath"])
    )
    volume = next(volume for volume in pod["volumes"] if volume["name"] == mount["name"])
    assert mount["readOnly"] is True
    assert volume["configMap"]["name"] == manifest["metadata"]["name"]
