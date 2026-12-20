"""Check scheduling across a UTC year boundary without relying on wall time."""

from datetime import datetime

import pytest

from dracarys.gateway import handlers


class FixedClock(datetime):
    @classmethod
    def utcnow(cls):
        return cls(2026, 12, 31, 11, 30)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("tomorrow at 10am", datetime(2027, 1, 1, 10)),
        ("tomorrow at 2pm", datetime(2027, 1, 1, 14)),
        ("tomorrow 10:00", datetime(2027, 1, 1, 10)),
        ("tomorrow at 12am", datetime(2027, 1, 1)),
        ("tomorrow at 12pm", datetime(2027, 1, 1, 12)),
        ("in 3 hours", datetime(2026, 12, 31, 14, 30)),
        ("in 1 hour", datetime(2026, 12, 31, 12, 30)),
        ("at 10am", datetime(2027, 1, 1, 10)),
        ("at 14:00", datetime(2026, 12, 31, 14)),
        ("at 11:30", datetime(2027, 1, 1, 11, 30)),
        ("at 12am", datetime(2027, 1, 1)),
        ("at 12pm", datetime(2026, 12, 31, 12)),
        ("Schedule for 2:45 PM", datetime(2026, 12, 31, 14, 45)),
        ("next week", datetime(2027, 1, 7, 10)),
        ("sometime soon", None),
        ("", None),
    ],
)
def test_parse_schedule_time(monkeypatch, text, expected):
    monkeypatch.setattr(handlers, "datetime", FixedClock)
    assert handlers._parse_schedule_time(text) == expected
