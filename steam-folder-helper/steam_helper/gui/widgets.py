"""Reusable tkinter widgets and small helpers."""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, ttk
from pathlib import Path


def browse_folder(initial: str | None = None) -> str | None:
    path = filedialog.askdirectory(initialdir=initial or None, title="Select a game folder")
    return path or None


def browse_save(parent: tk.Misc, defaultextension: str, filetypes) -> str | None:
    path = filedialog.asksaveasfilename(
        parent=parent, defaultextension=defaultextension, filetypes=filetypes
    )
    return path or None


def make_labeled_entry(parent: tk.Misc, label: str, value: str = "") -> tuple[ttk.Label, ttk.Entry]:
    frame = ttk.Frame(parent)
    lbl = ttk.Label(frame, text=label)
    lbl.pack(side="left", padx=(0, 6))
    ent = ttk.Entry(frame)
    ent.insert(0, value)
    ent.pack(side="left", fill="x", expand=True)
    frame.pack(fill="x", pady=2)
    return lbl, ent


class ReadonlyText(tk.Text):
    """A Text widget with a helper to append text (used for logs/results)."""

    def append(self, text: str) -> None:
        self.configure(state="normal")
        self.insert("end", text + "\n")
        self.configure(state="disabled")
        self.see("end")
