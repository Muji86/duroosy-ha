from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import DuroosyCoordinator
from .entity import DuroosyEntity
from .lessons import in_progress_lessons, lesson_end, lesson_hold_until


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: DuroosyCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([DuroosyLessonInProgressBinarySensor(coordinator)])


class DuroosyLessonInProgressBinarySensor(DuroosyEntity, BinarySensorEntity):
    """On from a lesson's start until the buffer after it ends.

    Switches on and off by itself at those moments, not on the next poll.
    """

    _attr_name = "Duroosy Lesson In Progress"

    def __init__(self, coordinator: DuroosyCoordinator) -> None:
        super().__init__(coordinator, "lesson_in_progress")

    @property
    def available(self) -> bool:
        # Timing comes from lessons already fetched, so a failed poll mid-lesson must not
        # make this unavailable (automations would stop treating the lesson as running).
        return self.coordinator.data is not None

    def _current(self) -> list[dict]:
        return in_progress_lessons(self.lessons, dt_util.utcnow(), self.buffer_minutes)

    @property
    def is_on(self) -> bool:
        return bool(self._current())

    @property
    def icon(self) -> str:
        return "mdi:school" if self.is_on else "mdi:school-outline"

    @property
    def extra_state_attributes(self) -> dict:
        current = self._current()
        attrs: dict = {"buffer_minutes": self.buffer_minutes, "lesson_count": len(current)}
        if not current:
            return attrs
        lesson = current[0]
        end = lesson_end(lesson)
        hold = max(lesson_hold_until(l, self.buffer_minutes) for l in current)
        attrs.update(
            {
                "lesson_title": lesson.get("lesson_title"),
                "student_names": lesson.get("student_names", []),
                "student_names_ar": lesson.get("student_names_ar", []),
                "start_time": lesson.get("start_time"),
                "end_time": end.isoformat() if end else None,
                "duration_minutes": lesson.get("duration_minutes"),
                "on_until": hold.isoformat() if hold else None,
            }
        )
        if len(current) > 1:
            attrs["student_names"] = sorted(
                {n for l in current for n in l.get("student_names", [])}
            )
            attrs["student_names_ar"] = sorted(
                {n for l in current for n in l.get("student_names_ar", [])}
            )
        return attrs
