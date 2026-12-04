"""Sensors for Swegon GOLD and CASA (temperatures, flows, efficiency, heat recovery)."""
from __future__ import annotations

from dataclasses import dataclass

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
    REVOLUTIONS_PER_MINUTE,
    UnitOfPower,
    UnitOfPressure,
    UnitOfTemperature,
    UnitOfVolumeFlowRate,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, GOLD_OPERATION_LEVEL_TEXT, MODELS
from .coordinator import SwegonDataUpdateCoordinator


@dataclass(frozen=True, kw_only=True)
class SwegonSensorDescription(SensorEntityDescription):
    """Describes a Swegon sensor."""

    always_create: bool = False


FLOW_UNIT = (
    UnitOfVolumeFlowRate.LITERS_PER_SECOND
    if hasattr(UnitOfVolumeFlowRate, "LITERS_PER_SECOND")
    else "l/s"
)

SENSORS: tuple[SwegonSensorDescription, ...] = (
    SwegonSensorDescription(
        key="outdoor_temp",
        name="Utetemperatur",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        always_create=True,
    ),
    SwegonSensorDescription(
        key="sa_temp",
        name="Tilluftstemperatur",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        always_create=True,
    ),
    SwegonSensorDescription(
        key="sa_temp_before_reheat",
        name="Tilluft före eftervärmare",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SwegonSensorDescription(
        key="ea_temp",
        name="Frånluftstemperatur",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        always_create=True,
    ),
    SwegonSensorDescription(
        key="exhaust_temp",
        name="Avluftstemperatur",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        always_create=True,
    ),
    SwegonSensorDescription(
        key="room_temp",
        name="Rumstemperatur",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SwegonSensorDescription(
        key="temp_lift",
        name="Temperaturhöjning värmeväxlare",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:thermometer-chevron-up",
        always_create=True,
    ),
    SwegonSensorDescription(
        key="hx_efficiency",
        name="Verkningsgrad",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:leaf-circle-outline",
        always_create=True,
    ),
    SwegonSensorDescription(
        key="heat_recovery_power",
        name="Återvunnen värmeeffekt",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:fire-circle",
        always_create=True,
    ),
    SwegonSensorDescription(
        key="sa_airflow",
        name="Tilluftsflöde",
        native_unit_of_measurement=FLOW_UNIT,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:weather-windy",
        always_create=True,
    ),
    SwegonSensorDescription(
        key="ea_airflow",
        name="Frånluftsflöde",
        native_unit_of_measurement=FLOW_UNIT,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:weather-windy",
    ),
    SwegonSensorDescription(
        key="sa_fan_level",
        name="Tilluftsfläkt",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:fan",
    ),
    SwegonSensorDescription(
        key="ea_fan_level",
        name="Frånluftsfläkt",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:fan",
    ),
    SwegonSensorDescription(
        key="sa_fan_rpm",
        name="Tilluftsfläkt varvtal",
        native_unit_of_measurement=REVOLUTIONS_PER_MINUTE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:fan-chevron-up",
    ),
    SwegonSensorDescription(
        key="ea_fan_rpm",
        name="Frånluftsfläkt varvtal",
        native_unit_of_measurement=REVOLUTIONS_PER_MINUTE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:fan-chevron-down",
    ),
    SwegonSensorDescription(
        key="sa_filter_pressure",
        name="Filtertryck tilluft",
        native_unit_of_measurement=UnitOfPressure.PA,
        device_class=SensorDeviceClass.PRESSURE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:air-filter",
    ),
    SwegonSensorDescription(
        key="ea_filter_pressure",
        name="Filtertryck frånluft",
        native_unit_of_measurement=UnitOfPressure.PA,
        device_class=SensorDeviceClass.PRESSURE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:air-filter",
    ),
    SwegonSensorDescription(
        key="hx_output",
        name="Värmeväxlare styrsignal",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:autorenew",
    ),
    SwegonSensorDescription(
        key="reheat_regulator",
        name="Eftervärme styrsignal",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:radiator",
    ),
    SwegonSensorDescription(
        key="sfp",
        name="SFP-tal",
        native_unit_of_measurement="kW/(m³/s)",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:lightning-bolt-outline",
    ),
    SwegonSensorDescription(
        key="ea_humidity",
        name="Relativ luftfuktighet",
        native_unit_of_measurement=PERCENTAGE,
        device_class=SensorDeviceClass.HUMIDITY,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SwegonSensorDescription(
        key="co2_level",
        name="Koldioxidhalt",
        native_unit_of_measurement=CONCENTRATION_PARTS_PER_MILLION,
        device_class=SensorDeviceClass.CO2,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SwegonSensorDescription(
        key="operation_level",
        name="Driftstatus",
        icon="mdi:information-outline",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Swegon sensors."""
    coordinator: SwegonDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[SwegonSensorEntity] = []
    for desc in SENSORS:
        if desc.always_create or desc.key in coordinator.data:
            entities.append(SwegonSensorEntity(coordinator, desc))
    async_add_entities(entities)


class SwegonSensorEntity(CoordinatorEntity[SwegonDataUpdateCoordinator], SensorEntity):
    """Representation of a Swegon Modbus sensor."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: SwegonDataUpdateCoordinator,
        description: SwegonSensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.entry.entry_id)},
            name=coordinator.device_name,
            manufacturer="Swegon",
            model=MODELS.get(coordinator.model, coordinator.model),
        )

    @property
    def native_value(self) -> float | int | str | None:
        val = self.coordinator.data.get(self.entity_description.key)
        if self.entity_description.key == "operation_level" and val is not None:
            return GOLD_OPERATION_LEVEL_TEXT.get(int(val), f"Kod {val}")
        return val
