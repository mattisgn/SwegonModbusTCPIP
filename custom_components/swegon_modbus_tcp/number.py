"""Writable number entities aligned with hjemmeautomasjon.no Summer Night Cooling names."""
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
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CASA_MODELS, DOMAIN
from .coordinator import SwegonModbusCoordinator
from .entity import SwegonBaseEntity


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
            name="temperature setpoint",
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
            SwegonModbusNumberDescription(
                key="summer_cooling_fresh_air_limit",
                name="summer cooling fresh air temperature limit",
                native_min_value=0.0,
                native_max_value=25.0,
                native_step=1.0,
                native_unit_of_measurement=UnitOfTemperature.CELSIUS,
                device_class=NumberDeviceClass.TEMPERATURE,
                icon="mdi:weather-night",
                mode=NumberMode.BOX,
                always_create=True,
            ),
            SwegonModbusNumberDescription(
                key="summer_cooling_fresh_air_start_limit",
                name="summer cooling fresh air temperature start limit",
                native_min_value=0.0,
                native_max_value=25.0,
                native_step=1.0,
                native_unit_of_measurement=UnitOfTemperature.CELSIUS,
                device_class=NumberDeviceClass.TEMPERATURE,
                icon="mdi:thermometer-chevron-down",
                mode=NumberMode.BOX,
                always_create=True,
            ),
            SwegonModbusNumberDescription(
                key="summer_cooling_room_temp_limit",
                name="summer cooling room temperature limit",
                native_min_value=0.0,
                native_max_value=35.0,
                native_step=1.0,
                native_unit_of_measurement=UnitOfTemperature.CELSIUS,
                device_class=NumberDeviceClass.TEMPERATURE,
                icon="mdi:home-thermometer",
                mode=NumberMode.BOX,
                always_create=True,
            ),
            SwegonModbusNumberDescription(
                key="summer_cooling_min_supply_limit",
                name="summer cooling minimum supply temperature limit",
                native_min_value=10.0,
                native_max_value=25.0,
                native_step=1.0,
                native_unit_of_measurement=UnitOfTemperature.CELSIUS,
                device_class=NumberDeviceClass.TEMPERATURE,
                icon="mdi:thermometer-low",
                mode=NumberMode.BOX,
                always_create=True,
            ),
            SwegonModbusNumberDescription(
                key="summer_cooling_boost_room_limit",
                name="summer cooling boost room temperature limit",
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
                name="summer cooling full boost room temperature limit",
                native_min_value=18.0,
                native_max_value=40.0,
                native_step=1.0,
                native_unit_of_measurement=UnitOfTemperature.CELSIUS,
                device_class=NumberDeviceClass.TEMPERATURE,
                icon="mdi:fan-alert",
                mode=NumberMode.BOX,
            ),
            SwegonModbusNumberDescription(
                key="smart_control_offset",
                name="smart control ventilation offset",
                native_min_value=-100.0,
                native_max_value=100.0,
                native_step=5.0,
                native_unit_of_measurement=PERCENTAGE,
                icon="mdi:tune",
                mode=NumberMode.SLIDER,
            ),
            SwegonModbusNumberDescription(
                key="fireplace_run_time",
                name="fireplace function run time",
                native_min_value=0.0,
                native_max_value=60.0,
                native_step=1.0,
                native_unit_of_measurement=UnitOfTime.MINUTES,
                icon="mdi:fireplace",
                mode=NumberMode.BOX,
            ),
            SwegonModbusNumberDescription(
                key="travelling_speed_drop",
                name="travelling mode speed drop",
                native_min_value=0.0,
                native_max_value=20.0,
                native_step=1.0,
                native_unit_of_measurement=PERCENTAGE,
                mode=NumberMode.BOX,
            ),
            SwegonModbusNumberDescription(
                key="travelling_temp_drop",
                name="travelling mode temperature drop",
                native_min_value=0.0,
                native_max_value=10.0,
                native_step=1.0,
                native_unit_of_measurement=UnitOfTemperature.CELSIUS,
                device_class=NumberDeviceClass.TEMPERATURE,
                mode=NumberMode.BOX,
            ),
            SwegonModbusNumberDescription(
                key="away_temp_drop",
                name="away mode temperature drop",
                native_min_value=0.0,
                native_max_value=10.0,
                native_step=1.0,
                native_unit_of_measurement=UnitOfTemperature.CELSIUS,
                device_class=NumberDeviceClass.TEMPERATURE,
                mode=NumberMode.BOX,
            ),
            SwegonModbusNumberDescription(
                key="auto_rh_boost_limit",
                name="auto RH boost limit",
                native_min_value=0.0,
                native_max_value=50.0,
                native_step=1.0,
                native_unit_of_measurement=PERCENTAGE,
                mode=NumberMode.BOX,
            ),
            SwegonModbusNumberDescription(
                key="auto_rh_full_boost_limit",
                name="auto RH full boost limit",
                native_min_value=0.0,
                native_max_value=50.0,
                native_step=1.0,
                native_unit_of_measurement=PERCENTAGE,
                mode=NumberMode.BOX,
            ),
            SwegonModbusNumberDescription(
                key="auto_aq_boost_limit",
                name="auto air quality boost limit",
                native_min_value=0.0,
                native_max_value=2000.0,
                native_step=50.0,
                native_unit_of_measurement=CONCENTRATION_PARTS_PER_MILLION,
                mode=NumberMode.BOX,
            ),
            SwegonModbusNumberDescription(
                key="heating_fresh_air_limit",
                name="heating fresh air limit",
                native_min_value=-50.0,
                native_max_value=50.0,
                native_step=1.0,
                native_unit_of_measurement=UnitOfTemperature.CELSIUS,
                device_class=NumberDeviceClass.TEMPERATURE,
                mode=NumberMode.BOX,
            ),
        )
        for d in casa_numbers:
            if d.always_create or d.key in coordinator.data:
                descriptions.append(d)

    async_add_entities([SwegonModbusNumberEntity(coordinator, d) for d in descriptions])


class SwegonModbusNumberEntity(SwegonBaseEntity, NumberEntity):
    def __init__(
        self,
        coordinator: SwegonModbusCoordinator,
        description: SwegonModbusNumberDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{DOMAIN}_{coordinator.entry.entry_id}_{description.key}_num"

    @property
    def native_value(self) -> float | None:
        val = self.coordinator.data.get(self.entity_description.key)
        return float(val) if val is not None else None

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_write_register_value(
            self.entity_description.key, value
        )
