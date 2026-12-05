"""FTX / Heat Recovery Ventilation (HRV) Climate entity for Swegon CASA & GOLD.

An FTX (balanced ventilation with rotary heat recovery + re-heater + summer night cooling)
does not operate in a generic "Fan Only" mode. It is either running under automatic
heat-recovery/supply-air regulation (HVACMode.AUTO) in one of its five operating modes
("Stopped", "Away", "Home", "Boost", "Travelling") or stopped (HVACMode.OFF).
"""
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
    CASA_MODELS,
    CASA_OPERATING_MODES,
    DOMAIN,
    GOLD_OPERATING_MODES,
    MODELS,
)
from .coordinator import SwegonModbusCoordinator

_FEATURES = ClimateEntityFeature.TARGET_TEMPERATURE | ClimateEntityFeature.PRESET_MODE
if hasattr(ClimateEntityFeature, "TURN_ON"):
    _FEATURES |= ClimateEntityFeature.TURN_ON | ClimateEntityFeature.TURN_OFF


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Swegon FTX climate entity."""
    coordinator: SwegonModbusCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([SwegonFtxClimateEntity(coordinator)])


class SwegonFtxClimateEntity(
    CoordinatorEntity[SwegonModbusCoordinator], ClimateEntity
):
    """FTX-adapted ClimateEntity for Swegon CASA R5-H and GOLD."""

    _attr_has_entity_name = True
    _attr_translation_key = "hrv"
    _attr_name = "HRV"
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    # No FAN_ONLY: an FTX either regulates automatically (AUTO) or is Stopped (OFF)
    _attr_hvac_modes = [HVACMode.AUTO, HVACMode.OFF]
    _attr_supported_features = _FEATURES
    _enable_turn_on_off_backwards_compatibility = False

    def __init__(self, coordinator: SwegonModbusCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{DOMAIN}_{coordinator.entry.entry_id}_climate"
        self._is_casa = coordinator.model in CASA_MODELS
        self._mode_map = CASA_OPERATING_MODES if self._is_casa else GOLD_OPERATING_MODES
        self._reverse_mode_map = {v: k for k, v in self._mode_map.items()}
        # Exact 5 CASA modes: ["Stopped", "Away", "Home", "Boost", "Travelling"]
        self._attr_preset_modes = list(self._mode_map.values())
        self._attr_min_temp = 13.0 if self._is_casa else 12.0
        self._attr_max_temp = 25.0 if self._is_casa else 30.0
        self._attr_target_temperature_step = 1.0 if self._is_casa else 0.5
        self._last_active_mode: int = 2 if self._is_casa else 0
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.entry.entry_id)},
            name=coordinator.device_name,
            manufacturer="Swegon",
            model=coordinator.detected_hw_model or MODELS.get(coordinator.model, coordinator.model),
            sw_version=coordinator.detected_fw_version,
        )

    @property
    def current_temperature(self) -> float | None:
        """Return the temperature the FTX controller is actively regulating against.

        - Supply Air control (4x5130 == 0, default on CASA R5-H): Supply Air Temp (3x6203)
        - Room Air control (4x5130 == 1): Room Temp (3x6206) if available, else Extract Air Temp (3x6204)
        """
        if self._is_casa and self.coordinator.data.get("temp_controller_method") == 1:
            room = self.coordinator.data.get("room_temp")
            if room is not None and room > 0.0:
                return room
            return self.coordinator.data.get("extract_temp")
        return self.coordinator.data.get("supply_temp")

    @property
    def current_humidity(self) -> float | None:
        """Return extract air relative humidity (3x6214)."""
        val = self.coordinator.data.get("air_rh")
        return float(val) if val is not None else None

    @property
    def target_temperature(self) -> float | None:
        """Return target temperature setpoint (4x5101, 1 C scale)."""
        return self.coordinator.data.get("target_temp_setpoint")

    @property
    def hvac_mode(self) -> HVACMode:
        """Return AUTO when FTX is running, OFF when Stopped."""
        raw_mode = self.coordinator.data.get("operating_mode")
        if self._is_casa:
            if raw_mode == 0:
                return HVACMode.OFF
            if raw_mode is not None and int(raw_mode) in (1, 2, 3, 4):
                self._last_active_mode = int(raw_mode)
            return HVACMode.AUTO
        if raw_mode in (1, 4, 5):
            return HVACMode.OFF
        return HVACMode.AUTO

    @property
    def hvac_action(self) -> HVACAction:
        """Return active FTX thermal action (Heating, Cooling, Idle, or Off)."""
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
        """Return active operating mode: Stopped, Away, Home, Boost, or Travelling."""
        raw_mode = self.coordinator.data.get("operating_mode")
        if raw_mode is None:
            return None
        return self._mode_map.get(int(raw_mode))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose key FTX context attributes directly on the climate entity."""
        return {
            "fresh_air_temperature": self.coordinator.data.get("fresh_air_temp"),
            "supply_air_before_reheater": self.coordinator.data.get("supply_before_reheater_temp"),
            "supply_air_temperature": self.coordinator.data.get("supply_temp"),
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
