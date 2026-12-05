"""English select entities for Swegon Operating Mode, Night Cooling & Auto Controls."""
from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CASA_AUTO_SENSOR_MODES,
    CASA_HEATING_MODES,
    CASA_MODELS,
    CASA_OPERATING_MODES,
    CASA_SUMMER_COOLING_MODES,
    CASA_TEMP_CTRL_METHODS,
    DOMAIN,
    GOLD_OPERATING_MODES,
    MODELS,
)
from .coordinator import SwegonModbusCoordinator


@dataclass(frozen=True, kw_only=True)
class SwegonSelectDescription(SelectEntityDescription):
    options_map: dict[int, str]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: SwegonModbusCoordinator = hass.data[DOMAIN][entry.entry_id]
    is_casa = coordinator.model in CASA_MODELS

    descs: list[SwegonSelectDescription] = [
        SwegonSelectDescription(
            key="operating_mode",
            translation_key="operating_mode",
            name="Operating Mode",
            icon="mdi:fan-auto",
            options_map=CASA_OPERATING_MODES if is_casa else GOLD_OPERATING_MODES,
        )
    ]

    if is_casa:
        casa_selects = (
            SwegonSelectDescription(
                key="summer_night_cooling_control",
                translation_key="summer_night_cooling_control",
                name="Summer Night Cooling Control",
                icon="mdi:weather-night",
                options_map=CASA_SUMMER_COOLING_MODES,
            ),
            SwegonSelectDescription(
                key="summer_night_cooling_boost_control",
                translation_key="summer_night_cooling_boost_control",
                name="Summer Night Cooling Boost Control",
                icon="mdi:weather-night-partly-cloudy",
                options_map=CASA_SUMMER_COOLING_MODES,
            ),
            SwegonSelectDescription(
                key="auto_rh_control",
                translation_key="auto_rh_control",
                name="Auto Humidity Control",
                icon="mdi:water-percent",
                options_map=CASA_AUTO_SENSOR_MODES,
            ),
            SwegonSelectDescription(
                key="auto_aq_control",
                translation_key="auto_aq_control",
                name="Auto Air Quality Control",
                icon="mdi:air-purifier",
                options_map=CASA_AUTO_SENSOR_MODES,
            ),
            SwegonSelectDescription(
                key="temp_controller_method",
                translation_key="temp_controller_method",
                name="Temperature Controller Method",
                icon="mdi:thermostat-cog",
                options_map=CASA_TEMP_CTRL_METHODS,
            ),
            SwegonSelectDescription(
                key="heating_mode",
                translation_key="heating_mode",
                name="Heating Mode",
                icon="mdi:thermometer-lines",
                options_map=CASA_HEATING_MODES,
            ),
        )
        for d in casa_selects:
            if d.key == "heating_mode":
                if (coordinator.data.get("heating_mode") or 0) > 0:
                    descs.append(d)
            elif d.key in coordinator.data:
                descs.append(d)

    async_add_entities([SwegonModbusSelectEntity(coordinator, d) for d in descs])


class SwegonModbusSelectEntity(
    CoordinatorEntity[SwegonModbusCoordinator], SelectEntity
):
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: SwegonModbusCoordinator,
        description: SwegonSelectDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._map = description.options_map
        self._rev = {v: k for k, v in self._map.items()}
        self._attr_options = list(self._map.values())
        self._attr_unique_id = f"{DOMAIN}_{coordinator.entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.entry.entry_id)},
            name=coordinator.device_name,
            manufacturer="Swegon",
            model=coordinator.detected_hw_model or MODELS.get(coordinator.model, coordinator.model),
            sw_version=coordinator.detected_fw_version,
        )

    @property
    def current_option(self) -> str | None:
        raw = self.coordinator.data.get(self.entity_description.key)
        return None if raw is None else self._map.get(int(raw))

    async def async_select_option(self, option: str) -> None:
        if option in self._rev:
            await self.coordinator.async_write_register_value(
                self.entity_description.key, float(self._rev[option])
            )
