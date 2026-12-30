"""Schedules when the clocks change, in a timezone that does it."""

import time
from datetime import datetime

import pytest

from webui import scheduler


@pytest.fixture
def zurich(monkeypatch):
    monkeypatch.setenv("TZ", "Europe/Zurich")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def _at(monkeypatch, epoch):
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime.fromtimestamp(epoch, tz)

    monkeypatch.setattr(scheduler, "datetime", Clock)
    monkeypatch.setattr(scheduler.time, "time", lambda: epoch)


@pytest.mark.parametrize("now, cron, hours", [
    ("2026-03-29T00:00:00+0100", "0 0 * * *", 23),  # spring: that day has 23 hours
    ("2026-06-10T00:00:00+0200", "0 0 * * *", 24),
    ("2026-03-29T01:55:00+0100", "*/5 * * * *", 5 / 60),
    ("2026-10-25T02:55:00+0200", "*/5 * * * *", 5 / 60),  # autumn: no hour without polls
    ("2026-10-25T02:00:00+0100", "*/5 * * * *", 5 / 60),  # the second 02:00
])
def test_the_wait_is_real_time(zurich, monkeypatch, now, cron, hours):
    epoch = datetime.strptime(now, "%Y-%m-%dT%H:%M:%S%z").timestamp()
    _at(monkeypatch, epoch)
    wake_at = scheduler._next_run(cron, datetime.fromtimestamp(epoch))
    assert scheduler._wait_s(wake_at) == pytest.approx(hours * 3600)


async def test_waking_up_an_hour_early_in_autumn_waits_again(zurich, monkeypatch):
    clock = {"epoch": datetime.strptime("2026-10-25T00:00:00+0200", "%Y-%m-%dT%H:%M:%S%z").timestamp()}

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime.fromtimestamp(clock["epoch"], tz)

    async def sleep(seconds):
        clock["epoch"] += seconds

    monkeypatch.setattr(scheduler, "datetime", Clock)
    monkeypatch.setattr(scheduler.time, "time", lambda: clock["epoch"])
    monkeypatch.setattr(scheduler.time, "monotonic", lambda: clock["epoch"])
    monkeypatch.setattr(scheduler.asyncio, "sleep", sleep)
    await scheduler._wait_until(datetime(2026, 10, 26, 0, 0))
    assert datetime.fromtimestamp(clock["epoch"]) == datetime(2026, 10, 26, 0, 0)
