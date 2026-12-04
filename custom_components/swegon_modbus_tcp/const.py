"""Constants and Modbus register maps for Swegon Modbus TCP/IP (GOLD Gen E/F & CASA)."""
from __future__ import annotations

from dataclasses import dataclass

DOMAIN = "swegon_modbus_tcp"

CONF_MODEL = "model"
CONF_PROTOCOL = "protocol"
CONF_SLAVE_ID = "slave_id"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_OUTDOOR_TEMP_SCALE = "outdoor_temp_scale"

DEFAULT_NAME = "Swegon Modbus"
DEFAULT_PORT = 502
DEFAULT_SLAVE_ID = 1
DEFAULT_SCAN_INTERVAL = 15

PROTOCOL_TCP = "tcp"
PROTOCOL_RTU_OVER_TCP = "rtuovertcp"
PROTOCOL_UDP = "udp"
PROTOCOL_RTU_OVER_UDP = "rtuoverudp"

PROTOCOLS: dict[str, str] = {
    PROTOCOL_TCP: "Modbus TCP/IP (Standard)",
    PROTOCOL_RTU_OVER_TCP: "Modbus RTU över TCP/IP (RS485-gateway, t.ex. USR-W610)",
    PROTOCOL_UDP: "Modbus över UDP",
    PROTOCOL_RTU_OVER_UDP: "Modbus RTU över UDP",
}

MODEL_GOLD_RX = "gold_rx"
MODEL_GOLD_PX = "gold_px"
MODEL_GOLD_CX = "gold_cx"
MODEL_GOLD_SD = "gold_sd"
MODEL_CASA = "casa"

MODELS: dict[str, str] = {
    MODEL_GOLD_RX: "Swegon GOLD RX (Gen E/F – Roterande värmeväxlare)",
    MODEL_GOLD_PX: "Swegon GOLD PX (Gen E/F – Plattvärmeväxlare)",
    MODEL_GOLD_CX: "Swegon GOLD CX (Gen E/F – Batterivärmeväxlare)",
    MODEL_GOLD_SD: "Swegon GOLD SD (Gen E/F – Enkelflöde Till-/Frånluft)",
    MODEL_CASA: "Swegon CASA (R3/R4/R5/R7/R15/W-serien – Smart/SEC)",
}

OUTDOOR_SCALE_AUTO = "auto"
OUTDOOR_SCALES: dict[str, str] = {
    OUTDOOR_SCALE_AUTO: "Automatisk per modell (GOLD 0.01 / CASA 0.1 + rimlighetskoll)",
    "0.01": "0.01 °C – Två decimaler (t.ex. 2150 = 21,50 °C)",
    "0.1": "0.1 °C – En decimal (t.ex. 215 = 21,5 °C)",
    "1.0": "1 °C – Heltal (t.ex. 21 = 21 °C)",
}

GOLD_OPERATION_MODES: dict[int, str] = {
    0: "auto",
    1: "total_stop",
    2: "low_speed",
    3: "high_speed",
    4: "normal_stop",
    5: "extended_normal_stop",
}

CASA_OPERATION_MODES: dict[int, str] = {
    0: "stopped",
    1: "away",
    2: "home",
    3: "boost",
    4: "travelling",
}

GOLD_OPERATION_LEVEL_TEXT: dict[int, str] = {
    0: "Fläkt ej tillgänglig",
    1: "Larmstopp",
    2: "Manuellt totalstopp",
    3: "Externt totalstopp",
    4: "Kommunikation totalstopp",
    5: "Kommunikation normalstopp",
    6: "Kommunikation förlängt normalstopp",
    7: "Tidkanal totalstopp",
    8: "Tidkanal normalstopp",
    9: "Tidkanal förlängt normalstopp",
    10: "Lågfart normalstopp",
    11: "Uppstart tilluftsfläkt",
    12: "Fläktreglering blockerad",
    16: "Efterkylning elvärmare",
    18: "Spjäll frånslagsfördröjning",
    19: "Manuell lågfart",
    20: "Extern lågfart",
    21: "Förlängd extern lågfart",
    22: "Kommunikation lågfart",
    23: "Tidkanal lågfart",
    24: "Morgonboost lågfart",
    25: "Intermittent nattvärme lågfart",
    26: "Manuell högfart",
    27: "Extern högfart",
    28: "Förlängd extern högfart",
    29: "Kommunikation högfart",
    30: "Tidkanal högfart",
    31: "Sommarnattkyla högfart",
    32: "Filterkalibrering",
    33: "Avfrostningskalibrering",
    34: "ReCO2-kalibrering",
    35: "Uppstart aggregat",
    36: "Eftervärme nedrampning",
    37: "Värmeväxlare nedrampning",
}


@dataclass(frozen=True)
class RegisterDef:
    """Definition of a single Swegon Modbus register (0-based wire address)."""

    key: str
    reg_type: str  # "input" (3x), "holding" (4x), "discrete" (1x), "coil" (0x)
    address: int   # 0-based wire address (Swegon manual number - 1)
    scale: float = 1.0
    signed: bool = False
    optional: bool = False


def get_register_map(model: str) -> dict[str, RegisterDef]:
    """Return register definitions for the selected Swegon model."""
    if model == MODEL_CASA:
        return {
            "outdoor_temp": RegisterDef("outdoor_temp", "input", 6200, 0.1, signed=True),
            "sa_temp_before_reheat": RegisterDef("sa_temp_before_reheat", "input", 6201, 0.1, signed=True, optional=True),
            "sa_temp": RegisterDef("sa_temp", "input", 6202, 0.1, signed=True),
            "ea_temp": RegisterDef("ea_temp", "input", 6203, 0.1, signed=True),
            "exhaust_temp": RegisterDef("exhaust_temp", "input", 6204, 0.1, signed=True, optional=True),
            "room_temp": RegisterDef("room_temp", "input", 6205, 0.1, signed=True, optional=True),
            "sa_fan_level": RegisterDef("sa_fan_level", "input", 6210, 1.0, optional=True),
            "ea_fan_level": RegisterDef("ea_fan_level", "input", 6211, 1.0, optional=True),
            "ea_humidity": RegisterDef("ea_humidity", "input", 6213, 1.0, optional=True),
            "sa_airflow": RegisterDef("sa_airflow", "input", 6219, 1.0, optional=True),
            "comm_operation_level": RegisterDef("comm_operation_level", "holding", 5000, 1.0),
            "target_temp_setpoint": RegisterDef("target_temp_setpoint", "holding", 5100, 1.0),
        }

    ea_temp_addr = {
        MODEL_GOLD_RX: 65,   # 3x0066 EA Temperature RX
        MODEL_GOLD_PX: 68,   # 3x0069 EA Temperature PX/CX
        MODEL_GOLD_CX: 68,   # 3x0069 EA Temperature PX/CX
        MODEL_GOLD_SD: 69,   # 3x0070 EA Temperature SD
    }.get(model, 65)

    hx_output_addr = {
        MODEL_GOLD_RX: 104,  # 3x0105 RHX operation level (%)
        MODEL_GOLD_PX: 124,  # 3x0125 PHX-2 Bypass output (%)
        MODEL_GOLD_CX: 136,  # 3x0137 CHX-2 Valve output (%)
        MODEL_GOLD_SD: 90,   # 3x0091 Heat exchanger regulator level (%)
    }.get(model, 104)

    return {
        "ahu_type": RegisterDef("ahu_type", "input", 1, 1.0, optional=True),
        "sa_airflow": RegisterDef("sa_airflow", "input", 3, 1.0),
        "ea_airflow": RegisterDef("ea_airflow", "input", 5, 1.0),
        "sa_duct_pressure": RegisterDef("sa_duct_pressure", "input", 7, 0.1, optional=True),
        "ea_duct_pressure": RegisterDef("ea_duct_pressure", "input", 9, 0.1, optional=True),
        "sa_filter_pressure": RegisterDef("sa_filter_pressure", "input", 26, 0.1, optional=True),
        "ea_filter_pressure": RegisterDef("ea_filter_pressure", "input", 28, 0.1, optional=True),
        "sa_fan_level": RegisterDef("sa_fan_level", "input", 36, 0.01),
        "ea_fan_level": RegisterDef("ea_fan_level", "input", 37, 0.01),
        "sa_fan_rpm": RegisterDef("sa_fan_rpm", "input", 38, 1.0, optional=True),
        "ea_fan_rpm": RegisterDef("ea_fan_rpm", "input", 39, 1.0, optional=True),
        "sa_fan_power": RegisterDef("sa_fan_power", "input", 44, 1.0, optional=True),
        "ea_fan_power": RegisterDef("ea_fan_power", "input", 45, 1.0, optional=True),
        "sfp": RegisterDef("sfp", "input", 62, 0.01, optional=True),
        "sa_temp": RegisterDef("sa_temp", "input", 63, 0.01, signed=True),
        "ea_temp": RegisterDef("ea_temp", "input", ea_temp_addr, 0.01, signed=True),
        "ea_reg_temp": RegisterDef("ea_reg_temp", "input", 67, 0.01, signed=True, optional=True),
        "outdoor_temp": RegisterDef("outdoor_temp", "input", 72, 0.01, signed=True),
        "ext_outdoor_temp": RegisterDef("ext_outdoor_temp", "input", 74, 0.01, signed=True, optional=True),
        "sa_temp_reg_sp": RegisterDef("sa_temp_reg_sp", "input", 86, 0.01, optional=True),
        "hx_regulator": RegisterDef("hx_regulator", "input", 90, 0.01, optional=True),
        "reheat_regulator": RegisterDef("reheat_regulator", "input", 93, 0.01, optional=True),
        "cool_regulator": RegisterDef("cool_regulator", "input", 100, 0.01, optional=True),
        "hx_output": RegisterDef("hx_output", "input", hx_output_addr, 0.01, optional=True),
        "hx_efficiency": RegisterDef("hx_efficiency", "input", 105, 0.01, optional=True),
        "sa_humidity": RegisterDef("sa_humidity", "input", 243, 0.01, optional=True),
        "ea_humidity": RegisterDef("ea_humidity", "input", 246, 0.01, optional=True),
        "exhaust_temp": RegisterDef("exhaust_temp", "input", 260, 0.01, signed=True, optional=True),
        "co2_level": RegisterDef("co2_level", "input", 266, 1.0, optional=True),
        "sw_version": RegisterDef("sw_version", "input", 567, 0.01, optional=True),
        "operation_level": RegisterDef("operation_level", "input", 591, 1.0, optional=True),
        "triggered_alarm": RegisterDef("triggered_alarm", "input", 603, 1.0, optional=True),
        "heat_rec_w": RegisterDef("heat_rec_w", "input", 722, 1.0, signed=True, optional=True),
        "heat_rec_kw": RegisterDef("heat_rec_kw", "input", 723, 1.0, signed=True, optional=True),
        "operation_active": RegisterDef("operation_active", "discrete", 0),
        "alarm_a": RegisterDef("alarm_a", "discrete", 12, optional=True),
        "alarm_b": RegisterDef("alarm_b", "discrete", 13, optional=True),
        "hx_active": RegisterDef("hx_active", "discrete", 16, optional=True),
        "hx_defrost": RegisterDef("hx_defrost", "discrete", 18, optional=True),
        "alarm_reset": RegisterDef("alarm_reset", "coil", 0, optional=True),
        "sa_low_airflow_sp": RegisterDef("sa_low_airflow_sp", "holding", 2, 1.0, optional=True),
        "ea_low_airflow_sp": RegisterDef("ea_low_airflow_sp", "holding", 3, 1.0, optional=True),
        "sa_high_airflow_sp": RegisterDef("sa_high_airflow_sp", "holding", 4, 1.0, optional=True),
        "ea_high_airflow_sp": RegisterDef("ea_high_airflow_sp", "holding", 5, 1.0, optional=True),
        "temp_reg_mode": RegisterDef("temp_reg_mode", "holding", 114, 1.0, optional=True),
        "target_temp_setpoint": RegisterDef("target_temp_setpoint", "holding", 131, 0.01),
        "ea_temp_setpoint": RegisterDef("ea_temp_setpoint", "holding", 134, 0.01, optional=True),
        "comm_operation_level": RegisterDef("comm_operation_level", "holding", 792, 1.0),
    }
