"""Climate entity for Swegon GOLD and CASA with independent temp/setpoint scaling."""
from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CASA_OPERATION_MODES,
    DOMAIN,
    GOLD_OPERATION_MODES,
    MODEL_CASA,
    MODELS,
)
from .coordinator import SwegonModbusCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Swegon Modbus climate entity."""
    coordinator: SwegonModbusCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([SwegonModbusClimateEntity(coordinator)])


class SwegonModbusClimateEntity(
    CoordinatorEntity[SwegonModbusCoordinator], ClimateEntity
):
    """Representation of the Swegon ventilation unit as a Climate entity."""

    _attr_has_entity_name = True
    _attr_name = "Ventilation"
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.OFF, HVACMode.FAN_ONLY, HVACMode.AUTO]
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.PRESET_MODE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )
    _enable_turn_on_off_backwards_compatibility = False

    def __init__(self, coordinator: SwegonModbusCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{DOMAIN}_{coordinator.entry.entry_id}_climate"
        self._is_casa = coordinator.model == MODEL_CASA
        self._mode_map = CASA_OPERATION_MODES if self._is_casa else GOLD_OPERATION_MODES
        self._reverse_mode_map = {v: k for k, v in self._mode_map.items()}
        self._attr_preset_modes = list(self._mode_map.values())
        self._attr_min_temp = 16.0 if self._is_casa else 12.0
        self._attr_max_temp = 25.0 if self._is_casa else 30.0
        self._attr_target_temperature_step = 1.0 if self._is_casa else 0.5
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.entry.entry_id)},
            name=coordinator.device_name,
            manufacturer="Swegon (Modbus TCP/IP)",
            model=MODELS.get(coordinator.model, coordinator.model),
        )

    @property
    def current_temperature(self) -> float | None:
        """Return measured supply air temperature (scaled separately from setpoint)."""
        return self.coordinator.data.get("sa_temp")

    @property
    def target_temperature(self) -> float | None:
        """Return target temperature setpoint."""
        return self.coordinator.data.get("target_temp_setpoint")

    @property
    def hvac_mode(self) -> HVACMode:
        """Return current HVAC mode."""
        raw_mode = self.coordinator.data.get("comm_operation_level")
        if self._is_casa:
            if raw_mode == 0:
                return HVACMode.OFF
            return HVACMode.AUTO
        if raw_mode in (1, 4, 5):
            return HVACMode.OFF
        if raw_mode == 0:
            return HVACMode.AUTO
        return HVACMode.FAN_ONLY

    @property
    def hvac_action(self) -> HVACAction:
        """Return current HVAC action."""
        if self.hvac_mode == HVACMode.OFF:
            return HVACAction.OFF
        if (self.coordinator.data.get("heat_recovery_power") or 0) > 50 or (
            self.coordinator.data.get("reheat_regulator") or 0
        ) > 1:
            return HVACAction.HEATING
        if (self.coordinator.data.get("cool_regulator") or 0) > 1:
            return HVACAction.COOLING
        return HVACAction.FAN

    @property
    def preset_mode(self) -> str | None:
        """Return active preset mode."""
        raw_mode = self.coordinator.data.get("comm_operation_level")
        if raw_mode is None:
            return None
        return self._mode_map.get(int(raw_mode))

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set new target temperature."""
        temp = kwargs.get(ATTR_TEMPERATURE)
        if temp is None:
            return
        await self.coordinator.async_write_register_value("target_temp_setpoint", float(temp))

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Set Swegon operation preset."""
        if preset_mode in self._reverse_mode_map:
            await self.coordinator.async_write_register_value(
                "comm_operation_level", float(self._reverse_mode_map[preset_mode])
            )

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Map HVAC mode to Swegon operation register."""
        if self._is_casa:
            val = 0 if hvac_mode == HVACMode.OFF else 2
        else:
            if hvac_mode == HVACMode.OFF:
                val = 1
            elif hvac_mode == HVACMode.AUTO:
                val = 0
            else:
                val = 2
        await self.coordinator.async_write_register_value("comm_operation_level", float(val))
