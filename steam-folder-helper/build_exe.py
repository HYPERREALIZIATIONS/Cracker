"""Optional PyInstaller build for a standalone Windows .exe.

This is NOT required to use the app. Run from source with `python -m steam_helper`.
Use this only if you want a single-file executable:

    pip install pyinstaller
    python build_exe.py
    # output: dist/SteamFolderHelper.exe
"""

from __future__ import annotations

import subprocess
import sys


def build() -> None:
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--name", "SteamFolderHelper",
        "--onefile",
        "--windowed",
        "--noconsole",
        "--clean",
        "steam_helper/__main__.py",
    ]
    print("Running:", " ".join(cmd))
    subprocess.call(cmd)


if __name__ == "__main__":
    build()
