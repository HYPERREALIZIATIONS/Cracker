"""Windows drag-and-drop support via ctypes (no third-party dependency).

This subclasses the Tk window procedure to handle WM_DROPFILES so users can drop a
folder onto the main window. On non-Windows platforms this is a no-op. The primary,
fully-supported folder selection method remains the Browse button.
"""

from __future__ import annotations

import ctypes
import logging
from ctypes import wintypes

logger = logging.getLogger("steam_folder_helper")

WM_DROPFILES = 0x0233
GWL_WNDPROC = -4

if hasattr(ctypes.windll, "shell32"):
    DragQueryFileW = ctypes.windll.shell32.DragQueryFileW
    DragQueryFileW.restype = wintypes.UINT
    DragQueryFileW.argtypes = [wintypes.HANDLE, wintypes.UINT, wintypes.LPWSTR, wintypes.UINT]

    DragFinish = ctypes.windll.shell32.DragFinish
    DragFinish.argtypes = [wintypes.HANDLE]

    DragAcceptFiles = ctypes.windll.shell32.DragAcceptFiles
    DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]

    SetWindowLongPtrW = ctypes.windll.user32.SetWindowLongPtrW
    SetWindowLongPtrW.restype = ctypes.c_void_p
    SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]

    CallWindowProcW = ctypes.windll.user32.CallWindowProcW
    CallWindowProcW.restype = ctypes.c_long
    CallWindowProcW.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]

    WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_long, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
else:  # pragma: no cover - non-Windows
    WNDPROC = None


def enable_drop(hwnd: int, callback) -> bool:
    """Enable dropping files onto the window with the given Tk hwnd.

    `callback` is called with a list of dropped path strings. Returns True on success.
    """
    if WNDPROC is None:
        return False
    old_proc = [0]

    def wndproc(h, msg, wp, lp):
        if msg == WM_DROPFILES:
            hdrop = wp
            try:
                count = DragQueryFileW(hdrop, 0xFFFFFFFF, None, 0)
                paths = []
                buf = ctypes.create_unicode_buffer(1024)
                for i in range(count):
                    DragQueryFileW(hdrop, i, buf, 1024)
                    paths.append(buf.value)
            except Exception:
                paths = []
            finally:
                try:
                    DragFinish(hdrop)
                except Exception:
                    pass
            if paths:
                try:
                    callback(paths)
                except Exception:
                    logger.exception("drop callback failed")
            return 0
        return CallWindowProcW(old_proc[0], h, msg, wp, lp)

    try:
        DragAcceptFiles(hwnd, True)
        proc = WNDPROC(wndproc)
        old = SetWindowLongPtrW(hwnd, GWL_WNDPROC, proc)
        old_proc[0] = old
        # Keep a reference so the Python callable is not garbage collected.
        enable_drop._procs[hwnd] = proc  # type: ignore[attr-defined]
        return True
    except Exception:
        logger.debug("Could not enable drag-and-drop", exc_info=True)
        return False


enable_drop._procs = {}  # type: ignore[attr-defined]
