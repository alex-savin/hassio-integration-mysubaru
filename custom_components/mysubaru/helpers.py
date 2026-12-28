"""Shared helper functions for MySubaru integration."""

from __future__ import annotations

import asyncio
from datetime import datetime
import json
import re
from typing import Any, Dict

import aiohttp

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .const import CONF_API_TOKEN, DEFAULT_RUN_MINUTES, DOMAIN

# Default timeout for HTTP requests in seconds
HTTP_TIMEOUT = 30
# The app waits up to 75 seconds for the vehicle to confirm a command
COMMAND_TIMEOUT = 100


def auth_headers(api_token: str | None) -> Dict[str, str]:
    """Return the headers for the app's optional API token."""
    return {"Authorization": f"Bearer {api_token}"} if api_token else {}


class AppError(HomeAssistantError):
    """A request to the app failed. ``reason`` is a stable key for the cause."""

    def __init__(self, message: str, reason: str = "") -> None:
        super().__init__(message)
        self.reason = reason


def normalize_ws_url(url: str) -> str:
    """Complete an address such as ``http://host:8080`` to the websocket URL."""
    url = re.sub(r"^http", "ws", url.strip().rstrip("/"))
    if "://" not in url:
        url = f"ws://{url}"
    return url if url.endswith("/ws") else f"{url}/ws"


def http_base(ws_url: str) -> str:
    """Return the base of the app's HTTP endpoints."""
    return re.sub(r"^ws", "http", ws_url).rsplit("/", 1)[0]


def _parse_error(body: str) -> tuple[str, str]:
    """Return the message and the reason of a failed request.

    Login endpoints of app 1.5.0 and newer answer with JSON, others with text.
    """
    try:
        data = json.loads(body)
        return str(data["error"]), str(data.get("reason") or "")
    except (ValueError, KeyError, TypeError, AttributeError):
        return body.strip() or "unknown error", ""


async def async_app_request(
    hass: HomeAssistant,
    url: str,
    *,
    method: str = "post",
    payload: Any = None,
    api_token: str | None = None,
    error_context: str = "Request",
    timeout: float = HTTP_TIMEOUT,
) -> Dict[str, Any]:
    """Call the app using Home Assistant's shared aiohttp session.

    Returns the parsed JSON body, or an empty dict when the body is empty or
    not valid JSON. Raises ``AppError`` on timeout, transport error, or any HTTP
    status >= 400.
    """
    session = async_get_clientsession(hass)
    try:
        async with asyncio.timeout(timeout):
            async with session.request(
                method, url, json=payload, headers=auth_headers(api_token)
            ) as resp:
                if resp.status == 401:
                    raise AppError(
                        f"{error_context} failed: the MySubaru app did not accept the "
                        "API token; reconfigure the integration with the app's "
                        "api_token",
                        "invalid_api_token",
                    )
                if resp.status >= 400:
                    message, reason = _parse_error(await resp.text())
                    raise AppError(
                        f"{error_context} failed ({resp.status}): {message}", reason
                    )
                try:
                    data = await resp.json(content_type=None)
                except ValueError:
                    return {}
                return {} if data is None else data
    except TimeoutError as err:
        # The app answers at once, unless it waits for MySubaru.
        raise AppError(
            f"{error_context} timed out after {timeout}s",
            "cannot_connect" if method == "get" else "mysubaru_unavailable",
        ) from err
    except (aiohttp.ClientError, ValueError) as err:
        raise AppError(f"{error_context} failed: {err}", "cannot_connect") from err


async def async_api_call(
    hass: HomeAssistant,
    url: str,
    *,
    method: str = "post",
    payload: Any = None,
    error_context: str = "Request",
    timeout: float = HTTP_TIMEOUT,
) -> Dict[str, Any]:
    """Call the app with the API token of the config entry."""
    return await async_app_request(
        hass,
        url,
        method=method,
        payload=payload,
        api_token=hass.data.get(DOMAIN, {}).get(CONF_API_TOKEN),
        error_context=error_context,
        timeout=timeout,
    )


async def async_command(
    hass: HomeAssistant,
    url: str,
    *,
    payload: Any = None,
    error_context: str = "Command",
) -> None:
    """Send a command and raise ``HomeAssistantError`` unless it succeeded.

    The app also answers HTTP 200 if the vehicle rejected the command or did not
    confirm it. The outcome is in ``status``, or in ``locate_status`` for a
    location update.
    """
    result = await async_api_call(
        hass,
        url,
        payload=payload,
        error_context=error_context,
        timeout=COMMAND_TIMEOUT,
    )
    if not isinstance(result, dict):
        return
    outcomes = (result.get("status"), result.get("locate_status"))
    if "error" in outcomes:
        reason = result.get("message") or "the vehicle did not carry it out"
        raise HomeAssistantError(f"{error_context} failed: {reason}")
    if "timeout" in outcomes:
        raise HomeAssistantError(
            f"{error_context}: no confirmation from the vehicle yet; "
            "it may still carry it out"
        )


def get_vehicle(store: Dict[str, Any], vin: str) -> Dict[str, Any] | None:
    """Return the current data of a vehicle.

    None if there is none, also when the connection to the app was lost, so that
    entities don't show old values as if they were current.
    """
    if store.get("stale"):
        return None
    return store.get("vehicles", {}).get(vin)


def climate_profile_labels(vehicle: Dict[str, Any]) -> Dict[str, str]:
    """Return the names to show for the climate profiles, by their key."""
    labels: Dict[str, str] = {}
    for key, profile in (vehicle.get("ClimateProfiles") or {}).items():
        name = profile.get("name") or key
        preset_type = profile.get("presetType")
        if key.startswith("quick_"):
            # A copy of the preset that the app's quick start button uses
            label = "Quick Start"
        else:
            label = {
                "subaruPreset": "Subaru Preset",
                "userPreset": "User Preset",
            }.get(preset_type, preset_type)
        labels[key] = f"{name} ({label})" if label else name
    return labels


def climate_profile_minutes(vehicle: Dict[str, Any], key: str | None) -> int:
    """Return how long the engine runs with a climate profile."""
    profile = (vehicle.get("ClimateProfiles") or {}).get(key) or {}
    try:
        return int(profile["runTimeMinutes"]) or DEFAULT_RUN_MINUTES
    except (KeyError, TypeError, ValueError):
        return DEFAULT_RUN_MINUTES


async def async_remote_start(
    hass: HomeAssistant,
    vin: str,
    *,
    profile: str | None = None,
    run_time: int | None = None,
) -> None:
    """Start the engine.

    Without a profile (its key), the one selected in the Climate Profile entity is
    used, and without a run time, the one of the profile.
    """
    store: Dict[str, Any] = hass.data.get(DOMAIN, {})
    base_http = store.get("runtime", {}).get("base_http")
    if not base_http:
        raise HomeAssistantError("MySubaru server base URL is unavailable")

    profile = profile or store.get("selected_climate_profile", {}).get(vin)
    payload: Dict[str, Any] = {}
    if profile:
        payload["profile"] = profile
    if run_time:
        payload["run_time"] = run_time
    # For the estimate of how long the engine is running
    vehicle = store.get("vehicles", {}).get(vin, {})
    store.setdefault("start_minutes", {})[vin] = run_time or climate_profile_minutes(
        vehicle, profile
    )
    await async_command(
        hass,
        f"{base_http}/vehicle/{vin}/remote_start",
        payload=payload or None,
        error_context="Remote start",
    )


def get_reported_at(vehicle: Dict[str, Any]) -> datetime | None:
    """Return when the vehicle sent its data to MySubaru, if the app tells.

    This can be long before the app fetched the data.
    """
    value = vehicle.get("ReportedAt")
    return dt_util.parse_datetime(value) if isinstance(value, str) else None


def get_lock_status(vehicle: Dict[str, Any]) -> bool | None:
    """Determine if vehicle is locked based on door lock states.

    Returns:
        True if all doors are locked
        False if any door is unlocked
        None if lock status cannot be determined
    """
    doors = vehicle.get("Doors", {}) or {}
    if not doors:
        return None

    locks = []
    for door in doors.values():
        val = door.get("Lock")
        if not val:
            continue
        norm = val.strip().upper()
        if norm in {"UNKNOWN", "NOT_EQUIPPED"}:
            continue
        locks.append(norm)

    if not locks:
        return None
    return all(lock == "LOCKED" for lock in locks)


def get_door_lock_states(vehicle: Dict[str, Any]) -> Dict[str, str]:
    """Get individual door lock states for display in entity attributes.

    Returns a dict like:
        {
            "door_boot": "LOCKED",
            "door_front_left": "LOCKED",
            "door_front_right": "LOCKED",
            "door_rear_left": "LOCKED",
            "door_rear_right": "LOCKED",
        }
    """
    doors = vehicle.get("Doors", {}) or {}
    result: Dict[str, str] = {}

    for name, door in doors.items():
        lock_val = door.get("Lock")
        if not lock_val:
            continue
        norm = lock_val.strip().upper()
        if norm in {"UNKNOWN", "NOT_EQUIPPED"}:
            continue
        result[name] = norm

    return result
