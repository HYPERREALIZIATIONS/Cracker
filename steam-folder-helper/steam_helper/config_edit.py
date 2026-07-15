"""Reversible edits to user-owned configuration files.

Only files flagged safe by gamefolder.is_editable() may be edited. Every edit first
backs up the originals; an undo restores them. Executables and game data are never
touched. This module performs no Steam calls and no network activity.
"""

from __future__ import annotations

import configparser
from pathlib import Path
from typing import Any

from . import backup, gamefolder, logutil

logger = logutil.get_logger()


def can_edit(path: str | Path) -> bool:
    return gamefolder.is_editable(path)


def edit_config_text(
    base_folder: str | Path,
    relative: str,
    new_content: str,
    backup_root: str | Path,
    label: str = "edit",
) -> dict[str, Any]:
    """Back up then overwrite a single config file with new text content.

    Returns info about the backup created (for undo).
    """
    base = Path(base_folder)
    target = base / relative
    if not can_edit(target):
        raise ValueError(f"Refusing to edit protected file: {target}")
    if not target.exists():
        raise FileNotFoundError(target)

    backup_dir = backup.backup_files(base, [relative], backup_root, label=label)
    target.write_text(new_content, encoding="utf-8")
    logger.info("Edited %s (backup: %s)", relative, backup_dir)
    return {"backup_dir": str(backup_dir), "relative": relative, "target": str(target)}


def edit_ini_values(
    base_folder: str | Path,
    relative: str,
    changes: dict[str, dict[str, str]],
    backup_root: str | Path,
    label: str = "ini-edit",
) -> dict[str, Any]:
    """Apply key/value changes to an INI file, backing up first.

    `changes` maps section -> {key: value}. Missing sections/keys are created/updated.
    """
    base = Path(base_folder)
    target = base / relative
    if not can_edit(target):
        raise ValueError(f"Refusing to edit protected file: {target}")
    if not target.exists():
        raise FileNotFoundError(target)

    parser = configparser.ConfigParser()
    parser.read_string(target.read_text(encoding="utf-8", errors="ignore"))

    for section, kv in changes.items():
        if not parser.has_section(section):
            parser.add_section(section)
        for key, value in kv.items():
            parser.set(section, key, value)

    backup_dir = backup.backup_files(base, [relative], backup_root, label=label)
    with target.open("w", encoding="utf-8") as fh:
        parser.write(fh)
    logger.info("Edited INI %s (backup: %s)", relative, backup_dir)
    return {"backup_dir": str(backup_dir), "relative": relative, "target": str(target)}


def undo_edit(backup_dir: str | Path, relative: str, target_base: str | Path) -> Path:
    """Restore a previously-edited file from its backup."""
    dst = backup.restore_file(backup_dir, relative, target_base)
    logger.info("Undid edit of %s from backup %s", relative, backup_dir)
    return dst
