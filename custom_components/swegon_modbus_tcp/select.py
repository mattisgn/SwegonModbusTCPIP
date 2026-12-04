"""Select entity for Swegon Modbus TCP/IP operating mode."""
from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MODEL_CASA, MODELS
from .coordinator import SwegonModbusCoordinator

GOLD_LABELS: dict[int, str] = {
    0: "Auto (Tidkanal)",
    1: "Totalstopp",
    2: "Lågfart",
    3: "Högfart (Forcering)",
    4: "Normalstopp",
    5: "Förlängt normalstopp",
}

CASA_LABELS: dict[int, str] = {
    0: "Stopp",
    1: "Borta (Låg)",
    2: "Hemma (Normal)",
    3: "Forcering (Boost)",
    4: "Resa",
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Swegon Modbus mode select."""
    coordinator: SwegonModbusCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([SwegonModbusModeSelect(coordinator)])


class SwegonModbusModeSelect(
    CoordinatorEntity[SwegonModbusCoordinator], SelectEntity
):
    """Select entity for controlling Swegon ventilation mode."""

    _attr_has_entity_name = True
    _attr_name = "Driftläge"
    _attr_icon = "mdi:fan-auto"

    def __init__(self, coordinator: SwegonModbusCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{DOMAIN}_{coordinator.entry.entry_id}_operation_mode"
        self._map = CASA_LABELS if coordinator.model == MODEL_CASA else GOLD_LABELS
        self._rev = {v: k for k, v in self._map.items()}
        self._attr_options = list(self._map.values())
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.entry.entry_id)},
            name=coordinator.device_name,
            manufacturer="Swegon (Modbus TCP/IP)",
            model=MODELS.get(coordinator.model, coordinator.model),
        )

    @property
    def current_option(self) -> str | None:
        raw = self.coordinator.data.get("comm_operation_level")
        if raw is None:
            return None
        return self._map.get(int(raw))

    async def async_select_option(self, option: str) -> None:
        if option in self._rev:
            await self.coordinator.async_write_register_value(
                "comm_operation_level", float(self._rev[option])
            )
