"""Sensibo Extended integration."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import SensiboClient
from .const import DOMAIN, NAME, PLATFORMS, VERSION
from .coordinator import SensiboCoordinator

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    from .websocket import async_register

    async_register(hass)
    from .services import async_register as register_services

    register_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    client = SensiboClient(async_get_clientsession(hass), entry.data.get("api_key", ""), entry.data.get("cookies"))
    client.read_only = bool(entry.options.get("read_only", False))
    coordinator = SensiboCoordinator(hass, entry, client)
    await coordinator.initialize()
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    if "sensibo-extended" not in hass.data.get("frontend_panels", {}):
        if not hass.data.get(f"{DOMAIN}_static"):
            await hass.http.async_register_static_paths(
                [StaticPathConfig("/sensibo_extended_static", str(Path(__file__).parent / "frontend"), True)]
            )
            hass.data[f"{DOMAIN}_static"] = True
        await panel_custom.async_register_panel(
            hass,
            frontend_url_path="sensibo-extended",
            webcomponent_name="sensibo-extended-panel",
            sidebar_title=NAME,
            sidebar_icon="mdi:air-conditioner",
            module_url=f"/sensibo_extended_static/panel.js?v={VERSION}",
            config={"version": VERSION},
        )
    await coordinator.start()
    entry.async_on_unload(entry.add_update_listener(_options_updated))
    return True


async def _options_updated(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    await entry.runtime_data.stop()
    hass.data[DOMAIN].pop(entry.entry_id, None)
    if not hass.data[DOMAIN]:
        frontend.async_remove_panel(hass, "sensibo-extended")
    return True
