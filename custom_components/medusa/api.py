"""Client for the Medusa API v2."""

from __future__ import annotations

from typing import Any

import aiohttp


class MedusaError(Exception):
    """Medusa could not be reached."""


class MedusaAuthError(MedusaError):
    """The API key was rejected."""


class MedusaClient:
    """Minimal client for the parts of the Medusa API v2 used here."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        *,
        host: str,
        port: int,
        ssl: bool,
        web_root: str,
        api_key: str,
    ) -> None:
        """Initialize the client."""
        web_root = web_root.strip().rstrip("/")
        if web_root and not web_root.startswith("/"):
            web_root = f"/{web_root}"
        self._base = f"{'https' if ssl else 'http'}://{host}:{port}{web_root}/api/v2"
        self._session = session
        self._api_key = api_key

    async def _get(
        self, path: str, params: list[tuple[str, str]] | None = None
    ) -> aiohttp.ClientResponse:
        # Medusa reads the key from the query (as the YAML version sent it) or
        # from the X-Api-Key header. Both are sent.
        try:
            resp = await self._session.get(
                f"{self._base}/{path}",
                params=[*(params or []), ("api_key", self._api_key)],
                headers={"X-Api-Key": self._api_key},
                timeout=aiohttp.ClientTimeout(total=30),
            )
        except (aiohttp.ClientError, TimeoutError) as err:
            raise MedusaError(f"Error talking to Medusa: {err!r}") from err
        if resp.status in (401, 403):
            resp.release()
            raise MedusaAuthError("Medusa rejected the API key")
        return resp

    async def async_get_schedule(self) -> dict[str, list[dict[str, Any]]]:
        """Return the episodes airing soon and today, per category."""
        resp = await self._get(
            "schedule", params=[("category[]", "soon"), ("category[]", "today")]
        )
        async with resp:
            if resp.status != 200:
                raise MedusaError(f"Medusa answered {resp.status}")
            try:
                return await resp.json(content_type=None)
            except ValueError as err:
                raise MedusaError("Medusa sent invalid JSON") from err

    async def async_get_asset(self, series_slug: str, asset: str) -> bytes | None:
        """Return an image of a series, or None if Medusa has none."""
        resp = await self._get(f"series/{series_slug}/asset/{asset}")
        async with resp:
            if resp.status != 200:
                return None
            return await resp.read()
