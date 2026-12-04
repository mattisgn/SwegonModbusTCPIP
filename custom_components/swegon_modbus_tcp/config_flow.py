"""Config flow and Options flow for Swegon Modbus TCP/IP."""
from __future__ import annotations

from typing import Any
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_MODEL,
    CONF_OUTDOOR_TEMP_SCALE,
    CONF_PROTOCOL,
    CONF_SCAN_INTERVAL,
    CONF_SLAVE_ID,
    DEFAULT_NAME,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_SLAVE_ID,
    DOMAIN,
    MODEL_CASA,
    MODEL_GOLD_RX,
    MODELS,
    OUTDOOR_SCALE_AUTO,
    OUTDOOR_SCALES,
    PROTOCOL_TCP,
    PROTOCOLS,
)
from .modbus_client import SwegonModbusTcpClient


def _build_schema(defaults: dict[str, Any], include_name: bool = True) -> vol.Schema:
    """Build UI schema using pure Home Assistant selectors for 100% serializer safety."""
    fields: dict[Any, Any] = {}
    if include_name:
        fields[
            vol.Required(CONF_NAME, default=str(defaults.get(CONF_NAME, DEFAULT_NAME)))
        ] = selector.TextSelector()

    fields.update(
        {
            vol.Required(
                CONF_MODEL, default=str(defaults.get(CONF_MODEL, MODEL_GOLD_RX))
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
                    min=1,
                    max=65535,
                    step=1,
                    mode=selector.NumberSelectorMode.BOX,
                )
            ),
            vol.Required(
                CONF_PROTOCOL, default=str(defaults.get(CONF_PROTOCOL, PROTOCOL_TCP))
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
                    min=1,
                    max=247,
                    step=1,
                    mode=selector.NumberSelectorMode.BOX,
                )
            ),
            vol.Required(
                CONF_OUTDOOR_TEMP_SCALE,
                default=str(
                    defaults.get(CONF_OUTDOOR_TEMP_SCALE, OUTDOOR_SCALE_AUTO)
                ),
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
                default=int(
                    defaults.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
                ),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=5,
                    max=300,
                    step=1,
                    mode=selector.NumberSelectorMode.BOX,
                )
            ),
        }
    )
    return vol.Schema(fields)


class SwegonModbusTcpConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Swegon Modbus TCP/IP."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> Any:
        """Handle the initial setup step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            host = str(user_input[CONF_HOST]).strip()
            port = int(user_input[CONF_PORT])
            slave_id = int(user_input[CONF_SLAVE_ID])
            protocol = str(user_input[CONF_PROTOCOL])
            model = str(user_input[CONF_MODEL])
            scan_interval = int(
                user_input.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
            )

            if not host:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(f"{DOMAIN}_{host}:{port}:{slave_id}")
                self._abort_if_unique_id_configured()

                client = SwegonModbusTcpClient(
                    host=host,
                    port=port,
                    protocol=protocol,
                    slave_id=slave_id,
                )
                probe_addr = 6200 if model == MODEL_CASA else 72
                try:
                    await client.async_test_connection("input", probe_addr)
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
                        CONF_PROTOCOL: protocol,
                        CONF_SLAVE_ID: slave_id,
                        CONF_OUTDOOR_TEMP_SCALE: str(
                            user_input.get(CONF_OUTDOOR_TEMP_SCALE, OUTDOOR_SCALE_AUTO)
                        ),
                        CONF_SCAN_INTERVAL: scan_interval,
                    }
                    return self.async_create_entry(
                        title=cleaned[CONF_NAME],
                        data=cleaned,
                    )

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
        """Return the options flow handler (compatible with HA 2023–2026+)."""
        return SwegonModbusTcpOptionsFlow(config_entry)


class SwegonModbusTcpOptionsFlow(config_entries.OptionsFlow):
    """Handle runtime options (IP, protocol, model, outdoor temp decimal scale)."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialize without assigning to read-only self.config_entry property."""
        self._entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> Any:
        """Manage the options."""
        if user_input is not None:
            cleaned = {
                CONF_MODEL: str(user_input[CONF_MODEL]),
                CONF_HOST: str(user_input[CONF_HOST]).strip(),
                CONF_PORT: int(user_input[CONF_PORT]),
                CONF_PROTOCOL: str(user_input[CONF_PROTOCOL]),
                CONF_SLAVE_ID: int(user_input[CONF_SLAVE_ID]),
                CONF_OUTDOOR_TEMP_SCALE: str(user_input[CONF_OUTDOOR_TEMP_SCALE]),
                CONF_SCAN_INTERVAL: int(
                    user_input.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
                ),
            }
            return self.async_create_entry(title="", data=cleaned)

        entry = getattr(self, "config_entry", None) or self._entry
        current = {**entry.data, **entry.options}
        return self.async_show_form(
            step_id="init",
            data_schema=_build_schema(current, include_name=False),
        )
