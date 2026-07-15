# Steam Folder Helper — Implementation Plan

A small, privacy-focused Windows desktop helper for managing your own Steam game folders.
It shows useful Steam info, backs up files before any optional config edit, and exports a
small report. It does **NOT** remove DRM, bypass Steam, download paid content, or modify
game executables.

## Decisions (confirmed)
- **GUI:** `tkinter` (ships with Python on Windows, zero extra install).
- **Optional config changes:** Backup first, then clearly-labeled, undoable edits to
  user-owned config files only (`.ini`/`.cfg`/etc.). Never touch executables or game data.
- **Packaging:** Runnable from source + Windows instructions; report exported as
  Markdown **and** JSON; include an optional PyInstaller `.exe` build script.

## Scope / Non-goals
- No analytics, telemetry, or tracking of any kind. No network calls except explicit
  Steam lookups triggered by the user and a manual (off-by-default) update check.
- All settings/state stored locally (JSON) under the app's config folder.
- Legal/safe guardrails shown in the GUI and README.

## Steam data sources (public, no API key)
- Name → AppID: `https://store.steampowered.com/api/storesearch/?term=<name>&l=english&cc=US`
  (returns `{items:[{id,name,...}]}`).
- AppID → details: `https://store.steampowered.com/api/appdetails?appids=<appid>&cc=US&l=english`
  (returns name, `dlc:[appids]`, developers, publishers, genres, platforms, is_free, etc.).
- DLC names: each DLC is an AppID; fetch `appdetails` per DLC, but **cap** the number
  resolved (setting `max_dlc_names`, default 25) to avoid many requests.
- Use **stdlib `urllib.request`** (no `requests` dependency). Respect a short timeout and
  basic rate limiting (sequential calls, small delay). Allow configurable `cc`/`l`.
- Also detect AppID locally from `steamapps/appmanifest_<appid>.acf` if present in/near
  the selected folder.

## Project layout
```
steam-folder-helper/
  README.md                 # Disclaimer, privacy statement, Windows run instructions, PyInstaller notes
  requirements.txt          # empty/notes (tkinter + urllib are stdlib)
  steam_helper/
    __init__.py
    __main__.py             # entry: `python -m steam_helper`
    config.py               # load/save settings JSON; privacy defaults; paths
    steam_api.py            # storesearch, appdetails, dlc name resolution (urllib)
    gamefolder.py           # scan folder: size, file count, appmanifest parse, find config files
    backup.py               # timestamped backup of selected files; manifest of backups
    config_edit.py          # reversible ini/cfg edits with backup + undo
    report.py               # export Markdown + JSON report
    logutil.py              # simple rotating log file (local)
    update_check.py         # OFF by default; manual button; checks a configurable URL only
    gui/
      __init__.py
      app.py                # main window, tabs (Lookup / Folder / Config / Logs / Settings)
      widgets.py            # folder picker, drag-drop, log viewer, helpers
  build_exe.py              # optional PyInstaller build (creates one-file .exe)
  tests/
    test_gamefolder.py      # appmanifest parse + folder scan (pure logic, OS-agnostic)
    test_steam_api.py       # parse storesearch/appdetails JSON from fixtures
    test_report.py          # report generation from a sample record
  .gitignore
```

## GUI (tkinter)
- **Header disclaimer banner** (always visible): "This tool does not remove DRM, bypass
  Steam, download paid content, or modify game executables. It is an informational helper."
- **Folder tab**
  - "Browse" button + Windows drag-and-drop (implement via `ctypes`/`WM_DROPFILES`, no
    extra dependency; fall back to Browse on non-Windows).
  - Shows: path, detected AppID (from `appmanifest` if present or manual entry), folder
    size, file count, and a list of detected config files (`.ini`/`.cfg`/`.json`,
    excluding executables).
- **Lookup tab**
  - Input: game name OR Steam AppID. "Look up" button (network, user-triggered).
  - Shows: AppID, name, developers, publishers, genres, platforms, is_free, and a DLC
    list (AppID + name, capped). Provides a "Use this AppID for the selected folder"
    action that links the lookup result to the folder tab.
- **Config tab**
  - Lists detected config files. Select one → simple, safe editor (e.g., key/value for
    `.ini`, or a text box for others). Any edit requires a **Backup** first (auto,
    timestamped) and offers **Undo** (restore from backup). Buttons clearly labeled;
    executables are never listed/editable.
- **Logs tab**
  - Live view of the local log file; level filter; "Open log folder" button.
- **Settings tab**
  - Country code (`cc`) + language (`l`) for Steam API, `max_dlc_names`, backup folder
    location, log level, and update-check URL (empty = disabled). Saved locally as JSON.
  - "Check for updates" button (manual only; disabled unless a URL is set). Off by default.

## Core behaviors
- **Backup (`backup.py`):** before any config edit, copy selected files to
  `<backup_root>/<YYYYMMDD-HHMMSS>/<relative_path>` and write a small `manifest.json`.
  Log each backup.
- **Config edit (`config_edit.py`):** apply only to user-selected config files; never
  executables. Keep original; provide undo that restores from the just-made backup.
- **Report (`report.py`):** export Markdown **and** JSON containing: game name, AppID,
  DLC list, folder path, size, file count, config files found, backup location, timestamp,
  and the standard disclaimer. Use a Save-As dialog.
- **Logging (`logutil.py`):** local rotating text log; no PII; no network.
- **Update check (`update_check.py`):** off by default; only runs when the user clicks the
  button and a URL is configured; compares local `version.txt` to remote JSON. Never
  auto-runs.

## Windows instructions (README)
1. Install Python 3.10+ from python.org; check "Add Python to PATH".
2. `cd steam-folder-helper`
3. `python -m steam_helper` (no pip install needed; tkinter + urllib are stdlib).
4. Optional `.exe`: `pip install pyinstaller` then `python build_exe.py`; the one-file
   executable appears in `dist/`.
5. Note: an internet connection is required only for Steam lookups and the manual
   update check.

## Validation (limited in this Linux/headless env)
- `tests/` run on any OS with `python -m pytest` (or plain `unittest`): appmanifest
  parsing, folder scan math, Steam JSON parsing from fixtures, report generation.
- Manual Windows smoke test (documented in README): launch, drag/browse a folder, look
  up by AppID and by name, confirm DLC list, make a reversible config edit (verify backup
  + undo), export Markdown + JSON, open log, confirm no network calls except on user
  action and that the update check is disabled by default.

## Risks / open notes
- `storesearch`/`appdetails` are unofficial public endpoints and may change; wrap in
  try/except with clear user-facing errors and no silent failures.
- DLC name resolution makes N requests; cap via `max_dlc_names` and run sequentially.
- Drag-and-drop on Windows uses `ctypes`; keep Browse as the reliable primary path.
- This environment is Linux/headless, so the GUI itself cannot be executed here; validate
  logic via `tests/` and document the Windows manual test.
