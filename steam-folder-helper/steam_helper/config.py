"""Local, privacy-first settings storage.

All configuration lives in a small JSON file on the user's machine. No values are
sent anywhere; network use is limited to explicit user-triggered Steam lookups and an
optional, off-by-default update check.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

APP_NAME = "SteamFolderHelper"
SETTINGS_FILENAME = "settings.json"
SETTINGS_VERSION = 1


def get_config_dir() -> Path:
    """Return the directory used for settings, logs and backups.

    Windows: %LOCALAPPDATA%\\SteamFolderHelper
    Other:   ~/.steam_folder_helper
    """
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA")
        if not base:
            base = os.path.expanduser("~")
        path = Path(base) / APP_NAME
    else:
        path = Path(os.path.expanduser("~")) / ".steam_folder_helper"
    path.mkdir(parents=True, exist_ok=True)
    return path


def default_settings() -> dict[str, Any]:
    cfg = get_config_dir()
    return {
        "version": SETTINGS_VERSION,
        "cc": "US",                 # Steam store country code
        "l": "english",             # Steam store language
        "max_dlc_names": 25,        # cap on DLC name lookups
        "backup_root": str(cfg / "backups"),
        "log_level": "INFO",
        "update_url": "",           # empty => update check disabled
        "window_geometry": None,
    }


def _settings_path() -> Path:
    return get_config_dir() / SETTINGS_FILENAME


def load_settings() -> dict[str, Any]:
    """Load settings, filling in any missing keys with defaults."""
    settings = default_settings()
    path = _settings_path()
    if path.exists():
        try:
            with path.open("r", encoding="utf-8") as fh:
                stored = json.load(fh)
            if isinstance(stored, dict):
                settings.update(stored)
        except (OSError, json.JSONDecodeError):
            # Corrupt settings: fall back to defaults rather than crash.
            pass
    # Make sure the backup root exists.
    try:
        Path(settings.get("backup_root", "")).mkdir(parents=True, exist_ok=True)
    except OSError:
        settings["backup_root"] = str(get_config_dir() / "backups")
        Path(settings["backup_root"]).mkdir(parents=True, exist_ok=True)
    return settings


def save_settings(settings: dict[str, Any]) -> None:
    path = _settings_path()
    settings["version"] = SETTINGS_VERSION
    with path.open("w", encoding="utf-8") as fh:
        json.dump(settings, fh, indent=2, sort_keys=True)


def get_setting(key: str, settings: dict[str, Any] | None = None) -> Any:
    if settings is None:
        settings = load_settings()
    return settings.get(key, default_settings().get(key))
