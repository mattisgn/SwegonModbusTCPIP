"""Binary sensors for Swegon Modbus TCP/IP alarms and active states."""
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
        name="Larm",
        device_class=BinarySensorDeviceClass.PROBLEM,
    ),
    BinarySensorEntityDescription(
        key="operation_active",
        name="Drift aktiv",
        device_class=BinarySensorDeviceClass.RUNNING,
    ),
    BinarySensorEntityDescription(
        key="hx_defrost",
        name="Avfrostning aktiv",
        device_class=BinarySensorDeviceClass.COLD,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up binary sensors."""
    coordinator: SwegonModbusCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities = [
        SwegonModbusBinarySensor(coordinator, desc)
        for desc in BINARY_SENSORS
        if desc.key == "alarm_active" or desc.key in coordinator.data
    ]
    async_add_entities(entities)


class SwegonModbusBinarySensor(
    CoordinatorEntity[SwegonModbusCoordinator], BinarySensorEntity
):
    """Swegon Modbus binary status/alarm sensor."""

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
            manufacturer="Swegon (Modbus TCP/IP)",
            model=MODELS.get(coordinator.model, coordinator.model),
        )

    @property
    def is_on(self) -> bool | None:
        val = self.coordinator.data.get(self.entity_description.key)
        return bool(val) if val is not None else None
