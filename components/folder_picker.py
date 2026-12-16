"""Folder selection that works in the app's window and in a web browser
(user-reported Oct 2026: the Transfer page, opened in a browser from Astro
Dwarf Session's "Archive" link, did nothing on its folder buttons).

app.native.main_window.create_file_dialog() opens the system dialog in the
app's own window (pywebview) - from a page shown in a browser it opens
there, out of sight, or not at all. choose_folder() keeps that dialog in
the app's window (pywebview exposes window.pywebview to its pages, a
browser doesn't) and otherwise shows a folder picker in the page: the
folders are listed by this backend, on the same PC, from a start folder,
never above an optional root."""
from __future__ import annotations

import os

from nicegui import app, run, ui

from api.drive_access import path_isdir
from components.i18n import t


async def _in_app_window(client) -> bool:
    if getattr(app.native, "main_window", None) is None:
        return False
    try:
        return bool(await client.run_javascript("!!window.pywebview", timeout=2.0))
    except Exception:
        return False


async def _native_folder(start_dir: str | None) -> str | None:
    import webview  # only with the native window

    folder_mode = webview.FileDialog.FOLDER if hasattr(webview, "FileDialog") else webview.FOLDER_DIALOG
    if start_dir:
        folder = await app.native.main_window.create_file_dialog(folder_mode, allow_multiple=False, directory=start_dir)
    else:
        folder = await app.native.main_window.create_file_dialog(folder_mode, allow_multiple=False)
    return folder[0] if folder else None


def _subfolders(path: str) -> list[str]:
    try:
        return sorted(
            (entry.name for entry in os.scandir(path) if entry.is_dir(follow_symlinks=False)),
            key=str.lower,
        )
    except OSError:
        return []


def _inside(path: str, root: str | None) -> bool:
    if not root:
        return True
    path, root = os.path.normcase(os.path.abspath(path)), os.path.normcase(os.path.abspath(root))
    return path == root or path.startswith(root.rstrip(os.sep) + os.sep)


async def _page_folder(start_dir: str | None, root: str | None) -> str | None:
    current = os.path.abspath(start_dir or root or os.path.expanduser("~"))
    if not path_isdir(current) or not _inside(current, root):
        current = os.path.abspath(root) if root else os.path.expanduser("~")
    state = {"path": current}

    # Wide enough for the Dwarf's long session folder names (a dialog's card
    # is 560px at most otherwise); a name too long wraps beside its icon
    with ui.dialog() as dialog, ui.card().classes("w-[min(95vw,1000px)]").style("max-width: none"):
        ui.label(t("folder_picker_title")).classes("text-base font-medium")
        path_label = ui.label("").classes("text-sm break-all")
        listing = ui.column().classes("w-full gap-0").style("max-height: 50vh; overflow-y: auto")
        with ui.row().classes("w-full justify-end gap-2 mt-2"):
            ui.button(t("cancel"), on_click=lambda: dialog.submit(None)).props("flat")
            ui.button(t("folder_picker_choose"), on_click=lambda: dialog.submit(state["path"])).props("color=primary")

    async def show(path: str) -> None:
        state["path"] = path
        path_label.set_text(path)
        names = await run.io_bound(_subfolders, path)
        listing.clear()
        with listing:
            parent = os.path.dirname(path.rstrip(os.sep)) or path
            if parent != path and _inside(parent, root):
                ui.button("..", icon="arrow_upward", on_click=lambda p=parent: show(p)).props(
                    "flat dense no-caps align=left"
                ).classes("w-full folder-picker-item")
            if not names:
                ui.label(t("folder_picker_empty")).classes("text-sm text-gray-500 p-2")
            for name in names:
                child = os.path.join(path, name)
                ui.button(name, icon="folder", on_click=lambda p=child: show(p)).props(
                    "flat dense no-caps align=left"
                ).classes("w-full folder-picker-item")

    await show(current)
    return await dialog


async def desktop_only() -> bool:
    """True in the app's window. Elsewhere (a phone's browser - user-asked
    Oct 2026) says this is done in Scope Archive's window on the PC, False:
    for the actions that only the system dialog does (Settings, backup
    drives, darks, USB / MTP transfer, a JSON saved for Siril)."""
    try:
        client = ui.context.client
    except RuntimeError:   # no page to tell: as before, the dialog tried
        return getattr(app.native, "main_window", None) is not None
    if await _in_app_window(client):
        return True
    ui.notify(t("desktop_only"), type="warning")
    return False


def on_this_pc() -> bool:
    """True when the click comes from this PC (the app's window, or a
    browser on the PC: loopback, or its own address asked). From another
    device (a phone - user-asked Oct 2026) says the folder or file would
    open on the PC, False: for "open in Explorer" / "open the file"."""
    try:
        request = ui.context.client.request
    except (AttributeError, RuntimeError):
        return True
    if request is None or request.client is None:
        return True
    host = request.client.host
    if host in ("127.0.0.1", "::1", "localhost") or host == (request.url.hostname or ""):
        return True
    ui.notify(t("pc_only"), type="warning")
    return False


def open_folder_on_pc(folder: str) -> None:
    """A folder in the PC's file manager, when the click comes from the PC
    (on_this_pc): Explorer on Windows, Finder on macOS, xdg-open on Linux
    (the pages ran macOS' "open" on Linux - user-asked Oct 2026)."""
    import platform
    import subprocess

    if not on_this_pc():
        return
    folder = os.path.normpath(str(folder))
    try:
        if platform.system() == "Windows":
            subprocess.Popen(f'explorer "{folder}"')
        elif platform.system() == "Darwin":
            subprocess.Popen(["open", folder])
        else:
            subprocess.Popen(["xdg-open", folder])
    except OSError as e:   # no file manager to open it with
        ui.notify(f"{folder}: {e}", color="warning")


async def choose_folder(client, start_dir: str | None = None, root: str | None = None) -> str | None:
    """A folder chosen by the user, or None (cancelled). The system dialog
    in the app's window, the in-page picker in a browser (never above
    root there; the caller still checks the native dialog's choice)."""
    if await _in_app_window(client):
        return await _native_folder(start_dir if path_isdir(start_dir) else None)
    return await _page_folder(start_dir, root)
