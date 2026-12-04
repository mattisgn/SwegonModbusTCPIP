"""English sensors covering Swegon CASA Smart SCB 3.0/3.1+ & GOLD registers."""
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
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CASA_MODELS,
    CASA_SPEED_STATE_TEXT,
    CASA_UNIT_STATE_TEXT,
    DOMAIN,
    GOLD_OPERATION_LEVEL_TEXT,
    MODELS,
)
from .coordinator import SwegonModbusCoordinator


@dataclass(frozen=True, kw_only=True)
class SwegonModbusSensorDescription(SensorEntityDescription):
    data_key: str | None = None
    always_create: bool = False
    raw_numeric: bool = False


SENSORS: tuple[SwegonModbusSensorDescription, ...] = (
    # --- Temperatures ---
    SwegonModbusSensorDescription(
        key="fresh_air_temp",
        translation_key="fresh_air_temp",
        name="Fresh Air Temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="supply_before_reheater_temp",
        translation_key="supply_before_reheater_temp",
        name="Supply Air Before Re-Heater Temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="supply_temp",
        translation_key="supply_temp",
        name="Supply Air Temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="extract_temp",
        translation_key="extract_temp",
        name="Extract Air Temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="exhaust_temp",
        translation_key="exhaust_temp",
        name="Exhaust Air Temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="room_temp",
        name="Room Temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SwegonModbusSensorDescription(
        key="panel1_temp",
        name="User Panel 1 Temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SwegonModbusSensorDescription(
        key="panel2_temp",
        name="User Panel 2 Temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SwegonModbusSensorDescription(
        key="water_radiator_temp",
        name="Water Radiator Temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SwegonModbusSensorDescription(
        key="preheater_temp",
        name="Pre-Heater Temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SwegonModbusSensorDescription(
        key="room_ctrl_supply_sp",
        name="Room Controller Supply Setpoint",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
    ),

    # --- Heat Recovery & Power ---
    SwegonModbusSensorDescription(
        key="temp_lift",
        translation_key="temp_lift",
        name="Heat Exchanger Temperature Lift",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:thermometer-chevron-up",
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="hx_efficiency",
        translation_key="hx_efficiency",
        name="Heat Exchanger Efficiency",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:leaf-circle-outline",
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="heat_recovery_power",
        translation_key="heat_recovery_power",
        name="Recovered Heat Power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:fire-circle",
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="supply_power_output",
        name="Re-Heater Output",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:radiator",
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="reheat_power_est",
        name="Re-Heater Estimated Power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:heating-coil",
    ),
    SwegonModbusSensorDescription(
        key="preheater_output",
        name="Pre-Heater Output",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:radiator",
    ),
    SwegonModbusSensorDescription(
        key="hx_bypass_position",
        name="Heat Exchanger Bypass Position",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:valve",
    ),

    # --- Humidity & Air Quality ---
    SwegonModbusSensorDescription(
        key="air_rh",
        name="Air Relative Humidity",
        native_unit_of_measurement=PERCENTAGE,
        device_class=SensorDeviceClass.HUMIDITY,
        state_class=SensorStateClass.MEASUREMENT,
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="air_ah",
        name="Air Absolute Humidity",
        native_unit_of_measurement="g/m³",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:water-percent",
    ),
    SwegonModbusSensorDescription(
        key="air_ah_setpoint",
        name="Absolute Humidity Setpoint",
        native_unit_of_measurement="g/m³",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:water-check",
    ),
    SwegonModbusSensorDescription(
        key="co2_filtered",
        name="CO2 Filtered",
        native_unit_of_measurement=CONCENTRATION_PARTS_PER_MILLION,
        device_class=SensorDeviceClass.CO2,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SwegonModbusSensorDescription(
        key="co2_unfiltered",
        name="CO2 Unfiltered",
        native_unit_of_measurement=CONCENTRATION_PARTS_PER_MILLION,
        device_class=SensorDeviceClass.CO2,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SwegonModbusSensorDescription(
        key="air_voc",
        name="Air Quality VOC",
        native_unit_of_measurement=CONCENTRATION_PARTS_PER_MILLION,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:air-purifier",
    ),

    # --- Airflow, Pressure & Fans ---
    SwegonModbusSensorDescription(
        key="supply_airflow",
        translation_key="supply_airflow",
        name="Supply Air Flow",
        native_unit_of_measurement="l/s",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:weather-windy",
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="exhaust_airflow",
        translation_key="exhaust_airflow",
        name="Exhaust Air Flow",
        native_unit_of_measurement="l/s",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:weather-windy",
    ),
    SwegonModbusSensorDescription(
        key="supply_fan_speed",
        translation_key="supply_fan_speed",
        name="Supply Fan Speed",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:fan",
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="exhaust_fan_speed",
        translation_key="exhaust_fan_speed",
        name="Exhaust Fan Speed",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:fan",
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="supply_fan_rpm",
        name="Supply Fan RPM",
        native_unit_of_measurement="rpm",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:fan-chevron-up",
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="exhaust_fan_rpm",
        name="Exhaust Fan RPM",
        native_unit_of_measurement="rpm",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:fan-chevron-down",
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="rotor_rpm",
        translation_key="rotor_rpm",
        name="Rotor RPM",
        native_unit_of_measurement="rpm",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:rotate-3d-variant",
    ),
    SwegonModbusSensorDescription(
        key="supply_duct_pressure",
        name="Supply Duct Pressure",
        native_unit_of_measurement=UnitOfPressure.PA,
        device_class=SensorDeviceClass.PRESSURE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SwegonModbusSensorDescription(
        key="exhaust_duct_pressure",
        name="Exhaust Duct Pressure",
        native_unit_of_measurement=UnitOfPressure.PA,
        device_class=SensorDeviceClass.PRESSURE,
        state_class=SensorStateClass.MEASUREMENT,
    ),

    # --- Regulation Diagnostics ---
    SwegonModbusSensorDescription(
        key="auto_rh_output",
        name="Auto RH Control Output",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:water-sync",
    ),
    SwegonModbusSensorDescription(
        key="auto_aq_output",
        name="Auto Air Quality Control Output",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:air-filter",
    ),
    SwegonModbusSensorDescription(
        key="auto_temp_boost_output",
        name="Auto Temperature Boost Output",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SwegonModbusSensorDescription(
        key="smart_control_status",
        name="Smart Control Output",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SwegonModbusSensorDescription(
        key="defrost_supply_limit",
        name="Defrost Supply Limit",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SwegonModbusSensorDescription(
        key="defrost_exhaust_forcing",
        name="Defrost Exhaust Forcing",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
    ),

    # --- State, Numerical Registers, Timers & Alarms ---
    SwegonModbusSensorDescription(
        key="unit_state",
        name="Unit State",
        icon="mdi:information-outline",
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="unit_state_numerical",
        data_key="unit_state",
        name="Unit State Numerical",
        icon="mdi:numeric",
        raw_numeric=True,
    ),
    SwegonModbusSensorDescription(
        key="speed_state",
        name="Ventilation Speed State",
        icon="mdi:fan-speed-2",
    ),
    SwegonModbusSensorDescription(
        key="operating_mode_numerical",
        data_key="operating_mode",
        name="Operating Mode Numerical",
        icon="mdi:numeric",
        raw_numeric=True,
    ),
    SwegonModbusSensorDescription(
        key="summer_night_cooling_control_numerical",
        data_key="summer_night_cooling_control",
        name="Summer Night Cooling Control Numerical",
        icon="mdi:numeric",
        raw_numeric=True,
    ),
    SwegonModbusSensorDescription(
        key="boost_time_left",
        name="Boost Time Remaining",
        native_unit_of_measurement=UnitOfTime.MINUTES,
        icon="mdi:timer-outline",
    ),
    SwegonModbusSensorDescription(
        key="service_hours_left",
        name="Hours to Next Service",
        native_unit_of_measurement=UnitOfTime.HOURS,
        icon="mdi:wrench-clock",
    ),
    SwegonModbusSensorDescription(
        key="active_alarm_descriptions",
        name="Active Alarm Details",
        icon="mdi:alert-outline",
        always_create=True,
    ),
    SwegonModbusSensorDescription(
        key="active_alarms_bits",
        name="Active Alarms Bitmask",
        icon="mdi:code-braces",
    ),
    SwegonModbusSensorDescription(
        key="info_alarms_bits",
        name="Unconfirmed Info Alarms Bitmask",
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


class SwegonModbusSensorEntity(
    CoordinatorEntity[SwegonModbusCoordinator], SensorEntity
):
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: SwegonModbusCoordinator,
        description: SwegonModbusSensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._lookup_key = description.data_key or description.key
        self._attr_unique_id = f"{DOMAIN}_{coordinator.entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.entry.entry_id)},
            name=coordinator.device_name,
            manufacturer="Swegon",
            model=coordinator.detected_hw_model or MODELS.get(coordinator.model, coordinator.model),
            sw_version=coordinator.detected_fw_version,
        )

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
