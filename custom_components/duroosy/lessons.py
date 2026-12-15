"""Pure lesson-timing helpers: no Home Assistant imports, so they are easy to test.

The Duroosy API only returns lessons that have not started yet, so a lesson drops out of
its response the moment it begins. The coordinator keeps every lesson it has seen until
it has ended plus ``buffer_minutes``; these helpers do the timing for that.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

DEFAULT_DURATION_MINUTES = 60


def parse_time(value: str | None) -> datetime | None:
    """Parse an ISO timestamp (``Z`` or offset) into an aware UTC datetime."""
    if not value or not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def lesson_start(lesson: dict) -> datetime | None:
    return parse_time(lesson.get("start_time"))


def lesson_end(lesson: dict) -> datetime | None:
    start = lesson_start(lesson)
    if start is None:
        return None
    try:
        duration = int(lesson.get("duration_minutes") or DEFAULT_DURATION_MINUTES)
    except (TypeError, ValueError):
        duration = DEFAULT_DURATION_MINUTES
    return start + timedelta(minutes=duration)


def lesson_hold_until(lesson: dict, buffer_minutes: int) -> datetime | None:
    """When the lesson stops counting as in progress: its end plus the buffer."""
    end = lesson_end(lesson)
    return end + timedelta(minutes=buffer_minutes) if end else None


def is_in_progress(lesson: dict, now: datetime, buffer_minutes: int) -> bool:
    start = lesson_start(lesson)
    hold = lesson_hold_until(lesson, buffer_minutes)
    return bool(start and hold and start <= now < hold)


def is_expired(lesson: dict, now: datetime, buffer_minutes: int) -> bool:
    hold = lesson_hold_until(lesson, buffer_minutes)
    return hold is None or now >= hold


def lesson_key(lesson: dict) -> str:
    return f"{lesson.get('lesson_title')}|{lesson.get('start_time')}"


def merge_lessons(
    known: list[dict], fetched: list[dict], now: datetime, buffer_minutes: int
) -> list[dict]:
    """Combine the API's latest list with lessons remembered from earlier polls.

    The API's list is the truth for anything that has not started. A remembered lesson
    that is missing from it is kept only if it has already started (the API leaves out
    started lessons), and only until its end plus the buffer. A missing lesson that has
    not started yet was cancelled or moved, so it is dropped.
    """
    merged: dict[str, dict] = {}
    for lesson in known:
        start = lesson_start(lesson)
        if start is None or start > now or is_expired(lesson, now, buffer_minutes):
            continue
        merged[lesson_key(lesson)] = lesson
    for lesson in fetched:
        if lesson_start(lesson) is None or is_expired(lesson, now, buffer_minutes):
            continue
        merged[lesson_key(lesson)] = lesson
    return sorted(merged.values(), key=lambda l: lesson_start(l) or now)


def active_lessons(lessons: list[dict], now: datetime, buffer_minutes: int) -> list[dict]:
    """Lessons not yet past their end plus the buffer."""
    return [l for l in lessons if not is_expired(l, now, buffer_minutes)]


def in_progress_lessons(lessons: list[dict], now: datetime, buffer_minutes: int) -> list[dict]:
    return [l for l in lessons if is_in_progress(l, now, buffer_minutes)]


def upcoming_lessons(lessons: list[dict], now: datetime) -> list[dict]:
    """Lessons that have not started yet, soonest first."""
    return [l for l in lessons if (s := lesson_start(l)) is not None and s > now]


def describe_lesson(lesson: dict, now: datetime, buffer_minutes: int) -> dict:
    """A lesson as shown in attributes, with its end time and live timing fields."""
    start = lesson_start(lesson)
    end = lesson_end(lesson)
    item = dict(lesson)
    item["end_time"] = end.isoformat() if end else None
    item["in_progress"] = is_in_progress(lesson, now, buffer_minutes)
    if start is not None:
        item["minutes_until_start"] = max(0, round((start - now).total_seconds() / 60))
    return item


def next_boundary(lessons: list[dict], now: datetime, buffer_minutes: int) -> datetime | None:
    """The next moment any lesson starts or leaves its end-plus-buffer window."""
    times: list[datetime] = []
    for lesson in lessons:
        for moment in (lesson_start(lesson), lesson_hold_until(lesson, buffer_minutes)):
            if moment is not None and moment > now:
                times.append(moment)
    return min(times) if times else None
