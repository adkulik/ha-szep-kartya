"""Reads the balance now."""

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import SzepConfigEntry, SzepCoordinator
from .entity import SzepEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: SzepConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the button of a card."""
    async_add_entities([SzepRefresh(entry.runtime_data)])


class SzepRefresh(SzepEntity, ButtonEntity):
    """For when an hour is too long."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: SzepCoordinator) -> None:
        super().__init__(coordinator, "refresh")

    async def async_press(self) -> None:
        """Read the balance."""
        await self.coordinator.async_request_refresh()
