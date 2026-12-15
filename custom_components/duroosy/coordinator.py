from datetime import timedelta
import logging
import aiohttp

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    API_URL,
    DOMAIN,
    LESSON_END_BUFFER_MINUTES,
    SCAN_INTERVAL_MINUTES,
    STORAGE_VERSION,
)
from .lessons import merge_lessons

_LOGGER = logging.getLogger(__name__)


class DuroosyCoordinator(DataUpdateCoordinator):
    """Polls the Duroosy API and remembers lessons after they start.

    The API drops a lesson as soon as it starts, so lessons seen on earlier polls are
    kept (and saved to HA storage, to survive a restart mid-lesson) until they have
    ended plus ``LESSON_END_BUFFER_MINUTES``.
    """

    def __init__(self, hass: HomeAssistant, api_key: str, entry_id: str) -> None:
        self.api_key = api_key
        self.buffer_minutes = LESSON_END_BUFFER_MINUTES
        self._store: Store = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}.lessons")
        self._known: list[dict] = []
        super().__init__(
            hass,
            _LOGGER,
            name="Duroosy",
            update_interval=timedelta(minutes=SCAN_INTERVAL_MINUTES),
        )

    async def async_load_known(self) -> None:
        try:
            stored = await self._store.async_load()
        except Exception:  # a corrupt store must not block setup
            _LOGGER.warning("Could not read remembered Duroosy lessons", exc_info=True)
            return
        if isinstance(stored, dict) and isinstance(stored.get("lessons"), list):
            self._known = stored["lessons"]

    async def async_remove_store(self) -> None:
        await self._store.async_remove()

    async def _async_update_data(self) -> dict:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    API_URL,
                    headers={"x-duroosy-api-key": self.api_key},
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as resp:
                    if resp.status == 401:
                        raise UpdateFailed("Invalid Duroosy API key")
                    resp.raise_for_status()
                    payload = await resp.json()
        except aiohttp.ClientError as err:
            raise UpdateFailed(f"Error communicating with Duroosy API: {err}") from err

        fetched = payload.get("lessons") or []
        merged = merge_lessons(self._known, fetched, dt_util.utcnow(), self.buffer_minutes)
        if merged != self._known:
            self._known = merged
            await self._store.async_save({"lessons": merged})
        return {**payload, "lessons": merged}
