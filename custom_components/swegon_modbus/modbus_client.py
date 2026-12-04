"""Standalone async pymodbus client supporting TCP, RTU-over-TCP, UDP and RTU-over-UDP."""
from __future__ import annotations

import asyncio
import inspect
import logging
from typing import Any

from pymodbus.client import AsyncModbusTcpClient, AsyncModbusUdpClient
from pymodbus.exceptions import ModbusException

from .const import (
    PROTOCOL_RTU_OVER_TCP,
    PROTOCOL_RTU_OVER_UDP,
    PROTOCOL_TCP,
    PROTOCOL_UDP,
)

_LOGGER = logging.getLogger(__name__)

try:
    from pymodbus import FramerType

    RTU_FRAMER = FramerType.RTU
    SOCKET_FRAMER = FramerType.SOCKET
except ImportError:
    from pymodbus.framer import ModbusRtuFramer, ModbusSocketFramer

    RTU_FRAMER = ModbusRtuFramer
    SOCKET_FRAMER = ModbusSocketFramer


class SwegonModbusClient:
    """Task-safe async Modbus client independent of HA's built-in modbus integration."""

    def __init__(
        self,
        host: str,
        port: int,
        protocol: str = PROTOCOL_TCP,
        slave_id: int = 1,
        timeout: float = 8.0,
    ) -> None:
        self.host = host
        self.port = port
        self.protocol = protocol
        self.slave_id = slave_id
        self.timeout = timeout
        self._client: AsyncModbusTcpClient | AsyncModbusUdpClient | None = None
        self._lock = asyncio.Lock()
        self._unit_kwarg: str = "slave"

    def _build_client(self) -> AsyncModbusTcpClient | AsyncModbusUdpClient:
        """Instantiate the requested transport and framer."""
        if self.protocol == PROTOCOL_RTU_OVER_TCP:
            return AsyncModbusTcpClient(
                host=self.host,
                port=self.port,
                framer=RTU_FRAMER,
                timeout=self.timeout,
                retries=3,
            )
        if self.protocol == PROTOCOL_UDP:
            return AsyncModbusUdpClient(
                host=self.host,
                port=self.port,
                framer=SOCKET_FRAMER,
                timeout=self.timeout,
                retries=3,
            )
        if self.protocol == PROTOCOL_RTU_OVER_UDP:
            return AsyncModbusUdpClient(
                host=self.host,
                port=self.port,
                framer=RTU_FRAMER,
                timeout=self.timeout,
                retries=3,
            )
        return AsyncModbusTcpClient(
            host=self.host,
            port=self.port,
            framer=SOCKET_FRAMER,
            timeout=self.timeout,
            retries=3,
        )

    def _detect_unit_kwarg(self) -> None:
        """Support both pymodbus <=3.9 (slave=) and pymodbus >=3.10 (device_id=)."""
        if not self._client:
            return
        params = inspect.signature(self._client.read_input_registers).parameters
        if "device_id" in params:
            self._unit_kwarg = "device_id"
        elif "slave" in params:
            self._unit_kwarg = "slave"
        elif "unit" in params:
            self._unit_kwarg = "unit"

    def _unit_args(self) -> dict[str, int]:
        return {self._unit_kwarg: self.slave_id}

    async def async_connect(self) -> bool:
        """Ensure client is connected."""
        if self._client is None:
            self._client = self._build_client()
            self._detect_unit_kwarg()
        if not self._client.connected:
            connected = await self._client.connect()
            if not connected:
                return False
        return True

    async def async_close(self) -> None:
        """Close underlying socket."""
        async with self._lock:
            if self._client is not None:
                self._client.close()
                self._client = None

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

    async def async_read_register(
        self, reg_type: str, address: int
    ) -> int | bool | None:
        """Read a single register/bit safely under lock (prevents RS485 gateway collisions)."""
        async with self._lock:
            if not await self.async_connect():
                raise ConnectionError(f"Kan inte ansluta till {self.host}:{self.port}")
            assert self._client is not None
            unit_kw = self._unit_args()

            try:
                if reg_type == "input":
                    resp = await self._client.read_input_registers(
                        address, count=1, **unit_kw
                    )
                    if resp.isError() or not getattr(resp, "registers", None):
                        return None
                    return int(resp.registers[0])

                if reg_type == "holding":
                    resp = await self._client.read_holding_registers(
                        address, count=1, **unit_kw
                    )
                    if resp.isError() or not getattr(resp, "registers", None):
                        return None
                    return int(resp.registers[0])

                if reg_type == "discrete":
                    resp = await self._client.read_discrete_inputs(
                        address, count=1, **unit_kw
                    )
                    if resp.isError() or not getattr(resp, "bits", None):
                        return None
                    return bool(resp.bits[0])

                if reg_type == "coil":
                    resp = await self._client.read_coils(
                        address, count=1, **unit_kw
                    )
                    if resp.isError() or not getattr(resp, "bits", None):
                        return None
                    return bool(resp.bits[0])
            except (ModbusException, OSError, asyncio.TimeoutError) as err:
                _LOGGER.debug(
                    "Modbus read error on %s:%s (%s): %s",
                    reg_type,
                    address,
                    self.host,
                    err,
                )
                raise ConnectionError(str(err)) from err

            return None

    async def async_write_holding(
        self, address: int, value: int, signed: bool = False
    ) -> bool:
        """Write a single 16-bit holding register (FC 06)."""
        async with self._lock:
            if not await self.async_connect():
                return False
            assert self._client is not None
            word = self.encode_int(value, signed=signed)
            resp = await self._client.write_register(
                address, word, **self._unit_args()
            )
            return not resp.isError()

    async def async_write_coil(self, address: int, state: bool) -> bool:
        """Write a single coil (FC 05)."""
        async with self._lock:
            if not await self.async_connect():
                return False
            assert self._client is not None
            resp = await self._client.write_coil(
                address, state, **self._unit_args()
            )
            return not resp.isError()

    async def async_test_connection(self, probe_reg_type: str, probe_address: int) -> Any:
        """Test connectivity during ConfigFlow by reading a known model register."""
        val = await self.async_read_register(probe_reg_type, probe_address)
        if val is None:
            raise ConnectionError("Enheten svarade med Modbus-fel på testregistret.")
        return val
