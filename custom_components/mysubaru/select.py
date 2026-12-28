"""Select entities for MySubaru climate profiles."""

from __future__ import annotations

from typing import Any, Dict, List

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN, UPDATE_SIGNAL
from .device_info import build_device_info
from .helpers import climate_profile_labels, climate_profile_minutes, get_vehicle


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    added: set[str] = set()

    @callback
    def _maybe_add_entities() -> None:
        new_entities: List[MySubaruClimateProfileSelect] = []
        store: Dict[str, Any] = hass.data.get(DOMAIN, {})
        for vin, vehicle in store.get("vehicles", {}).items():
            key = f"{vin}-climate-profile"
            if key in added:
                continue
            added.add(key)
            new_entities.append(MySubaruClimateProfileSelect(vin, vehicle))
        if new_entities:
            async_add_entities(new_entities)

    _maybe_add_entities()
    entry.async_on_unload(
        async_dispatcher_connect(hass, UPDATE_SIGNAL, _maybe_add_entities)
    )


class MySubaruClimateProfileSelect(SelectEntity, RestoreEntity):
    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(self, vin: str, vehicle: Dict[str, Any]) -> None:
        self._vin = vin
        self._base_name = vehicle.get("CarNickname") or vehicle.get("CarName") or vin
        self._attr_unique_id = f"{vin}-climate-profile"
        self._attr_translation_key = "climate_profile"  # used by the cards
        self._attr_name = "Climate Profile"
        self._name_to_key: Dict[str, str] = {}
        self._key_to_name: Dict[str, str] = {}
        self._attr_options = []
        self._attr_current_option = None
        self._restored_option: str | None = None

    async def async_added_to_hass(self) -> None:
        # Restore previous state
        if (last_state := await self.async_get_last_state()) is not None:
            self._restored_option = last_state.state

        self.async_on_remove(
            async_dispatcher_connect(self.hass, UPDATE_SIGNAL, self._handle_update)
        )
        self._handle_update()

    @callback
    def _handle_update(self) -> None:
        store: Dict[str, Any] = self.hass.data.get(DOMAIN, {})
        vehicle = get_vehicle(store, self._vin)
        if vehicle is None:
            self._attr_available = False
            self.async_write_ha_state()
            return

        profiles: Dict[str, Any] = vehicle.get("ClimateProfiles", {}) or {}
        key_to_name = climate_profile_labels(vehicle)
        options = sorted(key_to_name.values())
        user_presets = sorted(
            name
            for key, name in key_to_name.items()
            if profiles[key].get("presetType") == "userPreset"
            and not key.startswith("quick_")
        )
        self._name_to_key = name_to_key = {n: k for k, n in key_to_name.items()}
        self._key_to_name = key_to_name
        self._attr_options = options
        self._attr_available = bool(options)

        selected_store: Dict[str, str] = store.setdefault(
            "selected_climate_profile", {}
        )
        stored = selected_store.get(self._vin)

        # Priority: 1) in-memory store, 2) restored state from disk, 3) first option
        if stored in key_to_name:
            current = key_to_name[stored]
        elif stored in options:
            current = stored
            selected_store[self._vin] = name_to_key.get(current, stored)
        elif self._restored_option and self._restored_option in options:
            # Restore from saved state after restart
            current = self._restored_option
            selected_store[self._vin] = name_to_key.get(current, current)
        else:
            current = options[0] if options else None
            if current:
                selected_store[self._vin] = name_to_key.get(current, current)

        self._attr_current_option = current

        self._attr_extra_state_attributes = {
            "vin": self._vin,
            "timestamp": store.get("timestamp"),
            "profile_keys": list(profiles.keys()),
            "selected_profile_key": selected_store.get(self._vin),
            "user_presets": user_presets,
            "run_minutes": {
                name: climate_profile_minutes(vehicle, key)
                for key, name in key_to_name.items()
            },
        }
        self.async_write_ha_state()

    async def async_select_option(self, option: str) -> None:
        if option not in self._name_to_key:
            raise ValueError(f"Invalid climate profile: {option}")
        store: Dict[str, Any] = self.hass.data.get(DOMAIN, {})
        selected_store: Dict[str, str] = store.setdefault(
            "selected_climate_profile", {}
        )
        selected_store[self._vin] = self._name_to_key[option]
        self._attr_current_option = option
        self.async_write_ha_state()

    @property
    def device_info(self):
        store: Dict[str, Any] = self.hass.data.get(DOMAIN, {})
        vehicle = store.get("vehicles", {}).get(self._vin, {})
        return build_device_info(self._vin, vehicle, self._base_name)
