"""Constants for the Medusa integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "medusa"

CONF_SORT: Final = "sort"
CONF_WEB_ROOT: Final = "webroot"
# The name of the YAML setup. Also names the folder the images are stored in.
CONF_FOLDER: Final = "folder"

DEFAULT_NAME: Final = "medusa"
DEFAULT_HOST: Final = "localhost"
DEFAULT_PORT: Final = 8081
DEFAULT_SORT: Final = "name"
SORT_OPTIONS: Final = ["name", "date"]

SCAN_INTERVAL: Final = timedelta(minutes=10)
