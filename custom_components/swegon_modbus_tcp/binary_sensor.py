"""Binary sensors for Swegon CASA Smart SCB 3.0/3.1+ & GOLD (incl. Modbus Link Health)."""
from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import SwegonModbusCoordinator
from .entity import SwegonBaseEntity

BINARY_SENSORS: tuple[BinarySensorEntityDescription, ...] = (
    BinarySensorEntityDescription(
        key="modbus_connection_ok",
        name="modbus connection",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
    ),
    BinarySensorEntityDescription(
        key="alarm_active",
        name="active alarm",
        device_class=BinarySensorDeviceClass.PROBLEM,
    ),
    BinarySensorEntityDescription(
        key="info_alarm_active",
        name="unconfirmed info alarm",
        device_class=BinarySensorDeviceClass.PROBLEM,
    ),
    BinarySensorEntityDescription(
        key="filter_guard",
        name="filter guard",
        device_class=BinarySensorDeviceClass.PROBLEM,
        icon="mdi:air-filter",
    ),
    BinarySensorEntityDescription(
        key="service_info",
        name="service reminder",
        device_class=BinarySensorDeviceClass.PROBLEM,
        icon="mdi:wrench",
    ),
    BinarySensorEntityDescription(
        key="operation_active",
        name="operation active",
        device_class=BinarySensorDeviceClass.RUNNING,
    ),
    BinarySensorEntityDescription(
        key="rotor_active",
        name="rotor active",
        device_class=BinarySensorDeviceClass.RUNNING,
        icon="mdi:autorenew",
    ),
    BinarySensorEntityDescription(
        key="defrost_active",
        name="defrost active",
        device_class=BinarySensorDeviceClass.COLD,
    ),
    BinarySensorEntityDescription(
        key="preheater_active",
        name="pre-heater active",
        device_class=BinarySensorDeviceClass.HEAT,
    ),
    BinarySensorEntityDescription(
        key="cooling_active",
        name="cooling control active",
        device_class=BinarySensorDeviceClass.COLD,
    ),
    BinarySensorEntityDescription(
        key="summer_cool_active",
        name="summer night cooling active",
        device_class=BinarySensorDeviceClass.COLD,
        icon="mdi:weather-night",
    ),
    BinarySensorEntityDescription(
        key="travelling_active",
        name="travelling mode active",
        device_class=BinarySensorDeviceClass.RUNNING,
        icon="mdi:bag-suitcase-outline",
    ),
    BinarySensorEntityDescription(
        key="week_timer_active",
        name="week timer active",
        device_class=BinarySensorDeviceClass.RUNNING,
        icon="mdi:calendar-clock",
    ),
    BinarySensorEntityDescription(
        key="fireplace_active",
        name="fireplace function active",
        device_class=BinarySensorDeviceClass.RUNNING,
        icon="mdi:fireplace",
    ),
    BinarySensorEntityDescription(
        key="cvc_active",
        name="central vacuum cleaner active",
        device_class=BinarySensorDeviceClass.RUNNING,
        icon="mdi:vacuum",
    ),
    BinarySensorEntityDescription(
        key="hood_active",
        name="cooker hood compensation active",
        device_class=BinarySensorDeviceClass.RUNNING,
        icon="mdi:stove",
    ),
    BinarySensorEntityDescription(
        key="ext_boost_active",
        name="external boost active",
        device_class=BinarySensorDeviceClass.RUNNING,
    ),
    BinarySensorEntityDescription(
        key="ext_away_active",
        name="external away active",
        device_class=BinarySensorDeviceClass.RUNNING,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: SwegonModbusCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities = [
        SwegonModbusBinarySensor(coordinator, desc)
        for desc in BINARY_SENSORS
        if desc.key in ("modbus_connection_ok", "alarm_active", "summer_cool_active")
        or desc.key in coordinator.data
    ]
    async_add_entities(entities)


class SwegonModbusBinarySensor(SwegonBaseEntity, BinarySensorEntity):
    def __init__(
        self,
        coordinator: SwegonModbusCoordinator,
        description: BinarySensorEntityDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{DOMAIN}_{coordinator.entry.entry_id}_{description.key}"

    @property
    def is_on(self) -> bool | None:
        val = self.coordinator.data.get(self.entity_description.key)
        if val is None:
            return None
        return bool(int(val) > 0) if isinstance(val, (int, float)) else bool(val)
