"""Export a small, privacy-friendly report for the selected game.

Produces both a Markdown file (human readable) and a JSON file (machine readable).
The report only contains information the user already supplied or looked up publicly.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

DISCLAIMER = (
    "This report was produced by Steam Folder Helper, a local desktop tool. It does NOT "
    "remove DRM, bypass Steam, download paid content, or modify game executables. It only "
    "summarizes publicly available Steam store info and local folder details chosen by the user."
)


def build_record(
    *,
    folder_info: dict[str, Any],
    steam_info: dict[str, Any] | None,
    appid_source: str | None = None,
    backup_dir: str | None = None,
) -> dict[str, Any]:
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "disclaimer": DISCLAIMER,
        "folder": {
            "path": folder_info.get("path"),
            "size_bytes": folder_info.get("size_bytes"),
            "size_human": folder_info.get("size_human"),
            "file_count": folder_info.get("file_count"),
            "dir_count": folder_info.get("dir_count"),
            "config_files": folder_info.get("config_files", []),
        },
        "steam": steam_info or {},
        "appid_source": appid_source,
        "last_backup": backup_dir,
    }


def export_markdown(record: dict[str, Any], path: str | Path) -> Path:
    p = Path(path)
    steam = record.get("steam", {})
    folder = record.get("folder", {})
    lines: list[str] = []
    lines.append("# Steam Folder Helper - Game Report")
    lines.append("")
    lines.append(f"_Generated: {record.get('generated_at')}_")
    lines.append("")
    lines.append("> " + DISCLAIMER)
    lines.append("")
    lines.append("## Folder")
    lines.append(f"- Path: `{folder.get('path')}`")
    lines.append(f"- Size: {folder.get('size_human')} ({folder.get('size_bytes')} bytes)")
    lines.append(f"- Files: {folder.get('file_count')}  |  Folders: {folder.get('dir_count')}")
    lines.append(f"- AppID source: {record.get('appid_source') or 'n/a'}")
    lines.append("")
    lines.append("## Steam info")
    if steam:
        lines.append(f"- AppID: {steam.get('appid')}")
        lines.append(f"- Name: {steam.get('name')}")
        lines.append(f"- Type: {steam.get('type')}")
        lines.append(f"- Free to play: {steam.get('is_free')}")
        lines.append(f"- Developers: {', '.join(steam.get('developers', []) or []) or 'n/a'}")
        lines.append(f"- Publishers: {', '.join(steam.get('publishers', []) or []) or 'n/a'}")
        lines.append(f"- Genres: {', '.join(steam.get('genres', []) or []) or 'n/a'}")
        plat = steam.get("platforms", {}) or {}
        plist = [k for k, v in plat.items() if v]
        lines.append(f"- Platforms: {', '.join(plist) or 'n/a'}")
        dlc = steam.get("dlc", []) or []
        lines.append(f"- DLC count: {len(dlc)}")
        if dlc:
            lines.append("")
            lines.append("### DLC")
            for d in steam.get("dlc_details", []) or []:
                name = d.get("name") or "(name unavailable)"
                lines.append(f"- {d.get('appid')}: {name}")
            if len(dlc) > len(steam.get("dlc_details", [])):
                lines.append(f"- ... and {len(dlc) - len(steam.get('dlc_details', []))} more (not resolved)")
    else:
        lines.append("_No Steam lookup performed._")
    lines.append("")
    if record.get("last_backup"):
        lines.append(f"## Last backup: `{record.get('last_backup')}`")
        lines.append("")
    cfg = folder.get("config_files", []) or []
    if cfg:
        lines.append("## Detected config files")
        for c in cfg:
            lines.append(f"- `{c}`")
        lines.append("")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(lines), encoding="utf-8")
    return p


def export_json(record: dict[str, Any], path: str | Path) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    return p
