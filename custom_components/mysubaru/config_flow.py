"""Config flow for MySubaru websocket integration with 2FA assist."""

from __future__ import annotations

import asyncio
import re
from typing import Any, Dict

import aiohttp
import secrets
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import (
    CONF_API_TOKEN,
    CONF_DEVICE_ID,
    CONF_DEVICE_NAME,
    CONF_PASSWORD,
    CONF_PIN,
    CONF_REGION,
    CONF_USERNAME,
    CONF_WS_URL,
    DEFAULT_REGION,
    DEFAULT_WS_URL,
    DOMAIN,
)
from .helpers import auth_headers

_TOKEN_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


def _http_base(ws_url: str) -> str:
    # naive conversion: ws://host:port/ws -> http://host:port
    if ws_url.startswith("wss://"):
        return re.sub(r"^wss://", "https://", ws_url).rsplit("/", 1)[0]
    return re.sub(r"^ws://", "http://", ws_url).rsplit("/", 1)[0]


def _error_key(err: Exception) -> str:
    if isinstance(err, aiohttp.ClientResponseError) and err.status == 401:
        return "invalid_api_token"
    return "cannot_connect"


class MySubaruConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._ws_url: str | None = None
        self._creds: Dict[str, Any] | None = None
        self._api_token: str | None = None

    async def _get_json(self, url: str) -> Dict[str, Any]:
        session = async_get_clientsession(self.hass)
        async with asyncio.timeout(10):
            async with session.get(url, headers=auth_headers(self._api_token)) as resp:
                resp.raise_for_status()
                return await resp.json()

    async def _post_json(
        self, url: str, payload: Dict[str, Any] | None = None
    ) -> Dict[str, Any]:
        session = async_get_clientsession(self.hass)
        async with asyncio.timeout(10):
            async with session.post(
                url, json=payload, headers=auth_headers(self._api_token)
            ) as resp:
                resp.raise_for_status()
                try:
                    return await resp.json()
                except Exception:
                    return {}

    async def async_step_user(self, user_input=None):
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        errors: Dict[str, str] = {}

        if user_input is not None:
            ws_url: str = user_input[CONF_WS_URL]
            self._ws_url = ws_url
            self._api_token = user_input.get(CONF_API_TOKEN)
            self._creds = {
                CONF_USERNAME: user_input[CONF_USERNAME],
                CONF_PASSWORD: user_input[CONF_PASSWORD],
                CONF_PIN: user_input[CONF_PIN],
                CONF_DEVICE_ID: user_input[CONF_DEVICE_ID],
                CONF_DEVICE_NAME: user_input[CONF_DEVICE_NAME],
                CONF_REGION: user_input.get(CONF_REGION, DEFAULT_REGION),
            }

            base = _http_base(ws_url)
            config_url = f"{base}/auth/config"
            try:
                await self._post_json(config_url, self._creds)
                status = await self._get_json(f"{base}/auth/status")
            except Exception as err:
                errors["base"] = _error_key(err)
            else:
                if status.get("requires_2fa"):
                    try:
                        await self._post_json(f"{base}/auth/send_code")
                    except Exception:
                        errors["base"] = "cannot_connect"
                    if not errors:
                        return await self.async_step_verify()
                else:
                    data = dict(user_input)
                    return self.async_create_entry(
                        title="MySubaru Websocket", data=data
                    )

        default_device_id = (
            user_input.get(CONF_DEVICE_ID) if user_input else secrets.token_hex(16)
        )
        default_device_name = (
            user_input.get(CONF_DEVICE_NAME)
            if user_input
            else "Hassio MySubaru Websocket App"
        )

        data_schema = vol.Schema(
            {
                vol.Required(CONF_WS_URL, default=DEFAULT_WS_URL): str,
                vol.Required(CONF_USERNAME): str,
                vol.Required(CONF_PASSWORD): str,
                vol.Required(CONF_PIN): str,
                vol.Required(CONF_DEVICE_ID, default=default_device_id): str,
                vol.Required(CONF_DEVICE_NAME, default=default_device_name): str,
                vol.Optional(CONF_REGION, default=DEFAULT_REGION): vol.In(
                    ["USA", "CAN"]
                ),
                vol.Optional(CONF_API_TOKEN): _TOKEN_SELECTOR,
            }
        )
        return self.async_show_form(
            step_id="user", data_schema=data_schema, errors=errors
        )

    async def async_step_reconfigure(self, user_input=None):
        """Change how to connect to the app; the credentials stay the same."""
        entry = self._get_reconfigure_entry()
        errors: Dict[str, str] = {}
        if user_input is not None:
            self._api_token = user_input.get(CONF_API_TOKEN)
            try:
                await self._get_json(
                    f"{_http_base(user_input[CONF_WS_URL])}/auth/status"
                )
            except Exception as err:
                errors["base"] = _error_key(err)
            else:
                data = {k: v for k, v in entry.data.items() if k != CONF_API_TOKEN}
                return self.async_update_reload_and_abort(
                    entry, data={**data, **user_input}
                )

        data_schema = vol.Schema(
            {
                vol.Required(CONF_WS_URL): str,
                vol.Optional(CONF_API_TOKEN): _TOKEN_SELECTOR,
            }
        )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                data_schema, user_input or entry.data
            ),
            errors=errors,
        )

    async def async_step_verify(self, user_input=None):
        errors: Dict[str, str] = {}
        if user_input is not None and self._ws_url and self._creds:
            code = user_input["code"]
            base = _http_base(self._ws_url)
            verify_url = f"{base}/auth/verify?code={code}"
            try:
                await self._post_json(verify_url)
            except Exception:
                errors["base"] = "cannot_connect"
            else:
                data = {CONF_WS_URL: self._ws_url, **self._creds}
                if self._api_token:
                    data[CONF_API_TOKEN] = self._api_token
                return self.async_create_entry(title="MySubaru Websocket", data=data)

        data_schema = vol.Schema({vol.Required("code"): str})
        return self.async_show_form(
            step_id="verify", data_schema=data_schema, errors=errors
        )
