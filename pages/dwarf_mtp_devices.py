from components.i18n import t
import webview
from nicegui import ui, run, app, Client

import asyncio
import os

from api.dwarf_backup_db import DB_NAME, connect_db, close_db
from components.db_page_mixin import DbPageMixin
from api.dwarf_backup_db_api import device_exists_in_db, get_mtp_devices, add_mtp_device_to_db, get_dwarf_mtp_drive, get_backupDrive_list_dwarfId
from api.dwarf_backup_fct import create_local_dwarf_dir, get_local_dwarf_dir, safe_print, scan_backup_folder, sync_dwarf_sessions, win_long_path
from api.drive_access import network_drive_offline, path_isdir

from api.dwarf_backup_mtp_handler import MTPManager, MTPCopyError

from components.menu import menu
from components.folder_picker import desktop_only

def register_session(dwarf_id, drive_id, location, astronomy_dir, session, folder=""):
    """Blocking: the analysis made after a transfer, for a session copied to a
    backup drive (into its folder subfolder, if any). False when it isn't registered on that drive."""
    conn = connect_db(DB_NAME)
    if not conn:
        return False
    try:
        local_main_dir = create_local_dwarf_dir(conn)
        if not local_main_dir:
            return False
        local_dir = get_local_dwarf_dir(conn, dwarf_id)
        backup_dir = os.path.join(location, astronomy_dir or "", folder)
        sync_dwarf_sessions(dwarf_id, backup_dir, local_main_dir, session)
        kind = next((k for k in ("RESTACKED", "STARTRAILS") if session.startswith(k)), "")
        scan_backup_folder(DB_NAME, local_dir, None, dwarf_id, None, os.path.join(local_dir, kind, session))
        scan_backup_folder(DB_NAME, location, astronomy_dir, dwarf_id, drive_id, os.path.join(backup_dir, session))
        return conn.execute("SELECT 1 FROM BackupEntry WHERE backup_drive_id = ? AND session_dir = ?",
                            (drive_id, session)).fetchone() is not None
    finally:
        close_db(conn)

@ui.page("/MtpDevice")
async def mtp_page(client: Client):

    menu(t("page_mtp"))
    await ui.context.client.connected(timeout=10.0)
    # Launch the GUI
    TransferApp(client, DB_NAME)

class TransferApp(DbPageMixin):
    def __init__(self, client: Client, database):
        self.client = client
        self.database = database

        self.destination_dir = "./MTP_Downloads"
        self.destination_input = {}
        self.notification_label = {}
        self.copying = False
        self.drives = {}             # id: (name, location, astronomy_dir, dwarf_id, dwarf name)
        self.drive_select = None
        self.copy_drive = None       # (id, drive, folder) of the copy, None for a folder
        self.connected_dwarfs = {}   # id: name
        self.folder_boxes = []       # (session select, "store in RESTACKED" checkbox)
        self.mtp = MTPManager()
        self.dwarf_select = []
        self.build_ui()

    def build_ui(self):
        if not self.mtp.is_MTP_available():
            ui.label("MTP functions are not available! Can't use this page")
            return

        self.conn = connect_db(self.database)

        self.register_conn_close()

        with ui.card().classes("w-full p-4 mt-4 items-center"):
            ui.label(t("mtp_devices"))
            self.dwarf_select = []
            devices = self.mtp.list_mtp_devices()
            for name, path in devices:
                print(f" device: {name}-{path}")
                is_in_db = device_exists_in_db(self.conn, path)
                with ui.row().classes("items-center"):
                    ui.label(name).classes("text-blue-600").classes('text-bold')
                    if is_in_db:
                        ui.icon("check_circle", color="green")
                        dwarf_options = get_dwarf_mtp_drive(self.conn, path)
                        print(dwarf_options)
                        if dwarf_options:
                            self.connected_dwarfs.update({row[0]: row[1] for row in dwarf_options})
                            ui.label(t("dwarf_device"))
                            names = [name for _, name, _ in dwarf_options]
                            self.dwarf_select.append(names[0])
                            ui.select(options=names,value=names[0]).props('outlined')
                    else:
                        ui.button(t("save"), on_click=lambda n=name, p=path: add_mtp_device_to_db(self.conn, n, p))

        with ui.card().classes("w-full p-4 mt-4 items-center"):
            ui.label(t("destination_dir2"))
            for dwarf_id, dwarf_name in self.connected_dwarfs.items():
                for row in get_backupDrive_list_dwarfId(self.conn, dwarf_id):
                    self.drives[row[0]] = (row[1], row[3], row[4], dwarf_id, dwarf_name)
            if self.drives:
                self.drive_select = ui.select(self._drive_options(), value=0, label=t("backup_drive"),
                                              on_change=self.on_drive_change).props('outlined').classes("min-w-[300px] max-w-full")
                ui.timer(0.1, self.check_drives, once=True)
            self.destination_input = ui.input(placeholder="Enter Subdirectory Name", value=self.destination_dir).classes("min-w-[300px] overflow-x-auto whitespace-nowrap")
            self.folder_button = ui.button(t("select_destination"), on_click=lambda : self.select_local_folder())

        with ui.card().classes("w-full p-4 mt-4 items-center"):
            ui.label(t("saved_mtp"))
            devices = get_mtp_devices(self.conn)
            progress_bar = ui.circular_progress(max=100)
            self.notification_label = ui.label(t("idle"))
            self.stay_label = ui.label(t("mtp_stay_on_page")).classes("text-orange-700 font-bold text-center")
            self.stay_label.set_visibility(False)

            for device in devices:
                is_visible = False
                with ui.row().classes("items-center"):
                    dwarf_options = get_dwarf_mtp_drive(self.conn, device[2])
                    if dwarf_options:
                        names = [name for _, name, _ in dwarf_options]
                        # visible if connected
                        if names[0] in self.dwarf_select:
                            is_visible = True
                            ui.label(f"{device[1]}")
                            ui.select(options=names,value=names[0]).props('outlined')
                if is_visible:
                    subdirs = self.mtp.list_subdirectories(device[2])
                    if subdirs:
                        ui.label(t("select_directory"))
                        selected_subdir = ui.select(label=t("please_select"), options=subdirs, on_change=self.on_session_change).props('stack-label').props('outlined').classes('w-40').classes("min-w-[300px] w-auto overflow-x-auto whitespace-nowrap")
                        folder_box = ui.checkbox()
                        folder_box.set_visibility(False)
                        self.folder_boxes.append((selected_subdir, folder_box))
                        progress_label = ui.label(t("idle"))
                        ui.button(f"Copy from {device[1]}", on_click=lambda d=device[2], sd = selected_subdir, pb=progress_bar, pl=progress_label, fb=folder_box: self.start_copy(d, sd.value, pb, pl, fb.visible and fb.value))
                    else:
                        ui.label(t("no_subfolders"))

    def _drive_options(self, offline=()):
        options = {0: t("mtp_dest_folder")}
        for drive_id, (name, location, _, _, dwarf_name) in self.drives.items():
            state = f" ❌ {t('disk_offline')}" if drive_id in offline else ""
            options[drive_id] = f"{name} ({dwarf_name}) {location}{state}"
        return options

    async def check_drives(self):
        """Says which backup drives are disconnected; the first connected one
        is the default destination."""
        offline = await run.io_bound(
            lambda: [drive_id for drive_id, drive in self.drives.items() if not path_isdir(drive[1])])
        default = next((drive_id for drive_id in self.drives if drive_id not in offline), 0)
        self.drive_select.set_options(self._drive_options(offline), value=self.drive_select.value or default)

    async def on_drive_change(self):
        """A backup drive: its folder is the destination."""
        drive = self.drives.get(self.drive_select.value)
        self.destination_input.value = os.path.join(drive[1], drive[2] or "") if drive else "./MTP_Downloads"
        self.destination_input.set_enabled(not drive)
        self.folder_button.set_enabled(not drive)
        await self.update_folder_boxes()

    async def on_session_change(self):
        await self.update_folder_boxes()
        await self.resize_input()

    async def update_folder_boxes(self):
        """A session of RESTACKED or STARTRAILS can be stored in the same folder
        of the backup drive: the default when the drive has it."""
        drive = self.drives.get(self.drive_select.value) if self.drive_select else None
        for select, box in self.folder_boxes:
            folder = os.path.dirname(select.value or "")
            if drive and folder:
                box.set_text(t("mtp_store_in_folder", folder=folder))
                box.value = bool(await run.io_bound(path_isdir, os.path.join(drive[1], drive[2] or "", folder)))
            box.set_visibility(bool(drive and folder))

    async def resize_input(self):
        try:
            await self.client.run_javascript('''
                const input = document.querySelector('input');
                if (input) {
                    input.style.width = ((input.value.length + 1) * 8) + 'px';
               }
            ''')
        except Exception:
            pass
    
    async def select_local_folder(self):
        """Open folder selection dialog."""
        # The system dialog: in Scope Archive's window only (not from a phone)
        if not await desktop_only():
            return
        if hasattr(webview, 'FileDialog'):
            folder_mode = webview.FileDialog.FOLDER
        else:
            folder_mode = webview.FOLDER_DIALOG

        if self.destination_input.value:
            full_path = os.path.abspath(self.destination_input.value)
            folder = await app.native.main_window.create_file_dialog(folder_mode, allow_multiple=False,directory=full_path)
        else:
            folder = await app.native.main_window.create_file_dialog(folder_mode, allow_multiple=False)
        if folder:
            ui.notify(folder[0])
            folder = os.path.normpath(folder[0])
            self.destination_input.value = folder


    async def start_copy(self, device_id, subdir_name, progress_bar, progress_label, in_folder=False):

        self.destination_dir = self.destination_input.value
        if not self.destination_dir:
            progress_label.set_text(t("select_dest_dir"))
            ui.notify(t("no_dest_dir"), type='warning')
            return

        if not subdir_name:
            progress_label.set_text(t("select_src_dir_msg"))
            ui.notify(t("no_source_dir"), type='warning')
            return

        drive = self.drives.get(self.drive_select.value) if self.drive_select else None
        if drive and drive[3] not in [row[0] for row in get_dwarf_mtp_drive(self.conn, device_id)]:
            self._notify(t("mtp_drive_other_dwarf", drive=drive[0], dwarf=drive[4]), failed=True)
            return
        unreachable = await run.io_bound(
            lambda: not path_isdir(drive[1]) if drive else network_drive_offline(os.path.abspath(self.destination_dir)))
        if unreachable:
            self._notify(t("backup_folder_unreachable", path=drive[1] if drive else self.destination_dir), failed=True)
            return
        folder = os.path.dirname(subdir_name) if drive and in_folder else ""
        self.copy_drive = (self.drive_select.value, drive, folder) if drive else None
        self.destination_dir = os.path.join(self.destination_dir, folder) if folder else self.destination_dir

        # Check if destination path exists
        # "RESTACKED\\name": the session itself goes to the destination, as in Transfer
        destination_path = os.path.join(self.destination_dir, os.path.basename(subdir_name))
        if os.path.exists(destination_path):
            await self.confirm_overwrite(destination_path, device_id, subdir_name, progress_bar, progress_label)
        else:
            await self.execute_backup(device_id, subdir_name, progress_bar, progress_label)

    async def confirm_overwrite(self, dest_path, device_id, subdir_name, progress_bar, progress_label):

        print("confirm_overwrite")
        ui.notify(f"The destination '{dest_path}' already exists.!", type='warning')

        # Display confirmation dialog
        with ui.dialog().props('persistent') as dialog, ui.card().style('width: 800px; max-width: none'):
            ui.label(f"The destination:\n'{dest_path}' already exists.\nAre you sure you want to continue?")
            with ui.row():
                ui.button(t("yes"), on_click=lambda: dialog.submit('Yes'))
                ui.button(t("no"), on_click=lambda: dialog.submit('No'))

        result = await dialog
        if result == 'Yes':
            await self.execute_backup(device_id, subdir_name, progress_bar, progress_label)
        else:
            progress_label.set_text(t("transfer_canceled"))

    async def execute_backup(self, device_id, subdir_name, progress_bar, progress_label):
        if self.copying:
            return
        self.copying = True
        # The destination may be changed on the page during the copy
        destination, copy_drive = self.destination_dir, self.copy_drive
        state = [0, 0]   # copied, total: written by the copy's thread

        def show_progress():
            copied, total = state
            if total:
                self.notification_label.set_text(t("status_copying"))
                progress_bar.value = round(copied / total * 100)
                progress_label.set_text(t("copied_files", copied=copied, total=total))

        def on_progress(copied, total):
            state[:] = copied, total

        try:
            progress_bar.value = 0
            self.stay_label.set_visibility(True)
            self.notification_label.set_text(t("status_checking"))
            task = asyncio.ensure_future(run.io_bound(
                self.mtp.copy_session, device_id, subdir_name, destination,
                on_progress, lambda: app.is_stopping))
            while not task.done():
                await asyncio.wait([task], timeout=0.5)
                show_progress()
            total = task.result()
            registered = None
            # Not a session (darks...): nothing to analyse
            session = os.path.basename(subdir_name)
            if copy_drive and os.path.isfile(win_long_path(os.path.join(destination, session, "shotsInfo.json"))):
                self.notification_label.set_text(t("analysing_backup_drive"))
                registered = await self._register(session, *copy_drive)
        except Exception as e:
            safe_print(f"❌ {e}")
            reason = self._failure_reason(e)
            self.notification_label.set_text(t("status_idle"))
            progress_label.set_text(f"❌ {reason}")
            if getattr(e, "total", 0):
                reason = t("mtp_copy_failed", copied=e.copied, total=e.total, reason=reason)
            self._notify(reason, failed=True)
            return
        finally:
            self.copying = False
            self.stay_label.set_visibility(False)

        if not total:
            progress_label.set_text(t("no_files_to_copy"))
            self.notification_label.set_text(t("status_idle"))
            return
        self.notification_label.set_text(t("status_end"))
        msg = t("mtp_copy_done", total=total)
        if registered is not None:
            msg += " " + t("mtp_session_registered" if registered else "mtp_session_not_registered",
                           drive=copy_drive[1][0])
        self._notify(msg, failed=registered is False)

    async def _register(self, session, drive_id, drive, folder):
        _, location, astronomy_dir, dwarf_id, _ = drive
        try:
            return await run.io_bound(register_session, dwarf_id, drive_id, location, astronomy_dir, session, folder)
        except Exception as e:
            safe_print(f"❌ Analysis after the MTP copy: {e}")
            return False

    def _failure_reason(self, e):
        if not isinstance(e, MTPCopyError):
            return str(e)
        if e.reason == "space":
            return t("disk_space_short", needed=f"{e.needed / 1024 ** 3:.2f}",
                     free=f"{e.free / 1024 ** 3:.2f}", path=self.destination_dir)
        if e.reason == "disk_full":
            return t("disk_full", file=e.file)
        if e.reason == "file":
            return t("mtp_file_not_received", file=e.file)
        return t("mtp_unavailable") if e.reason == "unavailable" else t("mtp_session_unreachable")

    def _notify(self, msg, failed=False):
        """The result stays until it is closed: a copy is long, nobody may be
        looking when it ends."""
        try:
            with self.client:
                ui.notify(msg, type="negative" if failed else "positive", timeout=0, close_button=True,
                          multi_line=True, classes="[overflow-wrap:anywhere]")
        except Exception:
            pass   # the page is gone
