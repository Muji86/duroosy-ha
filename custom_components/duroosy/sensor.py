from __future__ import annotations
from datetime import datetime
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import DuroosyCoordinator
from .entity import DuroosyEntity
from .lessons import (
    active_lessons,
    describe_lesson,
    is_in_progress,
    lesson_start,
    upcoming_lessons,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: DuroosyCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        DuroosyNextLessonTitleSensor(coordinator),
        DuroosyNextLessonStartSensor(coordinator),
        DuroosyNextLessonStudentsSensor(coordinator),
        DuroosyNextLessonMinutesSensor(coordinator),
        DuroosyScheduleSensor(coordinator),
    ])


class _DuroosyBaseSensor(DuroosyEntity, SensorEntity):
    def _next_lesson(self) -> dict | None:
        """The next lesson that has not started yet (in-progress ones are skipped)."""
        upcoming = upcoming_lessons(self.lessons, dt_util.utcnow())
        return upcoming[0] if upcoming else None


class DuroosyNextLessonTitleSensor(_DuroosyBaseSensor):
    _attr_name = "Duroosy Next Lesson Title"
    _attr_icon = "mdi:school"

    def __init__(self, coordinator: DuroosyCoordinator) -> None:
        super().__init__(coordinator, "next_lesson_title")

    @property
    def native_value(self) -> str | None:
        lesson = self._next_lesson()
        return lesson.get("lesson_title") if lesson else None

    @property
    def extra_state_attributes(self) -> dict:
        lesson = self._next_lesson()
        if not lesson:
            return {}
        return {
            "student_names": lesson.get("student_names", []),
            "student_names_ar": lesson.get("student_names_ar", []),
            "duration_minutes": lesson.get("duration_minutes"),
            "start_time": lesson.get("start_time"),
        }


class DuroosyNextLessonStartSensor(_DuroosyBaseSensor):
    _attr_name = "Duroosy Next Lesson Start"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:calendar-clock"
    _attr_force_update = True

    def __init__(self, coordinator: DuroosyCoordinator) -> None:
        super().__init__(coordinator, "next_lesson_start")

    @property
    def native_value(self) -> datetime | None:
        lesson = self._next_lesson()
        return lesson_start(lesson) if lesson else None


class DuroosyNextLessonStudentsSensor(_DuroosyBaseSensor):
    _attr_name = "Duroosy Next Lesson Students"
    _attr_icon = "mdi:account-group"

    def __init__(self, coordinator: DuroosyCoordinator) -> None:
        super().__init__(coordinator, "next_lesson_students")

    @property
    def native_value(self) -> str | None:
        lesson = self._next_lesson()
        if not lesson:
            return None
        names = lesson.get("student_names", [])
        return ", ".join(names) if names else None


class DuroosyNextLessonMinutesSensor(_DuroosyBaseSensor):
    _attr_name = "Duroosy Next Lesson Minutes Until Start"
    _attr_native_unit_of_measurement = "min"
    _attr_icon = "mdi:timer-outline"

    def __init__(self, coordinator: DuroosyCoordinator) -> None:
        super().__init__(coordinator, "next_lesson_minutes_until_start")

    @property
    def native_value(self) -> int | None:
        lesson = self._next_lesson()
        start = lesson_start(lesson) if lesson else None
        if start is None:
            return None
        diff = (start - dt_util.utcnow()).total_seconds() / 60
        return max(0, round(diff))


class DuroosyScheduleSensor(_DuroosyBaseSensor):
    """Today's lessons. A lesson stays listed until it has ended plus the buffer."""

    _attr_name = "Duroosy Today Schedule"
    _attr_icon = "mdi:calendar-today"

    def __init__(self, coordinator: DuroosyCoordinator) -> None:
        super().__init__(coordinator, "today_schedule")

    def _today_lessons(self, now: datetime) -> list[dict]:
        today = now.date()
        return [
            l
            for l in active_lessons(self.lessons, now, self.buffer_minutes)
            if (s := lesson_start(l)) is not None
            and (s.date() == today or is_in_progress(l, now, self.buffer_minutes))
        ]

    @property
    def native_value(self) -> int:
        return len(self._today_lessons(dt_util.utcnow()))

    @property
    def extra_state_attributes(self) -> dict:
        now = dt_util.utcnow()
        return {
            "lessons": [
                describe_lesson(l, now, self.buffer_minutes) for l in self._today_lessons(now)
            ],
            "buffer_minutes": self.buffer_minutes,
            "updated_at": (self.coordinator.data or {}).get("updated_at"),
        }
