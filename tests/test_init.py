"""Tests for the Medusa integration."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.sensor import DOMAIN as SENSOR_DOMAIN
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component

from custom_components.medusa.api import MedusaAuthError
from custom_components.medusa.const import DOMAIN

USER_INPUT = {"host": "nas", "port": 8081, "ssl": False, "api_key": "key"}


async def test_user_flow(hass: HomeAssistant, medusa) -> None:
    """Medusa is added from the UI."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY

    state = hass.states.get("sensor.medusa")
    assert state.state == "success"
    data = state.attributes["data"]
    assert data[0]["title_default"] == "$title"
    assert [d["title"] for d in data[1:]] == ["Zulu Show", "Alpha Show"]
    assert data[1]["number"] == "S02E05"
    assert data[1]["airdate"] == "2026-12-24T21:00:00Z"
    assert data[1]["poster"] == "/local/custom-lovelace/medusa/images/tvdb12-poster.jpg"
    assert Path(
        hass.config.path("www/custom-lovelace/medusa/images/tvdb12-poster.jpg")
    ).exists()


async def test_invalid_auth(hass: HomeAssistant, medusa) -> None:
    """A wrong API key shows an error."""
    medusa.side_effect = MedusaAuthError
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["errors"] == {"base": "invalid_auth"}


async def test_yaml_import_and_sort(hass: HomeAssistant, medusa) -> None:
    """YAML is imported with its name, sort order and images folder."""
    assert await async_setup_component(
        hass,
        SENSOR_DOMAIN,
        {
            SENSOR_DOMAIN: {
                "platform": DOMAIN,
                "name": "tv",
                "host": "nas",
                "port": "8081",
                "token": "key",
                "sort": "date",
            }
        },
    )
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert entry.state is ConfigEntryState.LOADED
    data = hass.states.get("sensor.tv").attributes["data"]
    assert [d["title"] for d in data[1:]] == ["Alpha Show", "Zulu Show"]
    assert data[1]["poster"] == "/local/custom-lovelace/tv/images/tvdb34-poster.jpg"
    assert ir.async_get(hass).async_get_issue(
        "homeassistant", f"deprecated_yaml_{DOMAIN}"
    )


async def test_old_images_are_removed(hass: HomeAssistant, medusa) -> None:
    """Images of shows no longer scheduled are deleted."""
    folder = Path(hass.config.path("www/custom-lovelace/medusa/images"))
    folder.mkdir(parents=True)
    (folder / "tvdb99-poster.jpg").write_bytes(b"old")
    (folder / "keep-me.txt").write_bytes(b"x")
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    await hass.async_block_till_done()
    assert not (folder / "tvdb99-poster.jpg").exists()
    assert (folder / "keep-me.txt").exists()


async def test_two_servers_keep_their_own_images(hass: HomeAssistant, medusa) -> None:
    """A second server gets its own image folder, so neither deletes the other's."""
    for host in ("nas", "nas2"):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_USER}
        )
        await hass.config_entries.flow.async_configure(
            result["flow_id"], {**USER_INPUT, "host": host}
        )
        await hass.async_block_till_done()

    first, second = hass.config_entries.async_entries(DOMAIN)
    assert first.data["folder"] == "medusa"
    assert second.data["folder"] == "medusa_2"
    data = hass.states.get("sensor.medusa_2").attributes["data"]
    assert (
        data[1]["poster"] == "/local/custom-lovelace/medusa_2/images/tvdb12-poster.jpg"
    )

    # The second server's schedule has other shows; the first keeps its images.
    medusa.return_value = {"soon": []}
    await second.runtime_data.async_refresh()
    await hass.async_block_till_done()
    images = Path(hass.config.path("www/custom-lovelace"))
    assert (images / "medusa/images/tvdb12-poster.jpg").exists()
    assert not (images / "medusa_2/images/tvdb12-poster.jpg").exists()
