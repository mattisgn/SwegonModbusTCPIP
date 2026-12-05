"""Base entity keeping cached values available while new blocks are fetched."""
from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MODELS
from .coordinator import SwegonModbusCoordinator


class SwegonBaseEntity(CoordinatorEntity[SwegonModbusCoordinator]):
    """Base entity that remains available whenever committed in-memory data exists."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: SwegonModbusCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.entry.entry_id)},
            name=coordinator.device_name,
            manufacturer="Swegon",
            model=coordinator.detected_hw_model or MODELS.get(coordinator.model, coordinator.model),
            sw_version=coordinator.detected_fw_version,
        )

    @property
    def available(self) -> bool:
        """Stay available as long as committed cache exists and within failure grace window."""
        if self.coordinator.has_committed_data and self.coordinator.is_within_failure_tolerance:
            return True
        return super().available
