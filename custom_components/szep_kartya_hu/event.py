"""Announces spending and top-ups, for automations."""

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import EVENT_SPENDING, EVENT_TOP_UP
from .coordinator import SzepConfigEntry, SzepCoordinator
from .entity import SzepEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: SzepConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the event entity of a card."""
    async_add_entities([SzepTransaction(entry.runtime_data)])


class SzepTransaction(SzepEntity, EventEntity):
    """Fires once for every pocket whose balance changed."""

    _attr_event_types = [EVENT_SPENDING, EVENT_TOP_UP]

    def __init__(self, coordinator: SzepCoordinator) -> None:
        super().__init__(coordinator, "transaction")

    async def async_added_to_hass(self) -> None:
        """Also announce what was found before the entity was there."""
        await super().async_added_to_hass()
        self._handle_coordinator_update()

    @callback
    def _handle_coordinator_update(self) -> None:
        pending = self.coordinator.pending
        while pending:
            change = pending.popleft()
            self._trigger_event(
                EVENT_SPENDING if change.amount < 0 else EVENT_TOP_UP,
                {"amount": abs(change.amount), "pocket": change.pocket, "balance": change.balance},
            )
            self.async_write_ha_state()
