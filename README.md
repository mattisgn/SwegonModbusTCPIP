<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="brand/dark_logo@2x.png">
    <source media="(prefers-color-scheme: light)" srcset="brand/logo@2x.png">
    <img alt="Swegon Modbus RTU / TCP" src="brand/logo@2x.png" width="460">
  </picture>
</p>

<p align="center">
  <strong>Standalone Home Assistant FTX / HRV Integration for Swegon CASA R5-H (Smart SCB 3.0/3.1+) &amp; GOLD</strong><br>
  <em>English UI · Modbus RTU Default · Zero External Dependencies · Full Summer Night Cooling</em>
</p>

---

## Key Features (v4.0.0)

- **FTX / HRV-Adapted Climate Entity (`climate.*_hrv`)**:
  - Uses **only** applicable FTX HVAC modes (`auto` / `off` — no `fan_only`) and the exact five Swegon CASA operating presets: **`Stopped`**, **`Away`**, **`Home`**, **`Boost`**, and **`Travelling`** (`4x5001`).
  - Dynamically tracks the active regulation temperature (Supply Air `3x6203` or Room/Extract Air `3x6206`/`3x6204` based on `4x5130`), while independently scaling the integer setpoint (`4x5101`, `13–25 °C`).
  - Displays current relative humidity (`3x6214`) and real thermal action (`heating`, `cooling`, `idle`, `off`).
- **Fixed Decimal Scaling Across All Registers**:
  - Temperatures (`3x6201`–`3x6211`, `3x6320`) use `0.1 °C` (`62` → `6.2 °C`), Absolute Humidity (`3x6215`/`3x6216`) uses `0.01 g/m³` with auto-range guard, and holding setpoints/limits (`4x5101`, `4x5165`–`4x5170`) use `1 °C`.
- **Complete Summer Night Cooling Suite**:
  - Selectors for **Summer Night Cooling Control** (`4x5164`) and **Boost Control** (`4x5169`), writable limits for **Fresh Air Limit** (`4x5165`), **Fresh Air Start Limit** (`4x5166`), **Room Temp Limit** (`4x5167`), **Min Supply Limit** (`4x5168`), **Boost/Full Boost Room Limits** (`4x5170`/`4x5125`), **Open Cooker Hood Damper** switch (`4x5177`), and **Summer Night Cooling Active** binary sensor (`3x6334`).
