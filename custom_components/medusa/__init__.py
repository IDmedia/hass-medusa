"""The Medusa integration."""

from __future__ import annotations

from homeassistant.const import (
    CONF_API_KEY,
    CONF_HOST,
    CONF_PORT,
    CONF_SSL,
    Platform,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import MedusaClient
from .const import CONF_WEB_ROOT
from .coordinator import MedusaConfigEntry, MedusaCoordinator

PLATFORMS = [Platform.SENSOR]


def create_client(hass: HomeAssistant, data: dict) -> MedusaClient:
    """Create a Medusa client from config entry data."""
    return MedusaClient(
        async_get_clientsession(hass),
        host=data[CONF_HOST],
        port=int(data[CONF_PORT]),
        ssl=bool(data.get(CONF_SSL, False)),
        web_root=data.get(CONF_WEB_ROOT, ""),
        api_key=data[CONF_API_KEY],
    )


async def async_setup_entry(hass: HomeAssistant, entry: MedusaConfigEntry) -> bool:
    """Set up Medusa from a config entry."""
    coordinator = MedusaCoordinator(hass, entry, create_client(hass, dict(entry.data)))
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: MedusaConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_update_listener(hass: HomeAssistant, entry: MedusaConfigEntry) -> None:
    """Reload when the options change."""
    await hass.config_entries.async_reload(entry.entry_id)
