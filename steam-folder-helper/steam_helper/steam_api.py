"""Public Steam lookups using only the standard library (no API key required).

Endpoints used (unofficial but public, no authentication):
  - Name -> AppID:  https://store.steampowered.com/api/storesearch/
  - AppID -> info:  https://store.steampowered.com/api/appdetails

These endpoints are not part of the official authenticated Web API and may change.
All calls require an explicit user action; nothing is cached or uploaded.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from typing import Any

USER_AGENT = "SteamFolderHelper/0.1 (+local desktop tool; no analytics)"
_TIMEOUT = 15


class SteamLookupError(Exception):
    """Raised when a Steam lookup fails (network, HTTP or parse error)."""


def _get_json(url: str) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
            raw = resp.read()
    except Exception as exc:  # network / timeout / http errors
        raise SteamLookupError(f"Network error contacting Steam: {exc}") from exc
    try:
        return json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise SteamLookupError(f"Could not parse Steam response: {exc}") from exc


def search_appid(term: str, cc: str = "US", l: str = "english") -> list[dict[str, Any]]:
    """Resolve a game name to candidate AppIDs.

    Returns a list of {"appid": int, "name": str} dicts (best matches first).
    """
    term = (term or "").strip()
    if not term:
        return []
    query = urllib.parse.urlencode({"term": term, "cc": cc, "l": l})
    url = f"https://store.steampowered.com/api/storesearch/?{query}"
    data = _get_json(url)
    items = data.get("items") if isinstance(data, dict) else None
    results: list[dict[str, Any]] = []
    if items:
        for it in items:
            appid = it.get("id")
            name = it.get("name")
            if appid is not None:
                results.append({"appid": int(appid), "name": name})
    return results


def get_appdetails(appid: int, cc: str = "US", l: str = "english") -> dict[str, Any] | None:
    """Fetch public store details for an AppID.

    Returns the `data` dict on success, or None if the AppID has no store page.
    """
    query = urllib.parse.urlencode({"appids": str(appid), "cc": cc, "l": l})
    url = f"https://store.steampowered.com/api/appdetails?{query}"
    data = _get_json(url)
    entry = data.get(str(appid)) if isinstance(data, dict) else None
    if not isinstance(entry, dict):
        return None
    if not entry.get("success"):
        return None
    return entry.get("data") or {}


def _summarize(data: dict[str, Any] | None) -> dict[str, Any]:
    if not data:
        return {}
    genres = [g.get("description") for g in data.get("genres", []) if isinstance(g, dict)]
    categories = [c.get("description") for c in data.get("categories", []) if isinstance(c, dict)]
    platforms = data.get("platforms", {}) or {}
    return {
        "name": data.get("name"),
        "type": data.get("type"),
        "is_free": data.get("is_free"),
        "developers": data.get("developers", []),
        "publishers": data.get("publishers", []),
        "genres": genres,
        "categories": categories,
        "platforms": {
            "windows": bool(platforms.get("windows")),
            "mac": bool(platforms.get("mac")),
            "linux": bool(platforms.get("linux")),
        },
        "short_description": data.get("short_description"),
        "header_image": data.get("header_image"),
        "website": data.get("website"),
        "release_date": (data.get("release_date") or {}).get("date"),
        "dlc": data.get("dlc", []),
    }


def lookup_appid(appid: int, cc: str = "US", l: str = "english", max_dlc_names: int = 25) -> dict[str, Any]:
    """Full lookup for an AppID: details plus resolved DLC names (capped)."""
    details = get_appdetails(appid, cc=cc, l=l)
    summary = _summarize(details)
    dlc_ids: list[int] = summary.get("dlc", []) or []
    dlc_names: list[dict[str, Any]] = []
    for dlc_id in dlc_ids[: max(0, int(max_dlc_names))]:
        try:
            d = get_appdetails(dlc_id, cc=cc, l=l)
        except SteamLookupError:
            d = None
        dlc_names.append({"appid": dlc_id, "name": (d or {}).get("name")})
    summary["appid"] = appid
    summary["dlc"] = dlc_ids
    summary["dlc_details"] = dlc_names
    return summary
