"""Serves the dashboard cards that come with the integration."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

from .const import DOMAIN

CARDS_FILE = "mysubaru-cards.js"
CARDS_URL = f"/{DOMAIN}/{CARDS_FILE}"


async def async_register_cards(hass: HomeAssistant) -> None:
    """Make the cards available in every dashboard, without a resource entry."""
    path = Path(__file__).parent / "frontend" / CARDS_FILE
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARDS_URL, str(path), True)]
    )
    # Browsers cache the file, so its address changes with every version.
    integration = await async_get_integration(hass, DOMAIN)
    add_extra_js_url(hass, f"{CARDS_URL}?v={integration.version}")
