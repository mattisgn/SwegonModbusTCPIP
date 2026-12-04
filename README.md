# Swegon Modbus TCP/IP (`swegon_modbus_tcp` v2.2.0)

Fristående Home Assistant-integration för **Swegon GOLD (RX, PX, CX, SD – Generation E/F)** och **Swegon CASA (R3/R4/R5/R7/R15/W-serien)**.

Version 2.2.0 har **noll externa paketberoenden** (`"requirements": []` – ren asynkron Python `asyncio` för både Modbus TCP/IP och Modbus RTU-over-TCP med CRC16), vilket eliminerar alla import- och versionskonflikter med `pymodbus` i Home Assistant.

## Viktigt: Rätt mappnamn och omstart

1. Mappen under `/config/custom_components/` **måste** heta exakt:
   `/config/custom_components/swegon_modbus_tcp/`
2. Radera eventuella gamla mappar (`swegon` eller `swegon_modbus`) både på GitHub och i `/config/custom_components/`.
3. Gör en **fullständig omstart av Home Assistant** (*Inställningar → System → Starta om*) och ladda om webbläsaren (`Ctrl+F5`) innan du lägger till integrationen.
