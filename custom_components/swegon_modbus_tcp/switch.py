"""Switches for Swegon CASA Smart SCB 3.0/3.1+."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CASA_MODELS, DOMAIN
from .coordinator import SwegonModbusCoordinator
from .entity import SwegonBaseEntity


@dataclass(frozen=True, kw_only=True)
class SwegonSwitchDescription(SwitchEntityDescription):
    read_key: str | None = None
    always_create: bool = False


CASA_SWITCHES: tuple[SwegonSwitchDescription, ...] = (
    SwegonSwitchDescription(
        key="internal_heater_enabled",
        translation_key="internal_heater",
        name="internal re-heater",
        icon="mdi:radiator",
        always_create=True,
    ),
    SwegonSwitchDescription(
        key="fireplace_trigger",
        read_key="fireplace_active",
        translation_key="fireplace",
        name="fireplace function",
        icon="mdi:fireplace",
        always_create=True,
    ),
    SwegonSwitchDescription(
        key="summer_cooling_hood_damper",
        translation_key="summer_cooling_hood_damper",
        name="summer cooling open cooker hood damper",
        icon="mdi:stove",
    ),
    SwegonSwitchDescription(
        key="travelling_mode_cfg",
        name="travelling mode",
        icon="mdi:bag-suitcase-outline",
    ),
    SwegonSwitchDescription(
        key="cooker_hood_damper",
        name="cooker hood damper",
        icon="mdi:stove",
    ),
    SwegonSwitchDescription(
        key="cvc_mode_cfg",
        name="central vacuum cleaner mode",
        icon="mdi:vacuum",
    ),
    SwegonSwitchDescription(
        key="heating_boost_cfg",
        name="heating boost control",
        icon="mdi:fire",
    ),
    SwegonSwitchDescription(
        key="auto_hab_co2_cfg",
        name="auto home away boost CO2 control",
        icon="mdi:molecule-co2",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: SwegonModbusCoordinator = hass.data[DOMAIN][entry.entry_id]
    if coordinator.model not in CASA_MODELS:
        return

    entities = [
        SwegonModbusSwitchEntity(coordinator, desc)
        for desc in CASA_SWITCHES
        if desc.always_create or (desc.read_key or desc.key) in coordinator.data
    ]
    async_add_entities(entities)


class SwegonModbusSwitchEntity(SwegonBaseEntity, SwitchEntity):
    def __init__(
        self,
        coordinator: SwegonModbusCoordinator,
        description: SwegonSwitchDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._read_key = description.read_key or description.key
        self._attr_unique_id = f"{DOMAIN}_{coordinator.entry.entry_id}_{description.key}"

    @property
    def is_on(self) -> bool | None:
        val = self.coordinator.data.get(self._read_key)
        return bool(int(val) > 0) if val is not None else None

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_write_register_value(self.entity_description.key, 1.0)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_write_register_value(self.entity_description.key, 0.0)
