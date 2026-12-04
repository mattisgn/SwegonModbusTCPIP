"""English button entities for Swegon alarm/filter/service confirmations."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CASA_MODELS, DOMAIN, MODELS
from .coordinator import SwegonModbusCoordinator

CASA_BUTTONS: tuple[ButtonEntityDescription, ...] = (
    ButtonEntityDescription(
        key="reset_all_info_alarms",
        translation_key="reset_all_info_alarms",
        name="Reset All Info Alarms",
        icon="mdi:bell-cancel-outline",
    ),
    ButtonEntityDescription(
        key="confirm_filter_guard",
        translation_key="confirm_filter_guard",
        name="Confirm Filter Guard",
        icon="mdi:air-filter",
    ),
    ButtonEntityDescription(
        key="confirm_service_timer",
        translation_key="confirm_service_timer",
        name="Confirm Service Timer",
        icon="mdi:wrench-check-outline",
    ),
)

GOLD_BUTTONS: tuple[ButtonEntityDescription, ...] = (
    ButtonEntityDescription(
        key="reset_all_info_alarms",
        translation_key="reset_all_info_alarms",
        name="Reset Active Alarms",
        icon="mdi:bell-cancel-outline",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: SwegonModbusCoordinator = hass.data[DOMAIN][entry.entry_id]
    descs = CASA_BUTTONS if coordinator.model in CASA_MODELS else GOLD_BUTTONS
    async_add_entities([SwegonModbusButtonEntity(coordinator, d) for d in descs])


class SwegonModbusButtonEntity(
    CoordinatorEntity[SwegonModbusCoordinator], ButtonEntity
):
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: SwegonModbusCoordinator,
        description: ButtonEntityDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{DOMAIN}_{coordinator.entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.entry.entry_id)},
            name=coordinator.device_name,
            manufacturer="Swegon",
            model=coordinator.detected_hw_model or MODELS.get(coordinator.model, coordinator.model),
            sw_version=coordinator.detected_fw_version,
        )

    async def async_press(self) -> None:
        await self.coordinator.async_press_action(self.entity_description.key)
