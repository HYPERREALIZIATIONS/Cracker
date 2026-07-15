# Steam Folder Helper

A small, privacy-focused Windows desktop app for managing **your own** Steam game folders.

It helps you:
- Pick or **drag in** a game folder.
- Look up basic public Steam info (AppID, name, developers, genres, platforms, and the
  **DLC list**) by typing a game name or a Steam AppID.
- See useful local details (folder size, file count, detected config files).
- **Back up** configuration files before any optional, reversible edit.
- **Export a small report** (Markdown and JSON) for the selected game.

> ### ⚠️ Clear scope / disclaimer
> This tool does **NOT** remove DRM, bypass Steam, download paid content, or modify game
> executables. It is an informational helper for folders you already own. Optional edits
> are limited to user-owned configuration files (e.g. `.ini`/`.cfg`), are backed up first,
> and can be undone. Executables and game data are never touched.

## Privacy
- **No analytics, no telemetry, no tracking.** Nothing is uploaded.
- All settings are stored locally (in your user profile / config folder).
- Network access happens **only** when *you* click a lookup, and for an **optional,
  off-by-default** update check that runs solely when you press the button (and only if
  you configure a URL).
- Steam lookups use public store endpoints that require **no API key**.

## Requirements
- Windows 10/11 (the GUI uses `tkinter`, which ships with Python on Windows).
- Python 3.10 or newer.
- Internet connection **only** for Steam lookups and the optional update check.

No third-party Python packages are required to run from source.

## Run from source (Windows)
1. Install Python from <https://www.python.org/downloads/windows/>.
   - On the installer, tick **"Add Python to PATH"**.
2. Open a terminal (PowerShell or CMD) in this folder:
   ```powershell
   cd steam-folder-helper
   ```
3. Run the app:
   ```powershell
   python -m steam_helper
   ```
   That's it — no `pip install` needed.

## Optional: build a standalone `.exe`
Only if you want a single executable (not required):
```powershell
pip install pyinstaller
python build_exe.py
# Result: dist\SteamFolderHelper.exe
```

## How to use
1. **Folder tab** — click **Browse...** (or drag a Steam game folder onto the window).
   The app shows size, file counts, and any config files it finds. If the folder contains
   a `steamapps/appmanifest_<AppID>.acf`, the AppID is detected automatically.
2. **Lookup tab** — choose *By AppID* or *By game name*, type your input, and click
   **Search**. For a name, pick a match (the top match is looked up automatically) to see
   details and the DLC list. Use **"Use this AppID for the selected folder"** to link it.
3. **Config tab** — select a config file, click **Load / refresh**, then **Edit** and
   **Save changes**. The original is backed up first; **Undo last** restores it.
4. **Logs tab** — view the local, on-device log. Nothing here leaves your computer.
5. **Settings tab** — set store country/language, DLC name limit, backup location, log
   level, and (optionally) an update-check URL. Click **Check for updates** anytime; it is
   **off by default**.
6. **Export report** — on the Folder tab, click **Export report (Markdown)** or
   **Export report (JSON)** to save a small summary for the selected game.

## Project layout
```
steam-folder-helper/
  steam_helper/            # application package
    config.py              # local settings
    logutil.py             # local rotating logs
    steam_api.py           # public Steam lookups (no key)
    gamefolder.py          # folder scan + appmanifest AppID detection
    backup.py              # timestamped backups
    config_edit.py         # reversible config edits
    report.py              # Markdown/JSON export
    update_check.py        # optional, off-by-default update check
    gui/                   # tkinter UI
  tests/                   # OS-agnostic logic tests
  build_exe.py             # optional PyInstaller build
  README.md
```

## Notes & limitations
- The Steam `storesearch` / `appdetails` endpoints are public but unofficial and may
  change; lookups fail gracefully with a clear message.
- Resolving DLC *names* makes several requests, so it is capped by the
  `max_dlc_names` setting (default 25).
- Drag-and-drop uses a small Windows `ctypes` helper; the **Browse** button is the
  fully-supported primary method.
