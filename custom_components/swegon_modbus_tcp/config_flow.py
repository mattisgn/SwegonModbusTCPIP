"""Config flow and Options flow for Swegon Modbus RTU / TCP (with inter-block pause)."""
from __future__ import annotations

from typing import Any
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_ADDRESS_OFFSET,
    CONF_BLOCK_PAUSE_MS,
    CONF_MODEL,
    CONF_OUTDOOR_TEMP_SCALE,
    CONF_PROTOCOL,
    CONF_SCAN_INTERVAL,
    CONF_SLAVE_ID,
    DEFAULT_BLOCK_PAUSE_MS,
    DEFAULT_NAME,
    DEFAULT_PORT,
    DEFAULT_PROTOCOL,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_SLAVE_ID,
    DOMAIN,
    MODEL_CASA_R5H,
    MODELS,
    OUTDOOR_SCALE_AUTO,
    OUTDOOR_SCALES,
    PROTOCOLS,
)
from .modbus_client import (
    ModbusExceptionResponse,
    SerialNoResponseError,
    SwegonModbusTcpClient,
    TcpRefusedError,
    TcpTimeoutError,
)


def _build_schema(defaults: dict[str, Any], include_name: bool = True) -> vol.Schema:
    fields: dict[Any, Any] = {}
    if include_name:
        fields[
            vol.Required(CONF_NAME, default=str(defaults.get(CONF_NAME, DEFAULT_NAME)))
        ] = selector.TextSelector()

    fields.update(
        {
            vol.Required(
                CONF_MODEL, default=str(defaults.get(CONF_MODEL, MODEL_CASA_R5H))
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        selector.SelectOptionDict(value=k, label=v)
                        for k, v in MODELS.items()
                    ],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Required(
                CONF_HOST, default=str(defaults.get(CONF_HOST, ""))
            ): selector.TextSelector(),
            vol.Required(
                CONF_PORT, default=int(defaults.get(CONF_PORT, DEFAULT_PORT))
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=1, max=65535, step=1, mode=selector.NumberSelectorMode.BOX
                )
            ),
            vol.Required(
                CONF_PROTOCOL,
                default=str(defaults.get(CONF_PROTOCOL, DEFAULT_PROTOCOL)),
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        selector.SelectOptionDict(value=k, label=v)
                        for k, v in PROTOCOLS.items()
                    ],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Required(
                CONF_SLAVE_ID,
                default=int(defaults.get(CONF_SLAVE_ID, DEFAULT_SLAVE_ID)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=1, max=247, step=1, mode=selector.NumberSelectorMode.BOX
                )
            ),
            vol.Required(
                CONF_OUTDOOR_TEMP_SCALE,
                default=str(defaults.get(CONF_OUTDOOR_TEMP_SCALE, OUTDOOR_SCALE_AUTO)),
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        selector.SelectOptionDict(value=k, label=v)
                        for k, v in OUTDOOR_SCALES.items()
                    ],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(
                CONF_SCAN_INTERVAL,
                default=int(defaults.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=10, max=300, step=1, mode=selector.NumberSelectorMode.BOX
                )
            ),
            vol.Optional(
                CONF_BLOCK_PAUSE_MS,
                default=int(defaults.get(CONF_BLOCK_PAUSE_MS, DEFAULT_BLOCK_PAUSE_MS)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=50, max=2000, step=50, mode=selector.NumberSelectorMode.BOX
                )
            ),
        }
    )
    return vol.Schema(fields)


class SwegonModbusTcpConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Swegon Modbus RTU / TCP."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> Any:
        errors: dict[str, str] = {}

        if user_input is not None:
            host = str(user_input[CONF_HOST]).strip()
            port = int(user_input[CONF_PORT])
            slave_id = int(user_input[CONF_SLAVE_ID])
            requested_protocol = str(user_input[CONF_PROTOCOL])
            model = str(user_input[CONF_MODEL])
            scan_interval = int(user_input.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
            block_pause_ms = int(user_input.get(CONF_BLOCK_PAUSE_MS, DEFAULT_BLOCK_PAUSE_MS))

            if not host:
                errors["base"] = "tcp_timeout"
            else:
                await self.async_set_unique_id(f"{DOMAIN}_{host}:{port}:{slave_id}")
                self._abort_if_unique_id_configured()

                client = SwegonModbusTcpClient(
                    host=host, port=port, protocol=requested_protocol, slave_id=slave_id
                )
                detected_proto = requested_protocol
                detected_offset = 0
                try:
                    detected_proto, detected_offset = await client.async_smart_probe(
                        model=model, requested_protocol=requested_protocol
                    )
                except TcpRefusedError:
                    errors["base"] = "tcp_refused"
                except TcpTimeoutError:
                    errors["base"] = "tcp_timeout"
                except ModbusExceptionResponse:
                    errors["base"] = "modbus_exception"
                except SerialNoResponseError:
                    errors["base"] = "serial_no_response"
                except Exception:
                    errors["base"] = "cannot_connect"
                finally:
                    await client.async_close()

                if not errors:
                    cleaned = {
                        CONF_NAME: str(user_input[CONF_NAME]).strip() or DEFAULT_NAME,
                        CONF_MODEL: model,
                        CONF_HOST: host,
                        CONF_PORT: port,
                        CONF_PROTOCOL: detected_proto,
                        CONF_SLAVE_ID: slave_id,
                        CONF_ADDRESS_OFFSET: detected_offset,
                        CONF_OUTDOOR_TEMP_SCALE: str(
                            user_input.get(CONF_OUTDOOR_TEMP_SCALE, OUTDOOR_SCALE_AUTO)
                        ),
                        CONF_SCAN_INTERVAL: scan_interval,
                        CONF_BLOCK_PAUSE_MS: block_pause_ms,
                    }
                    return self.async_create_entry(title=cleaned[CONF_NAME], data=cleaned)

        return self.async_show_form(
            step_id="user",
            data_schema=_build_schema(user_input or {}, include_name=True),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        return SwegonModbusTcpOptionsFlow(config_entry)


class SwegonModbusTcpOptionsFlow(config_entries.OptionsFlow):
    """Handle runtime options."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> Any:
        errors: dict[str, str] = {}
        entry = getattr(self, "config_entry", None) or self._entry
        current = {**entry.data, **entry.options}

        if user_input is not None:
            host = str(user_input[CONF_HOST]).strip()
            port = int(user_input[CONF_PORT])
            slave_id = int(user_input[CONF_SLAVE_ID])
            requested_protocol = str(user_input[CONF_PROTOCOL])
            model = str(user_input[CONF_MODEL])

            client = SwegonModbusTcpClient(
                host=host, port=port, protocol=requested_protocol, slave_id=slave_id
            )
            detected_proto = requested_protocol
            detected_offset = int(current.get(CONF_ADDRESS_OFFSET, 0))
            try:
                detected_proto, detected_offset = await client.async_smart_probe(
                    model=model, requested_protocol=requested_protocol
                )
            except TcpRefusedError:
                errors["base"] = "tcp_refused"
            except TcpTimeoutError:
                errors["base"] = "tcp_timeout"
            except ModbusExceptionResponse:
                errors["base"] = "modbus_exception"
            except SerialNoResponseError:
                errors["base"] = "serial_no_response"
            except Exception:
                errors["base"] = "cannot_connect"
            finally:
                await client.async_close()

            if not errors:
                cleaned = {
                    CONF_MODEL: model,
                    CONF_HOST: host,
                    CONF_PORT: port,
                    CONF_PROTOCOL: detected_proto,
                    CONF_SLAVE_ID: slave_id,
                    CONF_ADDRESS_OFFSET: detected_offset,
                    CONF_OUTDOOR_TEMP_SCALE: str(user_input[CONF_OUTDOOR_TEMP_SCALE]),
                    CONF_SCAN_INTERVAL: int(
                        user_input.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
                    ),
                    CONF_BLOCK_PAUSE_MS: int(
                        user_input.get(CONF_BLOCK_PAUSE_MS, DEFAULT_BLOCK_PAUSE_MS)
                    ),
                }
                return self.async_create_entry(title="", data=cleaned)

        return self.async_show_form(
            step_id="init",
            data_schema=_build_schema(user_input or current, include_name=False),
            errors=errors,
        )
