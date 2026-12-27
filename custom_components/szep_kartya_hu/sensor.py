"""Balances, monthly totals and the last change."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import CURRENCY, EVENT_SPENDING, EVENT_TOP_UP
from .coordinator import SzepConfigEntry, SzepCoordinator
from .entity import SzepEntity
from .ledger import Ledger

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class SzepSensorDescription(SensorEntityDescription):
    """How to get a value out of the ledger."""

    value: Callable[[Ledger, datetime], int | datetime | None]
    monthly: bool = False


def _money(key: str, value: Callable[[Ledger, datetime], int | None], **kwargs: Any) -> SzepSensorDescription:
    return SzepSensorDescription(
        key=key,
        value=value,
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement=CURRENCY,
        suggested_display_precision=0,
        **kwargs,
    )


def _pocket(pocket: str) -> SzepSensorDescription:
    return _money(pocket, lambda ledger, _: ledger.balances.get(pocket), state_class=SensorStateClass.TOTAL)


SENSORS = (
    _money("total", lambda ledger, _: ledger.total, state_class=SensorStateClass.TOTAL),
    _money("spent_this_month", Ledger.spent_in_month, state_class=SensorStateClass.TOTAL, monthly=True),
    _money("topped_up_this_month", Ledger.topped_up_in_month, state_class=SensorStateClass.TOTAL, monthly=True),
    _money("last_change", lambda ledger, _: ledger.last_change.amount if ledger.last_change else None),
    SzepSensorDescription(
        key="last_reading",
        value=lambda ledger, _: ledger.updated_at,
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: SzepConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the sensors of a card."""
    coordinator = entry.runtime_data
    async_add_entities(
        SzepSensor(coordinator, description) for description in (*map(_pocket, coordinator.client.pockets), *SENSORS)
    )


class SzepSensor(SzepEntity, SensorEntity):
    """A number or a time from the ledger."""

    entity_description: SzepSensorDescription

    def __init__(self, coordinator: SzepCoordinator, description: SzepSensorDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> int | datetime | None:
        """The value now."""
        return self.entity_description.value(self.coordinator.data, dt_util.now())

    @property
    def last_reset(self) -> datetime | None:
        """Monthly totals start again on the first day."""
        if not self.entity_description.monthly:
            return None
        return dt_util.start_of_local_day(dt_util.now().replace(day=1))

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Details of the last change."""
        change = self.coordinator.data.last_change
        if self.entity_description.key != "last_change" or not change:
            return None
        return {
            "type": EVENT_SPENDING if change.amount < 0 else EVENT_TOP_UP,
            "pocket": change.pocket,
            "balance": change.balance,
            "time": change.time.isoformat(),
        }
