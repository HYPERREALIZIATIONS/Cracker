"""Main tkinter application for Steam Folder Helper.

Tabs:
  - Folder : pick/drag a game folder, see size/counts and detected config files
  - Lookup : look up Steam info (AppID or game name) and DLC list
  - Config : back up + make reversible edits to user-owned config files only
  - Logs   : local, on-device log viewer
  - Settings: local-only preferences; update check is OFF by default

A persistent disclaimer banner makes the legal/safe scope clear at all times.
"""

from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .. import __version__, config, logutil
from .. import backup, config_edit, gamefolder, report, steam_api, update_check
from . import widgets
from .windnd import enable_drop

DISCLAIMER = (
    "This tool does NOT remove DRM, bypass Steam, download paid content, or modify game "
    "executables. It is an informational helper for your own game folders."
)


class App:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.settings = config.load_settings()
        logutil.set_level(self.settings.get("log_level", "INFO"))

        self.folder_path: str | None = None
        self.folder_info: dict | None = None
        self.appid: int | None = None
        self.appid_source: str | None = None
        self.steam_info: dict | None = None
        self.last_backup: str | None = None
        self._last_edit: dict[str, str] = {}
        self._log_handler = None

        self._build_ui()
        self._attach_gui_log()
        self._setup_drop()
        logutil.get_logger().info("Steam Folder Helper %s started", __version__)

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        self.root.title(f"Steam Folder Helper {__version__}")
        geom = self.settings.get("window_geometry") or "900x640"
        self.root.geometry(geom)

        banner = ttk.Label(
            self.root, text=DISCLAIMER, foreground="white", background="#9a3b3b",
            anchor="center", padding=(8, 6), wraplength=900,
        )
        banner.pack(side="top", fill="x")

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(side="top", fill="both", expand=True, padx=8, pady=8)

        self._build_folder_tab()
        self._build_lookup_tab()
        self._build_config_tab()
        self._build_logs_tab()
        self._build_settings_tab()

        self.status_var = tk.StringVar(value="Ready.")
        status = ttk.Label(self.root, textvariable=self.status_var, relief="sunken", anchor="w")
        status.pack(side="bottom", fill="x")

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _tab(self, title: str) -> ttk.Frame:
        frame = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(frame, text=title)
        return frame

    # ------------------------------------------------------------- Folder tab
    def _build_folder_tab(self) -> None:
        f = self._tab("Folder")
        row = ttk.Frame(f)
        row.pack(fill="x")
        self.folder_var = tk.StringVar()
        ttk.Label(row, text="Game folder:").pack(side="left")
        ent = ttk.Entry(row, textvariable=self.folder_var)
        ent.pack(side="left", fill="x", expand=True, padx=4)
        ttk.Button(row, text="Browse...", command=self._browse_folder).pack(side="left")
        ttk.Label(f, text="Tip: you can also drag a folder onto this window.").pack(anchor="w", pady=(2, 6))

        self.folder_summary = widgets.ReadonlyText(f, height=8, state="disabled")
        self.folder_summary.pack(fill="both", expand=True)

        ttk.Label(f, text="Detected config files (safe to back up / edit):").pack(anchor="w", pady=(6, 2))
        cfg_frame = ttk.Frame(f)
        cfg_frame.pack(fill="both", expand=True)
        self.config_list = tk.Listbox(cfg_frame)
        self.config_list.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(cfg_frame, orient="vertical", command=self.config_list.yview)
        scroll.pack(side="right", fill="y")
        self.config_list.config(yscrollcommand=scroll.set)

        export = ttk.Frame(f)
        export.pack(fill="x", pady=(6, 0))
        ttk.Button(export, text="Export report (Markdown)", command=lambda: self._export_report("md")).pack(side="left")
        ttk.Button(export, text="Export report (JSON)", command=lambda: self._export_report("json")).pack(side="left", padx=6)

    # ------------------------------------------------------------- Lookup tab
    def _build_lookup_tab(self) -> None:
        f = self._tab("Lookup")
        self.lookup_mode = tk.StringVar(value="appid")
        mode_frame = ttk.Frame(f)
        mode_frame.pack(fill="x")
        ttk.Radiobutton(mode_frame, text="By AppID", variable=self.lookup_mode, value="appid").pack(side="left")
        ttk.Radiobutton(mode_frame, text="By game name", variable=self.lookup_mode, value="name").pack(side="left", padx=8)

        search_frame = ttk.Frame(f)
        search_frame.pack(fill="x", pady=4)
        self.lookup_var = tk.StringVar()
        ent = ttk.Entry(search_frame, textvariable=self.lookup_var)
        ent.pack(side="left", fill="x", expand=True, padx=4)
        ttk.Button(search_frame, text="Search", command=self._on_search).pack(side="left")

        cand_frame = ttk.Frame(f)
        cand_frame.pack(fill="both", expand=False, pady=4)
        ttk.Label(cand_frame, text="Matches:").pack(anchor="w")
        self.candidate_list = tk.Listbox(cand_frame, height=5)
        self.candidate_list.pack(side="left", fill="both", expand=True)
        cscroll = ttk.Scrollbar(cand_frame, orient="vertical", command=self.candidate_list.yview)
        cscroll.pack(side="right", fill="y")
        self.candidate_list.config(yscrollcommand=cscroll.set)
        self.candidate_list.bind("<<ListboxSelect>>", self._on_candidate_select)
        self._candidates: list[dict] = []
        ttk.Button(cand_frame, text="Look up selected", command=self._lookup_selected).pack(side="left", padx=6)

        self.lookup_result = widgets.ReadonlyText(f, height=14, state="disabled", wrap="word")
        self.lookup_result.pack(fill="both", expand=True)
        ttk.Button(f, text="Use this AppID for the selected folder", command=self._use_appid_for_folder).pack(anchor="e", pady=4)

    # ------------------------------------------------------------- Config tab
    def _build_config_tab(self) -> None:
        f = self._tab("Config")
        ttk.Label(f, text="These are user-owned config files from the selected folder. Edits are backed up first and can be undone.").pack(anchor="w", pady=(0, 4))
        self.config_edit_list = tk.Listbox(f, height=6)
        self.config_edit_list.pack(fill="x")
        self.config_edit_list.bind("<<ListboxSelect>>", self._on_config_select)

        self.config_text = widgets.ReadonlyText(f, height=14, state="disabled", wrap="none")
        self.config_text.pack(fill="both", expand=True)

        btn = ttk.Frame(f)
        btn.pack(fill="x", pady=4)
        ttk.Button(btn, text="Load / refresh", command=self._load_selected_config).pack(side="left")
        ttk.Button(btn, text="Edit", command=self._enable_editing).pack(side="left", padx=6)
        ttk.Button(btn, text="Save changes", command=self._save_config).pack(side="left", padx=6)
        ttk.Button(btn, text="Undo last", command=self._undo_config).pack(side="left", padx=6)
        self.config_status = tk.StringVar(value="Select a config file, then Load.")
        ttk.Label(f, textvariable=self.config_status).pack(anchor="w")

    # -------------------------------------------------------------- Logs tab
    def _build_logs_tab(self) -> None:
        f = self._tab("Logs")
        self.log_text = widgets.ReadonlyText(f, height=20, state="disabled", wrap="none")
        self.log_text.pack(fill="both", expand=True)
        btn = ttk.Frame(f)
        btn.pack(fill="x", pady=4)
        ttk.Button(btn, text="Clear view", command=lambda: self.log_text.configure(state="normal") or self.log_text.delete("1.0", "end") or self.log_text.configure(state="disabled")).pack(side="left")
        ttk.Button(btn, text="Open log folder", command=self._open_log_folder).pack(side="left", padx=6)
        self._load_log_file()

    # ----------------------------------------------------------- Settings tab
    def _build_settings_tab(self) -> None:
        f = self._tab("Settings")
        s = self.settings
        self.set_cc, self.cc_ent = widgets.make_labeled_entry(f, "Store country code (cc):", s.get("cc", "US"))
        self.set_l, self.l_ent = widgets.make_labeled_entry(f, "Store language (l):", s.get("l", "english"))
        self.set_max, self.max_ent = widgets.make_labeled_entry(f, "Max DLC names to resolve:", str(s.get("max_dlc_names", 25)))
        self.set_backup, self.backup_ent = widgets.make_labeled_entry(f, "Backup folder:", s.get("backup_root", ""))
        self.set_url, self.url_ent = widgets.make_labeled_entry(f, "Update check URL (blank = off):", s.get("update_url", ""))
        self.set_level, self.level_ent = widgets.make_labeled_entry(f, "Log level (DEBUG/INFO/WARNING):", s.get("log_level", "INFO"))

        btn = ttk.Frame(f)
        btn.pack(fill="x", pady=8)
        ttk.Button(btn, text="Save settings", command=self._save_settings).pack(side="left")
        ttk.Button(btn, text="Check for updates", command=self._check_update).pack(side="left", padx=6)
        self.update_status = tk.StringVar(value="Update check is OFF by default.")
        ttk.Label(f, textvariable=self.update_status).pack(anchor="w")

        ttk.Label(f, text="Privacy: all settings are stored locally. No analytics or telemetry are sent. "
                          "Network access is used only for Steam lookups you trigger and an optional, "
                          "manual update check.").pack(anchor="w", pady=(10, 0), fill="x")

    # --------------------------------------------------------------- helpers
    def _set_status(self, msg: str) -> None:
        self.status_var.set(msg)

    def _run_threaded(self, target, on_done) -> None:
        def worker() -> None:
            try:
                result = target()
            except Exception as exc:  # surface errors to GUI
                self.root.after(0, lambda: messagebox.showerror("Error", str(exc)))
                self.root.after(0, lambda: self._set_status("Error."))
                return
            self.root.after(0, lambda: on_done(result))

        threading.Thread(target=worker, daemon=True).start()

    def _on_search(self) -> None:
        query = self.lookup_var.get().strip()
        if not query:
            messagebox.showinfo("Lookup", "Enter an AppID or a game name.")
            return
        mode = self.lookup_mode.get()
        if mode == "appid":
            try:
                appid = int(query)
            except ValueError:
                messagebox.showerror("Invalid AppID", "AppID must be a number.")
                return
            self._set_status("Looking up AppID...")
            self._run_threaded(
                lambda: steam_api.lookup_appid(appid, cc=self.settings["cc"], l=self.settings["l"], max_dlc_names=self.settings["max_dlc_names"]),
                lambda info: self._show_lookup(appid, info),
            )
        else:
            self._set_status("Searching Steam...")
            self._run_threaded(
                lambda: steam_api.search_appid(query, cc=self.settings["cc"], l=self.settings["l"]),
                self._show_candidates,
            )

    def _show_candidates(self, candidates: list[dict]) -> None:
        self._candidates = candidates
        self.candidate_list.delete(0, "end")
        if not candidates:
            self.candidate_list.insert("end", "(no matches)")
            self._set_status("No matches found.")
            return
        for c in candidates:
            self.candidate_list.insert("end", f"{c['appid']}  -  {c.get('name')}")
        self._set_status(f"Found {len(candidates)} matches. Select one and 'Look up selected'.")
        # Auto-lookup the first match for convenience.
        self._lookup_selected()

    def _on_candidate_select(self, _evt) -> None:
        pass

    def _lookup_selected(self) -> None:
        sel = self.candidate_list.curselection()
        if not sel:
            if self._candidates:
                sel = (0,)
            else:
                return
        idx = sel[0]
        if idx >= len(self._candidates):
            return
        c = self._candidates[idx]
        appid = c["appid"]
        self._set_status(f"Looking up AppID {appid}...")
        self._run_threaded(
            lambda: steam_api.lookup_appid(appid, cc=self.settings["cc"], l=self.settings["l"], max_dlc_names=self.settings["max_dlc_names"]),
            lambda info: self._show_lookup(appid, info),
        )

    def _show_lookup(self, appid: int, info: dict | None) -> None:
        self.appid = appid
        self.appid_source = "steam-lookup"
        self.steam_info = info or {}
        self.steam_info["appid"] = appid
        self._render_lookup_text(appid, info)
        self._set_status(f"Looked up: {info.get('name') if info else appid}")
        logutil.get_logger().info("Looked up AppID %s (%s)", appid, (info or {}).get("name"))

    def _render_lookup_text(self, appid: int, info: dict | None) -> None:
        self.lookup_result.configure(state="normal")
        self.lookup_result.delete("1.0", "end")
        if not info:
            self.lookup_result.insert("end", f"AppID {appid}: no public store page found.\n")
            self.lookup_result.configure(state="disabled")
            return
        lines = [
            f"AppID: {appid}",
            f"Name: {info.get('name')}",
            f"Type: {info.get('type')}",
            f"Free to play: {info.get('is_free')}",
            f"Developers: {', '.join(info.get('developers', []) or [])}",
            f"Publishers: {', '.join(info.get('publishers', []) or [])}",
            f"Genres: {', '.join(info.get('genres', []) or [])}",
            f"Platforms: {', '.join(k for k, v in (info.get('platforms') or {}).items() if v)}",
            "",
            "DLC:",
        ]
        dlc = info.get("dlc", []) or []
        details = info.get("dlc_details", []) or []
        for d in details:
            lines.append(f"  - {d.get('appid')}: {d.get('name') or '(name unavailable)'}")
        if len(dlc) > len(details):
            lines.append(f"  ... and {len(dlc) - len(details)} more (not resolved)")
        if not dlc:
            lines.append("  (none)")
        self.lookup_result.insert("end", "\n".join(lines) + "\n")
        self.lookup_result.configure(state="disabled")

    def _use_appid_for_folder(self) -> None:
        if self.appid is None:
            messagebox.showinfo("Link", "Look up a game first.")
            return
        if not self.folder_path:
            messagebox.showinfo("Link", "Select a game folder first.")
            return
        self.appid_source = f"steam-lookup (linked by user); folder AppID detection may differ"
        self._set_status(f"Linked AppID {self.appid} to selected folder.")

    # ---------------------------------------------------------------- folder
    def _browse_folder(self) -> None:
        path = widgets.browse_folder(self.folder_path)
        if path:
            self._set_folder(path)

    def _on_drop(self, paths: list[str]) -> None:
        for p in paths:
            if Path(p).is_dir():
                self.root.after(0, lambda: self._set_folder(p))
                return

    def _set_folder(self, path: str) -> None:
        self.folder_path = path
        self.folder_var.set(path)
        try:
            info = gamefolder.scan_folder(path)
        except Exception as exc:
            messagebox.showerror("Folder error", str(exc))
            return
        self.folder_info = info
        detected = gamefolder.detect_appid_from_folder(path)
        self.config_list.delete(0, "end")
        for c in info["config_files"]:
            self.config_list.insert("end", c)
        self.config_edit_list.delete(0, "end")
        for c in info["config_files"]:
            self.config_edit_list.insert("end", c)

        self.folder_summary.configure(state="normal")
        self.folder_summary.delete("1.0", "end")
        text = [
            f"Path: {info['path']}",
            f"Size: {info['size_human']} ({info['size_bytes']} bytes)",
            f"Files: {info['file_count']}   Folders: {info['dir_count']}",
        ]
        if detected:
            text.append(f"Detected AppID from appmanifest: {detected['appid']} ({detected.get('name')})")
            self.appid = detected["appid"]
            self.appid_source = "appmanifest"
        else:
            text.append("Detected AppID: none (use the Lookup tab if needed)")
        self.folder_summary.insert("end", "\n".join(text) + "\n")
        self.folder_summary.configure(state="disabled")
        self._set_status(f"Loaded folder: {Path(path).name}")
        logutil.get_logger().info("Loaded folder %s (%s, %s files)", path, info["size_human"], info["file_count"])

    # ----------------------------------------------------------------- config
    def _on_config_select(self, _evt) -> None:
        pass

    def _selected_config_rel(self, listbox: tk.Listbox) -> str | None:
        sel = listbox.curselection()
        if not sel:
            return None
        return listbox.get(sel[0])

    def _load_selected_config(self) -> None:
        rel = self._selected_config_rel(self.config_edit_list)
        if not rel or not self.folder_path:
            self.config_status.set("Select a folder and a config file first.")
            return
        try:
            content = (Path(self.folder_path) / rel).read_text(encoding="utf-8", errors="replace")
        except Exception as exc:
            self.config_status.set(f"Could not read file: {exc}")
            return
        self.config_text.configure(state="normal")
        self.config_text.delete("1.0", "end")
        self.config_text.insert("end", content)
        self.config_text.configure(state="disabled")
        self.config_status.set(f"Loaded {rel} (read-only). Click Edit to modify.")

    def _enable_editing(self) -> None:
        rel = self._selected_config_rel(self.config_edit_list)
        if not rel:
            self.config_status.set("Select a config file first.")
            return
        self.config_text.configure(state="normal")
        self.config_status.set(f"Editing {rel}. Remember to Save (backed up automatically).")

    def _save_config(self) -> None:
        rel = self._selected_config_rel(self.config_edit_list)
        if not rel or not self.folder_path:
            self.config_status.set("Select a folder and a config file first.")
            return
        try:
            content = self.config_text.get("1.0", "end-1c")
            info = config_edit.edit_config_text(self.folder_path, rel, content, self.settings["backup_root"])
            self._last_edit[rel] = info["backup_dir"]
            self.last_backup = info["backup_dir"]
            self.config_status.set(f"Saved {rel}. Backup: {info['backup_dir']}")
        except Exception as exc:
            messagebox.showerror("Save failed", str(exc))

    def _undo_config(self) -> None:
        rel = self._selected_config_rel(self.config_edit_list)
        if not rel or not self.folder_path:
            self.config_status.set("Nothing to undo.")
            return
        backup_dir = self._last_edit.get(rel)
        if not backup_dir:
            self.config_status.set(f"No backup recorded for {rel} this session.")
            return
        try:
            config_edit.undo_edit(backup_dir, rel, self.folder_path)
            self.config_status.set(f"Undid changes to {rel} from backup.")
            self._load_selected_config()
        except Exception as exc:
            messagebox.showerror("Undo failed", str(exc))

    # ----------------------------------------------------------------- report
    def _export_report(self, kind: str) -> None:
        if not self.folder_info:
            messagebox.showinfo("Export", "Select a game folder first.")
            return
        default_name = "steam-folder-report"
        path = widgets.browse_save(
            self.root,
            defaultextension=".md" if kind == "md" else ".json",
            filetypes=[("Markdown", "*.md")] if kind == "md" else [("JSON", "*.json")],
        )
        if not path:
            return
        rec = report.build_record(
            folder_info=self.folder_info,
            steam_info=self.steam_info,
            appid_source=self.appid_source,
            backup_dir=self.last_backup,
        )
        try:
            if kind == "md":
                report.export_markdown(rec, path)
            else:
                report.export_json(rec, path)
            self._set_status(f"Report exported: {path}")
            messagebox.showinfo("Export", f"Report saved to:\n{path}")
        except Exception as exc:
            messagebox.showerror("Export failed", str(exc))

    # ------------------------------------------------------------------ logs
    def _attach_gui_log(self) -> None:
        def cb(text: str, _record) -> None:
            self.log_text.configure(state="normal")
            self.log_text.insert("end", text + "\n")
            self.log_text.see("end")
            self.log_text.configure(state="disabled")

        self._log_handler = logutil.add_gui_handler(cb)

    def _load_log_file(self) -> None:
        log_file = config.get_config_dir() / "logs" / "app.log"
        if log_file.exists():
            try:
                tail = log_file.read_text(encoding="utf-8", errors="replace").splitlines()[-500:]
            except OSError:
                tail = []
            self.log_text.configure(state="normal")
            self.log_text.insert("end", "\n".join(tail) + "\n")
            self.log_text.configure(state="disabled")

    def _open_log_folder(self) -> None:
        folder = config.get_config_dir() / "logs"
        folder.mkdir(parents=True, exist_ok=True)
        try:
            import webbrowser
            webbrowser.open(str(folder))
        except Exception:
            self._set_status(f"Log folder: {folder}")

    # -------------------------------------------------------------- settings
    def _save_settings(self) -> None:
        self.settings["cc"] = self.cc_ent.get().strip() or "US"
        self.settings["l"] = self.l_ent.get().strip() or "english"
        try:
            self.settings["max_dlc_names"] = max(0, int(self.max_ent.get()))
        except ValueError:
            self.settings["max_dlc_names"] = 25
        self.settings["backup_root"] = self.backup_ent.get().strip()
        self.settings["update_url"] = self.url_ent.get().strip()
        self.settings["log_level"] = self.level_ent.get().strip().upper() or "INFO"
        config.save_settings(self.settings)
        logutil.set_level(self.settings["log_level"])
        self._set_status("Settings saved.")
        messagebox.showinfo("Settings", "Settings saved locally.")

    def _check_update(self) -> None:
        url = self.settings.get("update_url", "")
        if not url:
            self.update_status.set("Update check is OFF (no URL configured). Set a URL in Settings to enable.")
            return
        self.update_status.set("Checking for updates...")
        self._run_threaded(
            lambda: update_check.check_for_update(url),
            lambda res: self.update_status.set(res.get("message", "Done.")),
        )

    # ------------------------------------------------------------------ misc
    def _setup_drop(self) -> None:
        try:
            enable_drop(self.root.winfo_id(), self._on_drop)
        except Exception:
            pass

    def _on_close(self) -> None:
        try:
            self.settings["window_geometry"] = self.root.geometry()
            config.save_settings(self.settings)
        except Exception:
            pass
        if self._log_handler is not None:
            logutil.remove_gui_handler(self._log_handler)
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    try:
        from tkinter import ttk
        style = ttk.Style()
        if "vista" in style.theme_names():
            style.theme_use("vista")
    except Exception:
        pass
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
