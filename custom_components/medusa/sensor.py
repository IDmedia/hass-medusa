"""Sensor of the Medusa integration."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.sensor import (
    PLATFORM_SCHEMA as SENSOR_PLATFORM_SCHEMA,
    SensorEntity,
)
from homeassistant.config_entries import SOURCE_IMPORT
from homeassistant.const import (
    CONF_HOST,
    CONF_NAME,
    CONF_PORT,
    CONF_PROTOCOL,
    CONF_TOKEN,
)
from homeassistant.core import DOMAIN as HOMEASSISTANT_DOMAIN, HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import config_validation as cv, issue_registry as ir
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import (
    AddConfigEntryEntitiesCallback,
    AddEntitiesCallback,
)
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType
from homeassistant.helpers.update_coordinator import CoordinatorEntity
import voluptuous as vol

from .const import (
    CONF_SORT,
    CONF_WEB_ROOT,
    DEFAULT_HOST,
    DEFAULT_NAME,
    DEFAULT_PORT,
    DEFAULT_SORT,
    DOMAIN,
)
from .coordinator import MedusaConfigEntry, MedusaCoordinator

_LOGGER = logging.getLogger(__name__)

# Only used to import a YAML setup into a config entry.
PLATFORM_SCHEMA = SENSOR_PLATFORM_SCHEMA.extend(
    {
        vol.Required(CONF_TOKEN): cv.string,
        vol.Optional(CONF_PORT, default=DEFAULT_PORT): cv.port,
        vol.Optional(CONF_HOST, default=DEFAULT_HOST): cv.string,
        vol.Optional(CONF_PROTOCOL, default="http"): vol.In(["http", "https"]),
        vol.Optional(CONF_NAME, default=DEFAULT_NAME): cv.string,
        vol.Optional(CONF_SORT, default=DEFAULT_SORT): vol.In(["name", "date"]),
        vol.Optional(CONF_WEB_ROOT, default=""): cv.string,
    }
)


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType | None = None,
) -> None:
    """Import a YAML setup into a config entry."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_IMPORT}, data=dict(config)
    )
    if (
        result["type"] is FlowResultType.CREATE_ENTRY
        or result.get("reason") == "already_configured"
    ):
        ir.async_create_issue(
            hass,
            HOMEASSISTANT_DOMAIN,
            f"deprecated_yaml_{DOMAIN}",
            is_fixable=False,
            issue_domain=DOMAIN,
            severity=ir.IssueSeverity.WARNING,
            translation_key="deprecated_yaml",
            translation_placeholders={"domain": DOMAIN, "integration_title": "Medusa"},
        )
    else:
        _LOGGER.warning("Could not import the YAML setup of %s: %s", DOMAIN, result)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MedusaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the Medusa sensor."""
    async_add_entities([MedusaUpcomingSensor(entry.runtime_data, entry)])


class MedusaUpcomingSensor(CoordinatorEntity[MedusaCoordinator], SensorEntity):
    """Upcoming episodes, in the format of the Upcoming Media Card."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_icon = "mdi:television-classic"
    # The list of episodes is large and only useful right now.
    _unrecorded_attributes = frozenset({"data"})

    def __init__(
        self, coordinator: MedusaCoordinator, entry: MedusaConfigEntry
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = entry.entry_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Medusa",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def native_value(self) -> str:
        """Return "success", as the YAML version of this sensor did."""
        return "success"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the episodes."""
        return {"data": self.coordinator.data}
