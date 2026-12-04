"""Number entities for Swegon Modbus TCP/IP setpoints (temperature and airflow)."""
from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MODEL_CASA, MODELS
from .coordinator import SwegonModbusCoordinator


@dataclass(frozen=True, kw_only=True)
class SwegonModbusNumberDescription(NumberEntityDescription):
    """Number description."""


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up writable number entities."""
    coordinator: SwegonModbusCoordinator = hass.data[DOMAIN][entry.entry_id]
    is_casa = coordinator.model == MODEL_CASA

    descriptions: list[SwegonModbusNumberDescription] = [
        SwegonModbusNumberDescription(
            key="target_temp_setpoint",
            name="Temperaturbörvärde",
            native_min_value=16.0 if is_casa else 12.0,
            native_max_value=25.0 if is_casa else 30.0,
            native_step=1.0 if is_casa else 0.5,
            native_unit_of_measurement=UnitOfTemperature.CELSIUS,
            device_class=NumberDeviceClass.TEMPERATURE,
            mode=NumberMode.BOX,
        ),
    ]

    if not is_casa:
        for key, title in (
            ("sa_low_airflow_sp", "Tilluft lågfart börvärde"),
            ("ea_low_airflow_sp", "Frånluft lågfart börvärde"),
            ("sa_high_airflow_sp", "Tilluft högfart börvärde"),
            ("ea_high_airflow_sp", "Frånluft högfart börvärde"),
        ):
            if key in coordinator.data:
                descriptions.append(
                    SwegonModbusNumberDescription(
                        key=key,
                        name=title,
                        native_min_value=10.0,
                        native_max_value=5000.0,
                        native_step=1.0,
                        native_unit_of_measurement="l/s",
                        icon="mdi:tune-vertical",
                        mode=NumberMode.BOX,
                    )
                )

    async_add_entities([SwegonModbusNumberEntity(coordinator, d) for d in descriptions])


class SwegonModbusNumberEntity(
    CoordinatorEntity[SwegonModbusCoordinator], NumberEntity
):
    """Writable Swegon Modbus setpoint entity."""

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
            manufacturer="Swegon (Modbus TCP/IP)",
            model=MODELS.get(coordinator.model, coordinator.model),
        )

    @property
    def native_value(self) -> float | None:
        val = self.coordinator.data.get(self.entity_description.key)
        return float(val) if val is not None else None

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_write_register_value(
            self.entity_description.key, value
        )
