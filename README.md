<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="brand/dark_logo@2x.png">
    <source media="(prefers-color-scheme: light)" srcset="brand/logo@2x.png">
    <img alt="Swegon Modbus RTU / TCP" src="brand/logo@2x.png" width="460">
  </picture>
</p>

# Swegon Modbus RTU / TCP (`swegon_modbus_tcp` v4.3.0)

Standalone Home Assistant FTX / HRV integration for **Swegon CASA R5-H (Smart SCB 3.0/3.1+)** and **Swegon GOLD**.

## What's New in v4.3.0 (Rock-Solid RS485 Pacing & Atomic Caching)

- **Small, Gap-Free Modbus Blocks (1–10 registers max)**: Eliminates timeouts on Swegon CASA's RS485 MCU caused by oversized block reads spanning unimplemented registers.
- **Configurable Inter-Block Pause (default `250 ms`) + Socket Cooldown (`450 ms`)**: Gives single-client RS485 gateways (USR-W610 / Elfin EW11 / Waveshare) breathing room between frames and clean reconnects.
- **Round-Robin Slow Blocks**: Only 5 tiny core blocks + 2 secondary blocks are read per cycle so every poll finishes quickly without saturating RS485.
- **Atomic Double-Buffered Memory Snapshot**: Blocks are staged into a private copy of `_committed_data` and published to Home Assistant only after the full cycle completes — entities stay available with last known good values across up to **20 consecutive failed cycles** while `binary_sensor.swegon_modbus_connection` reports live link status.

## What's New in v4.3.0

- **Cleaner FTX Climate UI**: Removed the redundant `Preset` button and duplicate `Stopped` entry. **Mode** is now strictly `Auto` / `Off` (`Stopped`), while **Fan mode** controls **`Away`**, **`Home`**, **`Boost`**, and **`Travelling`**.
