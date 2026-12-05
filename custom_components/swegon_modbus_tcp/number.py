"""English writable number entities (Temperature Setpoint, Summer Night Cooling Limits, Fine Tuning)."""
from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    CONCENTRATION_PARTS_PER_MILLION,
    PERCENTAGE,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CASA_MODELS, DOMAIN, MODELS
from .coordinator import SwegonModbusCoordinator


@dataclass(frozen=True, kw_only=True)
class SwegonModbusNumberDescription(NumberEntityDescription):
    always_create: bool = False


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: SwegonModbusCoordinator = hass.data[DOMAIN][entry.entry_id]
    is_casa = coordinator.model in CASA_MODELS

    descriptions: list[SwegonModbusNumberDescription] = [
        SwegonModbusNumberDescription(
            key="target_temp_setpoint",
            name="Temperature Setpoint",
            native_min_value=13.0 if is_casa else 12.0,
            native_max_value=25.0 if is_casa else 30.0,
            native_step=1.0 if is_casa else 0.5,
            native_unit_of_measurement=UnitOfTemperature.CELSIUS,
            device_class=NumberDeviceClass.TEMPERATURE,
            mode=NumberMode.BOX,
            always_create=True,
        ),
    ]

    if is_casa:
        casa_numbers: tuple[SwegonModbusNumberDescription, ...] = (
            # Full Summer Night Cooling Temperature Limits (4x5165..4x5170 & 4x5125)
            SwegonModbusNumberDescription(
                key="summer_cooling_fresh_air_limit",
                name="Summer Cooling Fresh Air Temperature Limit",
                native_min_value=0.0,
                native_max_value=25.0,
                native_step=1.0,
                native_unit_of_measurement=UnitOfTemperature.CELSIUS,
                device_class=NumberDeviceClass.TEMPERATURE,
                icon="mdi:weather-night",
                mode=NumberMode.BOX,
            ),
            SwegonModbusNumberDescription(
                key="summer_cooling_fresh_air_start_limit",
                name="Summer Cooling Fresh Air Start Limit",
                native_min_value=0.0,
                native_max_value=25.0,
                native_step=1.0,
                native_unit_of_measurement=UnitOfTemperature.CELSIUS,
                device_class=NumberDeviceClass.TEMPERATURE,
                icon="mdi:thermometer-chevron-down",
                mode=NumberMode.BOX,
            ),
            SwegonModbusNumberDescription(
                key="summer_cooling_room_temp_limit",
                name="Summer Cooling Room Temperature Limit",
                native_min_value=0.0,
                native_max_value=35.0,
                native_step=1.0,
                native_unit_of_measurement=UnitOfTemperature.CELSIUS,
                device_class=NumberDeviceClass.TEMPERATURE,
                icon="mdi:home-thermometer",
                mode=NumberMode.BOX,
            ),
            SwegonModbusNumberDescription(
                key="summer_cooling_min_supply_limit",
                name="Summer Cooling Minimum Supply Temperature Limit",
                native_min_value=10.0,
                native_max_value=25.0,
                native_step=1.0,
                native_unit_of_measurement=UnitOfTemperature.CELSIUS,
                device_class=NumberDeviceClass.TEMPERATURE,
                icon="mdi:thermometer-low",
                mode=NumberMode.BOX,
            ),
            SwegonModbusNumberDescription(
                key="summer_cooling_boost_room_limit",
                name="Summer Cooling Boost Room Temperature Limit",
                native_min_value=18.0,
                native_max_value=28.0,
                native_step=1.0,
                native_unit_of_measurement=UnitOfTemperature.CELSIUS,
                device_class=NumberDeviceClass.TEMPERATURE,
                icon="mdi:fan-plus",
                mode=NumberMode.BOX,
            ),
            SwegonModbusNumberDescription(
                key="summer_cooling_full_boost_limit",
                name="Summer Cooling Full Boost Room Temperature Limit",
                native_min_value=18.0,
                native_max_value=40.0,
                native_step=1.0,
                native_unit_of_measurement=UnitOfTemperature.CELSIUS,
                device_class=NumberDeviceClass.TEMPERATURE,
                icon="mdi:fan-alert",
                mode=NumberMode.BOX,
            ),
            # Smart Control, Mode Drops & Auto Limits
            SwegonModbusNumberDescription(
                key="smart_control_offset",
                name="Smart Control Ventilation Offset",
                native_min_value=-100.0,
                native_max_value=100.0,
                native_step=5.0,
                native_unit_of_measurement=PERCENTAGE,
                icon="mdi:tune",
                mode=NumberMode.SLIDER,
            ),
            SwegonModbusNumberDescription(
                key="fireplace_run_time",
                name="Fireplace Function Run Time",
                native_min_value=0.0,
                native_max_value=60.0,
                native_step=1.0,
                native_unit_of_measurement=UnitOfTime.MINUTES,
                icon="mdi:fireplace",
                mode=NumberMode.BOX,
            ),
            SwegonModbusNumberDescription(
                key="travelling_speed_drop",
                name="Travelling Mode Speed Drop",
                native_min_value=0.0,
                native_max_value=20.0,
                native_step=1.0,
                native_unit_of_measurement=PERCENTAGE,
                mode=NumberMode.BOX,
            ),
            SwegonModbusNumberDescription(
                key="travelling_temp_drop",
                name="Travelling Mode Temperature Drop",
                native_min_value=0.0,
                native_max_value=10.0,
                native_step=1.0,
                native_unit_of_measurement=UnitOfTemperature.CELSIUS,
                device_class=NumberDeviceClass.TEMPERATURE,
                mode=NumberMode.BOX,
            ),
            SwegonModbusNumberDescription(
                key="away_temp_drop",
                name="Away Mode Temperature Drop",
                native_min_value=0.0,
                native_max_value=10.0,
                native_step=1.0,
                native_unit_of_measurement=UnitOfTemperature.CELSIUS,
                device_class=NumberDeviceClass.TEMPERATURE,
                mode=NumberMode.BOX,
            ),
            SwegonModbusNumberDescription(
                key="auto_rh_boost_limit",
                name="Auto RH Boost Limit",
                native_min_value=0.0,
                native_max_value=50.0,
                native_step=1.0,
                native_unit_of_measurement=PERCENTAGE,
                mode=NumberMode.BOX,
            ),
            SwegonModbusNumberDescription(
                key="auto_rh_full_boost_limit",
                name="Auto RH Full Boost Limit",
                native_min_value=0.0,
                native_max_value=50.0,
                native_step=1.0,
                native_unit_of_measurement=PERCENTAGE,
                mode=NumberMode.BOX,
            ),
            SwegonModbusNumberDescription(
                key="auto_aq_boost_limit",
                name="Auto Air Quality Boost Limit",
                native_min_value=0.0,
                native_max_value=2000.0,
                native_step=50.0,
                native_unit_of_measurement=CONCENTRATION_PARTS_PER_MILLION,
                mode=NumberMode.BOX,
            ),
            SwegonModbusNumberDescription(
                key="heating_fresh_air_limit",
                name="Heating Fresh Air Limit",
                native_min_value=-50.0,
                native_max_value=50.0,
                native_step=1.0,
                native_unit_of_measurement=UnitOfTemperature.CELSIUS,
                device_class=NumberDeviceClass.TEMPERATURE,
                mode=NumberMode.BOX,
            ),
            SwegonModbusNumberDescription(
                key="room_temp_fine_tuning",
                name="Room Temperature Fine Tuning",
                native_min_value=-5.0,
                native_max_value=5.0,
                native_step=0.1,
                native_unit_of_measurement=UnitOfTemperature.CELSIUS,
                device_class=NumberDeviceClass.TEMPERATURE,
                mode=NumberMode.BOX,
            ),
            SwegonModbusNumberDescription(
                key="supply_temp_fine_tuning",
                name="Supply Temperature Fine Tuning",
                native_min_value=-5.0,
                native_max_value=5.0,
                native_step=0.1,
                native_unit_of_measurement=UnitOfTemperature.CELSIUS,
                device_class=NumberDeviceClass.TEMPERATURE,
                mode=NumberMode.BOX,
            ),
        )
        for d in casa_numbers:
            if d.key in coordinator.data:
                descriptions.append(d)

    async_add_entities([SwegonModbusNumberEntity(coordinator, d) for d in descriptions])


class SwegonModbusNumberEntity(
    CoordinatorEntity[SwegonModbusCoordinator], NumberEntity
):
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: SwegonModbusCoordinator,
        description: SwegonModbusNumberDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{DOMAIN}_{coordinator.entry.entry_id}_{description.key}_num"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.entry.entry_id)},
            name=coordinator.device_name,
            manufacturer="Swegon",
            model=coordinator.detected_hw_model or MODELS.get(coordinator.model, coordinator.model),
            sw_version=coordinator.detected_fw_version,
        )

    @property
    def native_value(self) -> float | None:
        val = self.coordinator.data.get(self.entity_description.key)
        return float(val) if val is not None else None

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_write_register_value(
            self.entity_description.key, value
        )
