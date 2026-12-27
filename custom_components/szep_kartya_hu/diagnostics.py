"""Diagnostics without card data and without amounts."""

from typing import Any

from homeassistant.core import HomeAssistant

from .const import CONF_BANK
from .coordinator import SzepConfigEntry


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: SzepConfigEntry) -> dict[str, Any]:
    """Only what helps to find a fault is listed; nothing is copied wholesale."""
    coordinator = entry.runtime_data
    return {
        "bank": entry.data[CONF_BANK],
        "pockets": sorted(coordinator.data.balances),
        "last_reading": coordinator.data.updated_at,
        "last_update_success": coordinator.last_update_success,
        "failures": coordinator.failures,
        "failing_since": coordinator.failing_since,
        "reason": coordinator.reason,
        "next_attempt": coordinator.next_attempt,
    }
