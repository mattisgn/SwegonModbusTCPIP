"""Button entities for Swegon alarm/filter/service confirmations."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CASA_MODELS, DOMAIN
from .coordinator import SwegonModbusCoordinator
from .entity import SwegonBaseEntity

CASA_BUTTONS: tuple[ButtonEntityDescription, ...] = (
    ButtonEntityDescription(
        key="reset_all_info_alarms",
        translation_key="reset_all_info_alarms",
        name="reset all info alarms",
        icon="mdi:bell-cancel-outline",
    ),
    ButtonEntityDescription(
        key="confirm_filter_guard",
        translation_key="confirm_filter_guard",
        name="confirm filter guard",
        icon="mdi:air-filter",
    ),
    ButtonEntityDescription(
        key="confirm_service_timer",
        translation_key="confirm_service_timer",
        name="confirm service timer",
        icon="mdi:wrench-check-outline",
    ),
)

GOLD_BUTTONS: tuple[ButtonEntityDescription, ...] = (
    ButtonEntityDescription(
        key="reset_all_info_alarms",
        translation_key="reset_all_info_alarms",
        name="reset active alarms",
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


class SwegonModbusButtonEntity(SwegonBaseEntity, ButtonEntity):
    def __init__(
        self,
        coordinator: SwegonModbusCoordinator,
        description: ButtonEntityDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{DOMAIN}_{coordinator.entry.entry_id}_{description.key}"

    async def async_press(self) -> None:
        await self.coordinator.async_press_action(self.entity_description.key)
