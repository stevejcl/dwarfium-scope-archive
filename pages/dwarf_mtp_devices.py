from components.i18n import t
import webview
from nicegui import ui, run, app, Client

import asyncio
import os

from api.dwarf_backup_db import DB_NAME, connect_db, close_db
from components.db_page_mixin import DbPageMixin
from api.dwarf_backup_db_api import device_exists_in_db, get_mtp_devices, add_mtp_device_to_db, get_dwarf_mtp_drive

from api.dwarf_backup_mtp_handler import MTPManager, MTPCopyError

from components.menu import menu
from components.folder_picker import desktop_only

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
                            ui.label(t("dwarf_device"))
                            names = [name for _, name, _ in dwarf_options]
                            self.dwarf_select.append(names[0])
                            ui.select(options=names,value=names[0]).props('outlined')
                    else:
                        ui.button(t("save"), on_click=lambda n=name, p=path: add_mtp_device_to_db(self.conn, n, p))

        with ui.card().classes("w-full p-4 mt-4 items-center"):
            ui.label(t("destination_dir2"))
            self.destination_input = ui.input(placeholder="Enter Subdirectory Name", value=self.destination_dir).classes("min-w-[300px] overflow-x-auto whitespace-nowrap")
            ui.button(t("select_destination"), on_click=lambda : self.select_local_folder())

        with ui.card().classes("w-full p-4 mt-4 items-center"):
            ui.label(t("saved_mtp"))
            devices = get_mtp_devices(self.conn)
            progress_bar = ui.circular_progress(max=100)
            self.notification_label = ui.label(t("idle"))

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
                        selected_subdir = ui.select(label=t("please_select"), options=subdirs, on_change=lambda: self.resize_input()).props('stack-label').props('outlined').classes('w-40').classes("min-w-[300px] w-auto overflow-x-auto whitespace-nowrap")
                        progress_label = ui.label(t("idle"))
                        ui.button(f"Copy from {device[1]}", on_click=lambda d=device[2], sd = selected_subdir, pb=progress_bar, pl=progress_label: self.start_copy(d, sd.value, pb, pl))
                    else:
                        ui.label(t("no_subfolders"))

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


    async def start_copy(self, device_id, subdir_name, progress_bar, progress_label):

        self.destination_dir = self.destination_input.value
        if not self.destination_dir:
            progress_label.set_text(t("select_dest_dir"))
            ui.notify(t("no_dest_dir"), type='warning')
            return

        if not subdir_name:
            progress_label.set_text(t("select_src_dir_msg"))
            ui.notify(t("no_source_dir"), type='warning')
            return

        # Check if destination path exists
        destination_path = os.path.join(self.destination_dir, subdir_name)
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
            self.notification_label.set_text(t("status_checking"))
            task = asyncio.ensure_future(run.io_bound(
                self.mtp.copy_session, device_id, subdir_name, self.destination_dir,
                on_progress, lambda: app.is_stopping))
            while not task.done():
                await asyncio.wait([task], timeout=0.5)
                show_progress()
            total = task.result()
        except Exception as e:
            print(f"❌ {e}")
            reason = self._failure_reason(e)
            self.notification_label.set_text(t("status_idle"))
            progress_label.set_text(f"❌ {reason}")
            if getattr(e, "total", 0):
                reason = t("mtp_copy_failed", copied=e.copied, total=e.total, reason=reason)
            self._notify(reason, failed=True)
            return
        finally:
            self.copying = False

        if not total:
            progress_label.set_text(t("no_files_to_copy"))
            self.notification_label.set_text(t("status_idle"))
            return
        self.notification_label.set_text(t("status_end"))
        self._notify(t("mtp_copy_done", total=total))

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
