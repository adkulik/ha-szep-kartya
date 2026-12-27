"""What all entities of a card share."""

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import SzepCoordinator


class SzepEntity(CoordinatorEntity[SzepCoordinator]):
    """An entity of a card. It keeps its last value when a reading fails."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: SzepCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def available(self) -> bool:
        """The last known balance is worth more than none."""
        return True
