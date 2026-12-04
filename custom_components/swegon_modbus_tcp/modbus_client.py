"""Zero-dependency pure-Python asyncio Modbus client (TCP, RTU-over-TCP, UDP, RTU-over-UDP).

Eliminates all pymodbus version/import conflicts across Home Assistant releases.
"""
from __future__ import annotations

import asyncio
import logging
import struct
from typing import Any

from .const import (
    PROTOCOL_RTU_OVER_TCP,
    PROTOCOL_RTU_OVER_UDP,
    PROTOCOL_TCP,
    PROTOCOL_UDP,
)

_LOGGER = logging.getLogger(__name__)

FC_READ_COILS = 0x01
FC_READ_DISCRETE_INPUTS = 0x02
FC_READ_HOLDING_REGISTERS = 0x03
FC_READ_INPUT_REGISTERS = 0x04
FC_WRITE_SINGLE_COIL = 0x05
FC_WRITE_SINGLE_REGISTER = 0x06


def crc16_modbus(data: bytes) -> int:
    """Compute standard CRC-16/MODBUS (polynomial 0xA001, init 0xFFFF)."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x0001:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc & 0xFFFF


class _UdpOnceProtocol(asyncio.DatagramProtocol):
    """Minimal asyncio DatagramProtocol for single Modbus UDP request/response."""

    def __init__(self, payload: bytes, future: asyncio.Future[bytes]) -> None:
        self._payload = payload
        self._future = future
        self._transport: asyncio.DatagramTransport | None = None

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        self._transport = transport  # type: ignore[assignment]
        assert self._transport is not None
        self._transport.sendto(self._payload)

    def datagram_received(self, data: bytes, addr: tuple[str | Any, int]) -> None:
        if not self._future.done():
            self._future.set_result(data)

    def error_received(self, exc: Exception) -> None:
        if not self._future.done():
            self._future.set_exception(exc)


class SwegonModbusTcpClient:
    """Task-safe pure-Python async Modbus client independent of pymodbus & HA modbus."""

    def __init__(
        self,
        host: str,
        port: int,
        protocol: str = PROTOCOL_TCP,
        slave_id: int = 1,
        timeout: float = 6.0,
    ) -> None:
        self.host = host
        self.port = port
        self.protocol = protocol
        self.slave_id = slave_id & 0xFF
        self.timeout = timeout
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._lock = asyncio.Lock()
        self._tx_id = 0

    @property
    def _is_rtu(self) -> bool:
        return self.protocol in (PROTOCOL_RTU_OVER_TCP, PROTOCOL_RTU_OVER_UDP)

    @property
    def _is_udp(self) -> bool:
        return self.protocol in (PROTOCOL_UDP, PROTOCOL_RTU_OVER_UDP)

    def _next_tx_id(self) -> int:
        self._tx_id = (self._tx_id % 65535) + 1
        return self._tx_id

    async def async_connect(self) -> bool:
        """Open TCP stream if using TCP/RTU-over-TCP."""
        if self._is_udp:
            return True
        if self._writer is not None and not self._writer.is_closing():
            return True
        await self._close_unlocked()
        try:
            self._reader, self._writer = await asyncio.wait_for(
                asyncio.open_connection(self.host, self.port),
                timeout=self.timeout,
            )
            return True
        except (OSError, asyncio.TimeoutError) as err:
            _LOGGER.debug("TCP connect failed (%s:%s): %s", self.host, self.port, err)
            await self._close_unlocked()
            return False

    async def _close_unlocked(self) -> None:
        if self._writer is not None:
            try:
                self._writer.close()
                await asyncio.wait_for(self._writer.wait_closed(), timeout=1.5)
            except Exception:
                pass
        self._reader = None
        self._writer = None

    async def async_close(self) -> None:
        """Close underlying socket safely."""
        async with self._lock:
            await self._close_unlocked()

    @staticmethod
    def decode_int(raw: int, signed: bool = False) -> int:
        """Convert 16-bit unsigned register to signed two's complement if needed."""
        if signed and raw > 32767:
            return raw - 65536
        return raw

    @staticmethod
    def encode_int(val: int, signed: bool = False) -> int:
        """Encode signed integer to 16-bit unsigned Modbus word."""
        if signed and val < 0:
            return (val + 65536) & 0xFFFF
        return int(val) & 0xFFFF

    async def _drain_stale_rtu_bytes(self) -> None:
        """Flush any stray RS485 turnaround bytes before sending an RTU-over-TCP request."""
        if self._reader is None:
            return
        try:
            await asyncio.wait_for(self._reader.read(256), timeout=0.008)
        except asyncio.TimeoutError:
            pass

    async def _exchange_pdu(self, pdu: bytes) -> bytes | None:
        """Send a Modbus PDU and return the response PDU (or None on Modbus exception)."""
        if self._is_udp:
            return await self._exchange_udp(pdu)
        if self._is_rtu:
            return await self._exchange_rtu_tcp(pdu)
        return await self._exchange_mbap_tcp(pdu)

    async def _exchange_mbap_tcp(self, pdu: bytes) -> bytes | None:
        if not await self.async_connect():
            raise ConnectionError(f"Kan inte ansluta till {self.host}:{self.port}")
        assert self._reader is not None and self._writer is not None

        tx_id = self._next_tx_id()
        mbap = struct.pack(">HHHB", tx_id, 0, len(pdu) + 1, self.slave_id)
        try:
            self._writer.write(mbap + pdu)
            await asyncio.wait_for(self._writer.drain(), timeout=self.timeout)

            for _ in range(3):
                hdr = await asyncio.wait_for(
                    self._reader.readexactly(7), timeout=self.timeout
                )
                rx_tx_id, proto_id, length, _rx_unit = struct.unpack(">HHHB", hdr)
                if proto_id != 0 or length < 2 or length > 260:
                    raise ConnectionError("Ogiltigt MBAP-svar från enheten")
                rx_pdu = await asyncio.wait_for(
                    self._reader.readexactly(length - 1), timeout=self.timeout
                )
                if rx_tx_id == tx_id:
                    if rx_pdu[0] & 0x80:
                        return None
                    return rx_pdu
            raise ConnectionError("Transaktions-ID matchade inte Modbus TCP-svaret")
        except (OSError, asyncio.IncompleteReadError, asyncio.TimeoutError) as err:
            await self._close_unlocked()
            raise ConnectionError(str(err)) from err

    async def _exchange_rtu_tcp(self, pdu: bytes) -> bytes | None:
        if not await self.async_connect():
            raise ConnectionError(f"Kan inte ansluta till {self.host}:{self.port}")
        assert self._reader is not None and self._writer is not None

        await self._drain_stale_rtu_bytes()
        body = bytes([self.slave_id]) + pdu
        frame = body + struct.pack("<H", crc16_modbus(body))

        try:
            self._writer.write(frame)
            await asyncio.wait_for(self._writer.drain(), timeout=self.timeout)

            head = await asyncio.wait_for(
                self._reader.readexactly(2), timeout=self.timeout
            )
            rx_unit, rx_fc = head[0], head[1]

            if rx_fc & 0x80:
                tail = await asyncio.wait_for(
                    self._reader.readexactly(3), timeout=self.timeout
                )
                msg = head + tail[:1]
                rx_crc = struct.unpack("<H", tail[1:3])[0]
                if crc16_modbus(msg) != rx_crc:
                    raise ConnectionError("CRC-fel i Modbus RTU-undantagssvar")
                await asyncio.sleep(0.02)
                return None

            if rx_fc in (
                FC_READ_COILS,
                FC_READ_DISCRETE_INPUTS,
                FC_READ_HOLDING_REGISTERS,
                FC_READ_INPUT_REGISTERS,
            ):
                bc_bytes = await asyncio.wait_for(
                    self._reader.readexactly(1), timeout=self.timeout
                )
                byte_count = bc_bytes[0]
                rest = await asyncio.wait_for(
                    self._reader.readexactly(byte_count + 2), timeout=self.timeout
                )
                data_part = rest[:byte_count]
                rx_crc = struct.unpack("<H", rest[byte_count:])[0]
                msg = head + bc_bytes + data_part
            else:
                rest = await asyncio.wait_for(
                    self._reader.readexactly(6), timeout=self.timeout
                )
                data_part = rest[:4]
                rx_crc = struct.unpack("<H", rest[4:6])[0]
                msg = head + data_part

            if rx_unit != self.slave_id or crc16_modbus(msg) != rx_crc:
                raise ConnectionError("CRC- eller Slave-ID-fel i Modbus RTU-svar")

            await asyncio.sleep(0.02)
            return msg[1:]
        except (OSError, asyncio.IncompleteReadError, asyncio.TimeoutError) as err:
            await self._close_unlocked()
            raise ConnectionError(str(err)) from err

    async def _exchange_udp(self, pdu: bytes) -> bytes | None:
        loop = asyncio.get_running_loop()
        fut: asyncio.Future[bytes] = loop.create_future()

        if self._is_rtu:
            body = bytes([self.slave_id]) + pdu
            packet = body + struct.pack("<H", crc16_modbus(body))
        else:
            tx_id = self._next_tx_id()
            packet = struct.pack(">HHHB", tx_id, 0, len(pdu) + 1, self.slave_id) + pdu

        transport, _ = await asyncio.wait_for(
            loop.create_datagram_endpoint(
                lambda: _UdpOnceProtocol(packet, fut),
                remote_addr=(self.host, self.port),
            ),
            timeout=self.timeout,
        )
        try:
            raw = await asyncio.wait_for(fut, timeout=self.timeout)
        except (OSError, asyncio.TimeoutError) as err:
            raise ConnectionError(str(err)) from err
        finally:
            transport.close()

        if self._is_rtu:
            if len(raw) < 5:
                raise ConnectionError("För kort RTU-UDP-svar")
            rx_crc = struct.unpack("<H", raw[-2:])[0]
            if crc16_modbus(raw[:-2]) != rx_crc:
                raise ConnectionError("CRC-fel i RTU-UDP-svar")
            rx_pdu = raw[1:-2]
        else:
            if len(raw) < 8:
                raise ConnectionError("För kort Modbus-UDP-svar")
            rx_pdu = raw[7:]

        if rx_pdu[0] & 0x80:
            return None
        return rx_pdu

    async def async_read_register(
        self, reg_type: str, address: int
    ) -> int | bool | None:
        """Read a single register or bit safely under lock."""
        fc_map = {
            "coil": FC_READ_COILS,
            "discrete": FC_READ_DISCRETE_INPUTS,
            "holding": FC_READ_HOLDING_REGISTERS,
            "input": FC_READ_INPUT_REGISTERS,
        }
        fc = fc_map.get(reg_type)
        if fc is None:
            return None

        pdu = struct.pack(">BHH", fc, address & 0xFFFF, 1)
        async with self._lock:
            rx_pdu = await self._exchange_pdu(pdu)
            if rx_pdu is None:
                return None

            if reg_type in ("input", "holding"):
                if len(rx_pdu) < 4 or rx_pdu[1] < 2:
                    return None
                return int(struct.unpack(">H", rx_pdu[2:4])[0])

            if len(rx_pdu) < 3 or rx_pdu[1] < 1:
                return None
            return bool(rx_pdu[2] & 0x01)

    async def async_write_holding(
        self, address: int, value: int, signed: bool = False
    ) -> bool:
        """Write a single 16-bit holding register (FC 06)."""
        word = self.encode_int(value, signed=signed)
        pdu = struct.pack(">BHH", FC_WRITE_SINGLE_REGISTER, address & 0xFFFF, word)
        async with self._lock:
            rx_pdu = await self._exchange_pdu(pdu)
            return rx_pdu is not None and len(rx_pdu) >= 5

    async def async_write_coil(self, address: int, state: bool) -> bool:
        """Write a single coil (FC 05)."""
        word = 0xFF00 if state else 0x0000
        pdu = struct.pack(">BHH", FC_WRITE_SINGLE_COIL, address & 0xFFFF, word)
        async with self._lock:
            rx_pdu = await self._exchange_pdu(pdu)
            return rx_pdu is not None and len(rx_pdu) >= 5

    async def async_test_connection(
        self, probe_reg_type: str, probe_address: int
    ) -> Any:
        """Test connectivity during ConfigFlow by reading a known model register."""
        val = await self.async_read_register(probe_reg_type, probe_address)
        if val is None:
            raise ConnectionError("Enheten svarade med Modbus-fel på testregistret.")
        return val
