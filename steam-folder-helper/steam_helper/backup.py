"""Timestamped backups of configuration files.

Before any optional config change, original files are copied to a timestamped backup
folder with a small manifest. This keeps edits reversible and safe.
"""

from __future__ import annotations

import json
import shutil
import time
from pathlib import Path
from typing import Any


def _timestamp() -> str:
    return time.strftime("%Y%m%d-%H%M%S")


def backup_files(
    base_folder: str | Path,
    files: list[str],
    backup_root: str | Path,
    label: str = "config",
) -> Path:
    """Copy `files` (relative to `base_folder`) into a new timestamped backup dir.

    Returns the created backup directory path.
    """
    base = Path(base_folder)
    root = Path(backup_root)
    root.mkdir(parents=True, exist_ok=True)
    stamp = _timestamp()
    backup_dir = root / f"{stamp}_{label}"
    backup_dir.mkdir(parents=True, exist_ok=True)

    backed_up: list[dict[str, str]] = []
    for rel in files:
        src = base / rel
        if not src.exists() or not src.is_file():
            continue
        dst = backup_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        backed_up.append({"relative": rel, "backup": str(dst)})

    manifest = {
        "created": stamp,
        "label": label,
        "base_folder": str(base),
        "files": backed_up,
    }
    (backup_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return backup_dir


def list_backups(backup_root: str | Path) -> list[dict[str, Any]]:
    """List backups with their manifest summaries, newest first."""
    root = Path(backup_root)
    if not root.is_dir():
        return []
    results: list[dict[str, Any]] = []
    for d in sorted(root.iterdir(), reverse=True):
        manifest = d / "manifest.json"
        if manifest.exists():
            try:
                data = json.loads(manifest.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            data["dir"] = str(d)
            results.append(data)
    return results


def restore_file(backup_dir: str | Path, relative: str, target_base: str | Path) -> Path:
    """Restore a single file from a backup into `target_base`."""
    src = Path(backup_dir) / relative
    dst = Path(target_base) / relative
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return dst
