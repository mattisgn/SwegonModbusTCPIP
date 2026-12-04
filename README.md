# Swegon Modbus TCP/IP (`swegon_modbus_tcp`)

Fristående Home Assistant-integration för **Swegon GOLD (RX, PX, CX, SD – Generation E/F)** och **Swegon CASA (R3/R4/R5/R7/R15/W-serien)**.

Integrationen använder den unika domänen `swegon_modbus_tcp` (`custom_components/swegon_modbus_tcp`) så att den aldrig krockar med HACS-reserverade `eriknn/ha-swegon` (`custom_components/swegon`) eller Home Assistants inbyggda `modbus`-integration.

## Viktigt vid uppdatering av ditt GitHub-repo (`mattisgn/SwegonModbusTCPIP`)

Om det i ditt GitHub-repo ligger kvar en gammal mapp som heter `custom_components/swegon` **måste den mappen raderas på GitHub** (att bara ladda upp nya filer via GitHubs webbgränssnitt tar inte bort gamla mappar). När endast `custom_components/swegon_modbus_tcp` finns i repot identifierar HACS rätt domän direkt.

## Funktioner

- **Fristående `pymodbus`-klient** med `asyncio.Lock` mot krockar på RS485-bryggor.
- **Välj i UI (Config & Options Flow)**:
  - **Modell**: `GOLD RX`, `GOLD PX`, `GOLD CX`, `GOLD SD` samt `CASA`.
  - **IP-adress, Port & Slave-ID**.
  - **Protokoll**: `Modbus TCP/IP` (standard), `Modbus RTU över TCP/IP` (för t.ex. USR-W610/EW11 på stift 1 & 2 i SEC/RJ45-porten), samt UDP-varianter.
  - **Decimalformat för utetemperatur**: Separat skalning för utetemperatur (`Auto`, `0.01 °C`, `0.1 °C`, `1 °C`) skild från temperaturbörvärdet.
- **Beräknad värmebesparing & verkningsgrad**: Återvunnen värmeeffekt (`W`), gratis temperaturhöjning (`°C`) och verkningsgrad (`%`).
