"""Tells that the balance is not fresh."""

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import SzepConfigEntry, SzepCoordinator
from .entity import SzepEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: SzepConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the sensor of a card."""
    async_add_entities([SzepProblem(entry.runtime_data)])


class SzepProblem(SzepEntity, BinarySensorEntity):
    """On while the last reading failed."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: SzepCoordinator) -> None:
        super().__init__(coordinator, "reading_problem")

    @property
    def is_on(self) -> bool:
        """Whether the balance shown may be old."""
        return not self.coordinator.last_update_success

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Why, and when the next try comes."""
        return {"reason": self.coordinator.reason, "next_attempt": self.coordinator.next_attempt}
