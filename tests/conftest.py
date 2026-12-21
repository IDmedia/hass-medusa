"""Fixtures for the Medusa tests."""

from __future__ import annotations

from collections.abc import Generator
from unittest.mock import AsyncMock, patch

import pytest

SCHEDULE = {
    "soon": [
        {
            "airdate": "2026-12-24",
            "airs": "Thursday 9:00 PM",
            "season": 2,
            "episode": 5,
            "showSlug": "tvdb12",
            "network": "HBO",
            "showName": "Zulu Show",
            "epName": "Pilot",
            "runtime": 60,
        }
    ],
    "today": [
        {
            "airdate": "2026-12-21",
            "airs": "Monday 8:00 PM",
            "season": 1,
            "episode": 1,
            "showSlug": "tvdb34",
            "network": "NRK",
            "showName": "Alpha Show",
            "epName": "Start",
            "runtime": 30,
        }
    ],
}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable custom integrations in all tests."""
    return


@pytest.fixture(autouse=True)
def config_dir(hass, tmp_path):
    """Keep the downloaded images out of the shared test config folder."""
    hass.config.config_dir = str(tmp_path)


@pytest.fixture
def medusa() -> Generator[AsyncMock]:
    """Patch the Medusa API."""
    with (
        patch(
            "custom_components.medusa.api.MedusaClient.async_get_schedule",
            AsyncMock(return_value=SCHEDULE),
        ) as schedule,
        patch(
            "custom_components.medusa.api.MedusaClient.async_get_asset",
            AsyncMock(return_value=b"jpg"),
        ),
    ):
        yield schedule
