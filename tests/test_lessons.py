"""Tests for the pure lesson-timing helpers. Run: python -m pytest tests"""
import importlib.util
import pathlib
from datetime import datetime, timedelta, timezone

_PATH = pathlib.Path(__file__).parents[1] / "custom_components" / "duroosy" / "lessons.py"
_spec = importlib.util.spec_from_file_location("duroosy_lessons", _PATH)
lessons = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lessons)

BUF = 10
START = datetime(2026, 12, 15, 12, 40, tzinfo=timezone.utc)


def lesson(title="Quran", start=START, duration=40):
    return {
        "lesson_title": title,
        "start_time": start.isoformat().replace("+00:00", "Z"),
        "duration_minutes": duration,
        "student_names": ["Ahmad"],
    }


def at(minutes):
    return START + timedelta(minutes=minutes)


def test_in_progress_window_runs_from_start_to_end_plus_buffer():
    l = lesson()
    assert not lessons.is_in_progress(l, at(-1), BUF)
    assert lessons.is_in_progress(l, at(0), BUF)
    assert lessons.is_in_progress(l, at(49), BUF)
    assert not lessons.is_in_progress(l, at(50), BUF)


def test_started_lesson_missing_from_api_is_kept_until_end_plus_buffer():
    l = lesson()
    known = lessons.merge_lessons([], [l], at(-30), BUF)
    assert known == [l]
    # The API drops the lesson once it has started.
    assert lessons.merge_lessons(known, [], at(4), BUF) == [l]
    assert lessons.merge_lessons(known, [], at(49), BUF) == [l]
    assert lessons.merge_lessons(known, [], at(50), BUF) == []


def test_future_lesson_missing_from_api_is_dropped_as_cancelled():
    l = lesson()
    assert lessons.merge_lessons([l], [], at(-5), BUF) == []


def test_fetched_lessons_replace_remembered_ones_and_are_sorted():
    early = lesson("A", START)
    later = lesson("B", START + timedelta(hours=2))
    merged = lessons.merge_lessons([early], [later], at(5), BUF)
    assert [m["lesson_title"] for m in merged] == ["A", "B"]


def test_upcoming_skips_in_progress_lessons():
    current = lesson("A", START)
    nxt = lesson("B", START + timedelta(hours=1))
    assert lessons.upcoming_lessons([current, nxt], at(5)) == [nxt]


def test_describe_lesson_adds_end_time_and_in_progress():
    item = lessons.describe_lesson(lesson(), at(10), BUF)
    assert item["end_time"] == "2026-12-15T13:20:00+00:00"
    assert item["in_progress"] is True
    assert item["minutes_until_start"] == 0
    assert lessons.describe_lesson(lesson(), at(-15), BUF)["minutes_until_start"] == 15


def test_next_boundary_is_next_start_or_end_plus_buffer():
    l = lesson()
    assert lessons.next_boundary([l], at(-10), BUF) == at(0)
    assert lessons.next_boundary([l], at(0), BUF) == at(50)
    assert lessons.next_boundary([l], at(50), BUF) is None


def test_missing_duration_defaults_to_an_hour():
    l = lesson(duration=None)
    assert lessons.lesson_end(l) == at(60)
