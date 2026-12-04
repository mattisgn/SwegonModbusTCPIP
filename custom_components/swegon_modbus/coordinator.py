"""DataUpdateCoordinator for Swegon Modbus with outdoor decimal fix & heat recovery calc."""
from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_MODEL,
    CONF_OUTDOOR_TEMP_SCALE,
    CONF_PROTOCOL,
    CONF_SCAN_INTERVAL,
    CONF_SLAVE_ID,
    DEFAULT_NAME,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_SLAVE_ID,
    DOMAIN,
    MODEL_CASA,
    MODEL_GOLD_RX,
    OUTDOOR_SCALE_AUTO,
    PROTOCOL_TCP,
    RegisterDef,
    get_register_map,
)
from .modbus_client import SwegonModbusClient

_LOGGER = logging.getLogger(__name__)


class SwegonDataUpdateCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinator polling Swegon registers and computing derived airflow/thermal metrics."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.entry = entry
        cfg = {**entry.data, **entry.options}

        self.device_name: str = cfg.get(CONF_NAME, DEFAULT_NAME)
        self.host: str = cfg[CONF_HOST]
        self.port: int = int(cfg.get(CONF_PORT, DEFAULT_PORT))
        self.protocol: str = cfg.get(CONF_PROTOCOL, PROTOCOL_TCP)
        self.slave_id: int = int(cfg.get(CONF_SLAVE_ID, DEFAULT_SLAVE_ID))
        self.model: str = cfg.get(CONF_MODEL, MODEL_GOLD_RX)
        self.outdoor_temp_scale_cfg: str = str(
            cfg.get(CONF_OUTDOOR_TEMP_SCALE, OUTDOOR_SCALE_AUTO)
        )
        scan_interval = int(cfg.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))

        self.registers: dict[str, RegisterDef] = get_register_map(self.model)
        self.client = SwegonModbusClient(
            host=self.host,
            port=self.port,
            protocol=self.protocol,
            slave_id=self.slave_id,
        )
        self._unsupported_optional: set[str] = set()

        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{self.host}",
            update_interval=timedelta(seconds=scan_interval),
        )

    def _scale_outdoor_temp(self, raw_signed: int, default_scale: float) -> float | None:
        """Apply explicit or auto-corrected decimal scaling for outdoor temperature."""
        if raw_signed in (-32768, 32767):
            return None

        if self.outdoor_temp_scale_cfg != OUTDOOR_SCALE_AUTO:
            scale = float(self.outdoor_temp_scale_cfg)
            val = round(raw_signed * scale, 2)
        else:
            val = round(raw_signed * default_scale, 2)
            # Auto-sanity check if unit uses 0.01 vs 0.1 decimal convention:
            if abs(val) > 65.0 and abs(raw_signed * 0.01) <= 55.0:
                val = round(raw_signed * 0.01, 2)

        if val <= -54.0 or val >= 124.0:
            return None
        return round(val, 1)

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch values from Swegon unit."""
        data: dict[str, Any] = {}
        core_reads_succeeded = 0

        for key, reg in self.registers.items():
            if reg.reg_type == "coil":
                continue
            if key in self._unsupported_optional:
                continue

            try:
                raw = await self.client.async_read_register(reg.reg_type, reg.address)
            except ConnectionError as err:
                if not reg.optional:
                    raise UpdateFailed(
                        f"Kommunikationsfel mot Swegon ({self.host}): {err}"
                    ) from err
                continue

            if raw is None:
                if reg.optional:
                    self._unsupported_optional.add(key)
                continue

            core_reads_succeeded += 1

            if isinstance(raw, bool):
                data[key] = raw
                continue

            decoded = self.client.decode_int(raw, signed=reg.signed)

            if key == "outdoor_temp":
                data[key] = self._scale_outdoor_temp(decoded, reg.scale)
                continue

            # Filter unconnected temperature sensor sentinels (-32768 / -55.00 °C)
            if "temp" in key and key not in (
                "target_temp_setpoint",
                "ea_temp_setpoint",
                "temp_reg_mode",
            ):
                if decoded in (-32768, 32767):
                    data[key] = None
                    continue
                scaled_temp = round(decoded * reg.scale, 1)
                if scaled_temp <= -54.0 or scaled_temp >= 124.0:
                    data[key] = None
                    continue
                if self.model == MODEL_CASA and key == "exhaust_temp" and decoded == 0:
                    data[key] = None
                    continue
                data[key] = scaled_temp
            else:
                val = decoded * reg.scale
                data[key] = round(val, 2) if reg.scale < 1.0 else int(round(val))

        if core_reads_succeeded == 0:
            raise UpdateFailed(f"Inga giltiga Modbus-svar från {self.host}:{self.port}")

        # Fallbacks for GOLD sensors if primary slot is unconnected
        if data.get("outdoor_temp") is None and data.get("ext_outdoor_temp") is not None:
            data["outdoor_temp"] = data["ext_outdoor_temp"]
        if data.get("ea_temp") is None and data.get("ea_reg_temp") is not None:
            data["ea_temp"] = data["ea_reg_temp"]

        # Derived metrics: temperature lift, efficiency, exhaust temp & heat recovery power (W)
        t_oa = data.get("outdoor_temp")
        t_sa = data.get("sa_temp")
        t_ea = data.get("ea_temp")
        q_sa = data.get("sa_airflow")  # l/s

        if t_oa is not None and t_sa is not None:
            data["temp_lift"] = round(max(0.0, t_sa - t_oa), 1)
        else:
            data["temp_lift"] = None

        eff = data.get("hx_efficiency")
        if (eff is None or eff == 0) and t_oa is not None and t_sa is not None and t_ea is not None:
            denom = t_ea - t_oa
            if abs(denom) >= 1.5:
                calc_eff = max(0.0, min(100.0, ((t_sa - t_oa) / denom) * 100.0))
                data["hx_efficiency"] = round(calc_eff, 1)

        if data.get("exhaust_temp") is None and t_ea is not None and t_sa is not None and t_oa is not None:
            if t_ea > t_oa:
                est_ex = t_ea - max(0.0, (t_sa - t_oa))
                data["exhaust_temp"] = round(max(t_oa, est_ex), 1)

        rec_kw = data.get("heat_rec_kw")
        rec_w = data.get("heat_rec_w")
        native_watts: int | None = None
        if rec_kw is not None or rec_w is not None:
            total_w = int((rec_kw or 0) * 1000 + (rec_w or 0))
            if total_w > 0:
                native_watts = total_w

        if native_watts is not None:
            data["heat_recovery_power"] = native_watts
        elif t_oa is not None and t_sa is not None and q_sa is not None and q_sa > 0:
            delta_t = max(0.0, t_sa - t_oa)
            data["heat_recovery_power"] = int(round(1.206 * float(q_sa) * delta_t))
        else:
            data["heat_recovery_power"] = 0

        data["alarm_active"] = bool(
            data.get("alarm_a")
            or data.get("alarm_b")
            or (data.get("triggered_alarm", 0) or 0) > 0
        )

        return data

    async def async_write_register_value(self, key: str, value: float) -> bool:
        """Scale and write a holding register, then refresh coordinator."""
        reg = self.registers.get(key)
        if not reg or reg.reg_type != "holding":
            return False
        raw_int = int(round(value / reg.scale))
        ok = await self.client.async_write_holding(reg.address, raw_int, signed=reg.signed)
        if ok:
            await self.async_request_refresh()
        return ok

    async def async_press_coil(self, key: str) -> bool:
        """Pulse a coil (e.g. alarm reset 0x0001)."""
        reg = self.registers.get(key)
        if not reg or reg.reg_type != "coil":
            return False
        ok = await self.client.async_write_coil(reg.address, True)
        if ok:
            await self.async_request_refresh()
        return ok
