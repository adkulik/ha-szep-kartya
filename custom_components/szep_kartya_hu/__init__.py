"""SZÉP Kártya balances in Home Assistant."""

from __future__ import annotations

from datetime import datetime

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.event import async_track_time_change

from .banks import create_client
from .const import CONF_BANK
from .coordinator import SzepConfigEntry, SzepCoordinator, async_clear_issues, card_store

PLATFORMS = [Platform.BINARY_SENSOR, Platform.BUTTON, Platform.EVENT, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: SzepConfigEntry) -> bool:
    """Set up one card."""
    # Every card gets a session, and so cookies, of its own.
    client = create_client(entry.data[CONF_BANK], async_create_clientsession(hass), entry.data)
    coordinator = SzepCoordinator(hass, entry, client)
    await coordinator.async_start()
    entry.runtime_data = coordinator

    @callback
    def new_day(_now: datetime) -> None:
        """The monthly totals go back to zero without waiting for a reading."""
        coordinator.async_update_listeners()

    entry.async_on_unload(async_track_time_change(hass, new_day, hour=0, minute=0, second=5))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SzepConfigEntry) -> bool:
    """Unload one card."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: SzepConfigEntry) -> None:
    """Forget everything about a card."""
    async_clear_issues(hass, entry)
    await card_store(hass, entry).async_remove()
