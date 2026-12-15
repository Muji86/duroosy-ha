from __future__ import annotations

from datetime import datetime

from homeassistant.core import CALLBACK_TYPE, callback
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .coordinator import DuroosyCoordinator
from .lessons import next_boundary


class DuroosyEntity(CoordinatorEntity[DuroosyCoordinator]):
    """Base entity that also refreshes its state whenever a lesson starts or finishes.

    Polls are 30 minutes apart, so on top of coordinator updates each entity schedules a
    callback at the next lesson start and at the next "end + buffer" moment, rewrites its
    state then, and schedules the following one.
    """

    _attr_has_entity_name = True

    def __init__(self, coordinator: DuroosyCoordinator, unique_suffix: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"duroosy_{unique_suffix}"
        self._unsub_boundary: CALLBACK_TYPE | None = None

    @property
    def lessons(self) -> list[dict]:
        return (self.coordinator.data or {}).get("lessons", [])

    @property
    def buffer_minutes(self) -> int:
        return self.coordinator.buffer_minutes

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success and self.coordinator.data is not None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._cancel_boundary)
        self._schedule_boundary()

    @callback
    def _handle_coordinator_update(self) -> None:
        self._schedule_boundary()
        super()._handle_coordinator_update()

    @callback
    def _cancel_boundary(self) -> None:
        if self._unsub_boundary is not None:
            self._unsub_boundary()
            self._unsub_boundary = None

    @callback
    def _schedule_boundary(self) -> None:
        self._cancel_boundary()
        moment = next_boundary(self.lessons, dt_util.utcnow(), self.buffer_minutes)
        if moment is not None:
            self._unsub_boundary = async_track_point_in_utc_time(
                self.hass, self._on_boundary, moment
            )

    @callback
    def _on_boundary(self, _now: datetime) -> None:
        self._unsub_boundary = None
        self._schedule_boundary()
        self.async_write_ha_state()
