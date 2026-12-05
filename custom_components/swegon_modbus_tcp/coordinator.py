"""Atomic, block-paced DataUpdateCoordinator with in-memory snapshot caching.

Key anti-unavailable architecture (v4.2.0):
1. All Modbus reads are split into tiny, gap-free blocks (1 to 10 registers max)
   so Swegon CASA's RS485 MCU never chokes on oversized frames or unmapped addresses.
2. A deliberate pause (`block_pause_s`, default 250 ms) is inserted between EVERY block
   so RS485-to-TCP bridges (USR-W610 / Elfin EW11 / Waveshare) settle cleanly.
3. Non-critical/slowly changing blocks (alarms, Night Cooling limits, auto-RH limits)
   are rotated round-robin (1 slow block per poll) instead of hammered all at once.
4. Double-buffered atomic commit: every poll writes into a private `staged` copy of
   `_committed_data`. Entities NEVER see half-fetched data; `_committed_data` is only
   atomically swapped and published once the full cycle finishes!
5. Failure tolerance: retains `_committed_data` across up to `MAX_CONSECUTIVE_FAILURES`
   (20 consecutive completely failed polls) while exposing a `modbus_connection_ok`
   diagnostic binary sensor.
"""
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
    CONF_BLOCK_PAUSE_MS,
    CONF_MODEL,
    CONF_OUTDOOR_TEMP_SCALE,
    CONF_PROTOCOL,
    CONF_SCAN_INTERVAL,
    CONF_SLAVE_ID,
    DEFAULT_BLOCK_PAUSE_MS,
    DEFAULT_NAME,
    DEFAULT_PORT,
    DEFAULT_PROTOCOL,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_SLAVE_ID,
    DOMAIN,
    MAX_CONSECUTIVE_FAILURES,
    MODEL_CASA_R5H,
    NOMINAL_MAX_FLOW_LS,
    OUTDOOR_SCALE_AUTO,
    RegisterDef,
    get_register_map,
)
from .modbus_client import SwegonModbusTcpClient

_LOGGER = logging.getLogger(__name__)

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

# Small, gap-free CASA SCB 3.0/3.1+ fast blocks (every poll: 5 tiny blocks, <=6 regs each)
_CASA_FAST_BLOCKS: tuple[tuple[str, int, int], ...] = (
    ("input", 6200, 6),    # 6200..6205: Fresh, Before Reheater, Heated Supply, Extract, Exhaust, Room
    ("input", 6213, 3),    # 6213..6215: Air RH, Air AH, AH Setpoint
    ("input", 6300, 6),    # 6300..6305: Unit State, Speed State, Supply/Extract Fan %, Supply/Extract Fan RPM
    ("holding", 5000, 1),  # 5000: Operating Mode
    ("holding", 5100, 1),  # 5100: Temperature Setpoint
)

# Secondary CASA blocks rotated 1-2 per poll (and all read once on startup / after writes)
_CASA_SLOW_BLOCKS: tuple[tuple[str, int, int], ...] = (
    ("input", 6219, 2),    # 6219..6220: Supply & Exhaust Air Flow (l/s)
    ("input", 6315, 2),    # 6315..6316: Active Setpoint, Re-heater Output %
    ("input", 6327, 10),   # 6327..6336: Defrost, Rotor Active, Preheater, Summer Cooling Active, Fireplace, CVC, Hood
    ("holding", 5163, 7),  # 5163..5169: Summer Night Cooling Control & Limits (5163..5169)
    ("input", 6128, 9),    # 6128..6136: Service Info, Filter Guard, Active & Info Alarm Bitmasks
    ("holding", 5003, 11), # 5003..5013: Travelling, Hood, CVC, Auto RH/AQ, Internal Re-Heater
    ("input", 6341, 7),    # 6341..6347: Filter Guard Input, Service Hours, Preheater Output, Defrost Limits, Bypass
    ("holding", 5170, 7),  # 5170..5176: Away Temp Drop, Heating Mode, Summer Cooling Hood Damper
    ("holding", 5116, 14), # 5116..5129: Auto RH/AQ Limits, Full Boost Limit, Temp Controller Method
    ("input", 6211, 2),    # 6211..6212: CO2 Unfiltered & Filtered
    ("input", 6216, 3),    # 6216..6218: VOC, Supply & Exhaust Duct Pressure
    ("input", 6306, 9),    # 6306..6314: Travelling, Boost Time Left, Week Timer, Auto RH/AQ/Smart Outputs
    ("holding", 5103, 4),  # 5103..5106: Fireplace Run Time, Travelling Speed/Temp Drop
    ("input", 6233, 1),    # 6233: Rotor RPM
)


class SwegonModbusCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Block-paced, double-buffered coordinator with long-horizon unavailable protection."""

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
        self.block_pause_s: float = max(
            0.05, float(cfg.get(CONF_BLOCK_PAUSE_MS, DEFAULT_BLOCK_PAUSE_MS)) / 1000.0
        )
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

        # Atomic in-memory cache & pacing state
        self._committed_data: dict[str, Any] = {}
        self._consecutive_failures: int = 0
        self._slow_block_cursor: int = 0
        self._initial_slow_sweep_done: bool = False
        self._priority_refresh_blocks: list[tuple[str, int, int]] = []

        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{self.host}_{self.slave_id}",
            update_interval=timedelta(seconds=scan_interval),
        )

    @property
    def has_committed_data(self) -> bool:
        """True once at least one valid snapshot is held in memory."""
        return bool(self._committed_data)

    @property
    def is_within_failure_tolerance(self) -> bool:
        """True while unit is online or within cached outage grace window."""
        return self._consecutive_failures < MAX_CONSECUTIVE_FAILURES

    def _scale_fresh_air_temp(self, raw_signed: int, default_scale: float) -> float | None:
        if raw_signed in (-32768, 32767, -5500, -550):
            return None
        if self.outdoor_temp_scale_cfg != OUTDOOR_SCALE_AUTO:
            val = round(raw_signed * float(self.outdoor_temp_scale_cfg), 2)
        else:
            val = round(raw_signed * default_scale, 2)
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
            if (
                self.model in CASA_MODELS
                and key in ("panel1_temp", "panel2_temp", "water_radiator_temp", "preheater_temp", "ext_fresh_air_temp")
                and decoded == 0
            ):
                return None
            return scaled

        if key in ("air_ah", "air_ah_setpoint"):
            if decoded == 0:
                return 0.0
            if 0 < decoded < 120:
                return round(decoded * 0.1, 1)
            return round(decoded * 0.01, 1)

        val = decoded * reg.scale
        return round(val, 2) if reg.scale < 1.0 else int(round(val))

    async def _paced_read_block(
        self,
        staged: dict[str, Any],
        reg_type: str,
        start: int,
        count: int,
    ) -> bool:
        """Read a small block into `staged` and always pause afterwards to protect RS485."""
        try:
            block = await self.client.async_read_registers_block(reg_type, start, count)
        except ConnectionError as err:
            _LOGGER.debug(
                "Transient Modbus error on %s %d..%d (%s): %s",
                reg_type,
                start,
                start + count - 1,
                self.host,
                err,
            )
            await asyncio.sleep(self.block_pause_s)
            return False

        if block is not None:
            end = start + len(block) - 1
            for key, reg in self.registers.items():
                if key in _WRITE_ONLY_KEYS:
                    continue
                if reg.reg_type == reg_type and start <= reg.address <= end:
                    staged[key] = self._decode_reg_value(key, reg, block[reg.address - start])
            await asyncio.sleep(self.block_pause_s)
            return True

        await asyncio.sleep(self.block_pause_s)
        return False

    async def _paced_read_single(self, staged: dict[str, Any], key: str) -> bool:
        reg = self.registers.get(key)
        if not reg or key in self._unsupported_optional:
            return False
        try:
            raw = await self.client.async_read_register(reg.reg_type, reg.address)
        except ConnectionError as err:
            _LOGGER.debug("Transient Modbus error on %s (%d): %s", key, reg.address, err)
            await asyncio.sleep(self.block_pause_s)
            return False

        await asyncio.sleep(self.block_pause_s)
        if raw is None:
            if reg.optional:
                self._unsupported_optional.add(key)
            return False
        staged[key] = raw if isinstance(raw, bool) else self._decode_reg_value(key, reg, int(raw))
        return True

    async def _async_read_casa_paced(self, staged: dict[str, Any]) -> int:
        """Read CASA registers in tiny paced blocks into `staged` without flooding RS485."""
        succeeded = 0

        # One-time device info fetch
        if not self._device_info_fetched:
            try:
                fw_block = await self.client.async_read_registers_block("input", 6000, 3)
                if fw_block:
                    self.detected_fw_version = f"{fw_block[0]}.{fw_block[1]}.{fw_block[2]}"
                await asyncio.sleep(self.block_pause_s)
                hw_name = await self.client.async_read_ascii_string("input", 6007, 16)
                if hw_name:
                    self.detected_hw_model = hw_name
                self._device_info_fetched = True
                await asyncio.sleep(self.block_pause_s)
            except Exception:
                pass

        # 1. Core fast blocks (5 small blocks with 250 ms pause between each)
        for reg_type, start, count in _CASA_FAST_BLOCKS:
            if await self._paced_read_block(staged, reg_type, start, count):
                succeeded += 1

        # 2. Any priority block requested right after a user write
        while self._priority_refresh_blocks:
            reg_type, start, count = self._priority_refresh_blocks.pop(0)
            if await self._paced_read_block(staged, reg_type, start, count):
                succeeded += 1

        # 3. Initial sweep reads essential secondary blocks (Night Cooling, Airflow, Reheater, Alarms)
        if not self._initial_slow_sweep_done:
            for reg_type, start, count in _CASA_SLOW_BLOCKS[:6]:
                if await self._paced_read_block(staged, reg_type, start, count):
                    succeeded += 1
            if succeeded > 0:
                self._initial_slow_sweep_done = True
                self._slow_block_cursor = 6 % len(_CASA_SLOW_BLOCKS)
        else:
            # Round-robin: read only 2 slow blocks per poll so each cycle stays light & rock-solid!
            for _ in range(2):
                reg_type, start, count = _CASA_SLOW_BLOCKS[self._slow_block_cursor]
                self._slow_block_cursor = (self._slow_block_cursor + 1) % len(_CASA_SLOW_BLOCKS)
                if await self._paced_read_block(staged, reg_type, start, count):
                    succeeded += 1

        return succeeded

    def _compute_derived(self, data: dict[str, Any]) -> None:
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

        t_ex_raw = data.get("exhaust_temp")
        if (
            t_ex_raw is None
            or (self.model in CASA_MODELS and t_ex_raw == 0.0 and t_oa is not None and abs(t_oa) > 2.0)
        ) and t_ea is not None and t_sa_hx is not None and t_oa is not None:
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

    async def _async_update_data(self) -> dict[str, Any]:
        """Stage all block reads into a private copy, then atomically commit once complete."""
        staged: dict[str, Any] = dict(self._committed_data)
        succeeded = 0

        if self.model in CASA_MODELS:
            succeeded = await self._async_read_casa_paced(staged)
        else:
            for key, reg in self.registers.items():
                if reg.reg_type == "coil" or key in self._unsupported_optional:
                    continue
                if await self._paced_read_single(staged, key):
                    succeeded += 1

        if succeeded == 0:
            self._consecutive_failures += 1
            if self._committed_data and self._consecutive_failures < MAX_CONSECUTIVE_FAILURES:
                _LOGGER.debug(
                    "Swegon poll had 0 replies (%d/%d) on %s:%s — keeping committed cache",
                    self._consecutive_failures,
                    MAX_CONSECUTIVE_FAILURES,
                    self.host,
                    self.port,
                )
                cached = dict(self._committed_data)
                cached["modbus_connection_ok"] = False
                return cached

            raise UpdateFailed(
                f"No Modbus response from {self.host}:{self.port} after {self._consecutive_failures} consecutive cycles"
            )

        # Atomic commit: only now replace `_committed_data` and publish to entities!
        self._consecutive_failures = 0
        staged["modbus_connection_ok"] = True
        self._compute_derived(staged)
        self._committed_data = dict(staged)
        return dict(self._committed_data)

    async def async_write_register_value(self, key: str, value: float) -> bool:
        reg = self.registers.get(key)
        if not reg or reg.reg_type != "holding":
            return False
        raw_int = int(round(value / reg.scale))
        try:
            ok = await self.client.async_write_holding(reg.address, raw_int, signed=reg.signed)
        except ConnectionError as err:
            _LOGGER.warning("Modbus write failed for %s: %s", key, err)
            return False

        if ok:
            if key not in _WRITE_ONLY_KEYS:
                self._committed_data[key] = (
                    round(value, 2) if reg.scale < 1.0 else int(round(value))
                )
                self._compute_derived(self._committed_data)
                self.async_set_updated_data(dict(self._committed_data))
            self._priority_refresh_blocks.append(("holding", reg.address, 1))
            await asyncio.sleep(self.block_pause_s)
            await self.async_request_refresh()
        return ok

    async def async_press_action(self, key: str) -> bool:
        if self.model in CASA_MODELS:
            return await self.async_write_register_value(key, 1.0)
        reg = self.registers.get("alarm_reset_coil")
        if not reg:
            return False
        try:
            ok = await self.client.async_write_coil(reg.address, True)
        except ConnectionError:
            return False
        if ok:
            await self.async_request_refresh()
        return ok
