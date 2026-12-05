"""Constants and full Swegon CASA Smart SCB 3.0/3.1+ & GOLD Modbus register maps."""
from __future__ import annotations

from dataclasses import dataclass

DOMAIN = "swegon_modbus_tcp"

CONF_MODEL = "model"
CONF_PROTOCOL = "protocol"
CONF_SLAVE_ID = "slave_id"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_OUTDOOR_TEMP_SCALE = "outdoor_temp_scale"
CONF_ADDRESS_OFFSET = "address_offset"

DEFAULT_NAME = "Swegon CASA R5-H"
DEFAULT_PORT = 502
DEFAULT_SLAVE_ID = 1
DEFAULT_SCAN_INTERVAL = 15

PROTOCOL_AUTO = "auto"
PROTOCOL_RTU_OVER_TCP = "rtuovertcp"
PROTOCOL_TCP = "tcp"
PROTOCOL_RTU_OVER_UDP = "rtuoverudp"
PROTOCOL_UDP = "udp"

DEFAULT_PROTOCOL = PROTOCOL_RTU_OVER_TCP

PROTOCOLS: dict[str, str] = {
    PROTOCOL_RTU_OVER_TCP: "Modbus RTU over TCP/IP (Default for RS485 bridge / gateway)",
    PROTOCOL_TCP: "Modbus TCP/IP (MBAP with automatic RTU fallback)",
    PROTOCOL_AUTO: "Auto-detect (Tries Modbus RTU first, then Modbus TCP)",
    PROTOCOL_RTU_OVER_UDP: "Modbus RTU over UDP",
    PROTOCOL_UDP: "Modbus over UDP",
}

MODEL_CASA_R5H = "casa_r5h"
MODEL_CASA_R = "casa_r"
MODEL_CASA_W = "casa_w"
MODEL_GOLD_RX = "gold_rx"
MODEL_GOLD_PX = "gold_px"

CASA_MODELS = {MODEL_CASA_R5H, MODEL_CASA_R, MODEL_CASA_W}

MODELS: dict[str, str] = {
    MODEL_CASA_R5H: "Swegon CASA R5-H (Smart SCB 3.0/3.1 - Rotary HRV + Re-heater)",
    MODEL_CASA_R: "Swegon CASA R-Series (R2/R3/R4/R5/R7/R12/R15 - Smart SCB 3.0+)",
    MODEL_CASA_W: "Swegon CASA W-Series (W3/W4/W5/W9 - Smart SCB 3.0+)",
    MODEL_GOLD_RX: "Swegon GOLD RX (Gen E/F)",
    MODEL_GOLD_PX: "Swegon GOLD PX/CX/SD (Gen E/F)",
}

NOMINAL_MAX_FLOW_LS: dict[str, float] = {
    MODEL_CASA_R5H: 117.0,
    MODEL_CASA_R: 117.0,
    MODEL_CASA_W: 100.0,
}

OUTDOOR_SCALE_AUTO = "auto"
OUTDOOR_SCALES: dict[str, str] = {
    OUTDOOR_SCALE_AUTO: "Automatic per model (CASA 0.1 C / GOLD 0.01 C + range guard)",
    "0.1": "0.1 C - One decimal (CASA 3x6201: e.g., 62 = 6.2 C)",
    "0.01": "0.01 C - Two decimals (e.g., 620 = 6.20 C)",
    "1.0": "1 C - Integer (e.g., 6 = 6 C)",
}

# Exact 5 FTX Operating Modes for Swegon CASA (4x5001 / address 5000)
CASA_OPERATING_MODES: dict[int, str] = {
    0: "Stopped",
    1: "Away",
    2: "Home",
    3: "Boost",
    4: "Travelling",
}

CASA_UNIT_STATE_TEXT: dict[int, str] = {
    0: "External Stop",
    1: "User Stopped",
    2: "Starting",
    3: "Normal",
    4: "Commissioning",
}

CASA_SPEED_STATE_TEXT: dict[int, str] = {
    0: "Stopped",
    1: "Away",
    2: "Home",
    3: "Boost",
}

CASA_SUMMER_COOLING_MODES: dict[int, str] = {
    0: "Off",
    1: "Low",
    2: "Normal",
    3: "High",
    4: "Full",
    5: "User",
}

CASA_AUTO_SENSOR_MODES: dict[int, str] = {
    0: "Off",
    1: "User",
    2: "Low",
    3: "Normal",
    4: "High",
    5: "Full",
}

CASA_TEMP_CTRL_METHODS: dict[int, str] = {
    0: "Supply Air",
    1: "Room Air",
}

CASA_HEATING_MODES: dict[int, str] = {
    1: "ECO",
    2: "Comfort",
}

# Bitwise active alarm descriptions from Smart_Modbus_Address-SCB_3_1.pdf (3x6136)
CASA_ALARM_BITS: dict[int, str] = {
    0: "Afterheater failure",
    1: "Preheater failure",
    2: "External preheater failure",
    3: "Water radiator freezing danger",
    4: "Supply fan failure",
    5: "Exhaust fan failure",
    6: "Temperature sensor T1-T8 failure",
    7: "Emergency stop active",
    8: "Filter guard",
    9: "Service reminder",
    10: "Internal temperature high",
    11: "Supply temperature low",
    12: "Supply temperature high",
    13: "Preheater temperature high",
    14: "Rotor alarm",
    15: "Fan control alarm",
}

GOLD_OPERATING_MODES: dict[int, str] = {
    0: "Auto",
    1: "Stopped",
    2: "Low Speed",
    3: "High Speed",
    4: "Normal Stop",
    5: "Extended Normal Stop",
}

GOLD_OPERATION_LEVEL_TEXT: dict[int, str] = {
    0: "Fan not available",
    1: "Alarm stop",
    2: "Manual total stop",
    4: "Communication total stop",
    5: "Communication normal stop",
    19: "Manual low speed",
    22: "Communication low speed",
    23: "Time channel low speed",
    26: "Manual high speed",
    29: "Communication high speed",
    30: "Time channel high speed",
}


@dataclass(frozen=True)
class RegisterDef:
    """Definition of a single Swegon Modbus register (0-based wire address)."""

    key: str
    reg_type: str  # "input" (3x, FC 04), "holding" (4x, FC 03/06), "discrete" (1x), "coil" (0x)
    address: int
    scale: float = 1.0
    signed: bool = False
    optional: bool = False


def get_register_map(model: str) -> dict[str, RegisterDef]:
    """Return comprehensive register map from Smart_Modbus_Address-SCB_3_1.pdf."""
    if model in CASA_MODELS:
        return {
            # === DEVICE INFORMATION (3x6001..3x6005) ===
            "fw_major": RegisterDef("fw_major", "input", 6000, 1.0, optional=True),
            "fw_minor": RegisterDef("fw_minor", "input", 6001, 1.0, optional=True),
            "fw_build": RegisterDef("fw_build", "input", 6002, 1.0, optional=True),
            "param_major": RegisterDef("param_major", "input", 6003, 1.0, optional=True),
            "param_minor": RegisterDef("param_minor", "input", 6004, 1.0, optional=True),

            # === ALARMS (3x6129..3x6137) ===
            "service_info": RegisterDef("service_info", "input", 6128, 1.0, optional=True),           # 3x6129
            "filter_guard": RegisterDef("filter_guard", "input", 6129, 1.0, optional=True),           # 3x6130
            "emergency_stop_alarm": RegisterDef("emergency_stop_alarm", "input", 6130, 1.0, optional=True), # 3x6131
            "unconfirmed_info_flag": RegisterDef("unconfirmed_info_flag", "input", 6132, 1.0, optional=True), # 3x6133
            "active_alarms_bits": RegisterDef("active_alarms_bits", "input", 6135, 1.0, optional=True), # 3x6136
            "info_alarms_bits": RegisterDef("info_alarms_bits", "input", 6136, 1.0, optional=True),     # 3x6137

            # === DIAGNOSTICS - MEASUREMENTS (3x6201..3x6234) ===
            # All temperatures in CASA SCB 3.0/3.1 are 0.1 C (signed 16-bit: e.g. 62 -> 6.2 C)
            "fresh_air_temp": RegisterDef("fresh_air_temp", "input", 6200, 0.1, signed=True),         # 3x6201
            "supply_before_reheater_temp": RegisterDef("supply_before_reheater_temp", "input", 6201, 0.1, signed=True, optional=True), # 3x6202
            "supply_temp": RegisterDef("supply_temp", "input", 6202, 0.1, signed=True),               # 3x6203
            "extract_temp": RegisterDef("extract_temp", "input", 6203, 0.1, signed=True),             # 3x6204
            "exhaust_temp": RegisterDef("exhaust_temp", "input", 6204, 0.1, signed=True, optional=True), # 3x6205
            "room_temp": RegisterDef("room_temp", "input", 6205, 0.1, signed=True, optional=True),    # 3x6206
            "panel1_temp": RegisterDef("panel1_temp", "input", 6206, 0.1, signed=True, optional=True),# 3x6207
            "panel2_temp": RegisterDef("panel2_temp", "input", 6207, 0.1, signed=True, optional=True),# 3x6208
            "water_radiator_temp": RegisterDef("water_radiator_temp", "input", 6208, 0.1, signed=True, optional=True), # 3x6209
            "preheater_temp": RegisterDef("preheater_temp", "input", 6209, 0.1, signed=True, optional=True), # 3x6210
            "ext_fresh_air_temp": RegisterDef("ext_fresh_air_temp", "input", 6210, 0.1, signed=True, optional=True), # 3x6211
            "co2_unfiltered": RegisterDef("co2_unfiltered", "input", 6211, 1.0, optional=True),       # 3x6212
            "co2_filtered": RegisterDef("co2_filtered", "input", 6212, 1.0, optional=True),           # 3x6213
            "air_rh": RegisterDef("air_rh", "input", 6213, 1.0, optional=True),                       # 3x6214 (%)
            # Note from hjemmeautomasjon.no thread: 6214 (3x6215 AH) is 0.01 g/m3 on CASA firmware (e.g. 620 -> 6.2 g/m3)
            "air_ah": RegisterDef("air_ah", "input", 6214, 0.01, optional=True),                      # 3x6215 (g/m3)
            "air_ah_setpoint": RegisterDef("air_ah_setpoint", "input", 6215, 0.01, optional=True),    # 3x6216 (g/m3)
            "air_voc": RegisterDef("air_voc", "input", 6216, 1.0, optional=True),                     # 3x6217 (ppm)
            "supply_duct_pressure": RegisterDef("supply_duct_pressure", "input", 6217, 1.0, optional=True), # 3x6218 (Pa)
            "exhaust_duct_pressure": RegisterDef("exhaust_duct_pressure", "input", 6218, 1.0, optional=True), # 3x6219 (Pa)
            "supply_airflow": RegisterDef("supply_airflow", "input", 6219, 1.0, optional=True),       # 3x6220 (l/s)
            "exhaust_airflow": RegisterDef("exhaust_airflow", "input", 6220, 1.0, optional=True),     # 3x6221 (l/s)
            "rotor_rpm": RegisterDef("rotor_rpm", "input", 6233, 1.0, optional=True),                 # 3x6234 (rpm)

            # === DIAGNOSTICS - UNIT STATUS (3x6301..3x6348) ===
            "unit_state": RegisterDef("unit_state", "input", 6300, 1.0, optional=True),               # 3x6301
            "speed_state": RegisterDef("speed_state", "input", 6301, 1.0, optional=True),             # 3x6302
            "supply_fan_speed": RegisterDef("supply_fan_speed", "input", 6302, 1.0, optional=True),   # 3x6303 (%)
            "exhaust_fan_speed": RegisterDef("exhaust_fan_speed", "input", 6303, 1.0, optional=True), # 3x6304 (%)
            "supply_fan_rpm": RegisterDef("supply_fan_rpm", "input", 6304, 1.0, optional=True),       # 3x6305 (rpm)
            "exhaust_fan_rpm": RegisterDef("exhaust_fan_rpm", "input", 6305, 1.0, optional=True),     # 3x6306 (rpm)
            "travelling_active": RegisterDef("travelling_active", "input", 6306, 1.0, optional=True), # 3x6307
            "boost_time_left": RegisterDef("boost_time_left", "input", 6307, 1.0, optional=True),     # 3x6308 (min)
            "week_timer_active": RegisterDef("week_timer_active", "input", 6308, 1.0, optional=True), # 3x6309
            "a_plus_control": RegisterDef("a_plus_control", "input", 6309, 1.0, signed=True, optional=True), # 3x6310 (%)
            "auto_rh_output": RegisterDef("auto_rh_output", "input", 6310, 1.0, optional=True),       # 3x6311 (%)
            "auto_aq_output": RegisterDef("auto_aq_output", "input", 6311, 1.0, optional=True),       # 3x6312 (%)
            "auto_temp_boost_output": RegisterDef("auto_temp_boost_output", "input", 6312, 1.0, optional=True), # 3x6313 (%)
            "fan_speed_limit_output": RegisterDef("fan_speed_limit_output", "input", 6313, 1.0, signed=True, optional=True), # 3x6314 (%)
            "smart_control_status": RegisterDef("smart_control_status", "input", 6314, 1.0, signed=True, optional=True), # 3x6315 (%)
            "active_temp_setpoint": RegisterDef("active_temp_setpoint", "input", 6315, 1.0, optional=True), # 3x6316 (C)
            "supply_power_output": RegisterDef("supply_power_output", "input", 6316, 1.0, optional=True), # 3x6317 (%)
            "room_ctrl_supply_sp": RegisterDef("room_ctrl_supply_sp", "input", 6319, 0.1, optional=True), # 3x6320 (0.1 C)
            "cooling_active": RegisterDef("cooling_active", "input", 6322, 1.0, optional=True),       # 3x6323
            "defrost_active_val": RegisterDef("defrost_active_val", "input", 6327, 1.0, optional=True), # 3x6328 (0..4)
            "rotor_active_val": RegisterDef("rotor_active_val", "input", 6331, 1.0, optional=True),   # 3x6332 (0..1)
            "preheater_active_val": RegisterDef("preheater_active_val", "input", 6332, 1.0, optional=True), # 3x6333
            "summer_cool_active": RegisterDef("summer_cool_active", "input", 6333, 1.0, optional=True), # 3x6334
            "fireplace_active": RegisterDef("fireplace_active", "input", 6334, 1.0, optional=True),   # 3x6335
            "cvc_active": RegisterDef("cvc_active", "input", 6335, 1.0, optional=True),               # 3x6336
            "hood_active": RegisterDef("hood_active", "input", 6336, 1.0, optional=True),             # 3x6337
            "ext_boost_active": RegisterDef("ext_boost_active", "input", 6337, 1.0, optional=True),   # 3x6338
            "ext_away_active": RegisterDef("ext_away_active", "input", 6338, 1.0, optional=True),     # 3x6339
            "filter_guard_input": RegisterDef("filter_guard_input", "input", 6341, 1.0, optional=True), # 3x6342
            "service_hours_left": RegisterDef("service_hours_left", "input", 6342, 1.0, optional=True), # 3x6343 (h)
            "preheater_output": RegisterDef("preheater_output", "input", 6344, 1.0, optional=True),   # 3x6345 (%)
            "defrost_supply_limit": RegisterDef("defrost_supply_limit", "input", 6345, 1.0, optional=True), # 3x6346 (%)
            "defrost_exhaust_forcing": RegisterDef("defrost_exhaust_forcing", "input", 6346, 1.0, optional=True), # 3x6347 (%)
            "hx_bypass_position": RegisterDef("hx_bypass_position", "input", 6347, 1.0, optional=True), # 3x6348 (%)

            # === HOLDING REGISTERS - USER SETTINGS (4x5001..4x5020) ===
            "operating_mode": RegisterDef("operating_mode", "holding", 5000, 1.0),                    # 4x5001 (0..4)
            "fireplace_trigger": RegisterDef("fireplace_trigger", "holding", 5001, 1.0, optional=True), # 4x5002 (W)
            "travelling_mode_cfg": RegisterDef("travelling_mode_cfg", "holding", 5003, 1.0, optional=True), # 4x5004
            "cooker_hood_damper": RegisterDef("cooker_hood_damper", "holding", 5004, 1.0, optional=True), # 4x5005
            "cvc_mode_cfg": RegisterDef("cvc_mode_cfg", "holding", 5005, 1.0, optional=True),         # 4x5006
            "auto_hab_co2_cfg": RegisterDef("auto_hab_co2_cfg", "holding", 5008, 1.0, optional=True), # 4x5009
            "auto_rh_control": RegisterDef("auto_rh_control", "holding", 5009, 1.0, optional=True),   # 4x5010 (0..5)
            "auto_aq_control": RegisterDef("auto_aq_control", "holding", 5010, 1.0, optional=True),   # 4x5011 (0..5)
            "heating_boost_cfg": RegisterDef("heating_boost_cfg", "holding", 5011, 1.0, optional=True), # 4x5012
            "internal_heater_enabled": RegisterDef("internal_heater_enabled", "holding", 5013, 1.0, optional=True), # 4x5014
            "smart_control_offset": RegisterDef("smart_control_offset", "holding", 5018, 1.0, signed=True, optional=True), # 4x5019 (-100..100%)

            # === HOLDING REGISTERS - TEMPERATURE, AUTO LIMITS & NIGHT COOLING (4x5101..4x5177) ===
            "target_temp_setpoint": RegisterDef("target_temp_setpoint", "holding", 5100, 1.0),        # 4x5101 (13..25 C, scale 1.0!)
            "fireplace_run_time": RegisterDef("fireplace_run_time", "holding", 5103, 1.0, optional=True), # 4x5104 (0..60 min)
            "travelling_speed_drop": RegisterDef("travelling_speed_drop", "holding", 5105, 1.0, optional=True), # 4x5106 (0..20 %)
            "travelling_temp_drop": RegisterDef("travelling_temp_drop", "holding", 5106, 1.0, optional=True), # 4x5107 (0..10 C)
            "auto_rh_boost_limit": RegisterDef("auto_rh_boost_limit", "holding", 5116, 1.0, optional=True), # 4x5117 (0..50 %)
            "auto_rh_full_boost_limit": RegisterDef("auto_rh_full_boost_limit", "holding", 5117, 1.0, optional=True), # 4x5118 (0..50 %)
            "auto_aq_boost_limit": RegisterDef("auto_aq_boost_limit", "holding", 5120, 1.0, optional=True), # 4x5121 (0..2000 ppm)
            "summer_cooling_full_boost_limit": RegisterDef("summer_cooling_full_boost_limit", "holding", 5124, 1.0, optional=True), # 4x5125 (18..40 C)
            "heating_fresh_air_limit": RegisterDef("heating_fresh_air_limit", "holding", 5128, 1.0, signed=True, optional=True), # 4x5129 (-50..50 C)
            "temp_controller_method": RegisterDef("temp_controller_method", "holding", 5129, 1.0, optional=True), # 4x5130 (0=Supply, 1=Room)
            "room_temp_fine_tuning": RegisterDef("room_temp_fine_tuning", "holding", 5131, 0.1, signed=True, optional=True), # 4x5132 (-5.0..5.0 C)
            "supply_temp_fine_tuning": RegisterDef("supply_temp_fine_tuning", "holding", 5154, 0.1, signed=True, optional=True), # 4x5155 (-5.0..5.0 C)

            # Summer Night Cooling block (4x5164..4x5177)
            "summer_night_cooling_control": RegisterDef("summer_night_cooling_control", "holding", 5163, 1.0, optional=True), # 4x5164 (0..5)
            "summer_cooling_fresh_air_limit": RegisterDef("summer_cooling_fresh_air_limit", "holding", 5164, 1.0, optional=True), # 4x5165 (0..25 C)
            "summer_cooling_fresh_air_start_limit": RegisterDef("summer_cooling_fresh_air_start_limit", "holding", 5165, 1.0, optional=True), # 4x5166 (0..25 C)
            "summer_cooling_room_temp_limit": RegisterDef("summer_cooling_room_temp_limit", "holding", 5166, 1.0, optional=True), # 4x5167 (0..35 C)
            "summer_cooling_min_supply_limit": RegisterDef("summer_cooling_min_supply_limit", "holding", 5167, 1.0, optional=True), # 4x5168 (10..25 C)
            "summer_night_cooling_boost_control": RegisterDef("summer_night_cooling_boost_control", "holding", 5168, 1.0, optional=True), # 4x5169 (0..5)
            "summer_cooling_boost_room_limit": RegisterDef("summer_cooling_boost_room_limit", "holding", 5169, 1.0, optional=True), # 4x5170 (18..28 C)
            "away_temp_drop": RegisterDef("away_temp_drop", "holding", 5170, 1.0, optional=True),     # 4x5171 (0..10 C)
            "heating_mode": RegisterDef("heating_mode", "holding", 5173, 1.0, optional=True),         # 4x5174 (1=ECO, 2=Comfort)
            "summer_cooling_hood_damper": RegisterDef("summer_cooling_hood_damper", "holding", 5176, 1.0, optional=True), # 4x5177 (0..1)

            # === HOLDING REGISTERS - ALARM CONFIRMATIONS (Write-only 4x5404..4x5406) ===
            "confirm_filter_guard": RegisterDef("confirm_filter_guard", "holding", 5403, 1.0, optional=True), # 4x5404
            "confirm_service_timer": RegisterDef("confirm_service_timer", "holding", 5404, 1.0, optional=True), # 4x5405
            "reset_all_info_alarms": RegisterDef("reset_all_info_alarms", "holding", 5405, 1.0, optional=True), # 4x5406
        }

    # Swegon GOLD fallback map
    ea_temp_addr = 65 if model == MODEL_GOLD_RX else 68
    hx_output_addr = 104 if model == MODEL_GOLD_RX else 124
    return {
        "supply_airflow": RegisterDef("supply_airflow", "input", 3, 1.0),
        "exhaust_airflow": RegisterDef("exhaust_airflow", "input", 5, 1.0),
        "supply_fan_speed": RegisterDef("supply_fan_speed", "input", 36, 0.01),
        "exhaust_fan_speed": RegisterDef("exhaust_fan_speed", "input", 37, 0.01),
        "supply_fan_rpm": RegisterDef("supply_fan_rpm", "input", 38, 1.0, optional=True),
        "exhaust_fan_rpm": RegisterDef("exhaust_fan_rpm", "input", 39, 1.0, optional=True),
        "supply_temp": RegisterDef("supply_temp", "input", 63, 0.01, signed=True),
        "extract_temp": RegisterDef("extract_temp", "input", ea_temp_addr, 0.01, signed=True),
        "fresh_air_temp": RegisterDef("fresh_air_temp", "input", 72, 0.01, signed=True),
        "supply_power_output": RegisterDef("supply_power_output", "input", 93, 0.01, optional=True),
        "hx_output": RegisterDef("hx_output", "input", hx_output_addr, 0.01, optional=True),
        "hx_efficiency": RegisterDef("hx_efficiency", "input", 105, 0.01, optional=True),
        "air_rh": RegisterDef("air_rh", "input", 246, 0.01, optional=True),
        "exhaust_temp": RegisterDef("exhaust_temp", "input", 260, 0.01, signed=True, optional=True),
        "co2_filtered": RegisterDef("co2_filtered", "input", 266, 1.0, optional=True),
        "unit_state": RegisterDef("unit_state", "input", 591, 1.0, optional=True),
        "triggered_alarm": RegisterDef("triggered_alarm", "input", 603, 1.0, optional=True),
        "heat_rec_w": RegisterDef("heat_rec_w", "input", 722, 1.0, signed=True, optional=True),
        "heat_rec_kw": RegisterDef("heat_rec_kw", "input", 723, 1.0, signed=True, optional=True),
        "operation_active": RegisterDef("operation_active", "discrete", 0),
        "alarm_a": RegisterDef("alarm_a", "discrete", 12, optional=True),
        "alarm_b": RegisterDef("alarm_b", "discrete", 13, optional=True),
        "defrost_active": RegisterDef("defrost_active", "discrete", 18, optional=True),
        "alarm_reset_coil": RegisterDef("alarm_reset_coil", "coil", 0, optional=True),
        "target_temp_setpoint": RegisterDef("target_temp_setpoint", "holding", 131, 0.01),
        "operating_mode": RegisterDef("operating_mode", "holding", 792, 1.0),
    }
