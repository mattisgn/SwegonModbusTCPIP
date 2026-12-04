"""DataUpdateCoordinator for Swegon CASA Smart SCB 3.0/3.1+ & GOLD."""
from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CASA_ALARM_BITS,
    CASA_MODELS,
    CONF_ADDRESS_OFFSET,
    CONF_MODEL,
    CONF_OUTDOOR_TEMP_SCALE,
    CONF_PROTOCOL,
    CONF_SCAN_INTERVAL,
    CONF_SLAVE_ID,
    DEFAULT_NAME,
    DEFAULT_PORT,
    DEFAULT_PROTOCOL,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_SLAVE_ID,
    DOMAIN,
    MODEL_CASA_R5H,
    NOMINAL_MAX_FLOW_LS,
    OUTDOOR_SCALE_AUTO,
    RegisterDef,
    get_register_map,
)
from .modbus_client import SwegonModbusTcpClient

_LOGGER = logging.getLogger(__name__)

# Temperature sensor keys that are measured (0.1 C on CASA) vs integer setpoint/limits (1 C)
_MEASURED_TEMP_KEYS = {
    "fresh_air_temp",
    "supply_before_reheater_temp",
    "supply_temp",
    "extract_temp",
    "exhaust_temp",
    "room_temp",
    "panel1_temp",
    "panel2_temp",
    "water_radiator_temp",
    "preheater_temp",
    "ext_fresh_air_temp",
}

_WRITE_ONLY_KEYS = {
    "fireplace_trigger",
    "confirm_filter_guard",
    "confirm_service_timer",
    "reset_all_info_alarms",
}


class SwegonModbusCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinator polling Swegon registers with per-register decimal scaling."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.entry = entry
        cfg = {**entry.data, **entry.options}

        self.device_name: str = cfg.get(CONF_NAME, DEFAULT_NAME)
        self.host: str = cfg[CONF_HOST]
        self.port: int = int(cfg.get(CONF_PORT, DEFAULT_PORT))
        self.protocol: str = cfg.get(CONF_PROTOCOL, DEFAULT_PROTOCOL)
        self.slave_id: int = int(cfg.get(CONF_SLAVE_ID, DEFAULT_SLAVE_ID))
        self.model: str = cfg.get(CONF_MODEL, MODEL_CASA_R5H)
        self.address_offset: int = int(cfg.get(CONF_ADDRESS_OFFSET, 0))
        self.outdoor_temp_scale_cfg: str = str(
            cfg.get(CONF_OUTDOOR_TEMP_SCALE, OUTDOOR_SCALE_AUTO)
        )
        scan_interval = int(cfg.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))

        self.registers: dict[str, RegisterDef] = get_register_map(self.model)
        self.client = SwegonModbusTcpClient(
            host=self.host,
            port=self.port,
            protocol=self.protocol,
            slave_id=self.slave_id,
            address_offset=self.address_offset,
        )
        self._unsupported_optional: set[str] = set()
        self.detected_hw_model: str | None = None
        self.detected_fw_version: str | None = None
        self._device_info_fetched = False

        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{self.host}_{self.slave_id}",
            update_interval=timedelta(seconds=scan_interval),
        )

    def _scale_fresh_air_temp(self, raw_signed: int, default_scale: float) -> float | None:
        """Apply explicit or auto-corrected decimal scale for fresh/outdoor air temperature.

        Fixes the hjemmeautomasjon.no decimal bug where raw 62 was shown as 62 C instead of 6.2 C.
        """
        if raw_signed in (-32768, 32767, -5500, -550):
            return None
        if self.outdoor_temp_scale_cfg != OUTDOOR_SCALE_AUTO:
            val = round(raw_signed * float(self.outdoor_temp_scale_cfg), 2)
        else:
            val = round(raw_signed * default_scale, 2)
            # Range guard: if a sensor outputs 0.01 C instead of 0.1 C (e.g. raw 620 -> 62.0 -> 6.2)
            if abs(val) > 65.0 and abs(raw_signed * 0.01) <= 55.0:
                val = round(raw_signed * 0.01, 2)
        if val <= -54.0 or val >= 120.0:
            return None
        return round(val, 1)

    def _decode_reg_value(self, key: str, reg: RegisterDef, raw: int) -> Any:
        decoded = self.client.decode_int(raw, signed=reg.signed)

        if key == "fresh_air_temp":
            return self._scale_fresh_air_temp(decoded, reg.scale)

        if key in _MEASURED_TEMP_KEYS:
            if decoded in (-32768, 32767) or (self.model in CASA_MODELS and decoded <= -480):
                return None
            scaled = round(decoded * reg.scale, 1)
            if abs(scaled) > 65.0 and abs(decoded * 0.01) <= 55.0:
                scaled = round(decoded * 0.01, 1)
            if scaled <= -48.0 or scaled >= 120.0:
                return None
            # Unconnected optional room/panel/radiator/preheater sensors report exact 0 on CASA
            if (
                self.model in CASA_MODELS
                and key in ("panel1_temp", "panel2_temp", "water_radiator_temp", "preheater_temp", "ext_fresh_air_temp")
                and decoded == 0
            ):
                return None
            return scaled

        # Absolute Humidity (3x6215 / 3x6216): CASA firmware uses 0.01 g/m3 (e.g. 620 = 6.2 g/m3)
        if key in ("air_ah", "air_ah_setpoint"):
            if decoded == 0:
                return 0.0
            val_001 = round(decoded * 0.01, 2)
            # If unit actually uses 0.1 g/m3 (e.g. raw 62 -> 0.62 g/m3 is too dry, 6.2 g/m3 is realistic)
            if 0 < decoded < 120:
                return round(decoded * 0.1, 1)
            return round(val_001, 1)

        val = decoded * reg.scale
        return round(val, 2) if reg.scale < 1.0 else int(round(val))

    async def _read_holding_block_into(
        self, data: dict[str, Any], start: int, count: int
    ) -> None:
        block = await self.client.async_read_registers_block("holding", start, count)
        if block is None:
            return
        end = start + count - 1
        for key, reg in self.registers.items():
            if key in _WRITE_ONLY_KEYS:
                continue
            if reg.reg_type == "holding" and start <= reg.address <= end:
                data[key] = self._decode_reg_value(key, reg, block[reg.address - start])

    async def _async_read_casa_fast(self) -> dict[str, Any]:
        """Contiguous block polling covering all major CASA Smart SCB 3.0/3.1+ registers."""
        data: dict[str, Any] = {}

        # Static firmware & ASCII model name (once)
        if not self._device_info_fetched:
            try:
                fw_block = await self.client.async_read_registers_block("input", 6000, 5)
                if fw_block:
                    self.detected_fw_version = f"{fw_block[0]}.{fw_block[1]}.{fw_block[2]}"
                hw_name = await self.client.async_read_ascii_string("input", 6007, 16)
                if hw_name:
                    self.detected_hw_model = hw_name
                self._device_info_fetched = True
            except Exception:
                pass

        # Input Block 1: Measurements 3x6201..3x6221 (wire 6200..6220)
        meas_block = await self.client.async_read_registers_block("input", 6200, 21)
        if meas_block is not None:
            for key, reg in self.registers.items():
                if reg.reg_type == "input" and 6200 <= reg.address <= 6220:
                    data[key] = self._decode_reg_value(key, reg, meas_block[reg.address - 6200])

        # Rotor RPM 3x6234 (wire 6233)
        if "rotor_rpm" not in self._unsupported_optional:
            try:
                r_rpm = await self.client.async_read_register("input", 6233)
                if r_rpm is not None:
                    data["rotor_rpm"] = int(r_rpm)
                else:
                    self._unsupported_optional.add("rotor_rpm")
            except ConnectionError:
                pass

        # Input Block 2: Unit status 3x6301..3x6348 (wire 6300..6347, 48 words)
        status_block = await self.client.async_read_registers_block("input", 6300, 48)
        if status_block is None:
            # Fallback to 43 words if 3x6348 isn't present on older SCB 3.0
            status_block = await self.client.async_read_registers_block("input", 6300, 43)
        if status_block is not None:
            end_addr = 6300 + len(status_block) - 1
            for key, reg in self.registers.items():
                if reg.reg_type == "input" and 6300 <= reg.address <= end_addr:
                    data[key] = self._decode_reg_value(key, reg, status_block[reg.address - 6300])

        # Input Block 3: Alarms 3x6129..3x6137 (wire 6128..6136)
        alarm_block = await self.client.async_read_registers_block("input", 6128, 9)
        if alarm_block is not None:
            for key, reg in self.registers.items():
                if reg.reg_type == "input" and 6128 <= reg.address <= 6136:
                    data[key] = self._decode_reg_value(key, reg, alarm_block[reg.address - 6128])

        # Holding Block 1: User modes & functions 4x5001..4x5019 (wire 5000..5018, 19 words)
        await self._read_holding_block_into(data, 5000, 19)

        # Holding Block 2: Setpoint & drops 4x5101..4x5107 (wire 5100..5106, 7 words)
        await self._read_holding_block_into(data, 5100, 7)

        # Holding Block 3: Auto RH/AQ/Temp Ctrl 4x5117..4x5132 (wire 5116..5131, 16 words)
        await self._read_holding_block_into(data, 5116, 16)

        # Holding Block 4: Summer Night Cooling & Heating Mode 4x5164..4x5177 (wire 5163..5176, 14 words)
        await self._read_holding_block_into(data, 5163, 14)

        # Optional Supply temp fine tuning 4x5155 (wire 5154)
        if "supply_temp_fine_tuning" not in self._unsupported_optional:
            ft = await self.client.async_read_register("holding", 5154)
            if ft is not None:
                data["supply_temp_fine_tuning"] = self._decode_reg_value(
                    "supply_temp_fine_tuning", self.registers["supply_temp_fine_tuning"], int(ft)
                )
            else:
                self._unsupported_optional.add("supply_temp_fine_tuning")

        # Fallback to individual reads if core measurements were not populated
        if "fresh_air_temp" not in data or "supply_temp" not in data:
            for key in ("fresh_air_temp", "supply_before_reheater_temp", "supply_temp", "extract_temp", "exhaust_temp", "operating_mode", "target_temp_setpoint"):
                if key in data:
                    continue
                reg = self.registers[key]
                raw = await self.client.async_read_register(reg.reg_type, reg.address)
                if raw is not None:
                    data[key] = self._decode_reg_value(key, reg, int(raw))

        return data

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            if self.model in CASA_MODELS:
                data = await self._async_read_casa_fast()
            else:
                data = {}
                for key, reg in self.registers.items():
                    if reg.reg_type == "coil" or key in self._unsupported_optional:
                        continue
                    raw = await self.client.async_read_register(reg.reg_type, reg.address)
                    if raw is None:
                        if reg.optional:
                            self._unsupported_optional.add(key)
                        continue
                    data[key] = raw if isinstance(raw, bool) else self._decode_reg_value(key, reg, int(raw))
        except ConnectionError as err:
            raise UpdateFailed(
                f"Communication error with Swegon ({self.host}:{self.port}): {err}"
            ) from err

        if not data:
            raise UpdateFailed(f"No valid Modbus responses from {self.host}:{self.port}")

        # Fallbacks
        if data.get("fresh_air_temp") is None and data.get("ext_fresh_air_temp") is not None:
            data["fresh_air_temp"] = data["ext_fresh_air_temp"]
        if data.get("target_temp_setpoint") is None and data.get("active_temp_setpoint") is not None:
            data["target_temp_setpoint"] = data["active_temp_setpoint"]

        if self.model in CASA_MODELS:
            unit_state = data.get("unit_state")
            speed_state = data.get("speed_state")
            data["operation_active"] = bool(unit_state == 3 and (speed_state or 0) > 0)
            data["defrost_active"] = bool((data.get("defrost_active_val") or 0) > 0)
            data["rotor_active"] = bool((data.get("rotor_active_val") or 0) > 0)
            data["preheater_active"] = bool((data.get("preheater_active_val") or 0) > 0)

            alarm_bits = int(data.get("active_alarms_bits") or 0)
            info_bits = int(data.get("info_alarms_bits") or 0)
            filter_flag = int(data.get("filter_guard") or 0) or int(data.get("filter_guard_input") or 0)
            active_list = [
                desc for bit, desc in CASA_ALARM_BITS.items() if alarm_bits & (1 << bit)
            ]
            if filter_flag and "Filter guard" not in active_list:
                active_list.append("Filter guard")
            data["active_alarm_descriptions"] = ", ".join(active_list) if active_list else "None"
            data["alarm_active"] = bool(alarm_bits > 0)
            data["info_alarm_active"] = bool(info_bits > 0 or (data.get("unconfirmed_info_flag") or 0) > 0)

            # Estimate airflow from nominal fan % when running in % speed mode (3x6220 reads 0)
            q_sa_raw = data.get("supply_airflow")
            fan_sa = data.get("supply_fan_speed")
            max_flow = NOMINAL_MAX_FLOW_LS.get(self.model, 117.0)
            if (q_sa_raw is None or q_sa_raw == 0) and fan_sa is not None and fan_sa > 0:
                data["supply_airflow_estimated"] = True
                data["supply_airflow"] = int(round(max_flow * (float(fan_sa) / 100.0)))
            else:
                data["supply_airflow_estimated"] = False

            q_ea_raw = data.get("exhaust_airflow")
            fan_ea = data.get("exhaust_fan_speed")
            if (q_ea_raw is None or q_ea_raw == 0) and fan_ea is not None and fan_ea > 0:
                data["exhaust_airflow"] = int(round(max_flow * (float(fan_ea) / 100.0)))
        else:
            data["alarm_active"] = bool(
                data.get("alarm_a")
                or data.get("alarm_b")
                or (data.get("triggered_alarm", 0) or 0) > 0
            )

        # True heat-exchanger efficiency & free recovered heat power (before electric re-heater!)
        t_oa = data.get("fresh_air_temp")
        t_sa_final = data.get("supply_temp")
        t_sa_hx = data.get("supply_before_reheater_temp")
        if t_sa_hx is None or t_sa_hx <= -40.0:
            t_sa_hx = t_sa_final
        t_ea = data.get("extract_temp")
        q_sa = data.get("supply_airflow")

        if t_oa is not None and t_sa_hx is not None:
            data["temp_lift"] = round(max(0.0, t_sa_hx - t_oa), 1)
        else:
            data["temp_lift"] = None

        eff = data.get("hx_efficiency")
        if (eff is None or eff == 0) and t_oa is not None and t_sa_hx is not None and t_ea is not None:
            denom = t_ea - t_oa
            if abs(denom) >= 1.5:
                calc_eff = max(0.0, min(100.0, ((t_sa_hx - t_oa) / denom) * 100.0))
                data["hx_efficiency"] = round(calc_eff, 1)

        # Estimate exhaust temp if sensor is missing/reports exact 0.0 C while extract > outdoor + 4 C
        t_ex_raw = data.get("exhaust_temp")
        if (t_ex_raw is None or (self.model in CASA_MODELS and t_ex_raw == 0.0 and t_oa is not None and abs(t_oa) > 2.0)) and t_ea is not None and t_sa_hx is not None and t_oa is not None:
            if t_ea > t_oa:
                est_ex = t_ea - max(0.0, (t_sa_hx - t_oa))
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
        elif t_oa is not None and t_sa_hx is not None and q_sa is not None and q_sa > 0:
            delta_t_hx = max(0.0, t_sa_hx - t_oa)
            data["heat_recovery_power"] = int(round(1.206 * float(q_sa) * delta_t_hx))
        else:
            data["heat_recovery_power"] = 0

        reheat_pct = data.get("supply_power_output")
        if self.model == MODEL_CASA_R5H and reheat_pct is not None:
            data["reheat_power_est"] = int(round(800.0 * (float(reheat_pct) / 100.0)))

        return data

    async def async_write_register_value(self, key: str, value: float) -> bool:
        reg = self.registers.get(key)
        if not reg or reg.reg_type != "holding":
            return False
        raw_int = int(round(value / reg.scale))
        ok = await self.client.async_write_holding(reg.address, raw_int, signed=reg.signed)
        if ok:
            await asyncio.sleep(0.25)
            await self.async_request_refresh()
        return ok

    async def async_press_action(self, key: str) -> bool:
        """Write 1 to a confirm/reset holding register (CASA) or coil (GOLD)."""
        if self.model in CASA_MODELS:
            return await self.async_write_register_value(key, 1.0)
        reg = self.registers.get("alarm_reset_coil")
        if not reg:
            return False
        ok = await self.client.async_write_coil(reg.address, True)
        if ok:
            await self.async_request_refresh()
        return ok
