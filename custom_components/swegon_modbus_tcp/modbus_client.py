"""Resilient pure-Python asyncio Modbus client tuned for RS485-to-TCP gateways."""
from __future__ import annotations

import asyncio
import errno
import logging
import struct
import time
from typing import Any

from .const import (
    CASA_MODELS,
    DEFAULT_PROTOCOL,
    PROTOCOL_AUTO,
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


class TcpRefusedError(ConnectionError):
    """TCP port actively refused connection."""


class TcpTimeoutError(ConnectionError):
    """Host unreachable or TCP SYN timed out."""


class SerialNoResponseError(ConnectionError):
    """TCP socket connected to gateway, but RS485 slave did not reply."""


class ModbusExceptionResponse(ConnectionError):
    """Device answered with a valid Modbus exception frame."""

    def __init__(self, exc_code: int) -> None:
        super().__init__(f"Modbus exception code 0x{exc_code:02X}")
        self.exc_code = exc_code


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
    def __init__(self, payload: bytes, future: asyncio.Future[bytes]) -> None:
        self._payload = payload
        self._future = future

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        transport.sendto(self._payload)  # type: ignore[attr-defined]

    def datagram_received(self, data: bytes, addr: tuple[str | Any, int]) -> None:
        if not self._future.done():
            self._future.set_result(data)

    def error_received(self, exc: Exception) -> None:
        if not self._future.done():
            self._future.set_exception(exc)


class SwegonModbusTcpClient:
    """Task-safe pure-Python async Modbus client with gateway socket cooldown."""

    def __init__(
        self,
        host: str,
        port: int,
        protocol: str = DEFAULT_PROTOCOL,
        slave_id: int = 1,
        timeout: float = 3.0,
        address_offset: int = 0,
    ) -> None:
        self.host = host
        self.port = port
        self.protocol = PROTOCOL_RTU_OVER_TCP if protocol == PROTOCOL_AUTO else protocol
        self.slave_id = slave_id & 0xFF
        self.timeout = timeout
        self.address_offset = address_offset
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._lock = asyncio.Lock()
        self._tx_id = 0
        self._last_close_ts: float = 0.0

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
        if self._is_udp:
            return True
        if self._writer is not None and not self._writer.is_closing():
            return True

        # Respect a 0.45s cooldown after socket close so single-client gateways (USR-W610/EW11)
        # have time to release the previous TCP session before we reconnect.
        elapsed = time.monotonic() - self._last_close_ts
        if self._last_close_ts > 0 and elapsed < 0.45:
            await asyncio.sleep(0.45 - elapsed)

        await self._close_unlocked()
        try:
            self._reader, self._writer = await asyncio.wait_for(
                asyncio.open_connection(self.host, self.port),
                timeout=self.timeout,
            )
            await asyncio.sleep(0.05)
            return True
        except ConnectionRefusedError as err:
            await self._close_unlocked()
            raise TcpRefusedError(f"Connection refused on {self.host}:{self.port}") from err
        except asyncio.TimeoutError as err:
            await self._close_unlocked()
            raise TcpTimeoutError(f"Timeout connecting to {self.host}:{self.port}") from err
        except OSError as err:
            await self._close_unlocked()
            if getattr(err, "errno", None) == errno.ECONNREFUSED:
                raise TcpRefusedError(f"Connection refused on {self.host}:{self.port}") from err
            raise TcpTimeoutError(f"Network error to {self.host}:{self.port}: {err}") from err

    async def _close_unlocked(self) -> None:
        if self._writer is not None:
            try:
                self._writer.close()
                await asyncio.wait_for(self._writer.wait_closed(), timeout=1.0)
            except Exception:
                pass
            self._last_close_ts = time.monotonic()
        self._reader = None
        self._writer = None

    async def async_close(self) -> None:
        async with self._lock:
            await self._close_unlocked()

    @staticmethod
    def decode_int(raw: int, signed: bool = False) -> int:
        if signed and raw > 32767:
            return raw - 65536
        return raw

    @staticmethod
    def encode_int(val: int, signed: bool = False) -> int:
        if signed and val < 0:
            return (val + 65536) & 0xFFFF
        return int(val) & 0xFFFF

    async def _drain_rx_buffer(self) -> None:
        """Clear any stale bytes from RS485 gateway buffer before sending a fresh request."""
        if self._reader is None:
            return
        try:
            await asyncio.wait_for(self._reader.read(512), timeout=0.015)
        except asyncio.TimeoutError:
            pass
        except OSError:
            await self._close_unlocked()

    async def _exchange_pdu_once(
        self, pdu: bytes, raise_on_modbus_exc: bool = False
    ) -> bytes | None:
        if self._is_udp:
            return await self._exchange_udp(pdu, raise_on_modbus_exc)
        if self._is_rtu:
            return await self._exchange_rtu_tcp(pdu, raise_on_modbus_exc)
        return await self._exchange_mbap_tcp(pdu, raise_on_modbus_exc)

    async def _exchange_pdu(
        self, pdu: bytes, raise_on_modbus_exc: bool = False, retries: int = 1
    ) -> bytes | None:
        last_err: Exception | None = None
        for attempt in range(retries + 1):
            try:
                return await self._exchange_pdu_once(pdu, raise_on_modbus_exc=raise_on_modbus_exc)
            except (ModbusExceptionResponse, TcpRefusedError):
                raise
            except ConnectionError as err:
                last_err = err
                if attempt < retries:
                    await self._close_unlocked()
                    await asyncio.sleep(0.35)
        assert last_err is not None
        raise last_err

    async def _exchange_mbap_tcp(
        self, pdu: bytes, raise_on_modbus_exc: bool = False
    ) -> bytes | None:
        await self.async_connect()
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
                    raise SerialNoResponseError("Invalid MBAP frame")
                rx_pdu = await asyncio.wait_for(
                    self._reader.readexactly(length - 1), timeout=self.timeout
                )
                if rx_tx_id == tx_id:
                    if rx_pdu[0] & 0x80:
                        exc_code = rx_pdu[1] if len(rx_pdu) > 1 else 0
                        if raise_on_modbus_exc:
                            raise ModbusExceptionResponse(exc_code)
                        return None
                    return rx_pdu
            raise SerialNoResponseError("MBAP transaction ID mismatch")
        except (asyncio.IncompleteReadError, asyncio.TimeoutError) as err:
            await self._close_unlocked()
            raise SerialNoResponseError(str(err)) from err
        except OSError as err:
            await self._close_unlocked()
            raise ConnectionError(str(err)) from err

    async def _exchange_rtu_tcp(
        self, pdu: bytes, raise_on_modbus_exc: bool = False
    ) -> bytes | None:
        await self.async_connect()
        assert self._reader is not None and self._writer is not None

        await self._drain_rx_buffer()
        if self._writer is None or self._reader is None:
            await self.async_connect()
            assert self._reader is not None and self._writer is not None

        body = bytes([self.slave_id]) + pdu
        frame = body + struct.pack("<H", crc16_modbus(body))

        try:
            self._writer.write(frame)
            await asyncio.wait_for(self._writer.drain(), timeout=self.timeout)

            rx_unit = -1
            for _ in range(8):
                b = await asyncio.wait_for(
                    self._reader.readexactly(1), timeout=self.timeout
                )
                if b[0] == self.slave_id:
                    rx_unit = b[0]
                    break
            if rx_unit != self.slave_id:
                raise SerialNoResponseError("Slave ID mismatch or RS485 line noise")

            fc_b = await asyncio.wait_for(
                self._reader.readexactly(1), timeout=self.timeout
            )
            rx_fc = fc_b[0]
            head = bytes([rx_unit, rx_fc])

            if rx_fc & 0x80:
                tail = await asyncio.wait_for(
                    self._reader.readexactly(3), timeout=self.timeout
                )
                msg = head + tail[:1]
                rx_crc = struct.unpack("<H", tail[1:3])[0]
                if crc16_modbus(msg) != rx_crc:
                    raise SerialNoResponseError("RTU exception CRC mismatch")
                await asyncio.sleep(0.05)
                if raise_on_modbus_exc:
                    raise ModbusExceptionResponse(tail[0])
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

            if crc16_modbus(msg) != rx_crc:
                raise SerialNoResponseError("RTU frame CRC mismatch")

            await asyncio.sleep(0.05)
            return msg[1:]
        except (asyncio.IncompleteReadError, asyncio.TimeoutError) as err:
            await self._close_unlocked()
            raise SerialNoResponseError(str(err)) from err
        except OSError as err:
            await self._close_unlocked()
            raise ConnectionError(str(err)) from err

    async def _exchange_udp(
        self, pdu: bytes, raise_on_modbus_exc: bool = False
    ) -> bytes | None:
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
            raise SerialNoResponseError(str(err)) from err
        finally:
            transport.close()

        if self._is_rtu:
            if len(raw) < 5:
                raise SerialNoResponseError("Short RTU-UDP frame")
            rx_crc = struct.unpack("<H", raw[-2:])[0]
            if crc16_modbus(raw[:-2]) != rx_crc:
                raise SerialNoResponseError("RTU-UDP CRC mismatch")
            rx_pdu = raw[1:-2]
        else:
            if len(raw) < 8:
                raise SerialNoResponseError("Short Modbus-UDP frame")
            rx_pdu = raw[7:]

        if rx_pdu[0] & 0x80:
            if raise_on_modbus_exc:
                raise ModbusExceptionResponse(rx_pdu[1] if len(rx_pdu) > 1 else 0)
            return None
        return rx_pdu

    async def async_read_registers_block(
        self, reg_type: str, start_address: int, count: int
    ) -> list[int] | None:
        fc = FC_READ_INPUT_REGISTERS if reg_type == "input" else FC_READ_HOLDING_REGISTERS
        wire_addr = (start_address + self.address_offset) & 0xFFFF
        pdu = struct.pack(">BHH", fc, wire_addr, count)
        async with self._lock:
            rx_pdu = await self._exchange_pdu(pdu, retries=1)
            if rx_pdu is None or len(rx_pdu) < 2 + count * 2:
                return None
            return list(struct.unpack(f">{count}H", rx_pdu[2 : 2 + count * 2]))

    async def async_read_register(
        self,
        reg_type: str,
        address: int,
        raise_on_modbus_exc: bool = False,
        retries: int = 1,
    ) -> int | bool | None:
        fc_map = {
            "coil": FC_READ_COILS,
            "discrete": FC_READ_DISCRETE_INPUTS,
            "holding": FC_READ_HOLDING_REGISTERS,
            "input": FC_READ_INPUT_REGISTERS,
        }
        fc = fc_map.get(reg_type)
        if fc is None:
            return None

        wire_addr = (address + self.address_offset) & 0xFFFF
        pdu = struct.pack(">BHH", fc, wire_addr, 1)
        async with self._lock:
            rx_pdu = await self._exchange_pdu(
                pdu, raise_on_modbus_exc=raise_on_modbus_exc, retries=retries
            )
            if rx_pdu is None:
                return None

            if reg_type in ("input", "holding"):
                if len(rx_pdu) < 4 or rx_pdu[1] < 2:
                    return None
                return int(struct.unpack(">H", rx_pdu[2:4])[0])

            if len(rx_pdu) < 3 or rx_pdu[1] < 1:
                return None
            return bool(rx_pdu[2] & 0x01)

    async def async_read_ascii_string(
        self, reg_type: str, start_address: int, reg_count: int
    ) -> str | None:
        words = await self.async_read_registers_block(reg_type, start_address, reg_count)
        if not words:
            return None
        raw_bytes = bytearray()
        for w in words:
            hi, lo = (w >> 8) & 0xFF, w & 0xFF
            if 32 <= hi <= 126:
                raw_bytes.append(hi)
            if 32 <= lo <= 126:
                raw_bytes.append(lo)
        text = raw_bytes.decode("ascii", errors="ignore").strip()
        return text or None

    async def async_write_holding(
        self, address: int, value: int, signed: bool = False
    ) -> bool:
        word = self.encode_int(value, signed=signed)
        wire_addr = (address + self.address_offset) & 0xFFFF
        pdu = struct.pack(">BHH", FC_WRITE_SINGLE_REGISTER, wire_addr, word)
        async with self._lock:
            rx_pdu = await self._exchange_pdu(pdu, retries=1)
            return rx_pdu is not None and len(rx_pdu) >= 5

    async def async_write_coil(self, address: int, state: bool) -> bool:
        word = 0xFF00 if state else 0x0000
        wire_addr = (address + self.address_offset) & 0xFFFF
        pdu = struct.pack(">BHH", FC_WRITE_SINGLE_COIL, wire_addr, word)
        async with self._lock:
            rx_pdu = await self._exchange_pdu(pdu, retries=1)
            return rx_pdu is not None and len(rx_pdu) >= 5

    async def async_smart_probe(
        self, model: str, requested_protocol: str
    ) -> tuple[str, int]:
        if requested_protocol in (PROTOCOL_UDP, PROTOCOL_RTU_OVER_UDP):
            proto_candidates = [requested_protocol]
        elif requested_protocol == PROTOCOL_TCP:
            proto_candidates = [PROTOCOL_TCP, PROTOCOL_RTU_OVER_TCP]
        else:
            proto_candidates = [PROTOCOL_RTU_OVER_TCP, PROTOCOL_TCP]

        if model in CASA_MODELS:
            probes = [
                ("input", 6200),
                ("input", 6300),
                ("holding", 5000),
                ("input", 6000),
            ]
        else:
            probes = [("input", 72), ("holding", 792), ("input", 63)]

        saw_modbus_exc: ModbusExceptionResponse | None = None

        for proto in proto_candidates:
            self.protocol = proto
            await self.async_close()

            for offset in (0, 1):
                self.address_offset = offset
                for reg_type, addr in probes:
                    try:
                        val = await self.async_read_register(
                            reg_type, addr, raise_on_modbus_exc=True, retries=0
                        )
                        if val is not None:
                            return proto, offset
                    except (TcpRefusedError, TcpTimeoutError):
                        raise
                    except ModbusExceptionResponse as exc:
                        saw_modbus_exc = exc
                        continue
                    except SerialNoResponseError:
                        break

        if saw_modbus_exc is not None:
            raise saw_modbus_exc
        raise SerialNoResponseError(
            f"No Modbus response from {self.host}:{self.port} (Slave {self.slave_id})"
        )
