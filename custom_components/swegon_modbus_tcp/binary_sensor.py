"""English binary sensors for Swegon CASA Smart SCB 3.0/3.1+ & GOLD."""
from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MODELS
from .coordinator import SwegonModbusCoordinator

BINARY_SENSORS: tuple[BinarySensorEntityDescription, ...] = (
    BinarySensorEntityDescription(
        key="alarm_active",
        name="Active Alarm",
        device_class=BinarySensorDeviceClass.PROBLEM,
    ),
    BinarySensorEntityDescription(
        key="info_alarm_active",
        name="Unconfirmed Info Alarm",
        device_class=BinarySensorDeviceClass.PROBLEM,
    ),
    BinarySensorEntityDescription(
        key="filter_guard",
        name="Filter Guard",
        device_class=BinarySensorDeviceClass.PROBLEM,
        icon="mdi:air-filter",
    ),
    BinarySensorEntityDescription(
        key="service_info",
        name="Service Reminder",
        device_class=BinarySensorDeviceClass.PROBLEM,
        icon="mdi:wrench",
    ),
    BinarySensorEntityDescription(
        key="operation_active",
        name="Operation Active",
        device_class=BinarySensorDeviceClass.RUNNING,
    ),
    BinarySensorEntityDescription(
        key="rotor_active",
        name="Heat Exchanger Rotor Active",
        device_class=BinarySensorDeviceClass.RUNNING,
        icon="mdi:autorenew",
    ),
    BinarySensorEntityDescription(
        key="defrost_active",
        name="Defrost Active",
        device_class=BinarySensorDeviceClass.COLD,
    ),
    BinarySensorEntityDescription(
        key="preheater_active",
        name="Pre-Heater Active",
        device_class=BinarySensorDeviceClass.HEAT,
    ),
    BinarySensorEntityDescription(
        key="cooling_active",
        name="Cooling Control Active",
        device_class=BinarySensorDeviceClass.COLD,
    ),
    BinarySensorEntityDescription(
        key="summer_cool_active",
        name="Summer Night Cooling Active",
        device_class=BinarySensorDeviceClass.COLD,
        icon="mdi:weather-night",
    ),
    BinarySensorEntityDescription(
        key="travelling_active",
        name="Travelling Mode Active",
        device_class=BinarySensorDeviceClass.RUNNING,
        icon="mdi:bag-suitcase-outline",
    ),
    BinarySensorEntityDescription(
        key="week_timer_active",
        name="Week Timer Active",
        device_class=BinarySensorDeviceClass.RUNNING,
        icon="mdi:calendar-clock",
    ),
    BinarySensorEntityDescription(
        key="fireplace_active",
        name="Fireplace Function Active",
        device_class=BinarySensorDeviceClass.RUNNING,
        icon="mdi:fireplace",
    ),
    BinarySensorEntityDescription(
        key="cvc_active",
        name="Central Vacuum Cleaner Active",
        device_class=BinarySensorDeviceClass.RUNNING,
        icon="mdi:vacuum",
    ),
    BinarySensorEntityDescription(
        key="hood_active",
        name="Cooker Hood Compensation Active",
        device_class=BinarySensorDeviceClass.RUNNING,
        icon="mdi:stove",
    ),
    BinarySensorEntityDescription(
        key="ext_boost_active",
        name="External Boost Active",
        device_class=BinarySensorDeviceClass.RUNNING,
    ),
    BinarySensorEntityDescription(
        key="ext_away_active",
        name="External Away Active",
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
        if desc.key in ("alarm_active", "summer_cool_active") or desc.key in coordinator.data
    ]
    async_add_entities(entities)


class SwegonModbusBinarySensor(
    CoordinatorEntity[SwegonModbusCoordinator], BinarySensorEntity
):
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: SwegonModbusCoordinator,
        description: BinarySensorEntityDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{DOMAIN}_{coordinator.entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.entry.entry_id)},
            name=coordinator.device_name,
            manufacturer="Swegon",
            model=coordinator.detected_hw_model or MODELS.get(coordinator.model, coordinator.model),
            sw_version=coordinator.detected_fw_version,
        )

    @property
    def is_on(self) -> bool | None:
        val = self.coordinator.data.get(self.entity_description.key)
        if val is None:
            return None
        return bool(int(val) > 0) if isinstance(val, (int, float)) else bool(val)
