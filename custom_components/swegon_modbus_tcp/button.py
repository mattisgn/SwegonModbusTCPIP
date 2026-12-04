"""Button entity to reset active alarms on Swegon GOLD (0x0001)."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MODEL_CASA, MODELS
from .coordinator import SwegonModbusCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up alarm reset button on GOLD models."""
    coordinator: SwegonModbusCoordinator = hass.data[DOMAIN][entry.entry_id]
    if coordinator.model != MODEL_CASA:
        async_add_entities([SwegonModbusAlarmResetButton(coordinator)])


class SwegonModbusAlarmResetButton(
    CoordinatorEntity[SwegonModbusCoordinator], ButtonEntity
):
    """Button to reset active Swegon GOLD alarms via coil 0x0001."""

    _attr_has_entity_name = True
    _attr_name = "Återställ larm"
    _attr_icon = "mdi:bell-cancel-outline"

    def __init__(self, coordinator: SwegonModbusCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{DOMAIN}_{coordinator.entry.entry_id}_alarm_reset"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.entry.entry_id)},
            name=coordinator.device_name,
            manufacturer="Swegon (Modbus TCP/IP)",
            model=MODELS.get(coordinator.model, coordinator.model),
        )

    async def async_press(self) -> None:
        await self.coordinator.async_press_coil("alarm_reset")
