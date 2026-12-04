# Swegon Modbus TCP/IP & RTU-over-TCP för Home Assistant

Fristående Home Assistant-integration för **Swegon GOLD (RX, PX, CX, SD – Generation E/F)** och **Swegon CASA (R3/R4/R5/R7/R15/W-serien)**.

Integrationen kräver **inte** Home Assistants inbyggda `modbus`-integration, utan kommunicerar direkt via `pymodbus` med inbyggd request-låsning (`asyncio.Lock`) så att RS485-bryggor inte krockar vid samtidiga läsningar och skrivningar.

## Funktioner

- **UI Config Flow & Options Flow**: Välj aggregatmodell, IP-adress, port, Slave-ID och protokoll direkt i gränssnittet:
  - **Modbus TCP/IP (Standard)** – för Swegon GOLD IQlogic direkt på Ethernet (port 502) eller Modbus TCP-gateways.
  - **Modbus RTU över TCP/IP** – för RS485-till-Ethernet/WiFi-omvandlare (t.ex. USR-W610 / Elfin EW11 kopplad mot stift 1 = A och stift 2 = B i RJ45/SEC-porten, 19200 eller 38400 bps, 8N1/8E1).
  - **Modbus över UDP / RTU över UDP**.
- **Fixad decimalskalning för utetemperatur och börvärde**:
  - Löser skalningskonflikten där mätt temperatur (`0,1 °C` på CASA `6200` respektive `0,01 °C` på GOLD `3x0073`) och börvärde (`1 °C` på CASA `5100` respektive `0,01 °C` på GOLD `4x0132`) har olika decimalplatser.
  - Möjlighet att i inställningarna överstyra utetemperaturens decimalformat (`Automatisk`, `0.01 °C`, `0.1 °C` eller `1 °C`).
- **Automatisk beräkning av värmeåtervinning**:
  - Exponerar verkningsgrad (%), temperaturhöjning i värmeväxlaren (°C) och återvunnen värmeeffekt (W) – både från inbyggda energiregister på GOLD (`3x0723`/`3x0724`) och termodynamiskt beräknat utifrån flöde och temperaturlyft.

## Installation

### Via HACS (Custom Repository)
1. Öppna **HACS → Integrationer → Anpassade förråd (Custom repositories)**.
2. Lägg till `https://github.com/mattisgn/SwegonModbusTCPIP` med kategori **Integration**.
3. Installera **Swegon Modbus** och starta om Home Assistant.
4. Gå till **Inställningar → Enheter och tjänster → Lägg till integration → Swegon Modbus**.

### Manuell installation
1. Kopiera mappen `custom_components/swegon_modbus` till `/config/custom_components/swegon_modbus` i Home Assistant.
2. Starta om Home Assistant och lägg till **Swegon Modbus** under **Enheter och tjänster**.
