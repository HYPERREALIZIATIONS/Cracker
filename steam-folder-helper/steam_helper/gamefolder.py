"""Inspection of a selected game folder.

Detects the Steam AppID from an appmanifest .acf file (if present), scans the folder
for size/counts, and finds user-owned configuration files that are safe to back up or
edit. Executables and game data are deliberately excluded from any edit workflow.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

# Extensions considered user-editable configuration (NOT executables or binaries).
CONFIG_EXTENSIONS = {
    ".ini", ".cfg", ".conf", ".config", ".json", ".txt", ".xml",
    ".yaml", ".yml", ".toml", ".properties", ".log",
}

# Extensions that must never be touched by the edit workflow.
PROTECTED_EXTENSIONS = {
    ".exe", ".dll", ".sys", ".bin", ".pak", ".vpk", ".bik", ".dat",
}


def _human_size(num: float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(num) < 1024.0:
            return f"{num:.1f} {unit}"
        num /= 1024.0
    return f"{num:.1f} PB"


def parse_acf(text: str) -> dict[str, Any]:
    """Parse a Valve key-values .acf file into a nested dict.

    Format example:
        "AppState"
        {
            "appid" "10"
            "name" "Counter-Strike"
        }
    """
    root: dict[str, Any] = {}
    stack: list[dict[str, Any]] = [root]
    owners: list[str | None] = [None]
    key: str | None = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("{") or line == "{":
            # The block that follows is the value of the most recent key.
            owners.append(key)
            stack.append({})
            key = None
            continue
        if line.startswith("}") or line == "}":
            if len(stack) > 1:
                finished = stack.pop()
                owner = owners.pop()
                if owner is not None:
                    stack[-1][owner] = finished
            key = None
            continue
        m = re.findall(r'"([^"]*)"', line)
        if len(m) >= 2:
            k, v = m[0], m[1]
            stack[-1][k] = v
            key = k
        elif len(m) == 1:
            key = m[0]
    return root


def detect_appid_from_folder(folder: str | os.PathLike) -> dict[str, Any] | None:
    """Find an appmanifest_*.acf near the folder and read appid + name.

    Checks the folder itself and a parent `steamapps` directory.
    """
    folder = Path(folder)
    candidates: list[Path] = []
    if folder.is_dir():
        candidates.extend(folder.glob("appmanifest_*.acf"))
        steamapps = folder.parent if folder.name.lower() == "common" else folder
        candidates.extend(steamapps.glob("appmanifest_*.acf"))
        candidates.extend(steamapps.parent.glob("appmanifest_*.acf"))
    for acf in candidates:
        try:
            data = parse_acf(acf.read_text(encoding="utf-8", errors="ignore"))
        except OSError:
            continue
        appstate = data.get("AppState", data)
        appid = appstate.get("appid")
        name = appstate.get("name")
        if appid:
            try:
                appid_int = int(appid)
            except (TypeError, ValueError):
                continue
            return {"appid": appid_int, "name": name, "source": str(acf)}
    return None


def _is_config_file(path: Path) -> bool:
    ext = path.suffix.lower()
    if ext in PROTECTED_EXTENSIONS:
        return False
    return ext in CONFIG_EXTENSIONS


def scan_folder(folder: str | os.PathLike, max_files: int = 200_000) -> dict[str, Any]:
    """Scan a folder and return size, counts and found config files."""
    base = Path(folder)
    if not base.exists() or not base.is_dir():
        raise ValueError(f"Folder does not exist or is not a directory: {folder}")
    total_bytes = 0
    file_count = 0
    dir_count = 0
    config_files: list[str] = []
    for root, dirs, files in os.walk(base):
        dir_count += len(dirs)
        for fname in files:
            file_count += 1
            fp = Path(root) / fname
            try:
                total_bytes += fp.stat().st_size
            except OSError:
                pass
            rel = fp.relative_to(base)
            if _is_config_file(fp):
                config_files.append(str(rel))
            if file_count >= max_files:
                break
        if file_count >= max_files:
            break
    config_files.sort()
    return {
        "path": str(base),
        "size_bytes": total_bytes,
        "size_human": _human_size(total_bytes),
        "file_count": file_count,
        "dir_count": dir_count,
        "config_files": config_files,
    }


def is_editable(path: str | os.PathLike) -> bool:
    """True if a file is considered safe to back up / edit (never an executable)."""
    return _is_config_file(Path(path))
