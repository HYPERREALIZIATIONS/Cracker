"""Optional update check.

IMPORTANT: This is OFF by default. It only runs when the user clicks the button AND a
URL is configured in settings. No request is ever made automatically. The remote
resource, if used, must be a small JSON document: {"version": "x.y.z", "url": "..."}.
"""

from __future__ import annotations

import json
import urllib.request
from typing import Any

from . import __version__
from . import logutil

logger = logutil.get_logger()
_TIMEOUT = 15


def check_for_update(update_url: str) -> dict[str, Any]:
    """Check a configured URL for a newer version.

    Returns a dict describing the result. If `update_url` is empty, the check is disabled.
    """
    if not update_url:
        return {"enabled": False, "message": "Update check is disabled (no URL configured)."}

    req = urllib.request.Request(
        update_url, headers={"User-Agent": f"SteamFolderHelper/{__version__}"}
    )
    try:
        with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:  # network / parse error
        logger.warning("Update check failed: %s", exc)
        return {"enabled": True, "ok": False, "message": f"Update check failed: {exc}"}

    latest = str(data.get("version", ""))
    if not latest:
        return {"enabled": True, "ok": False, "message": "Update check returned no version."}

    newer = _compare_versions(latest, __version__) > 0
    return {
        "enabled": True,
        "ok": True,
        "current": __version__,
        "latest": latest,
        "update_available": newer,
        "url": data.get("url"),
        "message": (
            f"A newer version is available: {latest} (you have {__version__})."
            if newer
            else f"You are up to date ({__version__})."
        ),
    }


def _compare_versions(a: str, b: str) -> int:
    """Lightweight semver-ish comparison without external deps."""

    def parse(v: str):
        parts = []
        for p in str(v).split("."):
            num = ""
            for ch in p:
                if ch.isdigit():
                    num += ch
                else:
                    break
            parts.append(int(num) if num else 0)
        while len(parts) < 3:
            parts.append(0)
        return parts[:3]

    pa, pb = parse(a), parse(b)
    return (pa > pb) - (pa < pb)
