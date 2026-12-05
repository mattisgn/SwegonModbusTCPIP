"""Sensors aligned with the hjemmeautomasjon.no Swegon CASA Modbus naming convention."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    CONCENTRATION_PARTS_PER_MILLION,
    PERCENTAGE,
    UnitOfPower,
    UnitOfPressure,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CASA_MODELS,
    CASA_SPEED_STATE_TEXT,
    CASA_UNIT_STATE_TEXT,
    DOMAIN,
    GOLD_OPERATION_LEVEL_TEXT,
)
from .coordinator import SwegonModbusCoordinator
from .entity import SwegonBaseEntity


@dataclass(frozen=True, kw_only=True)
class SwegonModbusSensorDescription(SensorEntityDescription):
    data_key: str | None = None
    always_create: bool = False
    raw_numeric: bool = False


SENSORS: tuple[SwegonModbusSensorDescription, ...] = (
    # --- Temperatures (Exact hjemmeautomasjon.no names) ---
    SwegonModbusSensorDescription(
        key="fresh_air_temp",
        translation_key="fresh_air_temp",
        name="fresh air temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="supply_before_reheater_temp",
        translation_key="supply_before_reheater_temp",
        name="supply air before re-heater temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="supply_temp",
        translation_key="supply_temp",
        name="heated supply air temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="extract_temp",
        translation_key="extract_temp",
        name="extract air temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="exhaust_temp",
        translation_key="exhaust_temp",
        name="exhaust air temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="room_temp",
        name="room temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="panel1_temp",
        name="user panel 1 temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SwegonModbusSensorDescription(
        key="panel2_temp",
        name="user panel 2 temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SwegonModbusSensorDescription(
        key="water_radiator_temp",
        name="water radiator temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SwegonModbusSensorDescription(
        key="preheater_temp",
        name="pre-heater temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SwegonModbusSensorDescription(
        key="room_ctrl_supply_sp",
        name="room controller supply setpoint",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
    ),

    # --- Humidity & Air Quality (Exact hjemmeautomasjon.no names) ---
    SwegonModbusSensorDescription(
        key="air_rh",
        name="air RH",
        native_unit_of_measurement=PERCENTAGE,
        device_class=SensorDeviceClass.HUMIDITY,
        state_class=SensorStateClass.MEASUREMENT,
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="air_ah",
        name="air AH",
        native_unit_of_measurement="g/m³",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:water-percent",
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="air_ah_setpoint",
        name="air AH setpoint",
        native_unit_of_measurement="g/m³",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:water-check",
    ),
    SwegonModbusSensorDescription(
        key="co2_filtered",
        name="CO2 filtered",
        native_unit_of_measurement=CONCENTRATION_PARTS_PER_MILLION,
        device_class=SensorDeviceClass.CO2,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SwegonModbusSensorDescription(
        key="co2_unfiltered",
        name="CO2 unfiltered",
        native_unit_of_measurement=CONCENTRATION_PARTS_PER_MILLION,
        device_class=SensorDeviceClass.CO2,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SwegonModbusSensorDescription(
        key="air_voc",
        name="air VOC",
        native_unit_of_measurement=CONCENTRATION_PARTS_PER_MILLION,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:air-purifier",
    ),

    # --- Fans, RPM, Airflow & Pressure ---
    SwegonModbusSensorDescription(
        key="supply_fan_rpm",
        name="supply fan RPM",
        native_unit_of_measurement="rpm",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:fan-chevron-up",
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="exhaust_fan_rpm",
        name="extract fan RPM",
        native_unit_of_measurement="rpm",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:fan-chevron-down",
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="supply_fan_speed",
        translation_key="supply_fan_speed",
        name="supply fan speed",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:fan",
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="exhaust_fan_speed",
        translation_key="exhaust_fan_speed",
        name="extract fan speed",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:fan",
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="supply_airflow",
        translation_key="supply_airflow",
        name="supply air flow",
        native_unit_of_measurement="l/s",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:weather-windy",
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="exhaust_airflow",
        translation_key="exhaust_airflow",
        name="exhaust air flow",
        native_unit_of_measurement="l/s",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:weather-windy",
    ),
    SwegonModbusSensorDescription(
        key="rotor_rpm",
        translation_key="rotor_rpm",
        name="rotor RPM",
        native_unit_of_measurement="rpm",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:rotate-3d-variant",
    ),
    SwegonModbusSensorDescription(
        key="supply_duct_pressure",
        name="supply duct pressure",
        native_unit_of_measurement=UnitOfPressure.PA,
        device_class=SensorDeviceClass.PRESSURE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SwegonModbusSensorDescription(
        key="exhaust_duct_pressure",
        name="exhaust duct pressure",
        native_unit_of_measurement=UnitOfPressure.PA,
        device_class=SensorDeviceClass.PRESSURE,
        state_class=SensorStateClass.MEASUREMENT,
    ),

    # --- Heat Recovery & Heating Power ---
    SwegonModbusSensorDescription(
        key="temp_lift",
        translation_key="temp_lift",
        name="heat exchanger temperature lift",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:thermometer-chevron-up",
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="hx_efficiency",
        translation_key="hx_efficiency",
        name="heat exchanger efficiency",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:leaf-circle-outline",
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="heat_recovery_power",
        translation_key="heat_recovery_power",
        name="recovered heat power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:fire-circle",
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="supply_power_output",
        name="re-heater output",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:radiator",
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="reheat_power_est",
        name="re-heater estimated power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:heating-coil",
    ),
    SwegonModbusSensorDescription(
        key="preheater_output",
        name="pre-heater output",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:radiator",
    ),
    SwegonModbusSensorDescription(
        key="hx_bypass_position",
        name="heat exchanger bypass position",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:valve",
    ),

    # --- Regulation Diagnostics ---
    SwegonModbusSensorDescription(
        key="auto_rh_output",
        name="auto RH control output",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:water-sync",
    ),
    SwegonModbusSensorDescription(
        key="auto_aq_output",
        name="auto air quality control output",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:air-filter",
    ),
    SwegonModbusSensorDescription(
        key="auto_temp_boost_output",
        name="auto temperature boost output",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SwegonModbusSensorDescription(
        key="smart_control_status",
        name="smart control output",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SwegonModbusSensorDescription(
        key="defrost_supply_limit",
        name="defrost supply limit",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SwegonModbusSensorDescription(
        key="defrost_exhaust_forcing",
        name="defrost exhaust forcing",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
    ),

    # --- State & Numerical Registers (Exact hjemmeautomasjon.no names) ---
    SwegonModbusSensorDescription(
        key="unit_state",
        name="unit state",
        icon="mdi:information-outline",
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="unit_state_numerical",
        data_key="unit_state",
        name="unit state numerical",
        icon="mdi:numeric",
        raw_numeric=True,
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="speed_state",
        name="ventilation speed state",
        icon="mdi:fan-speed-2",
    ),
    SwegonModbusSensorDescription(
        key="operating_mode_numerical",
        data_key="operating_mode",
        name="operating mode numerical",
        icon="mdi:numeric",
        raw_numeric=True,
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="summer_night_cooling_control_numerical",
        data_key="summer_night_cooling_control",
        name="summer night cooling control numerical",
        icon="mdi:numeric",
        raw_numeric=True,
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="boost_time_left",
        name="boost time left",
        native_unit_of_measurement=UnitOfTime.MINUTES,
        icon="mdi:timer-outline",
    ),
    SwegonModbusSensorDescription(
        key="service_hours_left",
        name="hours to next service",
        native_unit_of_measurement=UnitOfTime.HOURS,
        icon="mdi:wrench-clock",
    ),
    SwegonModbusSensorDescription(
        key="active_alarm_descriptions",
        name="active alarm details",
        icon="mdi:alert-outline",
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="active_alarms_bits",
        name="active alarms bitwise",
        icon="mdi:code-braces",
    ),
    SwegonModbusSensorDescription(
        key="info_alarms_bits",
        name="unconfirmed info bitwise",
        icon="mdi:code-braces",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: SwegonModbusCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[SwegonModbusSensorEntity] = []
    for desc in SENSORS:
        lookup = desc.data_key or desc.key
        if desc.always_create or (
            lookup in coordinator.data and coordinator.data.get(lookup) is not None
        ):
            entities.append(SwegonModbusSensorEntity(coordinator, desc))
    async_add_entities(entities)


class SwegonModbusSensorEntity(SwegonBaseEntity, SensorEntity):
    def __init__(
        self,
        coordinator: SwegonModbusCoordinator,
        description: SwegonModbusSensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._lookup_key = description.data_key or description.key
        self._attr_unique_id = f"{DOMAIN}_{coordinator.entry.entry_id}_{description.key}"

    @property
    def native_value(self) -> float | int | str | None:
        val = self.coordinator.data.get(self._lookup_key)
        if val is None:
            return None
        if self.entity_description.raw_numeric:
            return int(val)
        if self.entity_description.key == "unit_state":
            if self.coordinator.model in CASA_MODELS:
                return CASA_UNIT_STATE_TEXT.get(int(val), f"Code {val}")
            return GOLD_OPERATION_LEVEL_TEXT.get(int(val), f"Code {val}")
        if self.entity_description.key == "speed_state":
            return CASA_SPEED_STATE_TEXT.get(int(val), f"Mode {val}")
        return val

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.key == "supply_airflow":
            return {
                "estimated_from_fan_pct": bool(
                    self.coordinator.data.get("supply_airflow_estimated", False)
                )
            }
        return None
