"""FTX / Heat Recovery Ventilation (HRV) Climate entity for Swegon CASA R5h & GOLD."""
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
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CASA_MODELS, CASA_OPERATING_MODES, DOMAIN, GOLD_OPERATING_MODES
from .coordinator import SwegonModbusCoordinator
from .entity import SwegonBaseEntity

_FEATURES = ClimateEntityFeature.TARGET_TEMPERATURE | ClimateEntityFeature.PRESET_MODE
if hasattr(ClimateEntityFeature, "TURN_ON"):
    _FEATURES |= ClimateEntityFeature.TURN_ON | ClimateEntityFeature.TURN_OFF


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: SwegonModbusCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([SwegonFtxClimateEntity(coordinator)])


class SwegonFtxClimateEntity(SwegonBaseEntity, ClimateEntity):
    """FTX-adapted ClimateEntity: AUTO/OFF only (no FAN_ONLY) + exact 5 CASA modes."""

    _attr_translation_key = "casa_r5h"
    _attr_name = "CASA R5h"
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.AUTO, HVACMode.OFF]
    _attr_supported_features = _FEATURES
    _enable_turn_on_off_backwards_compatibility = False

    def __init__(self, coordinator: SwegonModbusCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{DOMAIN}_{coordinator.entry.entry_id}_climate"
        self._is_casa = coordinator.model in CASA_MODELS
        self._mode_map = CASA_OPERATING_MODES if self._is_casa else GOLD_OPERATING_MODES
        self._reverse_mode_map = {v: k for k, v in self._mode_map.items()}
        self._attr_preset_modes = list(self._mode_map.values())
        self._attr_min_temp = 13.0 if self._is_casa else 12.0
        self._attr_max_temp = 25.0 if self._is_casa else 30.0
        self._attr_target_temperature_step = 1.0 if self._is_casa else 0.5
        self._last_active_mode: int = 2 if self._is_casa else 0

    @property
    def current_temperature(self) -> float | None:
        if self._is_casa and self.coordinator.data.get("temp_controller_method") == 1:
            room = self.coordinator.data.get("room_temp")
            if room is not None and room > 0.0:
                return room
            return self.coordinator.data.get("extract_temp")
        return self.coordinator.data.get("supply_temp")

    @property
    def current_humidity(self) -> float | None:
        val = self.coordinator.data.get("air_rh")
        return float(val) if val is not None else None

    @property
    def target_temperature(self) -> float | None:
        return self.coordinator.data.get("target_temp_setpoint")

    @property
    def hvac_mode(self) -> HVACMode:
        raw_mode = self.coordinator.data.get("operating_mode")
        if self._is_casa:
            if raw_mode == 0:
                return HVACMode.OFF
            if raw_mode is not None and int(raw_mode) in (1, 2, 3, 4):
                self._last_active_mode = int(raw_mode)
            return HVACMode.AUTO
        return HVACMode.OFF if raw_mode in (1, 4, 5) else HVACMode.AUTO

    @property
    def hvac_action(self) -> HVACAction:
        if self.hvac_mode == HVACMode.OFF:
            return HVACAction.OFF
        if self.coordinator.data.get("summer_cool_active") or self.coordinator.data.get("cooling_active"):
            return HVACAction.COOLING
        if (
            (self.coordinator.data.get("supply_power_output") or 0) > 0
            or self.coordinator.data.get("preheater_active")
            or (self.coordinator.data.get("heat_recovery_power") or 0) > 50
        ):
            return HVACAction.HEATING
        return HVACAction.IDLE

    @property
    def preset_mode(self) -> str | None:
        raw_mode = self.coordinator.data.get("operating_mode")
        return None if raw_mode is None else self._mode_map.get(int(raw_mode))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "fresh_air_temperature": self.coordinator.data.get("fresh_air_temp"),
            "supply_air_before_reheater_temperature": self.coordinator.data.get("supply_before_reheater_temp"),
            "heated_supply_air_temperature": self.coordinator.data.get("supply_temp"),
            "extract_air_temperature": self.coordinator.data.get("extract_temp"),
            "exhaust_air_temperature": self.coordinator.data.get("exhaust_temp"),
            "heat_exchanger_efficiency": self.coordinator.data.get("hx_efficiency"),
            "recovered_heat_power_w": self.coordinator.data.get("heat_recovery_power"),
            "reheater_output_pct": self.coordinator.data.get("supply_power_output"),
            "summer_night_cooling_active": bool(self.coordinator.data.get("summer_cool_active")),
            "defrost_active": bool(self.coordinator.data.get("defrost_active")),
        }

    async def async_set_temperature(self, **kwargs: Any) -> None:
        temp = kwargs.get(ATTR_TEMPERATURE)
        if temp is not None:
            await self.coordinator.async_write_register_value("target_temp_setpoint", float(temp))

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        if preset_mode in self._reverse_mode_map:
            mode_val = self._reverse_mode_map[preset_mode]
            if self._is_casa and mode_val != 0:
                self._last_active_mode = mode_val
            await self.coordinator.async_write_register_value("operating_mode", float(mode_val))

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        if self._is_casa:
            val = 0 if hvac_mode == HVACMode.OFF else self._last_active_mode
        else:
            val = 1 if hvac_mode == HVACMode.OFF else 0
        await self.coordinator.async_write_register_value("operating_mode", float(val))

    async def async_turn_on(self) -> None:
        await self.async_set_hvac_mode(HVACMode.AUTO)

    async def async_turn_off(self) -> None:
        await self.async_set_hvac_mode(HVACMode.OFF)
