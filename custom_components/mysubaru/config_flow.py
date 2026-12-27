"""Config flow: finds the app, logs in to MySubaru and verifies the device.

The app does the actual login. Every way in (setup, signing in again, changing
the account) goes through ``_async_login`` and, if MySubaru doesn't know this
installation yet, through the ``contact`` and ``verify`` steps.
"""

from __future__ import annotations

from collections.abc import Mapping
import re
import secrets
from typing import TYPE_CHECKING, Any, Dict

import voluptuous as vol
from homeassistant.config_entries import (
    SOURCE_REAUTH,
    SOURCE_RECONFIGURE,
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
)
from homeassistant.data_entry_flow import section
from homeassistant.helpers.selector import (
    BooleanSelector,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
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
    DEFAULT_DEVICE_NAME,
    DEFAULT_REGION,
    DEFAULT_WS_URL,
    DOMAIN,
)
from .helpers import AppError, async_app_request, http_base, normalize_ws_url

if TYPE_CHECKING:
    from homeassistant.helpers.service_info.hassio import HassioServiceInfo

SECTION_ADVANCED = "advanced"
CONF_CONTACT = "contact"
CONF_CODE = "code"
CONF_RESEND = "resend"

# A login takes a few seconds, and up to a minute if MySubaru is slow.
LOGIN_TIMEOUT = 60

# Reasons that have a text of their own under config.error.
ERRORS = {
    "account_locked",
    "cannot_connect",
    "code_expired",
    "invalid_account",
    "invalid_api_token",
    "invalid_auth",
    "invalid_code",
    "invalid_pin",
    "mysubaru_unavailable",
    "no_vehicles",
    "password_warning",
    "recently_rejected",
    "too_many_attempts",
}

_PASSWORD = TextSelector(
    TextSelectorConfig(type=TextSelectorType.PASSWORD, autocomplete="current-password")
)
_SECRET = TextSelector(
    TextSelectorConfig(type=TextSelectorType.PASSWORD, autocomplete="off")
)
_EMAIL = TextSelector(
    TextSelectorConfig(type=TextSelectorType.EMAIL, autocomplete="username")
)
_REGION = SelectSelector(
    SelectSelectorConfig(
        options=[
            SelectOptionDict(value="USA", label="United States"),
            SelectOptionDict(value="CAN", label="Canada"),
        ],
        mode=SelectSelectorMode.DROPDOWN,
    )
)


def _suggest(value: Any) -> Dict[str, Any]:
    return {"suggested_value": value} if value else {}


def _form_errors(reason: str) -> Dict[str, str]:
    """Show an error at the field that it is about, if there is one."""
    if reason not in ERRORS:
        reason = "login_failed"
    field = {"invalid_pin": CONF_PIN, "invalid_code": CONF_CODE}.get(reason, "base")
    return {field: reason}


def _valid_pin(pin: str) -> bool:
    return re.fullmatch(r"[0-9]{4}", pin) is not None


class MySubaruConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up the integration, and repair or change its login."""

    VERSION = 1

    def __init__(self) -> None:
        self._ws_url: str = DEFAULT_WS_URL
        self._api_token: str | None = None
        self._creds: Dict[str, Any] = {}

    # ── The app ─────────────────────────────────────────────────────────

    async def _async_request(
        self, method: str, path: str, payload: Any = None
    ) -> Dict[str, Any]:
        return await async_app_request(
            self.hass,
            f"{http_base(self._ws_url)}{path}",
            method=method,
            payload=payload,
            api_token=self._api_token,
            timeout=10 if method == "get" else LOGIN_TIMEOUT,
        )

    async def _async_status(self) -> Dict[str, Any]:
        return await self._async_request("get", "/auth/status")

    async def _async_login(self) -> bool:
        """Log in with the current credentials; False if a code is needed."""
        result = await self._async_request("post", "/auth/config", self._creds)
        if "requires_2fa" not in result:  # app before 1.3.0
            result = await self._async_status()
        return not result.get("requires_2fa")

    def _use_entry(self, entry: ConfigEntry) -> None:
        self._ws_url = entry.data[CONF_WS_URL]
        self._api_token = entry.data.get(CONF_API_TOKEN)
        self._creds = {
            key: value
            for key, value in entry.data.items()
            if key not in (CONF_WS_URL, CONF_API_TOKEN)
        }

    async def _async_finish(self) -> ConfigFlowResult:
        data = {CONF_WS_URL: self._ws_url, **self._creds}
        if self._api_token:
            data[CONF_API_TOKEN] = self._api_token
        if self.source == SOURCE_REAUTH:
            return self.async_update_reload_and_abort(
                self._get_reauth_entry(), data=data
            )
        if self.source == SOURCE_RECONFIGURE:
            return self.async_update_reload_and_abort(
                self._get_reconfigure_entry(), data=data
            )
        return self.async_create_entry(title="MySubaru Websocket", data=data)

    # ── Setup ───────────────────────────────────────────────────────────

    async def async_step_hassio(
        self, discovery_info: HassioServiceInfo
    ) -> ConfigFlowResult:
        """The app announced itself (app 1.5.0 and newer)."""
        await self._async_handle_discovery_without_unique_id()
        config = discovery_info.config
        self._ws_url = f"ws://{config['host']}:{config['port']}/ws"
        self._api_token = config.get(CONF_API_TOKEN)
        self.context["title_placeholders"] = {"name": "MySubaru"}
        return self._show_user_form({})

    async def async_step_user(
        self, user_input: Dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        if user_input is None:
            # Say at once if the app is missing, not after everything was typed.
            try:
                await self._async_status()
            except AppError as err:
                return self._show_user_form(_form_errors(err.reason))
            return self._show_user_form({})

        advanced = user_input[SECTION_ADVANCED]
        self._ws_url = normalize_ws_url(advanced[CONF_WS_URL])
        self._api_token = advanced.get(CONF_API_TOKEN)
        self._creds = {
            CONF_USERNAME: user_input[CONF_USERNAME].strip(),
            CONF_PASSWORD: user_input[CONF_PASSWORD],
            CONF_PIN: user_input[CONF_PIN].strip(),
            CONF_DEVICE_ID: advanced.get(CONF_DEVICE_ID)
            or self._creds.get(CONF_DEVICE_ID)
            or secrets.token_hex(16),
            CONF_DEVICE_NAME: advanced[CONF_DEVICE_NAME],
            CONF_REGION: user_input[CONF_REGION],
        }
        if not _valid_pin(self._creds[CONF_PIN]):
            return self._show_user_form({CONF_PIN: "invalid_pin"})
        try:
            if await self._async_login():
                return await self._async_finish()
        except AppError as err:
            return self._show_user_form(_form_errors(err.reason))
        return await self.async_step_contact()

    def _show_user_form(self, errors: Dict[str, str]) -> ConfigFlowResult:
        creds = self._creds
        app_problem = errors.get("base") in ("cannot_connect", "invalid_api_token")
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_USERNAME, description=_suggest(creds.get(CONF_USERNAME))
                ): _EMAIL,
                vol.Required(
                    CONF_PASSWORD, description=_suggest(creds.get(CONF_PASSWORD))
                ): _PASSWORD,
                vol.Required(
                    CONF_PIN, description=_suggest(creds.get(CONF_PIN))
                ): _SECRET,
                vol.Required(
                    CONF_REGION, default=creds.get(CONF_REGION, DEFAULT_REGION)
                ): _REGION,
                vol.Required(SECTION_ADVANCED): section(
                    vol.Schema(
                        {
                            vol.Required(CONF_WS_URL, default=self._ws_url): str,
                            vol.Optional(
                                CONF_API_TOKEN, description=_suggest(self._api_token)
                            ): _SECRET,
                            vol.Required(
                                CONF_DEVICE_NAME,
                                default=creds.get(
                                    CONF_DEVICE_NAME, DEFAULT_DEVICE_NAME
                                ),
                            ): str,
                            vol.Optional(CONF_DEVICE_ID): str,
                        }
                    ),
                    {"collapsed": not app_problem},
                ),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    # ── Verification code ───────────────────────────────────────────────

    async def async_step_contact(
        self, user_input: Dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose where MySubaru sends the verification code."""
        if user_input is None:
            return await self._async_show_contact_form({})
        try:
            try:
                await self._async_send_code(user_input.get(CONF_CONTACT))
            except AppError as err:
                if err.reason in ("cannot_connect", "invalid_api_token"):
                    raise
                # The form may have been open for hours, until the session with
                # MySubaru expired. Log in again and retry once.
                if await self._async_login():
                    return await self._async_finish()
                await self._async_send_code(user_input.get(CONF_CONTACT))
        except AppError as err:
            return await self._async_show_contact_form(_form_errors(err.reason))
        return self._show_verify_form({})

    async def _async_send_code(self, method: str | None) -> None:
        query = f"?method={method}" if method else ""
        await self._async_request("post", f"/auth/send_code{query}")

    async def _async_show_contact_form(
        self, errors: Dict[str, str]
    ) -> ConfigFlowResult:
        try:
            methods = (await self._async_status()).get("contact_methods") or {}
        except AppError as err:
            methods, errors = {}, _form_errors(err.reason)
        # The user name and the email address are often the same.
        by_address = {address: method for method, address in methods.items()}
        schema: Dict[Any, Any] = {}
        if by_address:
            schema[
                vol.Required(CONF_CONTACT, default=next(iter(by_address.values())))
            ] = SelectSelector(
                SelectSelectorConfig(
                    options=[
                        SelectOptionDict(value=method, label=address)
                        for address, method in by_address.items()
                    ],
                    mode=SelectSelectorMode.LIST,
                )
            )
        # Apps before 1.5.0 don't tell the methods and always send an email.
        return self.async_show_form(
            step_id="contact", data_schema=vol.Schema(schema), errors=errors
        )

    async def async_step_verify(
        self, user_input: Dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Enter the verification code."""
        if user_input is None:
            return self._show_verify_form({})
        if user_input.get(CONF_RESEND):
            return await self._async_show_contact_form({})
        code = re.sub(r"\s", "", user_input.get(CONF_CODE, ""))
        if not re.fullmatch(r"[0-9]{6}", code):
            return self._show_verify_form({CONF_CODE: "invalid_code"})
        try:
            await self._async_request("post", f"/auth/verify?code={code}")
        except AppError as err:
            if err.reason == "code_expired":
                return await self._async_show_contact_form({"base": "code_expired"})
            return self._show_verify_form(_form_errors(err.reason))
        return await self._async_finish()

    def _show_verify_form(self, errors: Dict[str, str]) -> ConfigFlowResult:
        schema = vol.Schema(
            {
                vol.Optional(CONF_CODE): TextSelector(
                    TextSelectorConfig(autocomplete="one-time-code")
                ),
                vol.Optional(CONF_RESEND, default=False): BooleanSelector(),
            }
        )
        return self.async_show_form(step_id="verify", data_schema=schema, errors=errors)

    # ── Signing in again ────────────────────────────────────────────────

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """MySubaru wants something from the user: ask only for that."""
        self._use_entry(self._get_reauth_entry())
        try:
            status = await self._async_status()
        except AppError:
            return await self.async_step_reauth_confirm()
        if status.get("requires_2fa"):
            return await self.async_step_contact()
        if status.get("authenticated") and status.get("pin_rejected"):
            return await self.async_step_reauth_pin()
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: Dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._async_step_secret(
            "reauth_confirm", CONF_PASSWORD, user_input
        )

    async def async_step_reauth_pin(
        self, user_input: Dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._async_step_secret("reauth_pin", CONF_PIN, user_input)

    async def _async_step_secret(
        self, step_id: str, field: str, user_input: Dict[str, Any] | None
    ) -> ConfigFlowResult:
        errors: Dict[str, str] = {}
        if user_input is not None:
            value = user_input[field]
            if field == CONF_PIN and not _valid_pin(value):
                errors = {CONF_PIN: "invalid_pin"}
            else:
                self._creds[field] = value
                try:
                    if await self._async_login():
                        return await self._async_finish()
                    return await self.async_step_contact()
                except AppError as err:
                    errors = _form_errors(err.reason)
        schema = vol.Schema(
            {vol.Required(field): _PASSWORD if field == CONF_PASSWORD else _SECRET}
        )
        if errors.keys() - {"base", field}:
            errors = {"base": "login_failed"}  # about a field that is not shown
        return self.async_show_form(
            step_id=step_id,
            data_schema=schema,
            errors=errors,
            description_placeholders={"username": self._creds.get(CONF_USERNAME, "")},
        )

    # ── Reconfigure ─────────────────────────────────────────────────────

    async def async_step_reconfigure(
        self, user_input: Dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        self._use_entry(self._get_reconfigure_entry())
        return self.async_show_menu(
            step_id="reconfigure", menu_options=["account", "connection"]
        )

    async def async_step_account(
        self, user_input: Dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the MySubaru account; empty secrets stay as they are."""
        errors: Dict[str, str] = {}
        if user_input is not None:
            pin = user_input.get(CONF_PIN)
            if pin and not _valid_pin(pin):
                errors = {CONF_PIN: "invalid_pin"}
            else:
                self._creds.update({k: v for k, v in user_input.items() if v})
                try:
                    if await self._async_login():
                        return await self._async_finish()
                    return await self.async_step_contact()
                except AppError as err:
                    errors = _form_errors(err.reason)
        schema = vol.Schema(
            {
                vol.Required(CONF_USERNAME, default=self._creds[CONF_USERNAME]): _EMAIL,
                vol.Optional(CONF_PASSWORD): _PASSWORD,
                vol.Optional(CONF_PIN): _SECRET,
                vol.Required(
                    CONF_REGION, default=self._creds.get(CONF_REGION, DEFAULT_REGION)
                ): _REGION,
            }
        )
        return self.async_show_form(
            step_id="account", data_schema=schema, errors=errors
        )

    async def async_step_connection(
        self, user_input: Dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change how to connect to the app; the account stays the same."""
        errors: Dict[str, str] = {}
        if user_input is not None:
            self._ws_url = normalize_ws_url(user_input[CONF_WS_URL])
            self._api_token = user_input.get(CONF_API_TOKEN)
            try:
                await self._async_status()
            except AppError as err:
                errors = _form_errors(err.reason)
            else:
                return await self._async_finish()
        schema = vol.Schema(
            {
                vol.Required(CONF_WS_URL, default=self._ws_url): str,
                vol.Optional(
                    CONF_API_TOKEN, description=_suggest(self._api_token)
                ): _SECRET,
            }
        )
        return self.async_show_form(
            step_id="connection", data_schema=schema, errors=errors
        )
