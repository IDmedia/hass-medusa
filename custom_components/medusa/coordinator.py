"""Data update coordinator for the Medusa integration."""

from __future__ import annotations

from datetime import datetime
import logging
from pathlib import Path
import re
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import MedusaAuthError, MedusaClient, MedusaError
from .const import CONF_FOLDER, CONF_SORT, DEFAULT_NAME, DEFAULT_SORT, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)

type MedusaConfigEntry = ConfigEntry[MedusaCoordinator]

# The first item tells the Upcoming Media Card how to show the others.
CARD_DEFAULTS = {
    "title_default": "$title",
    "line1_default": "$episode",
    "line2_default": "$release",
    "line3_default": "$number - $rating - $runtime",
    "line4_default": "$genres",
    "icon": "mdi:eye-off",
}

IMAGE_RE = re.compile(r".+-(fanart|poster|banner)\.jpg$")
# Image name suffix -> Medusa asset name.
ASSETS = {"poster": "posterThumb", "fanart": "fanart", "banner": "banner"}


def _airdate(show: dict[str, Any]) -> str:
    """Return the air time in the format the cards expect."""
    try:
        aired = datetime.strptime(
            f"{show['airdate']} {show['airs']}", "%Y-%m-%d %A %I:%M %p"
        )
    except (KeyError, TypeError, ValueError):
        return f"{show.get('airdate', '')}T00:00:00Z"
    return aired.strftime("%Y-%m-%dT%H:%M:%SZ")


class MedusaCoordinator(DataUpdateCoordinator[list[dict[str, Any]]]):
    """Fetches the schedule of Medusa and keeps the images of it on disk."""

    config_entry: MedusaConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: MedusaConfigEntry, client: MedusaClient
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"Medusa {entry.title}",
            update_interval=SCAN_INTERVAL,
        )
        self.client = client
        folder = entry.data.get(CONF_FOLDER, DEFAULT_NAME)
        self._directory = Path(
            hass.config.path("www", "custom-lovelace", folder, "images")
        )
        self._url_prefix = f"/local/custom-lovelace/{folder}/images"

    async def _async_update_data(self) -> list[dict[str, Any]]:
        try:
            schedule = await self.client.async_get_schedule()
        except MedusaAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except MedusaError as err:
            raise UpdateFailed(str(err)) from err

        existing = await self.hass.async_add_executor_job(self._list_images)
        keep: set[str] = set()
        shows: list[dict[str, Any]] = []
        for category, episodes in (schedule or {}).items():
            for show in episodes or []:
                slug = show.get("showSlug")
                item = {
                    "airdate": _airdate(show),
                    "number": f"S{int(show.get('season', 0)):02d}"
                    f"E{int(show.get('episode', 0)):02d}",
                    "category": category,
                    "studio": show.get("network"),
                    "title": show.get("showName"),
                    "episode": show.get("epName"),
                    "release": show.get("airdate"),
                    "runtime": show.get("runtime"),
                }
                for kind, asset in ASSETS.items():
                    filename = f"{slug}-{kind}.jpg"
                    if slug and await self._async_ensure_image(
                        filename, slug, asset, existing
                    ):
                        keep.add(filename)
                        item[kind] = f"{self._url_prefix}/{filename}"
                    else:
                        item[kind] = ""
                shows.append(item)

        await self.hass.async_add_executor_job(self._delete_images, existing - keep)

        sort = self.config_entry.options.get(
            CONF_SORT, self.config_entry.data.get(CONF_SORT, DEFAULT_SORT)
        )
        if sort == "date":
            shows.sort(key=lambda item: item["airdate"])
        return [CARD_DEFAULTS, *shows]

    async def _async_ensure_image(
        self, filename: str, slug: str, asset: str, existing: set[str]
    ) -> bool:
        if filename in existing:
            return True
        try:
            data = await self.client.async_get_asset(slug, asset)
        except MedusaError as err:
            _LOGGER.debug("Could not download %s: %s", filename, err)
            return False
        if not data:
            return False
        try:
            await self.hass.async_add_executor_job(
                (self._directory / filename).write_bytes, data
            )
        except OSError as err:
            _LOGGER.error("Unable to save %s: %s", filename, err)
            return False
        existing.add(filename)
        return True

    def _list_images(self) -> set[str]:
        self._directory.mkdir(parents=True, exist_ok=True)
        return {p.name for p in self._directory.iterdir() if IMAGE_RE.match(p.name)}

    def _delete_images(self, filenames: set[str]) -> None:
        for filename in filenames:
            try:
                (self._directory / filename).unlink(missing_ok=True)
            except OSError as err:
                _LOGGER.error("Unable to delete %s: %s", filename, err)
