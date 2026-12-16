from components.i18n import t
import webview
import os

from nicegui import app, run, ui

from api.drive_access import network_drive_offline, path_exists, path_isdir
from api.dwarf_backup_db import DB_NAME, connect_db, close_db
from components.db_page_mixin import DbPageMixin
from api.dwarf_backup_db_api import (
    get_dwarf_Names,
    get_backupDrive_list_dwarfId,
    get_DarkLibrary_list,
    get_or_create_DarkLibrary,
    delete_DarkLibrary,
    scan_dark_library,
    get_dark_library_locations,
    get_dwarf_sessions_for_darks,
)
from api.dark_missing import analyse_missing_darks
from api.dark_library_legacy import pair_masters, scan_legacy_darks
from components.win_log import WinLog
from components.menu import menu, setStyle
from components.folder_picker import desktop_only


@ui.page('/DarkLibrary')
async def dark_library_page(LibraryId: int = None):
    menu(t("page_darks"))
    await ui.context.client.connected(timeout=10.0)
    DarkLibraryApp(DB_NAME, LibraryId=LibraryId)


class DarkLibraryApp(DbPageMixin):
    def __init__(self, database, LibraryId=None):
        self.database  = database
        self.library_id = LibraryId   # pre-selected library id from URL
        self.WinLog    = WinLog()
        self.current_location = None
        self.current_backupId = None
        self.build_ui()

    # =========================================================================
    # UI
    # =========================================================================

    def build_ui(self):
        self.conn = connect_db(self.database)
        self.register_conn_close()
        sizeBTN='w-56'
        sizeBTN2='w-58'

        with ui.card().classes("w-full max-w-3xl mx-auto"):

            # ── Top buttons ──────────────────────────────────────────────────
            with ui.row().classes('items-start gap-4'):
                ui.button(t("show_all_libraries"),
                          on_click=self.refresh_library_list).classes(sizeBTN)

            ui.separator()

            # ── Main content: Add New (left) + form (right) ──────────────────
            with ui.row().classes('w-full gap-8 items-start'):

                with ui.column().classes('items-start pt-8'):
                    ui.button(t("add_library"),
                              on_click=self.set_new_library).classes(sizeBTN)

                with ui.column().classes('items-start flex-1'):
                    ui.label(t("select_existing_lib")).classes(
                        "text-lg font-semibold")

                    self.library_selector = ui.select(
                        options=[],
                        on_change=self.load_selected_library,
                        label=t("please_select"),
                    ).props('stack-label outlined').classes('w-60')

                    with ui.row().classes('items-center gap-4'):
                        self.library_name = ui.input(t("library_name")).classes('w-55')
                        ui.button(t("delete_library"),
                                  on_click=self.confirm_and_delete_library).props("color=red").classes(sizeBTN)

                    # Dwarf selector — filters which BackupDrives are shown
                    self.dwarf_list = get_dwarf_Names(self.conn)
                    self.dwarf_name_to_id = {name: id_ for id_, name in self.dwarf_list}

                    self.dwarf_selector = ui.select(
                        options=list(self.dwarf_name_to_id.keys()),
                        label="Dwarf",
                        on_change=self.on_dwarf_change,
                    ).props('stack-label outlined').classes('w-60')

                    # BackupDrive selector — populated after Dwarf is chosen
                    self.backup_data = {}
                    self.backup_selector = ui.select(
                        options=[],
                        label="Backup Drive",
                    ).props('stack-label outlined').classes('w-60')
                    self.backup_selector.on_value_change(self.on_backup_change)

                    with ui.row().classes('items-center gap-4'):
                        self.location_input = (
                            ui.input(t("cali_frame_location"))
                            .classes("overflow-x-auto whitespace-nowrap")
                            .style("min-width: 260px; max-width: 400px;")
                        )
                        ui.button(t("select_folder"),
                                  on_click=self.select_folder).classes(sizeBTN2)

                    with ui.card().tight():
                        ui.colors(brand='#A1A0A1')
                        ui.item_label(t("last_scan")).props('stack-label').classes(
                            'pl-3 pr-3 pt-2 text-brand')
                        self.last_scan_label = ui.label("").classes("pl-3 pr-3 pb-2")

            # ── Bottom buttons ───────────────────────────────────────────────
            ui.separator()
            with ui.row().classes("w-full mt-2 mb-2 justify-between"):
                ui.button(t("save_update_library"),
                          on_click=self.save_or_update_library).classes(sizeBTN)
                ui.button(t("download_darks"),
                          on_click=self.navigate_to_download).props("color=indigo").classes(sizeBTN)
                ui.button(t("scan_library"),
                          on_click=self.scan_library).props("color=teal").classes(sizeBTN)
            # The darks the Dwarf's sessions need and the libraries don't have
            with ui.row().classes("w-full mb-2"):
                ui.button(t("missing_darks_btn"), icon="rule",
                          on_click=self.show_missing_darks).props("color=orange").classes(sizeBTN)
                ui.label(t("missing_darks_btn_hint")).classes("text-xs text-gray-500 self-center")

        # ── Inventory card (shown after scan) ────────────────────────────────
        with ui.card().classes("w-full max-w-3xl mx-auto mt-4") as self.inventory_card:
            ui.label(t("dark_inventory")).classes("text-lg font-semibold mb-2")
            self.inventory_container = ui.column().classes('w-full')
        self.inventory_card.visible = False

        # ── Missing darks card (shown by the "Missing darks" button) ─────────
        with ui.card().classes("w-full max-w-3xl mx-auto mt-4") as self.missing_card:
            ui.label(t("missing_darks_title")).classes("text-lg font-semibold mb-2")
            self.missing_container = ui.column().classes('w-full')
        self.missing_card.visible = False

        setStyle()
        self.refresh_library_list()

    # =========================================================================
    # Helpers
    # =========================================================================

    def _library_label(self, row):
        """Build dropdown label from a get_DarkLibrary_list row."""
        lib_id    = row[0]
        lib_name  = row[1] or row[2]   # name or location
        dwarf_nm  = row[7] or "?"
        bd_nm     = row[5] or "?"
        return f"{lib_id} - {lib_name} ({dwarf_nm} / {bd_nm})"

    # =========================================================================
    # List refresh
    # =========================================================================

    def refresh_library_list(self):
        self.libraries = get_DarkLibrary_list(self.conn)
        self.library_map = {}
        self.inventory_card.visible = False
        self.inventory_container.clear()
        self.missing_card.visible = False
        self.missing_container.clear()

        options = []
        for row in self.libraries:
            label = self._library_label(row)
            options.append(label)
            self.library_map[label] = row

        self.library_selector.set_options(options)
        
        # Auto-select if LibraryId was passed
        if self.library_id:
            for label, row in self.library_map.items():
                if row[0] == self.library_id:
                    self.library_selector.set_value(label)
                    self._fill_form(row)
                    break

    # =========================================================================
    # Form fill / clear
    # =========================================================================

    def _fill_form(self, row):
        """Populate form fields from a get_DarkLibrary_list row."""
        self.library_id      = row[0]
        self.library_name.value  = row[1] or ""
        self.last_scan_label.text = row[4] or ""

        # Set Dwarf selector then populate BackupDrives
        dwarf_name = row[7]
        self.current_backupId = row[3]
        self.current_location  = row[2] or ""
        self.location_input.value = self.current_location 
        print(self.current_location)

        if dwarf_name and dwarf_name in self.dwarf_name_to_id:
            self.dwarf_selector.set_value(dwarf_name)
            self._populate_backup_drives(self.dwarf_name_to_id[dwarf_name],
                                          preselect_bd_id=self.current_backupId )


    def set_new_library(self):
        self.library_selector.value = ""
        self.dwarf_selector.value = ""
        self.backup_selector.value = ""
        self.library_id = None
        self.library_name.value   = ""
        self.location_input.value = ""
        self.last_scan_label.text = ""
        self.inventory_card.visible = False
        self.inventory_container.clear()
        self.missing_card.visible = False
        self.missing_container.clear()

    def load_selected_library(self, _):
        self.inventory_card.visible = False
        self.inventory_container.clear()
        self.missing_card.visible = False
        self.missing_container.clear()
        label = self.library_selector.value
        if label and label in self.library_map:
            self._fill_form(self.library_map[label])

    # =========================================================================
    # Dwarf / BackupDrive cascade
    # =========================================================================

    def on_dwarf_change(self, _):
        name = self.dwarf_selector.value
        dwarf_id = self.dwarf_name_to_id.get(name)
        if dwarf_id:
            self._populate_backup_drives(dwarf_id)

    def _populate_backup_drives(self, dwarf_id, preselect_bd_id=None):
        rows = get_backupDrive_list_dwarfId(self.conn, dwarf_id)
        # rows: (id, name, description, location, astronomy_dir, dwarf_id)
        self.backup_data = {
            f"{r[0]} - {r[1]}": (r[0], r[3])   # label → (id, location)
            for r in rows
        }
        options = list(self.backup_data.keys())
        self.backup_selector.set_options(options)

        if preselect_bd_id:
            for label, (bid, _) in self.backup_data.items():
                if bid == preselect_bd_id:
                    self.backup_selector.set_value(label)
                    self.location_input.set_value(self.current_location)
                    break
        elif options:
            self.backup_selector.set_value(options[0])
            bid, location = self.backup_data[options[0]]
            if (bid == self.current_backupId):
                self.location_input.set_value(self.current_location)
            else:
                self.location_input.set_value(location or "")

    def on_backup_change(self, e):
        label = e.value
        if label in self.backup_data:
            bid, location = self.backup_data[label]
            if bid == self.current_backupId:
                # original db value
                self.location_input.set_value(self.current_location or location or "")
            else: 
                self.location_input.set_value(location or "")
        
    def _get_selected_backup(self):
        """Return (backup_drive_id, backup_location) or (None, None)."""
        label = self.backup_selector.value
        if label and label in self.backup_data:
            return self.backup_data[label]
        return None, None

    # =========================================================================
    # Folder selection
    # =========================================================================

    async def select_folder(self):
        # The system dialog: in Scope Archive's window only (not from a phone)
        if not await desktop_only():
            return
        if hasattr(webview, 'FileDialog'):
            folder_mode = webview.FileDialog.FOLDER
        else:
            folder_mode = webview.FOLDER_DIALOG

        # Start from the BackupDrive root so the user is one click away from
        # CALI_FRAME — fall back to any existing location value, then no hint.
        _, bd_location = self._get_selected_backup()
        start_dir = None
        if bd_location and path_exists(bd_location):
            start_dir = bd_location
        elif self.location_input.value and path_exists(self.location_input.value):
            start_dir = self.location_input.value

        if start_dir:
            folder = await app.native.main_window.create_file_dialog(
                folder_mode, allow_multiple=False, directory=start_dir)
        else:
            folder = await app.native.main_window.create_file_dialog(
                folder_mode, allow_multiple=False)

        if folder:
            self.location_input.value = os.path.normpath(folder[0])

    # =========================================================================
    # Save / Delete
    # =========================================================================

    def save_or_update_library(self):
        location = self.location_input.value.strip()
        if not location:
            ui.notify(t("set_cali_loc"), type="warning")
            return

        backup_drive_id, _ = self._get_selected_backup()
        if not backup_drive_id:
            ui.notify(t("select_backup_drive"), type="warning")
            return

        name = self.library_name.value.strip() or os.path.basename(location)

        lib_id = get_or_create_DarkLibrary(
            self.conn, location, backup_drive_id, name=name
        )
        if lib_id:
            self.library_id = lib_id
            ui.notify(t("dark_lib_saved"), type="positive")
            self.refresh_library_list()
        else:
            ui.notify(t("dark_lib_failed"), type="negative")

    async def confirm_and_delete_library(self):
        if not self.library_id:
            ui.notify(t("no_library_selected"), type="warning")
            return
        await self.WinLog.show(
            t("confirm_delete_dark_library"),
            t("confirm_delete_dark_library_msg"),
            self._do_delete_library,
        )

    def _do_delete_library(self):
        if delete_DarkLibrary(self.conn, self.library_id):
            ui.notify(t("dark_library_deleted"), type="positive")
            self.set_new_library()
            self.refresh_library_list()
        else:
            ui.notify(t("delete_failed"), type="negative")

    # =========================================================================
    # Download (navigate to Transfer page with forced CALI_FRAME destination)
    # =========================================================================

    def navigate_to_download(self):
        location = self.location_input.value.strip()
        if not location or not self.library_id:
            ui.notify(t("save_lib_first"), type="warning")
            return

        backup_drive_id, _ = self._get_selected_backup()
        dwarf_name = self.dwarf_selector.value
        dwarf_id   = self.dwarf_name_to_id.get(dwarf_name)

        # Build Transfer URL: Archive mode, correct Dwarf + BackupDrive.
        # dest_override sets the starting point for the destination picker
        # (the BackupDrive root) — user then navigates into CALI_FRAME themselves.
        import urllib.parse
        _, bd_location = self._get_selected_backup()
        # Destination starts at BackupDrive root — user picks where to copy.
        # The transfer will create CALI_FRAME as a subfolder (non-full-backup mode).
        params = {
            "mode":          "Archive",
            "dest_override":location or bd_location,
        }
        if dwarf_id:
            params["DwarfId"] = dwarf_id
        if backup_drive_id:
            params["BackupId"] = backup_drive_id

        # Add back URL so user can return to DarkLibrary
        back = f"/DarkLibrary?LibraryId={self.library_id}" if self.library_id else "/DarkLibrary"
        params["back_url"] = back

        url = "/Transfer?" + urllib.parse.urlencode(params)
        ui.navigate.to(url)

    # =========================================================================
    # Scan
    # =========================================================================

    def scan_library(self):
        location = self.location_input.value.strip()
        if not location or not self.library_id:
            ui.notify(t("set_cali_first"), type="warning")
            return
        if not path_isdir(location):
            ui.notify(t("folder_not_found", path=location), type="negative")
            return

        ui.run_javascript("document.body.style.cursor='wait'")
        result = scan_dark_library(location)
        try:            # the raw darks in DWARF_DARK, next to CALI_FRAME
            result["legacy"] = scan_legacy_darks(location)
        except OSError as e:
            result["legacy"] = {"dirs": [], "total": 0, "sets": [], "errors": [str(e)]}
        ui.run_javascript("document.body.style.cursor='default'")

        # Update scan date if library is already saved
        if self.library_id:
            backup_drive_id, _ = self._get_selected_backup()
            get_or_create_DarkLibrary(self.conn, location, backup_drive_id)
            self.refresh_library_list()

        self._show_inventory(result)

    # =========================================================================
    # Missing darks
    # =========================================================================

    async def show_missing_darks(self):
        """The sessions of the selected Dwarf against the darks of its libraries."""
        dwarf_name = self.dwarf_selector.value
        dwarf_id = self.dwarf_name_to_id.get(dwarf_name)
        if not dwarf_id:
            ui.notify(t("missing_darks_no_dwarf"), type="warning")
            return
        libraries = get_dark_library_locations(self.conn, dwarf_id)
        if not libraries:
            ui.notify(t("missing_darks_no_library"), type="warning")
            return
        offline = [lib for lib in libraries if network_drive_offline(lib)]
        if offline:     # its darks would be reported as missing
            ui.notify(t("backup_folder_unreachable", path=", ".join(offline)), type="warning", timeout=8000)
            libraries = [lib for lib in libraries if lib not in offline]
            if not libraries:
                return
        rows = get_dwarf_sessions_for_darks(self.conn, dwarf_id)

        self.missing_card.visible = True
        self.missing_container.clear()
        with self.missing_container:
            with ui.row().classes("items-center gap-2"):
                ui.spinner(size="md")
                ui.label(t("missing_darks_running")).classes("text-gray-500")
        try:
            result = await run.io_bound(analyse_missing_darks, rows, libraries)
        except Exception as e:
            self.missing_container.clear()
            with self.missing_container:
                ui.label(f"❌ {e}").classes("text-red-600")
            return
        self._show_missing(result, dwarf_name, len(libraries))

    def _show_missing(self, result: dict, dwarf_name: str, n_libraries: int):
        self.missing_container.clear()
        cam_label = {"cam_0": "📷 Tele (cam_0)", "cam_1": "📷 Wide (cam_1)"}
        with self.missing_container:
            session_key = "session_singular" if result["sessions"] == 1 else "session_plural"
            lib_key = "library_singular" if n_libraries == 1 else "library_plural"

            ui.label(t(
                "missing_darks_summary",
                dwarf=dwarf_name,
                n=result["sessions"],
                lib_sessions=t(session_key),
                ok=result["ok"],
                libs=n_libraries,
                lib_label=t(lib_key),
                partial=result["partial"],
                none=result["none"]
            )).classes("text-sm text-gray-700")

            if result["skipped"]:
                session_key = "session_singular" if result["skipped"] == 1 else "session_plural"
                ui.label(t(
                    "missing_darks_skipped",
                    n=result["skipped"],
                    lib_sessions=t(session_key)
                )).classes("text-xs text-gray-500")

            if not result["groups"]:
                ui.label("✅ " + t("missing_darks_all_ok")).classes("text-green-700 font-semibold mt-2")
                return

            ui.label(t("missing_darks_hint")).classes("mt-2 font-semibold")

            with ui.row().classes("items-center gap-4 text-xs"):
                ui.label("🟥 " + t("missing_darks_legend_none")).classes("text-red-600")
                ui.label("🟧 " + t("missing_darks_legend_temp")).classes("text-orange-600")

            for g in result["groups"]:
                exp = f"{g['exp_s']:g}"
                recipe = f"{cam_label.get(g['cam'], g['cam'])}  exp={exp}s  gain={g['gain']}  bin={g['binning']}"
                if g["min_temp"] is not None and g["max_temp"] is not None:
                    span = (f"{g['min_temp']}°C" if g["min_temp"] == g["max_temp"]
                            else f"{g['min_temp']}–{g['max_temp']}°C")
                    recipe += f"  ~{span}"
                n = len(g["sessions"])
                session_key = "session_singular" if n == 1 else "session_plural"
                # red: no dark of these settings; orange: darks, but not at the
                # sessions' temperature (user-asked Nov 2026)
                if g["status"] == "none":
                    state = t("missing_darks_status_none")
                    color, icon, quasar = "text-red-600", "block", "red-8"
                else:
                    have = ", ".join(f"{tc}°C" for tc in g["available_temps"]) or "?"
                    state = t("missing_darks_status_temp", have=have)
                    color, icon, quasar = "text-orange-600", "device_thermostat", "orange-8"
                with ui.expansion(f"{recipe}  →  {t('missing_darks_n_sessions', n=n, lib_sessions=t(session_key))}",
                                  icon=icon, caption=state).classes("w-full") \
                        .props(f"header-class=text-{quasar} expand-icon-class=text-{quasar}"):
                    for sess in g["sessions"]:
                        temps = ""
                        if sess["min_temp"] is not None and sess["max_temp"] is not None:
                            temps = f"  ({sess['min_temp']}–{sess['max_temp']}°C)"
                        ui.label(f"• {sess['date'][:10]}  {sess['target'] or '?'}{temps}"
                                 ).classes(f"text-sm ml-4 {color}")

    def _show_legacy_inventory(self, legacy: dict):
        """The DWARF_DARK raw sets without a CALI_FRAME master (all of them on
        a firmware making none, an older session at the same temperature, a
        master deleted, undated folders):
        used for a session like a master."""
        ui.separator().classes("mt-3")
        if legacy["sets"]:
            ui.label(t("legacy_darks_title", n=sum(s["count"] for s in legacy["sets"]))).classes("font-semibold text-green-700")
            ui.label(t("legacy_darks_hint")).classes("text-xs text-gray-500")
        for cam_name in ("cam_0", "cam_1"):
            sets = [s for s in legacy["sets"] if s["cam"] == cam_name]
            if not sets:
                continue
            ui.label("📷 Tele (cam_0)" if cam_name == "cam_0" else "📷 Wide (cam_1)").classes("font-semibold mt-2")
            for s in sorted(sets, key=lambda s: (s["exp_s"], s["gain"], s["binning"], s["date"] or "")):
                temp = f"{s['temp_c']}°C" if s["temp_c"] is not None else "?°C"
                date = s["date"][:10] if s["date"] else t("legacy_darks_undated")
                ui.label(
                    f"  exp={s['exp_s']:g}s  gain={s['gain']}  bin={s['binning']}  →  "
                    f"{s['count']} raw  {temp}  ({date}, firmware {s.get('firmware') or '?'})"
                ).classes("text-sm text-gray-700 ml-4")
        if legacy["errors"]:
            ui.label(t("legacy_darks_unknown", n=len(legacy["errors"]))).classes("text-xs text-orange-600 mt-1")

    def _show_inventory(self, result: dict):
        self.inventory_card.visible = True
        self.inventory_container.clear()

        total = result["total"]
        errors = result["errors"]
        by_cam = result["by_cam"]

        legacy = result.get("legacy") or {"total": 0, "sets": [], "errors": []}
        # each master with the raw frames it was built from (DWARF_DARK)
        masters = [{**e, "cam": cam} for cam, entries in by_cam.items() for e in entries]
        unpaired = pair_masters(masters, legacy["sets"])
        raw_of = {m["file"]: m["raw"] for m in masters if "raw" in m}
        with self.inventory_container:
            if total == 0 and legacy["total"] == 0:
                ui.label(t("no_dark_files")).classes(
                    "text-orange-600")
                ui.label(
                    f"{t('expected_format')}: dark_exp_15.0_gain_80_bin_1_14C.fits"
                ).classes("text-xs text-gray-500 mt-1")
            elif total:
                ui.label(t("total_dark_files", total=total)).classes("text-green-700 font-semibold")

            for cam_name, entries in by_cam.items():
                cam_label = "📷 Tele (cam_0)" if cam_name == "cam_0" else "📷 Wide (cam_1)"
                ui.label(cam_label).classes("font-semibold mt-3")
                ui.separator()

                # Group by exp/gain/binning for a clean summary
                groups: dict = {}
                for e in entries:
                    key = (e["exp_s"], e["gain"], e["binning"])
                    groups.setdefault(key, []).append((e["temp_c"], raw_of.get(e["file"])))

                for (exp, gain, binning), temps in sorted(groups.items(), key=lambda g: g[0]):
                    temps_str = ", ".join(
                        f"{tc}°C" + (t("darks_master_raws", n=raw["count"], date=(raw["date"] or "?")[:10], fw=raw.get("firmware") or "?") if raw else "")
                        for tc, raw in sorted(temps, key=lambda p: p[0]))
                    ui.label(
                        f"  exp={exp}s  gain={gain}  bin={binning}  "
                        f"→  {len(temps)} {t("darks_files_temp")} {temps_str}"
                    ).classes("text-sm text-gray-700 ml-4")

            if unpaired or legacy["errors"]:
                self._show_legacy_inventory({**legacy, "sets": unpaired})

            if errors:
                ui.separator()
                ui.label(f"⚠️ {len(errors)} file(s) with unrecognised names:").classes(
                    "text-orange-600 mt-2")
                for err in errors[:10]:
                    ui.label(f"  • {os.path.basename(err)}").classes(
                        "text-xs text-gray-500 ml-4")
                if len(errors) > 10:
                    ui.label(f"  … and {len(errors)-10} more").classes(
                        "text-xs text-gray-400 ml-4")