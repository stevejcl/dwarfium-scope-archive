from components.i18n import t
import os
from urllib.parse import urlencode
import mimetypes
from astropy.io import fits
from datetime import datetime
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
import subprocess
import json
import shutil
import re
import sys
import asyncio
import time
import urllib.parse
from glob import glob
from nicegui import app, run, ui, background_tasks
from api.drive_access import path_exists, path_isdir
from api.dwarf_backup_db import DB_NAME, close_db, connect_db
from components.session_notes import session_notes_widget
from api import sky_map_hidden
from api.dark_library_legacy import folder_firmware
from api.dwarf_backup_db_api import get_backup_entry_id_by_dwarf_data, get_Objects_by_sky_position, count_sessions_by_sky_position
from components.sky_search_dialog import open_sky_search_dialog
from api.dwarf_backup_db_api import (
    get_dwarf_Names, get_dwarf_detail, get_Objects_dwarf, get_countObjects_dwarf, get_ObjectSelect_dwarf,
    get_backupDrive_Names, get_backupDrive_dwarfId, get_backupDrive_dwarfNames, get_astro_object_description,
    get_Objects_backup, get_countObjects_backup, get_ObjectSelect_backup, delete_backup_entry_and_dwarf_data,
    get_Objects_duplicate_backup, get_countObjects_duplicate_backup, get_ObjectSelect_duplicate_backup,
    get_session_present_in_Dwarf, get_session_present_in_backupDrive, get_sessions_backup, toggle_favorite,
    has_related_manual_sessions, get_ManualSession_by_backup_entry_id, insert_session_quality_dwarf_folder_data,
    find_matching_darks, generate_siril_session_json, get_backupDrive_id_from_backupEntry, 
    get_dwarf_session_error_by_dir, get_sky_filter_entry_ids, get_folder_size_bytes, insert_session_quality_folder_data,
    get_astro_object_coords
)
from api.dwarf_backup_fct import (
    get_Backup_fullpath, get_extension, check_files, get_file_path, generate_fits_preview, show_date_session, show_short_date_session,
    get_directory_size, count_fits_files, count_failed_fits_files, count_tiff_files, count_failed_tiff_files, get_png_name_from_zip, get_fits_name_from_zip,
    get_fits_raw_size,
    hours_to_hms, deg_to_dms, is_path_local_dwarf_dir, get_total_exposure, get_total_mosaic_exposure, format_seconds_hms, 
    preprocess_dso_catalog_json, is_Restacked, get_name_object, parse_exposure, cleanup_fits_files, restore_fits_files, win_long_path
)
from api.dwarf_backup_fct_mosaic import (load_image, generate_panorama, create_thumbnail_mosaic, get_mosaic_panels, get_mosaic_zip, rebuild_mosaic_zip, load_mosaic_info)
from api.dwarf_backup_fct_mosaic_fits import (stitch_fits_from_transforms)

from api.image_preview import set_base_folder, build_preview_url
from components.win_log import WinLog
from components.menu import menu
from components.astro_object_associate import DwarfData, show_unknown_target_dialog
from components.db_page_mixin import DbPageMixin
from components.action_icon import ActionIcon
from components.session_nav import SessionNav
from components.folder_picker import choose_folder
from components import frame_review
from components import wcs_mosaic
from components import foreground_repair
from api import foreground_fix
from api import photometry_results
from components.tonight_plan import PlanTarget, TonightPlan

from api.dwarf_backup_fct import CATALOG_FILE, SKY_CATALOG_FILE, UNKNOWN, MOSAIC_UNKNOWN, MANUAL, TAKEN, RESTACK
from api.dwarf_backup_fct import _err_path
from components.stitch_params_editor import StitchParamsEditor, get_stitch_params
from components.folder_picker import desktop_only, open_folder_on_pc
from tools.quality_scan import score_entry_ids, scan_folder_sizes, scan_dwarf_session_sizes

ALL_BACKUPS = "(All Backups)"  # internal key — translated in UI
ALL_DWARFS = "(All Dwarfs)"
ALL_SESSIONS = "[ALL SESSIONS]"

# Lists condensed beyond this many entries: the objects list, and the
# sessions lists (the dropdown and the one under it)
DENSE_LIST_MIN = 10
DENSE_LIST_SESSION_MIN = 14
# "Prepare for Siril": sessions shown at a time in its list
SIRIL_PICKER_PAGE = 30
# The sessions' gallery and the mouse wheel: a session per notch (100 px in
# Chrome / Edge), its image once it stopped that long, thumbnails loaded ahead
GALLERY_WHEEL_STEP_PX = 100
GALLERY_WHEEL_SETTLE_S = 0.4
GALLERY_PRELOAD = 3

def _session_eq_mode(session_dir):
    """The "eq" field of the session's shotsInfo.json (True: captured in EQ
    mode), None when the file or the field is missing - older firmwares
    didn't write it (user-requested Oct 2026)."""
    if not session_dir:
        return None
    try:
        with open(os.path.join(session_dir, "shotsInfo.json"), encoding="utf-8") as f:
            value = json.load(f).get("eq")
    except (OSError, ValueError, AttributeError):
        return None
    return value if isinstance(value, bool) else None


@dataclass
class BackupEntryData:
    backup_drive_id: int
    dwarf_id: int
    dwarf_data_id: int

def safe_print(text):
    try:
        print(text)
    except UnicodeEncodeError:
        print(text.encode(sys.stdout.encoding, errors='replace').decode())

@ui.page('/Explore/')
async def dwarf_explore(BackupDriveId:int = None, DwarfId:int = None, mode:str = 'backup', back_url:str = None, SessionId: int = None, only_on_dwarf: int = 0, only_already_backed: int = 0):

    menu(t("page_explore"))
    await ui.context.client.connected()

    print(f" BackupDriveId: {BackupDriveId}")
    print(f" DwarfId: {DwarfId}")
    print(f" mode: {mode}")

    # Launch the GUI with the parameters
    app_instance =  ExploreApp(DB_NAME, BackupDriveId=BackupDriveId, DwarfId=DwarfId, mode=mode, BackUrl=back_url, SessionId=SessionId, OnlyOnDwarf=bool(only_on_dwarf), OnlyAlreadyBacked=bool(only_already_backed))

    ui.context.explore_app = app_instance

    # Cancel any running timers when the client disconnects
    async def on_disconnect():
        if app_instance.slideshow_timer:
            app_instance.slideshow_timer.cancel()
            app_instance.slideshow_timer = None
        if app_instance.slideshow_timer_anim:
            app_instance.slideshow_timer_anim.active = False

    ui.context.client.on_disconnect(on_disconnect)


def _quality_stars(score) -> str:
    """Return star rating + score string."""
    if score is None:
        return ""
    score = float(score)
    if score >= 80:   stars = "⭐⭐⭐⭐⭐"
    elif score >= 65: stars = "⭐⭐⭐⭐"
    elif score >= 50: stars = "⭐⭐⭐"
    elif score >= 35: stars = "⭐⭐"
    else:             stars = "⭐"
    return f"{stars} {score:.0f}"


def _quality_dot(score) -> str:
    """Return a colored dot for compact list display."""
    if score is None: return "☆"
    score = float(score)
    if score >= 65: return "🟢"
    if score >= 40: return "🟡"
    return "🔴"


class ExploreApp(DbPageMixin):
    def __init__(self, database, BackupDriveId=None, DwarfId=None, mode='backup', BackUrl=None, SessionId=None, OnlyOnDwarf=False, OnlyAlreadyBacked=False):
        self.database = database
        self.BackupDriveId = BackupDriveId
        self.BackupDriveId_Init = BackupDriveId
        # Sky position filter state
        self.sky_filter_ra:   float | None = None
        self.sky_filter_dec:  float | None = None
        self.sky_filter_label: str  = ""
        self.sky_filter_radius: float = 3.0
        self.sky_filter_entry_ids: list | None = None
        self.quality_filter: int | None = None  # None=all, 65=green, 40=yellow
        self.fits_filter: str | None = None  # Dwarf mode: None=all, "with" / "without" raw FITS on the Dwarf
        self._current_files: list = []
        self.sky_badge = None  # ui element, set later
        self.DwarfId = DwarfId
        self.mode = mode
        self.OnlyOnDwarf = OnlyOnDwarf
        self.OnlyAlreadyBacked = OnlyAlreadyBacked
        import urllib.parse as _up
        self.BackUrl = _up.unquote(BackUrl) if BackUrl else BackUrl
        self.SessionId = SessionId
        self.AutoSelection_done = False
        self.only_on_dwarf = False
        self.only_on_backup = False
        self.dwarf_options = []
        self.backup_options = []
        self.all_files_rows = []
        self.objects = []
        self._initializing = True  # Prevent on_change load_objects during init
        self.base_folder = None
        self.selected_object = None
        self.selected_object_id = None
        self.selected_object_description = None
        self.selected_object_is_group = False
        self.preview_image_type = "jpg"
        self.astro_files = {}
        self.slideshow_image_data = []
        self.slideshow_timer_anim = None
        self.slideshow_timer = None
        self.slideshow_image_full = False
        # Persistent gallery dialog refs
        self.gallery_dialog      = None
        self.gallery_img         = None
        self.gallery_info        = None
        self.gallery_detail      = None
        self.gallery_spinner     = None
        self._gallery_btn_prev   = None
        self._gallery_btn_next   = None
        self._gallery_btn_select = None
        self.show_gallery_icon = {}
        self.open_folder_icon = {}
        self.preview_icons = {}
        self.fullscreen_icon = {}
        self.backup_session_icon = {}
        self.linked_manual_session_icon = None  # button to jump to linked ManualSession
        self.delete_session_icon = {}
        self.score_session_icon = None
        self.siril_json_icon = {}
        self.action_fits_files_icon = {}
        self.cleanup_fits_files_action  = True
        # Restore FITS shown for the Dwarf's local copy (Dwarf_Local): the FITS
        # must go onto the Dwarf itself, through USB - its FTP is read-only
        self.restore_needs_usb = False
        self.nb_fits_files = None
        self.nb_failed_fits_files = None
        self.nb_tiff_files = None
        self.nb_failed_tiff_files = None
        self.cancel_restore = False
        self.result_on_dwarf = None
        self.result_on_backupDrive = None
        self.selected_sessions_multi = set()  # labels selected for multi-transfer
        self._session_labels = []  # label presentation list for current object's sessions (Siril picker)
        self.transfer_multi_btn = None  # button shown when multi-selection active
        self.megastack_btn = None  # megastack on the Dwarf: picks among the object's sessions (Dwarf mode)
        self.image_dialog = {}
        self.selected_path = ""
        self.selected_DeleteEntryInfo = None
        self.current_session_row = None
        self.session_offline = False   # the selected session's network drive doesn't answer
        self.current_backup_location = None
        self.classified_label = None
        self.expanded_nodes = set()
        self.dso_catalog = False
        self.label_to_index = {}
        self.WinLog = WinLog()
        self.mobile_panel = 0  # 0=left, 1=right — used for mobile navigation
        self.mobile_left_col = None
        self.mobile_right_col = None
        self.build_ui()

    def build_ui(self):
        # Capture client context here — in UI thread, before any background tasks
        try:
            self._ui_client = ui.context.client
        except Exception:
            self._ui_client = None
        self.conn = connect_db(self.database)
        self.register_conn_close()
        # Load the preprocessed catalog once at app start
        preprocess_dso_catalog_json(CATALOG_FILE, SKY_CATALOG_FILE)

        if os.path.exists(SKY_CATALOG_FILE): 
            with open(SKY_CATALOG_FILE  , "r", encoding="utf-8") as f:
                self.dso_catalog = json.load(f)
        # parameter for stitch params
        self.stitch_params = get_stitch_params(self.conn)

        # Mobile nav bar - hidden initially, shown when on right panel
        with ui.row().classes('w-full items-center gap-2 mobile-nav-bar') as self.mobile_nav:
            self.mobile_back_btn = ui.button(t("back"), on_click=self._mobile_go_left) \
                .classes('text-sm')

        # Force initial mobile layout
        ui.run_javascript('''
            // Not once a session was opened (user-reported Oct 2026: a session
            // auto-selected from a link went back to the list in portrait -
            // the delayed calls below came after it)
            window.exploreOnSession = false;
            function initMobileLayout() {
                if (window.innerWidth <= 768 && !window.exploreOnSession) {
                    document.querySelectorAll(".mobile-right-col").forEach(e => e.style.display="none");
                    document.querySelectorAll(".mobile-left-col").forEach(e => e.style.display="flex");
                    document.querySelectorAll(".mobile-nav-bar").forEach(e => e.style.display="none");
                }
            }
            if (document.readyState === "complete") {
                initMobileLayout();
            } else {
                window.addEventListener("load", initMobileLayout);
            }
            setTimeout(initMobileLayout, 300);
            setTimeout(initMobileLayout, 1000);
        ''')

        with ui.row().classes('w-full items-start'):
            # minmax(0, ...): a grid column otherwise grows to its content's width - a long
            # session label pushed the right column (and its buttons) past the window
            with ui.grid(columns='minmax(300px, 1fr) minmax(0, 2fr)').classes('w-full items-start mobile-explore-grid').style('height: calc(100vh - 100px)'):
                with ui.column().classes('w-full min-w-[300px] h-full flex flex-col min-h-0 mobile-left-col') as self.mobile_left_col:
                    if self.mode == "backup":
                        with ui.grid(columns=12).classes('w-full items-end gap-2'):
                            # back button
                            if self.BackUrl:
                                print(f"[explore] BackUrl={self.BackUrl!r} BackupDriveId={self.BackupDriveId} BackupDriveId_Init={self.BackupDriveId_Init}")
                                ui.button(
                                    t("back_btn"),
                                    icon='arrow_back',
                                    on_click=lambda: ui.navigate.to(
                                        f"{self.BackUrl}{self.BackupDriveId if self.BackupDriveId else self.BackupDriveId_Init}"
                                    )
                                ).classes(
                                    '''
                                    col-span-12 sm:col-span-2 md:col-span-2
                                    w-full sm:w-auto
                                    '''
                                )

                            # backup drive
                            with ui.column().classes(
                                'col-span-12 sm:col-span-5 md:col-span-5'
                            ) as self.backup_filter_col:

                                ui.label(t("backup_drive"))

                                self.backup_filter = ui.select(
                                    options=[],
                                    on_change=self.on_backup_filter_change
                                ).props('outlined').classes('w-full')

                            # dwarf device
                            with ui.column().classes(
                                'col-span-12 sm:col-span-5 md:col-span-5'
                            ) as self.dwarf_filter_col:

                                ui.label(t("dwarf_device"))

                                self.dwarf_filter = ui.select(
                                    options=[],
                                    on_change=self.load_objects
                                ).props('outlined').classes('w-full')

                        with ui.card().tight().classes('pr-3').bind_visibility_from(self.dwarf_filter, "value", lambda value: value != t("all_dwarfs")):
                            self.only_on_dwarf = ui.checkbox(t("only_backed_up"),on_change = self.on_change_only_on_dwarf)
                            self.only_on_backup = ui.checkbox(t("only_backed_not_dwarf"),on_change = self.on_change_only_on_backup)
                            self.only_duplicates_backup = ui.checkbox(t("only_duplicates"),on_change = self.load_objects)
                    else:
                        if self.BackUrl:
                            print(f"[explore dwarf] BackUrl={self.BackUrl!r} DwarfId={self.DwarfId}")
                            ui.button(t("back_btn"), icon='arrow_back',
                                      on_click=lambda: ui.navigate.to(f"{self.BackUrl}{self.get_selected_dwarf_id() if self.get_selected_dwarf_id() else self.DwarfId}")) \
                                .props('size=sm').classes('mb-1')

                        with ui.row().classes('w-full') as self.dwarf_filter_col:
                            ui.label(t("dwarf_device"))
                            self.dwarf_filter = ui.select(options=[], on_change=self.load_objects).props('outlined')

                        with ui.row().classes('w-full'):
                            with ui.card().tight().bind_visibility_from(self.dwarf_filter, "value", lambda value: value != t("all_dwarfs")):
                                ui.label("")
                                self.only_on_dwarf = ui.checkbox(t("only_not_backed"), value=self.OnlyOnDwarf, on_change = self.on_change_only_on_dwarf)
                                ui.label("")
                                self.only_on_backup = ui.checkbox(t("only_already_backed"), value=self.OnlyAlreadyBacked, on_change = self.on_change_only_on_backup)
                                # Raw FITS still on the Dwarf - the Storage Report's measure
                                # (one query): a megastack needs them
                                with ui.row().classes("items-center gap-1 px-2 pb-1"):
                                    ui.label(t("fits_filter_label")).classes("text-xs text-gray-500")
                                    ui.toggle(
                                        {"all": t("fits_filter_all"), "with": t("fits_filter_with"), "without": t("fits_filter_without")},
                                        value="all",
                                        on_change=self._on_fits_filter_change,
                                    ).props("dense no-caps size=sm").tooltip(t("fits_filter_tooltip"))

                    self.count_label = ui.label(t("total_sessions_zero"))
                    with ui.card().tight().classes('w-full flex-1 flex overflow-hidden'):
                        with ui.row().classes('items-center m-4 gap-2'):
                            self.object_filter = (
                                ui.input(placeholder=t('filter_objects'), on_change=lambda e: self.load_objects_ui() if e.value else self.load_objects())
                                .classes('flex-1')
                                .props('clearable')
                            )
                            self.refresh_btn = (
                                ui.button(icon='refresh', on_click=self.load_objects)
                                .props('flat round dense')
                                .bind_visibility_from(self.object_filter, 'value', lambda v: bool(v))
                            )
                            ui.button(
                                "🔭",
                                on_click=lambda: open_sky_search_dialog(self._on_sky_result, conn=self.conn),
                            ).props('flat round dense').tooltip(t("sky_search_title"))
                            self.loading_spinner = ui.spinner(size="lg")

                        # Sky filter badge (hidden by default)
                        with ui.row().classes("w-full items-center gap-1 px-2 pb-1") as self.sky_badge_row:
                            self.sky_badge = ui.badge("", color="blue").classes("hidden")
                            self.sky_clear_btn = ui.button(
                                "✖", on_click=self._clear_sky_filter
                            ).props("flat dense round size=xs").classes("hidden")

                        # Quality filter — hidden in dwarf mode (no BackupEntry = no score)
                        with ui.row().classes("w-full items-center gap-1 px-2 pb-1") as _quality_filter_row:
                            ui.label(t("quality_filter_label")).classes("text-xs text-gray-400")
                            self.quality_filter_select = ui.toggle(
                                {0: "🌐", 65: "🟢", 40: "🟡"},
                                value=0,
                                on_change=self._on_quality_filter_change,
                            ).props("dense").tooltip(t("quality_filter_tooltip"))
                        _quality_filter_row.visible = (self.mode != "dwarf")

                        self.object_list = ui.list().classes('w-full flex-1 overflow-y-scroll min-h-0 object-list-scroll').style(
    'scrollbar-width: thin; scrollbar-gutter: stable;'
)
                        ui.button(icon='keyboard_arrow_up',
                            on_click=lambda: ui.run_javascript(
                                'document.querySelector(".object-list-scroll").scrollTo({top: 0, behavior: "smooth"})'
                            )
                        ).props('round dense flat color=primary') \
                         .classes('sticky bottom-2 left-full z-10 opacity-60 hover:opacity-100') \
                         .tooltip(t('top'))

                with ui.column().classes('w-full min-w-0 mobile-right-col') as self.mobile_right_col:
                    # Create the dialog that simulates fullscreen
                    with ui.dialog().props('maximized') as self.image_dialog, ui.card().classes("w-full h-full no-padding"):
                        self.fullscreen_image = ui.image().classes('w-full h-auto object-contain')
                        ui.button('✕', on_click=self.image_dialog.close) \
                            .props('round flat') \
                            .classes('absolute top-2 right-2 z-10 bg-black text-white opacity-70')

                    with ui.row().classes('w-full min-w-0'):
                        with ui.column().classes('w-full min-w-0'):
                            with ui.row().classes('items-center gap-2'):
                                ui.label(t("session_list"))
                                self.fav_filter_btn = (
                                    ui.button(icon='star', on_click=self._toggle_fav_filter)
                                    .props('flat round dense')
                                    .tooltip(t("filter_favorites_only"))
                                )
                                self.fav_filter_active = False
                                self._update_fav_filter_icon()
                                self.session_nav = SessionNav()
                            self.file_list = ui.select(options=[], on_change=self.on_file_selected).props('outlined').classes('w-full max-w-full').style('overflow-x: auto;')
                            self.file_list.style('overflow: hidden; text-overflow: ellipsis;')
                            self._dense_when_many(self.file_list)
                            self.session_nav.attach(self.file_list)

                        # Large icons, text in a tooltip (components/action_icon.py), grouped:
                        # view · process · plan · archive · delete (apart, red)
                        with ui.row().classes('w-full items-center gap-2 flex-wrap') as self.icon_row:
                            self.show_gallery_icon = ActionIcon(t("show_gallery"), "collections", lambda: self.show_gallery())
                            self.show_gallery_icon.visible = False
                            self.open_folder_icon = ActionIcon(t("open_folder_icon"), "folder_open", lambda: self.open_folder())
                            self.fullscreen_icon = ActionIcon(t("show_fullscreen_img"), "fullscreen", self.show_fullscreen_image)
                            self.siril_json_icon = ActionIcon(t("prepare_siril"), "layers", self.prepare_siril_json)
                            self.siril_json_icon.visible = False
                            # The session's photometry, Siril in the background (api/photometry_auto.py)
                            self.photometry_auto_icon = ActionIcon(t("photometry_auto"), "insights",
                                                                   self._auto_photometry_dialog)
                            self.photometry_auto_icon.visible = False
                            self.score_session_icon = ActionIcon(t("score_session_btn"), "grade", lambda: self._score_current_object())
                            self.score_session_icon.visible = False
                            self.action_fits_files_icon = ActionIcon("", "cleaning_services", lambda: self.action_cleanup_restore_fits())
                            self.action_fits_files_icon.visible = False
                            # Plan the selected object tonight on a Dwarf (Astro Dwarf Session),
                            # alone or in tonight's plan (components/tonight_plan.py)
                            self.plan_tonight_icon = ActionIcon(t("explore_plan_tonight"), "event", self._plan_tonight)
                            self.plan_tonight_icon.visible = False
                            self.backup_session_icon = ActionIcon(t("backup_session"), "backup", lambda: self._navigate_backup())
                            self.backup_session_icon.visible = False
                            self.transfer_multi_btn = ActionIcon(t("backup_selected"), "drive_file_move", lambda: ui.navigate.to(self.get_multi_transfer_url()))
                            self.transfer_multi_btn.visible = False
                            # Megastack on the Dwarf (components/dwarf_megastack.py): its picker, Dwarf mode
                            self.megastack_btn = ActionIcon(t("megastack_title_short"), "auto_awesome_motion", self._megastack)
                            self.megastack_btn.visible = False
                            # The session's frames (its Thumbnail JPGs): bad ones deleted, FITS and
                            # JPG, the rejected failed_ ones too (components/frame_review.py)
                            self.frame_review_icon = ActionIcon(t("frames_title"), "burst_mode", self._frame_review)
                            self.frame_review_icon.visible = False
                            # A mosaic tile's session ("... R1C2"): the Mosaic page's Milky Way
                            # tab on its mosaic (components/wcs_mosaic.py), backup drives
                            self.wcs_mosaic_icon = ActionIcon(t("wcs_mosaic_btn"), "auto_awesome_mosaic", self._wcs_mosaic)
                            self.wcs_mosaic_icon.visible = False
                            # A wide session shot before its Dwarf froze the foreground: the
                            # trees fixed from its raw subs (components/foreground_repair.py)
                            self.fg_fix_icon = ActionIcon(t("fg_fix_btn"), "park", self._fix_foreground)
                            self.fg_fix_icon.visible = False
                            # Link to the ManualSession that was imported alongside this BackupEntry
                            self.linked_manual_session_icon = ActionIcon(t("view_linked_manual"), "link", self.navigate_to_linked_manual_session)
                            self.linked_manual_session_icon.visible = False
                            self.delete_session_icon = ActionIcon(t("delete_session"), "delete", lambda: self.delete_directory(), danger=True).classes('ml-4')
                            self.delete_session_icon.visible = False
                            self.update_preview_icons()  # populate icons

                            #self.preview_icons['jpg'] = ui.image('image/image-jpg.png').classes('w-16 h-16 cursor-pointer hover:opacity-80').tooltip('JPG File')
                            #self.preview_icons['png'] = ui.image('image/image-png.png').classes('w-16 h-16 cursor-pointer hover:opacity-80').tooltip('PNG File')
                            #self.preview_icons['fits'] = ui.image('image/image-fits.png').classes('w-16 h-16 cursor-pointer hover:opacity-80').tooltip('FITS File')

                            #Optional: Add click behavior
                            #self.preview_icons['jpg'].on('click', lambda e: ui.notify(t("jpg_icon_clicked")))
                            #self.preview_icons['png'].on('click', lambda e: ui.notify(t("png_icon_clicked")))
                            #self.preview_icons['fits'].on('click', lambda e: ui.notify(t("fits_icon_clicked")))

                    # Infos / Image as two tabs sliding into each other (swipe on a
                    # touch screen) instead of the image under a long info list
                    # (user-requested Oct 2026)
                    with ui.tabs().props('dense align=left inline-label active-color=primary indicator-color=primary') \
                            .classes('w-full explore-view-tabs') as self.view_tabs:
                        tab_infos = ui.tab('infos', label=t('explore_tab_infos'), icon='info')
                        tab_image = ui.tab('image', label=t('explore_tab_image'), icon='image')
                        # the session's foreground fixed (components/foreground_repair.py), once it is
                        self.tab_fixed = ui.tab('fixed', label=t('explore_tab_fixed'), icon='park')
                        self.tab_fixed.set_visibility(False)
                        # its photometry (the Siril script's 📈 Photometry, api/photometry_results.py), once done
                        self.tab_photometry = ui.tab('photometry', label=t('explore_tab_photometry'), icon='show_chart')
                        self.tab_photometry.set_visibility(False)
                        # Read again on each click: a run of the Siril script after
                        # the session was selected showed the previous plots (user-
                        # reported Oct 2026)
                        self.tab_photometry.on('click', lambda _e=None: self._show_photometry_tab())
                    with ui.tab_panels(self.view_tabs, value=tab_infos) \
                            .props('animated swipeable transition-prev=slide-right transition-next=slide-left') \
                            .classes('w-full bg-transparent'):
                        with ui.tab_panel(tab_infos).classes('p-0'):
                            with ui.row().classes('w-full').style('scrollbar-width: thin; scrollbar-gutter: stable;'):
                                with ui.card().tight().classes('w-full'):
                                    # List on the side
                                    self.details_files = ui.list().classes('w-full overflow-y-auto session-details')
                                    self.details_preview = ui.list().classes('w-full overflow-y-auto')
                        with ui.tab_panel(tab_image).classes('p-0'):
                            # The wheel over it changes session; its height kept while an image loads
                            with ui.element('div').classes('w-full').style('min-height: 50vh') as image_area:
                                self.preview_image = ui.image().classes('w-full h-auto mb-4').props('fit=contain').on('click', self.show_fullscreen_image)
                                # Why there is no image: no session chosen, or its image can't be read
                                self.no_image_label = ui.label(t('explore_no_image')).classes('text-gray-500 p-4') \
                                    .bind_visibility_from(self.preview_image, 'visible', backward=lambda v: not v)
                            self.session_nav.wheel_on(image_area)
                        with ui.tab_panel(self.tab_fixed).classes('p-0'):
                            # A click on the image opens it in the system's viewer
                            self.fixed_image = ui.image().classes('w-full h-auto mb-2 cursor-pointer') \
                                .props('fit=contain').tooltip(t('fg_fix_open_image'))
                            self.fixed_image.on('click', lambda: self._open_fixed_preview())
                            with ui.row().classes('w-full items-center gap-2 px-2'):
                                self.fixed_label = ui.label('').classes('text-xs text-gray-500')
                                ui.button(t('fg_fix_open_image'), icon='image',
                                          on_click=lambda: self._open_fixed_preview()).props('flat dense no-caps')
                                ui.button(t('wcs_mosaic_open_folder'), icon='folder_open',
                                          on_click=lambda: wcs_mosaic.show_in_folder(self.fixed_label.text)) \
                                    .props('flat dense no-caps')
                        with ui.tab_panel(self.tab_photometry).classes('p-0'):
                            # Filled by _show_photometry_tab(): one block per star measured
                            self.photometry_box = ui.column().classes('w-full gap-2')

        self.fullscreen_image.visible = False
        self.preview_image.visible = False
        self.loading_spinner.set_visibility(False)

        self._initializing = False  # Allow load_objects now

        if self.mode == "backup":
            self.populate_backup_filter()
        else:
            self.populate_dwarf_filter()

        self.selected_path = ""

        # Persistent gallery dialog created once in the main page context
        self._build_persistent_dialog()

        # Tonight's plan list, floating at the bottom when not empty
        self.tonight_plan = TonightPlan()
        self.tonight_plan.panel()

    async def show_fullscreen_image(self):
        if self.fullscreen_image.visible: 
            self.image_dialog.open()
            width = await ui.run_javascript('window.innerWidth')

            if width >= 768:  # pas mobile
                ui.notify(t("press_esc"), position="top", type="info")

    def populate_backup_filter(self):
        print(f"backup_filter: {self.BackupDriveId}")
        self.backup_options = get_backupDrive_Names(self.conn)

        # Only add ALL_BACKUPS when there are multiple backup drives
        if len(self.backup_options) > 1:
            names = [t("all_backups")] + [name for _, name in self.backup_options]
        else:
            names = [name for _, name in self.backup_options]
        initial_value = names[0] if names else None
        if self.BackupDriveId:
            match = next((name for did, name in self.backup_options if did == self.BackupDriveId), None)
            if match:
                initial_value = match
        self.backup_filter.set_options(names, value=initial_value)

    async def on_backup_filter_change(self):
        current_dwarf_id = self.get_selected_dwarf_id()
        print(f"on_backup_filter_change: {self.BackupDriveId}-{current_dwarf_id}")
        current_backup_id = self.BackupDriveId
        selected_name = self.backup_filter.value
        if selected_name == t('all_backups'):
            self.BackupDriveId = None
        else:
            for bid, name in self.backup_options:
                if name == selected_name:
                    self.BackupDriveId = bid
                    break
        self.populate_dwarf_filter()

        # reload objects if neccessary : new BackupDriveId and same dwarf_id
        if current_backup_id != self.BackupDriveId and current_dwarf_id == self.get_selected_dwarf_id():
            await self.load_objects()

    def populate_dwarf_filter(self):
        current_dwarf_id = self.get_selected_dwarf_id()
        print(f"dwarf_filter: {self.BackupDriveId}-{current_dwarf_id}")
        if self.BackupDriveId:
            self.dwarf_options = get_backupDrive_dwarfNames(self.conn, self.BackupDriveId)
            names = [name for _, name in self.dwarf_options]
        else:
            self.dwarf_options = get_dwarf_Names(self.conn)
            names = [name for _, name in self.dwarf_options]

        print(names)

        # Only add ALL_DWARFS when there are multiple dwarfs
        if not self.BackupDriveId and len(self.dwarf_options) > 1:
            names = [t("all_dwarfs")] + names
        initial_value = names[0] if names else None
        matching_value = current_dwarf_id or self.DwarfId
        if matching_value:
            match = next((name for did, name in self.dwarf_options if did == matching_value), None)
            if match:
                initial_value = match
        self.dwarf_filter.set_options(names, value=initial_value)

    def get_selected_dwarf_id(self):
        value = self.dwarf_filter.value
        if self.BackupDriveId is None:
            if value == t('all_dwarfs'):
                return None
            return next((id_ for id_, name in self.dwarf_options if name == value), None)
        else:
            return next((id_ for id_, name in self.dwarf_options if name == value), None)

    async def on_change_only_on_dwarf(self):
        if self.only_on_dwarf.value and self.only_on_backup.value:
            self.only_on_backup.value = False
        await self.load_objects()

    async def on_change_only_on_backup(self):
        if self.only_on_dwarf.value and self.only_on_backup.value:
            self.only_on_dwarf.value = False
        await self.load_objects()
      
    def _score_current_object(self):
        """Score sessions of the current object — delegates to quality_scan.score_entry_ids()."""

        if self.current_session_row:
            entry_ids = [self.current_session_row[22]] if self.current_session_row[22] is not None else []
        else:
            print(f"_current_files: {len(self._current_files)}")
            entry_ids = [row[22] for row in self._current_files if row[22] is not None]
        if not entry_ids:
            ui.notify(t("score_no_sessions"), type="warning")
            return

        ui.notify(t("score_running", count=len(entry_ids)), type="info")
        print(entry_ids)
        client = ui.context.client
        async def _run():
            n = await run.io_bound(score_entry_ids, self.database, entry_ids)
            with client:
                self.ensure_conn()
                ui.notify(t("score_done", count=n), type="positive")
                self._reload_current_object()

        background_tasks.create(_run())

    def _reload_current_object(self):
        """The current object's sessions shown again (its scores changed),
        the same session selected."""
        print(f"selected_object: {self.selected_object}")
        if self.selected_object is not None:
            current_sid = (self.current_session_row[22]
                           if self.current_session_row is not None else None)
            
            if self.selected_object_id is None and self.selected_object == ALL_SESSIONS:
                self.loading_spinner.set_visibility(True)
                self._handle_object_click(None, ALL_SESSIONS, ALL_SESSIONS, None, True, current_sid)
                return
                
            # Match by oid first (reliable), fallback to normalised name
            match = next(
                ((oid, dso_id, ig) for oid, name, dso_id, ig in self.objects
                 if oid == self.selected_object_id),
                None
            )
            if match is None:
                # Fallback: strip extra spaces and compare
                sel_norm = " ".join(self.selected_object.split())
                match = next(
                    ((oid, dso_id, ig) for oid, name, dso_id, ig in self.objects
                     if " ".join(name.split()) == sel_norm),
                    None
                )
            if match:
                oid, dso_id, is_group = match
                # Through _handle_object_click(): its timer is made in the page's
                # client. A bare ui.timer here ran in a slot whose parent was
                # deleted by the list rebuild, and _mobile_go_right()'s
                # ui.run_javascript raised "parent element ... has been deleted"
                self._handle_object_click(oid, self.selected_object,
                                          self.selected_object_description,
                                          dso_id, is_group, current_sid)
            elif self.selected_object_id is None and getattr(self, "_last_click", None):
                # "[ALL]" entry of an object: its own click shown again
                # Through _handle_object_click(), as the [ALL SESSIONS] view above:
                # its timer is made in the page's client, not in the slot of the
                # list being rebuilt ("parent element ... has been deleted")
                oid, dso_id, is_group = self._last_click
                self._handle_object_click(oid, self.selected_object,
                                          self.selected_object_description,
                                          dso_id, is_group, current_sid)
            else:
                print(f"[Score] No match found for selected_object_id={self.selected_object_id} name='{self.selected_object}'")

    def _clear_score(self, backup_entry_id):
        """The session's quality score cleared (api/sky_map_hidden.py): it
        then reads "no score" - Score scores it again."""
        self.ensure_conn()
        if sky_map_hidden.clear_quality_score(self.conn, backup_entry_id):
            ui.notify(t("score_cleared"), type="positive")
        self._reload_current_object()

    def _toggle_sky_map_hidden(self, backup_entry_id, button):
        """Hidden from the Sky Map, or shown again (api/sky_map_hidden.py)."""
        self.ensure_conn()
        hidden = not sky_map_hidden.is_hidden(self.conn, "backup", backup_entry_id)
        sky_map_hidden.set_hidden(self.conn, "backup", backup_entry_id, hidden)
        button.props(f"icon={'visibility_off' if hidden else 'travel_explore'}")
        button.tooltip(t("sky_map_unhide") if hidden else t("sky_map_hide"))
        ui.notify(t("sky_map_hidden_done") if hidden else t("sky_map_shown_done"), type="info")

    def _on_fits_filter_change(self, e):
        val = e.value if hasattr(e, "value") else e
        self.fits_filter = val if val in ("with", "without") else None
        if not self._initializing:
            ui.timer(0.05, self.load_objects, once=True)

    def _on_quality_filter_change(self, e):
        """Update quality filter and reload objects."""
        val = e.value if hasattr(e, "value") else e
         # val can be int 0 or string "0" depending on NiceGUI version
        try:
            val = int(val)
        except (TypeError, ValueError):
            val = 0
        self.quality_filter = None if val == 0 else val
        if not self._initializing:
            ui.timer(0.05, self.load_objects, once=True)

    def _on_sky_result(self, ra_deg: float, dec_deg: float, label: str, radius_deg: float):
        """Called by the sky search dialog when the user clicks Show sessions."""
        self.sky_filter_ra     = ra_deg
        self.sky_filter_dec    = dec_deg
        self.sky_filter_label  = label
        self.sky_filter_radius = radius_deg
        # Compute entry_ids once — used by ALL_SESSIONS and per-object combos
        dwarf_id = self.get_selected_dwarf_id()
        self.sky_filter_entry_ids = get_sky_filter_entry_ids(
            self.conn, ra_deg, dec_deg, radius_deg,
            backup_drive_id=self.BackupDriveId,
            dwarf_id=dwarf_id if dwarf_id else None,
        )
        badge_text = f"🔭 {label}  {radius_deg:.1f}°"
        self.sky_badge.set_text(badge_text)
        self.sky_badge.classes(remove="hidden")
        self.sky_clear_btn.classes(remove="hidden")
        background_tasks.create(self.load_objects())

    def _clear_sky_filter(self):
        """Remove the sky position filter and return to normal mode."""
        self.sky_filter_ra         = None
        self.sky_filter_dec        = None
        self.sky_filter_label      = ""
        self.sky_filter_entry_ids  = None
        self.sky_badge.set_text("")
        self.sky_badge.classes("hidden")
        self.sky_clear_btn.classes("hidden")
        background_tasks.create(self.load_objects())

    async def load_objects(self):
        if self._initializing:
            print("Cancelling load_objects")
            return

        print("Starting load_objects")
        # Capture client context — needed when called from background_tasks
        try:
            _client_ctx = ui.context.client
        except Exception:
            _client_ctx = None

        self.loading_spinner.set_visibility(True)
        dwarf_id = self.get_selected_dwarf_id()
        # Save current selection — restore it after reload if still in list
        saved_object      = self.selected_object
        saved_object_id   = self.selected_object_id
        saved_description = self.selected_object_description
        saved_is_group    = self.selected_object_is_group
        self.clear_selected_object()
        await asyncio.sleep(0.1)
        # ── Sky position filter (replaces normal filters) ─────────────────────
        if self.sky_filter_ra is not None and self.sky_filter_dec is not None:
            self.objects = get_Objects_by_sky_position(
                self.conn,
                self.sky_filter_ra, self.sky_filter_dec,
                self.sky_filter_radius,
                backup_drive_id=self.BackupDriveId,
                dwarf_id=dwarf_id if dwarf_id else None,
                min_quality=self.quality_filter
            )
            count = count_sessions_by_sky_position(
                self.conn,
                self.sky_filter_ra, self.sky_filter_dec,
                self.sky_filter_radius,
                backup_drive_id=self.BackupDriveId,
                dwarf_id=dwarf_id if dwarf_id else None,
                min_quality=self.quality_filter
            )
        elif self.mode == "backup":
            show_only_dwarf = self.only_on_dwarf.value if self.only_on_dwarf else False
            show_only_backup = self.only_on_backup.value if self.only_on_backup else False
            show_only_duplicates = self.only_duplicates_backup.value if self.only_duplicates_backup and dwarf_id else False
            if show_only_duplicates:
                self.objects = get_Objects_duplicate_backup(self.conn, self.BackupDriveId, dwarf_id, show_only_dwarf, show_only_backup, self.object_filter.value)
                count = get_countObjects_duplicate_backup(self.conn, self.BackupDriveId, dwarf_id, show_only_dwarf, show_only_backup, self.object_filter.value)
            else: 
                self.objects = get_Objects_backup(self.conn, self.BackupDriveId, dwarf_id, show_only_dwarf, show_only_backup, self.object_filter.value, min_quality=self.quality_filter)
                count = get_countObjects_backup(self.conn, self.BackupDriveId, dwarf_id, show_only_dwarf, show_only_backup, self.object_filter.value, min_quality=self.quality_filter)
        else:
            show_only_dwarf = self.only_on_dwarf.value if self.only_on_dwarf else False
            show_only_backup = self.only_on_backup.value if self.only_on_backup else False
            self.objects = get_Objects_dwarf(self.conn, dwarf_id, show_only_dwarf, show_only_backup, self.object_filter.value, fits=self.fits_filter)
            count = get_countObjects_dwarf(self.conn, dwarf_id, show_only_dwarf, show_only_backup, self.object_filter.value, fits=self.fits_filter)

        self.count_label.text = f"{t('total_matching')} {count}"
        print (f"Total matching sessions: {count}")
        print (f"Total objects: {len(self.objects)}")
        print (f"Total objects: {[f'{oid} - {name} {dso_id} {"G" if is_group else ""}' for oid, name, dso_id, is_group in self.objects]}")

        def _create_timer(fn):
            _client = getattr(self, '_ui_client', None) or _client_ctx
            if _client:
                with _client:
                    ui.timer(0.1, fn, once=True)
            else:
                ui.timer(0.1, fn, once=True)

        # Restore previous selection if it still exists in the new list
        visible_names = [name for _, name, _, _ in self.objects]
        if saved_object == ALL_SESSIONS:
            self.selected_object             = saved_object
            self.selected_object_id          = saved_object_id
            self.selected_object_description = saved_description
            self.selected_object_is_group    = saved_is_group
            _create_timer(lambda: self._handle_object_click_work(None, None, True))
        elif saved_object and saved_object in visible_names:
            self.selected_object             = saved_object
            self.selected_object_id          = saved_object_id
            self.selected_object_description = saved_description
            self.selected_object_is_group    = saved_is_group
            for oid, name, dso_id, is_group in self.objects:
                if oid == saved_object_id:
                    _create_timer(lambda o=oid, d=dso_id, g=is_group: self._handle_object_click_work(o, d, g))
                    break
        else:
            self.selected_object = None
            self.selected_object_description = None
            self.selected_object_is_group = False
            self.load_objects_ui()
        self.loading_spinner.set_visibility(False)

        # ✅ Auto-select session if provided and at first
        if not self.AutoSelection_done and self.SessionId:
            self.AutoSelection_done = True
            self.loading_spinner.set_visibility(True)
            await self.auto_select_session()
 
    async def auto_select_session(self):
        print(f"[auto_select] SessionId={self.SessionId} mode={self.mode}")

        if not self.SessionId:
            return

        if self.mode == "dwarf":
            # SessionId is a DwarfEntry.id in dwarf mode
            from api.dwarf_backup_db_api import get_sessions_dwarf
            sessions = get_sessions_dwarf(self.conn, dwarf_id=self.DwarfId, session_id=self.SessionId)
            if not sessions:
                # Fallback: try with session_id only (no dwarf filter)
                sessions = get_sessions_dwarf(self.conn, session_id=self.SessionId)
            if not sessions:
                print(f"[auto_select] No DwarfEntry found for id={self.SessionId}")
                return
            print(f"[auto_select] Found DwarfEntry: {sessions[0]}")
            self._handle_object_click(None, ALL_SESSIONS, ALL_SESSIONS, None, True, self.SessionId)
            return

        # Backup mode — SessionId is a BackupEntry.id
        sessions = get_sessions_backup(self.conn, session_id=self.SessionId)
        print(f"[auto_select] backup sessions found: {len(sessions)}")

        if not sessions:
            print(f"[auto_select] No BackupEntry found for id={self.SessionId}")
            return

        session = sessions[0]
        try:
            row = get_backupDrive_id_from_backupEntry(self.conn, self.SessionId)
            if row and row[0]:
                self.BackupDriveId = row[0]
                for bid, name in self.backup_options:
                    if bid == self.BackupDriveId:
                        self.backup_filter._props["model-value"] = name
                        self.backup_filter.update()
                        break
        except Exception as e:
            print(f"[auto_select] could not set BackupDriveId: {e}")

        print("[auto_select] selecting session via ALL_SESSIONS")
        self._handle_object_click(None, ALL_SESSIONS, ALL_SESSIONS, None, True, self.SessionId)

    def _update_expanded_nodes(self, expanded_keys: list[str]):
        self.expanded_nodes = set(expanded_keys)

    def load_objects_ui(self, init_view=True):
        from collections import defaultdict

        self.object_list.clear()
        filter_dso = set()
        visible_names = []
        dso_id_counts = defaultdict(int)
        self.tree_data_lookup = {}
        node_selected = None

        # Step 1: Count how many times each dso_id appears after filtering
        for _, name, dso_id, _ in self.objects:
            name_object, _ = get_name_object(name)
            if self.object_filter.value and self.object_filter.value.lower() not in name_object.lower():
                if dso_id is not None:
                    filter_dso.add(dso_id)
                continue
            if dso_id is not None:
                dso_id_counts[dso_id] += 1

        shown_all_for_dso = set()
        grouped_objects = defaultdict(list)
        priority_order = {
            ALL_SESSIONS: 0,
            "Manual": 1,
            "MOSAIC_Unknown": 2,
            "Unknown": 3,
        }

        def sort_key(name_object):
            return (priority_order.get(name_object, 4), name_object.casefold())

        def base_name_equals(name1: str, name2: str) -> bool:
            def get_base(name):
                if name:
                    return name.rsplit(" _ ", 1)[0].strip()
                else:
                    return None

            return get_base(name1) == get_base(name2)

        # Step 2: Group objects by display name
        # Pre-compute which DSO ids already have a group object (is_group=1)
        # so we can skip creating a redundant [ALL] entry for them
        # DSO ids where exactly 1 group exists → [ALL] is redundant, the group itself serves as [ALL]
        from collections import Counter as _Counter
        _group_dso_counts = _Counter(dso_id for _, _, dso_id, is_group in self.objects if is_group and dso_id is not None)
        dso_ids_with_single_group = {dso_id for dso_id, cnt in _group_dso_counts.items() if cnt == 1}

        for oid, name, dso_id, is_group in self.objects:
            name_object, _ = get_name_object(name)
            if self.object_filter.value and self.object_filter.value.lower() not in name_object.lower():
                continue
            # If this IS the group object and it's the only group for its DSO,
            # key it as "[ALL]" so it appears at root level instead of as a sub-item
            if dso_id in dso_ids_with_single_group:
                if is_group:
                    # Group appears as sole entry — individual members hidden (same data)
                    grouped_objects[name_object].append((oid, name, dso_id, is_group))
                # else: skip individual members, covered by the group entry
            else:
                grouped_objects[name_object].append((oid, name, dso_id, is_group))

        display_items = []

        all_sessions_name = ALL_SESSIONS
        all_sessions_display = t("all_sessions_display")
        grouped_objects[all_sessions_name].append((None, all_sessions_name, None, True))

        for name_object in sorted(grouped_objects.keys(), key=sort_key):
            entries = grouped_objects[name_object]
            visible_names.append(name_object)

            if len(entries) == 1:
                oid, full_name, dso_id, is_group = entries[0]

                # Add [ALL] if applicable
                if (
                    dso_id is not None and
                    dso_id_counts[dso_id] > 1 and
                    dso_id not in shown_all_for_dso and
                    dso_id not in filter_dso and
                    dso_id not in dso_ids_with_single_group
                    #sum(1 for entries_g in grouped_objects.values() for e in entries_g if e[2] == dso_id and e[3]) != 1  # skip only if exactly 1 group covers all
                ):
                    all_name = f"{name_object.split(' [')[0]} [ALL]"
                    visible_names.append(all_name)
                    label = f"{'✨ ' if is_group else ''}{all_name}"
                    data = {
                        "oid": None,
                        "name": all_name,
                        "desc": full_name,
                        "dso_id": dso_id,
                        "is_group": is_group,
                    }
                    display_items.append({
                        "type": "item",
                        "label": all_name,
                        "label_full": label,
                        "data": data,
                    })
                    shown_all_for_dso.add(dso_id)

                # Single object -> flat item
                oid, full_name, dso_id, is_group = entries[0]
                display_name = t('all_sessions_display') if name_object == ALL_SESSIONS else name_object
                label = f"{'✨ ' if is_group else ''}{display_name}"
                data = {
                    "oid": oid,
                    "name": name_object,
                    "desc": full_name,
                    "dso_id": dso_id,
                    "is_group": is_group,
                }
                display_items.append({
                    "type": "item",
                    "label": display_name,
                    "label_full": label,
                    "data": data,
                })

            else:
                # Multiple entries -> tree node
                children = []
                for index, (oid, full_name, dso_id, is_group) in enumerate(entries, start=1):
                    name_item = f"{name_object} .{index}"
                    label = f"{'✨ ' if is_group else ''}{name_item}"
                    node_id = f"obj_{oid}"
                    data = {
                        "oid": oid,
                        "name": name_item,
                        "desc": full_name,
                        "dso_id": dso_id,
                        "is_group": is_group,
                    }
                    is_selected = self.selected_object == name_item
                    if is_selected:
                        node_selected = node_id
                    visible_names.append(name_item)
                    children.append({
                        "id": node_id,
                        "label": label,
                        "data": data,
#                        "style": "background-color: var(--q-primary); color: white;" if is_selected else "",
                        "icon": "check" if is_selected else None,  # optional icon
                    })
                    self.tree_data_lookup[node_id] = data

                # Add [ALL] if applicable
                dso_id = entries[0][2]  # dso_id from first item
                full_name = entries[0][1]
                is_group = entries[0][3]
                if (
                    dso_id is not None and
                    dso_id_counts[dso_id] > 1 and
                    dso_id not in shown_all_for_dso and
                    dso_id not in filter_dso and
                    dso_id not in dso_ids_with_single_group
                    #sum(1 for e in entries if e[3]) != 1  # skip only if exactly 1 group covers all sessions
                ):
                    all_name = f"{name_object} [ALL]"
                    all_node_id = f"all_{dso_id}"
                    visible_names.append(all_name)
                    is_selected = self.selected_object == all_name
                    if is_selected:
                        node_selected = all_node_id
                    children.insert(0, {
                        "id": all_node_id,
                        "label": all_name,
                        "data": {
                            "oid": None,
                            "name": all_name,
                            "desc": full_name,
                            "dso_id": None,
                            "is_group": is_group,
                        },
                        "icon": "check" if is_selected else None,  # optional icon
#                        "style": "background-color: var(--q-primary); color: white;" if is_selected else "",                        "icon": "check" if is_selected else None,  # optional icon
                    })
                    self.tree_data_lookup[all_node_id] = {
                        "oid": None,
                        "name": all_name,
                        "desc": full_name,
                        "dso_id": dso_id,
                        "is_group": is_group,
                    }
                    shown_all_for_dso.add(dso_id)

                children.sort(key=lambda c: c["label"].lower())
                display_items.append({
                    "type": "tree",
                    "label": name_object,
                    "node": {
                        "id": name_object,
                        "label": f"{name_object} ({len(entries)})",
                        "children": children,
                    }
                })

        # Many objects (more than fit on a 16/9 screen): the list condensed
        # (.dense-list, dwarfium_scope_archive.py)
        def _count(nodes):
            return sum(1 + _count(n.get("children") or []) for n in nodes)
        _n_objects = sum(1 if e["type"] == "item" else _count([e["node"]]) for e in display_items)
        if _n_objects > DENSE_LIST_MIN:
            self.object_list.classes(add='dense-list')
        else:
            self.object_list.classes(remove='dense-list')

        # Step 3: Render UI
        with self.object_list:
            ui.item_label(t('list_objects')).props('header').classes('text-bold')
            ui.separator()

            def handle_click(data):
                self.selected_object = data["name"]
                self.selected_object_id = data["oid"]
                self._handle_object_click(data["oid"], data["name"], data["desc"], data["dso_id"], data["is_group"])

            def handle_select(event):
                node_id = event.value
                if not node_id:
                    return
                data = self.tree_data_lookup.get(node_id)
                if data:
                    handle_click(data)

            # Highlight selected in nodes
            def customize_tree_nodes(nodes, selected_name):
                for node in nodes:
                    if node.get("data", {}).get("name") == selected_name:
#                        node["style"] = "background-color: var(--q-primary); color: white;" if is_selected else "",
                        node["icon"] = "check"
                    else:
                        node["style"] = ""
                    # Recursively apply to children if needed
                    if "children" in node:
                        customize_tree_nodes(node["children"], selected_name)

            for entry in display_items:
                treeview = None
                if entry["type"] == "item":
                    data = entry["data"]
                    item = ui.item(
                        entry["label_full"],
                        on_click=lambda d=data: handle_click(d),
                    )
                    if data["name"] == self.selected_object:
                        item.classes('bg-primary text-white')
                    else:
                        item.classes('bg-transparent')

                elif entry["type"] == "tree":
                    node = entry["node"]
                    #customize_tree_nodes([node], self.selected_object)
                    treeview = ui.tree(
                        nodes=[node],
                        node_key='id',
                        label_key='label',
                        children_key='children',
                        on_select=handle_select,
                        on_expand=lambda e: self._update_expanded_nodes(e.value),
                    ).expand()

                if node_selected and treeview:
                    treeview.props(add=f"selected={node_selected}")

        if self.selected_object not in visible_names:
            self.selected_object = None
            self.clear_selected_object()

        self.object_list.update()
        ui.update()
        self.loading_spinner.set_visibility(False)

    def _handle_object_click(self, oid, name, desc, dso_id, is_group, session_id = None):
        self.loading_spinner.set_visibility(True)
        self.selected_object = name
        self.selected_object_id = oid
        self.selected_object_description = desc 
        self.selected_object_is_group = is_group
        # Kept to show the same view again after a rescoring: an "[ALL]" entry
        # (oid None) is not in self.objects, it can't be found back by its name
        self._last_click = (oid, dso_id, is_group)
        fn = lambda: self._handle_object_click_work(oid, dso_id, is_group, session_id)
        _client = getattr(self, '_ui_client', None)
        if _client:
            with _client:
                ui.timer(0.05, fn, once=True)
        else:
            ui.timer(0.05, fn, once=True)

    def _handle_object_click_work(self, oid, dso_id, is_group, session_id=None):
        print(f'[click_work] oid={oid} is_group={is_group} session_id={session_id}', flush=True)
        self.select_object(oid, dso_id, is_group, session_id)
        self.load_objects_ui()
        self.loading_spinner.set_visibility(False)

    def clear_selected_object(self):
        self.fullscreen_image.visible = False
        self.preview_image.visible = False
        if getattr(self, 'no_image_label', None):
            self.no_image_label.text = t('explore_no_image')

        self.details_files.clear()
        self.details_preview.clear()
        self.reset_preview_icons()
        self.file_list.set_options([])
        self.all_files_rows = []
        self.selected_sessions_multi.clear()
        self._session_labels = []
        if self.transfer_multi_btn:
            self.transfer_multi_btn.visible = False
        if self.megastack_btn:
            self.megastack_btn.visible = False
        if getattr(self, "plan_tonight_icon", None):
            self.plan_tonight_icon.visible = False

    def _selected_coords(self):
        """(RA, Dec) in degrees of the selected object, or None (no object,
        all sessions, no coordinates anywhere). From, in order: the mean of
        its sessions' (the center of a mosaic's panels), its AstroObject
        record, the DSO catalog by name."""
        import math
        from api.dwarf_backup_fct import dms_to_degrees, hms_to_hours
        if not self.selected_object:
            return None
        all_sessions = self.selected_object == ALL_SESSIONS
        if all_sessions and not self.current_session_row:
            return None   # all sessions: the session chosen in the list
        rows = [self.current_session_row] if all_sessions else (self.all_files_rows or [])
        object_id = self.current_session_row[17] if all_sessions else self.selected_object_id

        def parse(ra_raw, dec_raw):
            # shotsInfo.json values: decimal or "HHh MMm SSs" / "+DD° MM′ SS″"
            if str(ra_raw).strip() in ("", "None", "N/A") or str(dec_raw).strip() in ("", "None", "N/A"):
                return None
            ra_h, dec_d = hms_to_hours(ra_raw), dms_to_degrees(dec_raw)
            if ra_h == 0.0 and dec_d == 0.0:   # unreadable (both helpers answer 0.0)
                return None
            return ra_h * 15, dec_d

        x = y = z = 0.0
        n = 0
        for row in rows:
            coords = parse(row[15], row[14]) if len(row) > 15 else None
            if not coords:
                continue
            ra, dec = math.radians(coords[0]), math.radians(coords[1])
            x += math.cos(dec) * math.cos(ra); y += math.cos(dec) * math.sin(ra); z += math.sin(dec)
            n += 1
        if n:
            return math.degrees(math.atan2(y, x)) % 360, math.degrees(math.atan2(z, math.hypot(x, y)))

        names = [self._plan_name()]
        if all_sessions:
            names += [str(self.current_session_row[13] or "")]
        if object_id is not None:
            row = get_astro_object_coords(self.conn, object_id)
            if row:
                coords = parse(row[1], row[2])
                if coords:
                    return coords
                names.insert(0, row[0] or "")
        # "Andromeda Galaxy [M31]": the designation in brackets too
        import re
        names += re.findall(r"\[([^\]]+)\]", self._plan_name())
        try:
            from api.dso_matching import load_dso_catalog, normalize_name
            wanted = {normalize_name(nm) for nm in names if nm}
            for obj in load_dso_catalog():
                keys = {normalize_name(obj.get(k) or "") for k in ("designation", "id", "displayName", "name")}
                if wanted & keys and obj.get("ra_deg") is not None and obj.get("dec_deg") is not None:
                    return float(obj["ra_deg"]), float(obj["dec_deg"])
        except Exception as e:
            print(f"[plan_tonight] catalog lookup failed: {e}")
        return None

    def _plan_name(self) -> str:
        """The selected object's name, or with all sessions, the chosen
        session's object."""
        row = self.current_session_row
        if self.selected_object == ALL_SESSIONS and row:
            return str(row[19] or row[13] or "")
        return str(self.selected_object or "")

    def _update_plan_tonight_icon(self):
        """Shown once an object is selected - with all sessions, once a
        session is chosen - and usable when it has coordinates."""
        all_sessions = self.selected_object == ALL_SESSIONS
        self.plan_tonight_icon.visible = bool(self.selected_object) and (not all_sessions or bool(self.current_session_row))
        if self.plan_tonight_icon.visible:
            self.plan_tonight_icon.set_enabled(self._selected_coords() is not None)

    async def _plan_tonight(self):
        """Tonight's window of the selected object at the default site
        (computed now, cached per night), then plan it or add it to
        tonight's plan."""
        from api.dwarf_location_api import get_all_locations, get_default_location
        coords = self._selected_coords()
        if not coords:
            ui.notify(t("explore_plan_no_coords"), type="warning")
            return
        location = get_default_location(self.conn) or next(iter(get_all_locations(self.conn)), None)
        if location:
            location = {"name": location.get("name", ""), "lat": location.get("latitude"), "lon": location.get("longitude")}
        name = self._plan_name()
        target = PlanTarget(name=name, catalog_id=name, ra_deg=coords[0], dec_deg=coords[1])
        await self.tonight_plan.choose_computed(target, location)

    def _is_mobile(self):
        """Returns True if screen width <= 768px (evaluated client-side via JS)."""
        # We rely on the mobile_back_btn visibility as proxy —
        # on desktop the CSS hides the nav bar anyway so no visual impact.
        return True  # always call, CSS on desktop hides the nav bar

    def _mobile_go_right(self):
        """On mobile only: hide left column, show right column."""
        if self.mobile_left_col and self.mobile_right_col:
            ui.run_javascript('''
                window.exploreOnSession = true;
                if (window.innerWidth <= 768) {
                    document.querySelectorAll(".mobile-left-col").forEach(e => e.style.display="none");
                    document.querySelectorAll(".mobile-right-col").forEach(e => e.style.display="flex");
                    document.querySelectorAll(".mobile-nav-bar").forEach(e => e.style.display="flex");
                }
            ''')

    def _mobile_go_left(self):
        """On mobile only: show left column, hide right column."""
        if self.mobile_left_col and self.mobile_right_col:
            ui.run_javascript('''
                window.exploreOnSession = false;
                if (window.innerWidth <= 768) {
                    document.querySelectorAll(".mobile-left-col").forEach(e => e.style.display="flex");
                    document.querySelectorAll(".mobile-right-col").forEach(e => e.style.display="none");
                    document.querySelectorAll(".mobile-nav-bar").forEach(e => e.style.display="none");
                }
            ''')

    def _update_fav_filter_icon(self):
        """Update the favorite filter button icon based on active state."""
        if not hasattr(self, 'fav_filter_btn'):
            return
        if self.fav_filter_active:
            self.fav_filter_btn.props('color=warning')
        else:
            self.fav_filter_btn.props('color=grey')

    def _toggle_fav_filter(self):
        """Toggle favorites-only filter on the session list."""
        print("_toggle_fav_filter")
        print(self.selected_object)
        self.fav_filter_active = not self.fav_filter_active
        self._update_fav_filter_icon()
        # Reload current object with new filter
        if self.selected_object == ALL_SESSIONS:
            self._handle_object_click(None, ALL_SESSIONS, ALL_SESSIONS, None, True)
        else:
            for oid, name, dso_id, is_group in self.objects:
                if oid == self.selected_object_id:
                    self._handle_object_click(oid, name, self.selected_object_description, dso_id, is_group)
                    break
 
    def select_object(self, object_id, dso_id, is_group, session_id=None):
        dwarf_id = self.get_selected_dwarf_id()
        details = []
        self.clear_selected_object()
        self._mobile_go_right()  # slide to right panel on mobile

        if self.mode == "backup":
            show_only_duplicates = self.only_duplicates_backup.value if self.only_duplicates_backup and dwarf_id else False
            if show_only_duplicates:
                files = get_ObjectSelect_duplicate_backup(
                    self.conn, object_id, dso_id, self.BackupDriveId, dwarf_id,
                    self.only_on_dwarf.value, self.only_on_backup.value, is_group,
                    self.object_filter.value, session_id,
                    entry_ids=self.sky_filter_entry_ids,
                    min_quality=self.quality_filter,
                )
                self._current_files = list(files)
            else:
                files = get_ObjectSelect_backup(
                    self.conn, object_id, dso_id, self.BackupDriveId, dwarf_id,
                    self.only_on_dwarf.value, self.only_on_backup.value, is_group,
                    self.object_filter.value, session_id,
                    entry_ids=self.sky_filter_entry_ids,
                    min_quality=self.quality_filter,
                )
                self._current_files = list(files)
        else:
            files = get_ObjectSelect_dwarf(
                self.conn, object_id, dso_id, dwarf_id,
                self.only_on_dwarf.value, self.only_on_backup.value, is_group,
                self.object_filter.value, session_id,
                entry_ids=self.sky_filter_entry_ids,
                min_quality=self.quality_filter,
                fits=self.fits_filter,
            )
            self._current_files = list(files)

        # Store all rows globally so we can access them later
        self.all_files_rows = [list(row) for row in files]
        self.current_session_row = None
        self._update_plan_tonight_icon()
        self.selected_DeleteEntryInfo = None
        self.update_gallery_icon()
    
        if len(files) == 0:
     
            self.label_to_index = {}
            self.file_list.set_options([])
            with self.details_files:
                ui.item_label(t('no_session_found')).props('header').classes('text-bold')

        if len(files) == 1:
            self.selected_DeleteEntryInfo = BackupEntryData(
                backup_drive_id=files[0][20],
                dwarf_id=files[0][21],
                dwarf_data_id=files[0][0]
            )
            # If only one file, put it in the ComboBox and display it directly
            file_path = files[0][1]
            backup_path = files[0][6]  # location from BackupDrive or USB Dwarf

            select_file = [file_path]
            self.label_to_index[file_path] = 0
            self.file_list.set_options(select_file, value=select_file[0])

        else:
            # Populate combobox with readable file names
            details = []
            value_select = f"{t('select_session_for')} {self.selected_object}"
            if self.selected_object == ALL_SESSIONS:
                value_select = f"{t('select_session_for')} {t("all_sessions")}"
            select_file = [value_select]
            stackeds = 0
            total_time_exp = 0
            self.label_to_index = {}

            for idx, row in enumerate(files):
                # Extracting values for clarity
                self.selected_DeleteEntryInfo = BackupEntryData(
                    backup_drive_id=row[20],
                    dwarf_id=row[21],
                    dwarf_data_id=row[0]
                )
                # extract DB Values
                dwarf_data_id = row[0]
                file_path = row[1]
                exp_time = row[2]
                gainDB = row[3]
                IR_filter  = row[4]
                stacks = row[5] if row[5] is not None else 0
                backup_path = row[6]  # location from BackupDrive or USB Dwarf
                session_date = row[7]
                session_dir = row[8]
                dwarf_name = row[9]
                minTemp = row[10]
                maxTemp = row[11]
                is_favorite = row[12]  # The favorite column (0 or 1)
                init_target = row[13] if row[13] is not None else UNKNOWN
                declination = row[14]
                right_ascencion = row[15]
                _binning_raw = row[16]
                try:
                    binning = int(str(_binning_raw).split("*")[0]) if _binning_raw else 1
                except Exception:
                    binning = 1
                astro_object_id = row[17]
                astro_group_id = row[18]
                descriptionDB = row[19]
                # row[20]=backup_drive_id  row[21]=dwarf_id row[22]=backup_entry_id 
                _qdot = _quality_dot(row[23] if len(row) > 23 else None)

                # display Values
                session_date = show_short_date_session(session_date)
                lens = "(W)" if ("_WIDE_") in session_dir else ""
                exp = f"{exp_time}s" if exp_time is not None else "N/A"
                gain = gainDB if gainDB is not None else "N/A"
                astro_filter = f"{IR_filter}" if IR_filter else "No Filter"
                stackeds += stacks
                if exp_time:
                    total_time_exp += stacks * parse_exposure(f"{exp_time}s")

                # Displaying star icon based on favorite status only in backup mode
                star_icon = '⭐ ' if is_favorite else '☆ '
                bad_icon = '❗ ' if int(stacks) < 50 else ''
                info_stack = t("restack") if is_Restacked(session_dir) else t("taken")
                target = init_target[:10]
                description,_ =  get_name_object(descriptionDB)
                # Building the details string with the star icon
                label_text = f"{info_stack} {t('with_label')} 🔭 {dwarf_name}{lens} 📅 {session_date} ⚙️ Exp {exp}, Gain {gain}, {astro_filter} 📊 Stacks {stacks} 🛰️ {description}"

                # If label already exists (duplicate), append a small invisible suffix
                count = 0
                # Skip non-favorites when filter is active
                if getattr(self, 'fav_filter_active', False) and not is_favorite:
                    continue

                base_label = f"{star_icon}{_qdot} {bad_icon}{label_text}"
                details_text = base_label
                while details_text in self.label_to_index:
                    # Add zero-width character to make it unique
                    count += 1
                    details_text = details_text + ("\u200b" * count)
                details.append(
                    details_text
                )
                self.label_to_index[details_text] = idx
                select_file.append(
                    details_text
                )

            self.file_list.set_options(select_file, value=value_select)
            # Keep the same label presentation available for the Siril multi-session picker dialog
            self._session_labels = details
            # Megastack on the Dwarf: its own picker of this object's sessions
            # (components/dwarf_megastack.py), Dwarf mode, a Dwarf selected
            if self.megastack_btn:
                dwarf_id = self.get_selected_dwarf_id()
                self.megastack_btn.visible = (
                    self.mode != "backup" and bool(dwarf_id) and dwarf_id != t('all_dwarfs') and bool(details)
                )

            # Many sessions: their list condensed (like the objects list)
            many = len(details) > DENSE_LIST_SESSION_MIN
            if many:
                self.details_files.classes(add='dense-sessions')
            else:
                self.details_files.classes(remove='dense-sessions')

            with self.details_files:
                ui.item_label(f"{len(files)} {t('sessions_found') if len(files)>1 else t('session_found')} {stackeds} {t('stacks_exp') if stackeds > 1 else t('stack_exp')} {format_seconds_hms(total_time_exp)}.").props('header').classes('text-bold')
                ui.separator()

                selected_sessions = set()  # will store selected labels

                def update_buttons():
                    # Enable/disable buttons depending on selection
                    has_selection = len(selected_sessions) > 0
                    self.backup_session_icon.enabled = has_selection
                    self.delete_session_icon.enabled = has_selection

                def toggle_select_all(state: bool):
                    for cb in checkboxes:
                        cb.value = state
                    selected_sessions.clear()
                    if state:
                        for lbl in details:
                            selected_sessions.add(lbl)
                    update_buttons()

                # Enable multi-selection in dwarf mode to allow multi-session transfer
                checkboxes = []
                # Dwarf mode: sessions not backed up yet (Backup Selected) - the
                # megastack picks its own (its button, components/dwarf_megastack.py)
                dwarf_not_backed = bool(self.only_on_dwarf and self.only_on_dwarf.value)
                use_checkboxes = (len(files) > 1) and (
                    (
                        self.mode != "backup"
                        and dwarf_not_backed
                        and bool(self.get_selected_dwarf_id())
                    ) or (
                        self.mode == "backup"
                        and bool(self.only_on_backup and self.only_on_backup.value)
                        and bool(self.BackupDriveId)
                        and bool(self.get_selected_dwarf_id())
                    )
                )

                def on_multi_selection_change():
                    has_sel = (
                        len(self.selected_sessions_multi) > 0
                        and (
                            (
                                self.mode != "backup"
                                and dwarf_not_backed
                                and bool(self.get_selected_dwarf_id())
                            ) or (
                                self.mode == "backup"
                                and bool(self.only_on_backup and self.only_on_backup.value)
                                and bool(self.BackupDriveId)
                                and bool(self.get_selected_dwarf_id())
                            )
                        )
                    )
                    # Backup Selected: Dwarf mode, sessions not backed up yet only
                    can_transfer = has_sel and (self.mode == "backup" or dwarf_not_backed)
                    if self.transfer_multi_btn:
                        self.transfer_multi_btn.visible = can_transfer
                        if can_transfer:
                            self.transfer_multi_btn.set_text(
                                t("restore_selected") if self.mode == "backup"
                                else t("backup_selected")
                            )
                            self.transfer_multi_btn.enable()
                        else:
                            self.transfer_multi_btn.disable()
                    # Keep backup_session_icon mutually exclusive with transfer_multi_btn
                    if self.backup_session_icon:
                        if has_sel:
                            self.backup_session_icon.visible = False
                            self.backup_session_icon.disable()
                        else:
                            # Re-evaluate correct state based on current selection/mode
                            self.update_preview_icons()

                if use_checkboxes:
                    self.selected_sessions_multi.clear()
                    on_multi_selection_change()

                    with ui.row().classes('items-center gap-4 m-2'):
                        select_all_cb = ui.checkbox(t("select_all"), on_change=lambda e: toggle_select_all(e.value))
                        ui.button(t("deselect_all"), on_click=lambda: toggle_select_all(False)).props('flat dense')

                    # Checkboxes for each detail
                    for data_detail in details:
                        def on_check_change(e, label=data_detail):
                            if e.value:
                                self.selected_sessions_multi.add(label)
                            else:
                                self.selected_sessions_multi.discard(label)
                            on_multi_selection_change()

                        with ui.row().classes('items-center gap-2 flex-nowrap'):
                            cb = ui.checkbox(on_change=on_check_change).classes('shrink-0')
                            if many:
                                cb.props('dense')
                            checkboxes.append(cb)
                            # clickable label still selects single session for detail view
                            ui.label(data_detail).on('click', lambda e, i=data_detail: self.select_single_session(i, checkboxes)).props('clickable').classes('cursor-pointer break-all')

                else:

                    def clean_label(text: str) -> str:
                        # remove star and bad icons
                        return re.sub(r"[⭐☆❗]", "", text).strip()

                    for data_detail in details:
                        ui.item(data_detail, on_click=lambda i=data_detail: self.file_list.set_value(i)).props('clickable').classes('cursor-pointer session-row')

    def open_folder(self, directory = None):
        if not self.selected_path and not directory:
            print("No folder selected!")
            return

        # Normalize the path
        if directory:
            folder_path = os.path.normpath(directory)
        else:
            folder_path = os.path.normpath(self.selected_path)
        if folder_path and path_exists(folder_path):
            open_folder_on_pc(folder_path)
        else:
            print("Folder does not exist!")

    async def delete_directory(self, directory=None):
        folder_path = directory or self.selected_path
        if not folder_path:
            ui.notify(t("no_folder_selected"), color="negative")
            return

        folder_path = os.path.normpath(folder_path)

        if not path_exists(folder_path):
            ui.notify(t("folder_not_exist", path=folder_path), color="negative")
            return

        async def ok_confirm_delete_session():
            try:
                self.ensure_conn()
                shutil.rmtree(folder_path)
                ui.notify(t("folder_deleted", path=folder_path), color="positive")
                # delete data
                if self.selected_DeleteEntryInfo:
                    delete_backup_entry_and_dwarf_data( self.conn, 
                                                        self.selected_DeleteEntryInfo.backup_drive_id,
                                                        self.selected_DeleteEntryInfo.dwarf_id,
                                                        self.selected_DeleteEntryInfo.dwarf_data_id)

            except Exception as e:
                ui.notify(t("error_deleting_folder", error=e), color="negative")
            finally:
                await self.load_objects()

        # Ask for confirmation
        await self.WinLog.show(
            t("confirm_deletion"),
            t("confirm_delete_session").format(folder_path=folder_path),
            ok_confirm_delete_session
        )

    async def action_cleanup_restore_fits(self, directory=None):
        if self.restore_needs_usb:
            ui.notify(t("restore_fits_usb_hint"), type="warning", multi_line=True, timeout=10000)
            return
        if self.cleanup_fits_files_action:
            await self.cleanup_fits(directory=None)
        else:
            await self.restore_fits(directory=None)

    async def cleanup_fits(self, directory=None):
        folder_path = directory or self.selected_path
        if not folder_path:
            ui.notify(t("no_folder_selected"), color="negative")
            return

        folder_path = os.path.normpath(folder_path)

        if not path_exists(folder_path):
            ui.notify(t("folder_not_exist", path=folder_path), color="negative")
            return

        async def ok_confirm_cleanup_fits():
            ui.notify(t("clean_fits"))
            try:
                self.ensure_conn()
                ui.notify(t("fits_cleanup_running", path=folder_path), color="positive")
                deleted_count = await run.io_bound(cleanup_fits_files, folder_path)
                if deleted_count > 1:
                    ui.notify(t("fits_deleted_count", count=deleted_count), color="positive")
                elif deleted_count == 1:
                    ui.notify(t("fits_deleted_one"), color="positive")
                else:
                    ui.notify(t("fits_deleted_none"), color="positive")

                # Recalculate session size in DB
                be_id = get_backup_entry_id_by_dwarf_data(self.conn, self._get_current_dwarf_data_id())
                if be_id:
                    await run.io_bound(scan_folder_sizes, self.database, [be_id], None, True, None)
                    await run.io_bound(scan_dwarf_session_sizes, self.database, None, None, True, None, [be_id])

            except Exception as e:
                ui.notify(t("fits_cleanup_error", error=e), color="negative")
            finally:
                await self.on_file_selected()

        # Ask for confirmation
        await self.WinLog.show(
            t("fits_cleanup_confirm_title"),
            t("fits_cleanup_confirm_msg"),
            ok_confirm_cleanup_fits
        )

    async def restore_fits(self, directory=None):
        dwarf_folder_path = directory or self.selected_path
        print(f"dwarf_folder_path: {dwarf_folder_path}")
        print(f"path_result_on_backupDrive: {self.path_result_on_backupDrive}")
        if not dwarf_folder_path:
            ui.notify(t("no_folder_selected"), color="negative")
            return

        dwarf_folder_path = os.path.normpath(dwarf_folder_path)

        if not path_exists(dwarf_folder_path):
            ui.notify(t("folder_not_exist", path=dwarf_folder_path), color="negative")
            return

        if not self.path_result_on_backupDrive or not path_exists(self.path_result_on_backupDrive):
            ui.notify(t("folder_not_exist", path=self.path_result_on_backupDrive), color="negative")
            return

        async def ok_confirm_restore_fits():
            self.cancel_restore = False  # reset cancel flag

            with ui.context.client.layout:
                with ui.dialog().props('persistent') as progress_dialog, ui.card():
                    ui.label(t("restoring_fits"))
                    self.progress = ui.circular_progress(max=100, show_value=True)
                    with ui.row():
                        self.cancel_button = ui.button(t("cancel"), on_click=lambda: setattr(self, "cancel_restore", True))
    
            progress_dialog.open()
            ui.notify(t("restoring_fits"))
            try:
                self.ensure_conn()
                restored_count, skipped_count, total_fits_files = await run.io_bound(restore_fits_files, self.path_result_on_backupDrive, dwarf_folder_path, self, None)
                if self.cancel_restore:
                    ui.notify(t("restore_cancelled", restored=restored_count, total=total_fits_files, skipped=skipped_count), color="warning")
                else:
                    ui.notify(t("restore_completed", restored=restored_count, total=total_fits_files, skipped=skipped_count), color="positive")
                    # Recalculate session size in DB
                    _ddid = self._get_current_dwarf_data_id()
                    be_id = get_backup_entry_id_by_dwarf_data(self.conn, _ddid)
                    print(f"[restore] dwarf_data_id={_ddid} be_id={be_id}")
                    if be_id:
                        n1 = await run.io_bound(scan_folder_sizes, self.database, [be_id], None, True, None)
                        n2 = await run.io_bound(scan_dwarf_session_sizes, self.database, None, None, True, None, [be_id])
                        print(f"[restore] size recalc: backup={n1} dwarf={n2}")

            except Exception as e:
                ui.notify(t("restore_error", error=e), color="negative")
            finally:
                progress_dialog.close()
                await self.on_file_selected()

        # Ask for confirmation
        await self.WinLog.show(
            t("fits_restore_confirm_title"),
            t("fits_restore_confirm_msg"),
            ok_confirm_restore_fits
        )

    def _get_current_dwarf_data_id(self):
        """Return the dwarf_data_id of the currently selected session."""
        if self.selected_DeleteEntryInfo and self.selected_DeleteEntryInfo.dwarf_data_id:
            return self.selected_DeleteEntryInfo.dwarf_data_id
        # Fallback: first row in current file list
        if self.all_files_rows:
            return self.all_files_rows[0][0]
        return None

    def show_full_image(self, path):
        with ui.dialog().props('maximized') as full_dialog:
            with ui.card().classes("w-full h-full justify-center items-center bg-black"):
                ui.image(path).classes('w-full max-h-full object-contain')
        full_dialog.open()
        ui.notify(t("press_esc"), position="top", type="info")

    def open_gallery_dialog(self, mosaic_dir: str, panels):

        with ui.dialog() as dialog:
            with ui.card().classes("w-full p-4").style("max-width: 2600px; margin: auto"):
                with ui.row().classes('w-full justify-center'):
                    ui.label(t("mosaic_gallery")).classes("text-center mt-2 text-lg font-semibold mr-auto")
                    ui.label(Path(mosaic_dir).name).classes("text-center mt-4 text-md font-medium")
                    ui.button(t("close"), on_click=dialog.close).classes("mt-4 ml-auto")

                with ui.row().classes("justify-center mx-auto"):
                    if len(panels) == 2:
                        with ui.column().classes("gap-2 items-center mx-auto"):
                            for i, (panel_name, image_path) in enumerate(panels, start=1):
                                with ui.column().classes("items-center p-1 border rounded shadow-md"):
                                    print(image_path)
                                    ui.image(image_path).classes('w-[90vw] max-w-[2460px] h-auto rounded mx-auto').props('fit=contain').on('click', lambda path=image_path: self.show_full_image(path))
                                    ui.label(f"Panel {i}").classes("text-sm")
                    
                    elif len(panels) == 4:
                        reordered = [panels[0], panels[1], panels[3], panels[2]]
                        with ui.grid(columns = 2):
                            with ui.column().classes("gap-2 items-center mx-auto"):
                                for i, (panel_name, image_path) in enumerate(reordered[:2], start=1):
                                    with ui.column().classes("items-center p-1 border rounded shadow-md"):
                                        ui.image(image_path).classes('w-[45vw] max-w-[1280px] h-auto rounded mx-auto').props('fit=contain').on('click', lambda path=image_path: self.show_full_image(path))
                                        ui.label(f"Panel {i}").classes("text-sm")
                            with ui.column().classes("gap-2 items-center mx-auto"):
                                for i, (panel_name, image_path) in enumerate(reordered[2:], start=3):
                                    with ui.column().classes("items-center p-1 border rounded shadow-md"):
                                        ui.image(image_path).classes('w-[45vw] max-w-[1280px] h-auto rounded mx-auto').props('fit=contain').on('click', lambda path=image_path: self.show_full_image(path))
                                        ui.label(f"Panel {3-int(i) + 4}").classes("text-sm")

        dialog.open()

    @staticmethod
    def _dense_when_many(select):
        """The sessions list (a ui.select) condensed in its dropdown when it
        holds more than DENSE_LIST_SESSION_MIN sessions."""
        set_options = select.set_options

        def _set_options(options, *args, **kwargs):
            set_options(options, *args, **kwargs)
            if len(options) > DENSE_LIST_SESSION_MIN:
                select.props('options-dense')
            else:
                select.props(remove='options-dense')
        select.set_options = _set_options

    async def on_file_selected(self):
        self.current_session_row = None
        self._update_plan_tonight_icon()
        selection_index = None
        selected_value = self.file_list.value
        details = []

        if not selected_value or selected_value.startswith(t('select_session_for').split(' {')[0]):
            return

        self.details_files.clear()
        self.details_preview.clear()
        self.reset_preview_icons()
        self.selected_DeleteEntryInfo = None

        details_files_text = ""
        if selected_value and len(self.all_files_rows) == 1:
            selection_index = 0

        # Try to find the selected value in the options and get the corresponding index
        try:

            # Map the selected label back to the correct row index
            # remove icons
            selection_index = self.label_to_index.get(selected_value)

        except ValueError:
            print("Selected value not found")

        if selection_index is not None:

            row = self.all_files_rows[selection_index]

            self.selected_DeleteEntryInfo = BackupEntryData(
                backup_drive_id=row[20],
                dwarf_id=row[21],
                dwarf_data_id=row[0]
            )
            self.current_session_row = row
            self._update_plan_tonight_icon()   # all sessions: the chosen session's object
            self.wcs_mosaic_icon.visible = self.mode == "backup" and wcs_mosaic.tile_key(row[13], row[8]) is not None
            self.current_backup_location = row[6] if row[6] else ""
            # extract DB Values
            dwarf_data_id = row[0]
            file_path = row[1]
            exp_time = row[2]
            gainDB = row[3]
            IR_filter  = row[4]
            stacks = row[5] if row[5] is not None else 0
            backup_path = row[6]  # location from BackupDrive or USB Dwarf
            session_date = row[7]
            session_dir = row[8]
            dwarf_name = row[9]
            minTemp = row[10]
            maxTemp = row[11]
            is_favorite = row[12]  # The favorite column (0 or 1)
            init_target = row[13] if row[13] is not None else UNKNOWN
            declination = row[14]
            right_ascencion = row[15]
            _binning_raw = row[16]
            try:
                binning = int(str(_binning_raw).split("*")[0]) if _binning_raw else 1
            except Exception:
                binning = 1
            astro_object_id = row[17]
            astro_group_id = row[18]
            descriptionDB = row[19]
            # row[20]=backup_drive_id  row[21]=dwarf_id row[22]=backup_entry_id 
            dwarf_id = row[21]
            _qscore = row[23] if len(row) > 23 else None

            # display Values
            info_stack = t("restack") if is_Restacked(session_dir) else t("taken")
            star_icon = '⭐ ' if is_favorite else '☆ '
            full_path = get_Backup_fullpath (self.conn, backup_path, "", file_path, self.get_selected_dwarf_id(),
                                             skip_offline=True)
            # Its network drive disconnected: what the database knows is shown,
            # nothing read on the drive (Windows waits about 20 s, the page
            # frozen) - no folder selected, so no action on it either
            self.session_offline = not full_path
            if self.session_offline:
                full_path = os.path.join(backup_path or "", file_path)
            self.selected_path = "" if self.session_offline else os.path.dirname(full_path)
            self.current_session_full_dir = self.selected_path
            self.fg_fix_icon.visible = (self.mode == "backup" and "_WIDE_" in os.path.basename(self.selected_path).upper()
                                        and foreground_fix.can_repair(self.selected_path))
            self._show_fixed_tab()
            self._show_photometry_tab()
            print(f"Full PAth: {full_path}")
            print(f"file_path: {file_path}")
            # Store the base folder once
            self.base_folder = full_path.replace("\\", "/").rsplit(file_path.replace("\\", "/"), 1)[0]
            set_base_folder(full_path.replace("\\", "/").rsplit(file_path.replace("\\", "/"), 1)[0])
            lens = "(Wide)" if ("_WIDE_") in session_dir else "(Tele)"

            details_files_text = f"{star_icon}{info_stack} {t('with_label')} 🔭 {dwarf_name} {lens} {t("on_label")} 📅 {show_date_session(session_date)}"

            # details

            #details.append(f"Session: {session_dir}")
            details.append(f"🛰️ {t('dwarf_target')}: {init_target}")

            classified_text, descriptiondb = self.update_classified_label(astro_object_id, init_target, "", True)
            if classified_text:
                details.append(classified_text)
            details.append(f"RA: {hours_to_hms(right_ascencion)} | Dec: {deg_to_dms(declination)}")

            lens = "Wide" if ("_WIDE_") in session_dir else "Tele"
            exp = f"️{exp_time}s" if exp_time is not None else "N/A"
            gain = gainDB if gainDB is not None else "N/A"

            details.append(f"⚙️ {t('lens_label')}: {lens} | {t('exposure_label')}: {exp} | {t('gain_label')}: {gain} | {t('filter_label')}: {IR_filter}")
            if minTemp and maxTemp:
                details.append(f"{t('min_temp')}: {minTemp} | {t('max_temp')}: {maxTemp}")
            bad_icon = '❗ ' if int(stacks) < 50 else ''
            _qstr = f"  {_quality_stars(_qscore)}" if _qscore is not None else ""
            details.append(f"📊 Stacks: {bad_icon}{stacks}{_qstr}")

            self.astro_files = {} if self.session_offline else check_files(full_path)

            with self.details_files:
                label = ui.item_label(f"{details_files_text}").props('header').classes('text-bold').props('clickable').classes(f'cursor-pointer {self.get_hover_class()} transition-colors duration-200 rounded')
                # Set the tooltip text based on the favorite state
                tooltip_text = "Click to Remove from Favorites" if is_favorite else "Click to Add to Favorites"
                # Add tooltip
                label.props(f'title="{tooltip_text}"')
                # Make the label clickable to toggle favorite
                label.on('click', lambda _, eid=dwarf_data_id, lbl=label, mode=self.mode: self.toggle_favorite_ui(eid, lbl, mode))
                ui.separator()

                # Add colored details
                ui.item(f"Session: {session_dir}").classes('text-blue-800')
                with ui.row().classes('w-full gap-x-8 gap-y-0 items-center'):
                    ui.item(f"🛰️ {t('dwarf_target')}: {init_target}").classes('text-green-600')
                    if self.dso_catalog:
                        ui.button(t("identify_target"), on_click=lambda: self.on_identify_target_click(
                            DwarfData.from_row(row), descriptiondb,
                            row[22] if self.mode == "backup" and len(row) > 22 else None)).props('dense').classes('px-2 mx-4 session-btn')

                self.classified_label = ui.label().classes('text-gray-500 px-4')
                self.update_classified_label(astro_object_id, init_target, descriptiondb)

                ui.item(f"RA: {hours_to_hms(right_ascencion)} | Dec: {deg_to_dms(declination)}").classes('text-purple-600')

                lens = "Wide" if ("_WIDE_") in session_dir else "Tele"
                exp = f"{exp_time}s" if exp_time is not None else "N/A"
                exp_value = parse_exposure(exp) if exp != "N/A" else 0
                gain = gainDB if gainDB is not None else "N/A"
                with ui.row().classes('w-full gap-x-8 gap-y-0 items-center'):
                    ui.item(f"⚙️ {t('lens_label')}: {lens} | {t('exposure_label')}: {exp} | {t('gain_label')}: {gain} | {t('filter_label')}: {IR_filter}").classes('text-yellow-700')

                    if minTemp and maxTemp:
                        ui.item(f"{t('min_temp')}: {minTemp} | {t('max_temp')}: {maxTemp}").classes('text-sky-700')

                    # EQ mode of the capture (shotsInfo.json "eq", written by
                    # recent firmwares only - nothing shown without it)
                    eq_mode = _session_eq_mode(self.current_session_full_dir)
                    if eq_mode is not None:
                        ui.item(f"{t('eq_mode_label')}: {t('eq_mode_on') if eq_mode else t('eq_mode_off')}") \
                            .classes('text-teal-700' if eq_mode else 'text-orange-700')

                color = 'text-red-600' if stacks < 100 else 'text-indigo-600'
                
                # get exposure for Restacked session
                exposure_time = format_seconds_hms(exp_value * stacks)
                if is_Restacked(session_dir) and not self.session_offline:
                    if "_MOSAIC_" in full_path:
                        exposure_time = format_seconds_hms(get_total_mosaic_exposure(os.path.dirname(full_path)))
                    else:
                        fits_path = self.astro_files.get('fits')
                        if fits_path and os.path.isfile(fits_path):
                            exposure_time = format_seconds_hms(get_total_exposure(fits_path))

                _qdot = _quality_dot(_qscore) if _qscore is not None else ""
                _qstr2 = f"  {_quality_stars(_qscore)}" if _qscore is not None else ""
                # --- Session Notes + score button (need backup_entry_id) ---
                _be_id = get_backup_entry_id_by_dwarf_data(self.conn, dwarf_data_id)
                _quality_str = f" - {t('image_quality')} {_qdot} {_qstr2}" if self.mode != "dwarf" else ""
                # Star size measured on the stacked FITS (tools/quality_scan.py): why a
                # long session can score low. Columns missing before the first scoring.
                if _quality_str and _be_id:
                    try:
                        _f = self.conn.execute(
                            "SELECT focus_fwhm_arcsec, focus_roundness FROM SessionQuality WHERE backup_entry_id = ?",
                            (_be_id,)).fetchone()
                        if _f and _f[0]:
                            _quality_str += f" | FWHM {_f[0]:.1f}\" r={_f[1]:.2f}"
                    except Exception:
                        pass
                with ui.row().classes('w-full gap-x-8 gap-y-0 items-center'):
                    ui.item(f"📊 {stacks} {t('stacked_shots') if stacks > 1 else t('stacked_shots_one')} {exposure_time}{_quality_str}").classes(color)
                    if not _qscore and _be_id and self.mode != "dwarf":
                        ui.button(t("score_session_btn"), on_click=lambda: self._score_current_object()).props('dense').classes('px-2 mx-4 session-btn')
                    # Its score cleared; hidden from the Sky Map / shown again
                    # (user-requested Oct 2026: only the best session on the map)
                    if _qscore and _be_id and self.mode != "dwarf":
                        ui.button(icon="backspace", on_click=lambda eid=_be_id: self._clear_score(eid)) \
                            .props('flat round dense size=sm color=grey').tooltip(t("score_clear"))
                    if _be_id and self.mode != "dwarf" and sky_map_hidden.is_solved(self.conn, "backup", _be_id):
                        _hidden = sky_map_hidden.is_hidden(self.conn, "backup", _be_id)
                        _sky_btn = ui.button(icon='visibility_off' if _hidden else 'travel_explore') \
                            .props('flat round dense size=sm color=grey') \
                            .tooltip(t("sky_map_unhide") if _hidden else t("sky_map_hide"))
                        _sky_btn.on_click(lambda eid=_be_id, b=_sky_btn: self._toggle_sky_map_hidden(eid, b))

                # --- Dark match badge ---
                if dwarf_id and exp_time and gainDB:
                    try:
                        _dark = find_matching_darks(
                            self.conn,
                            dwarf_id = dwarf_id,
                            exp_s    = parse_exposure(f"{exp_time}s") if exp_time is not None else 0.0,
                            gain     = int(gainDB),
                            binning  = binning,
                            min_temp = int(minTemp) if minTemp is not None else None,
                            max_temp = int(maxTemp) if maxTemp is not None else None,
                            cam_name = "cam_1" if "_WIDE_" in str(session_dir or "").upper() else "cam_0",
                            session_date = session_date,
                            session_firmware = folder_firmware(self.selected_path),
                        )
                        # DWARF_DARK raw darks without their CALI_FRAME master
                        _legacy = f" {t('darks_legacy')}" if _dark.get("legacy") else ""
                        if _dark["status"] == "matched":
                            ui.item(f"🎯 {_dark['count']} {t('darks_matched_range')}{_legacy}").classes('text-green-600')
                        elif _dark["status"] == "partial":
                            ui.item(f"🎯 {_dark['count']} {t('darks_matched_closest')}{_legacy}").classes('text-orange-500')
                        else:
                            ui.item(t("no_darks_found")).classes('text-red-500')
                    except Exception as _e:
                        print(f"[dark match] {_e}")

                # --- Repair badge ---
                if dwarf_id:
                    repair_row = get_dwarf_session_error_by_dir(self.conn, dwarf_id, session_dir)
                    # A capture that ended badly: its stacked.jpg but no stacked
                    # FITS (user-asked Oct 2026: not in the Dwarf's Album though
                    # shown here) - said, with the way to repair it
                    from api.session_repair import missing_stack
                    failed_capture = (repair_row["status"] == "ERROR") if repair_row else (
                        not self.session_offline and "_MOSAIC_" not in session_dir.upper() and missing_stack(os.path.dirname(full_path)))
                    if failed_capture:
                        with ui.item():
                            with ui.row().classes("items-center gap-2"):
                                ui.badge(t("failed_capture_badge"), color="red").classes("text-sm")
                                ui.label(t("failed_capture_hint")).classes("text-xs text-gray-500")
                                ui.button(t("failed_capture_repair"), icon="build", on_click=lambda d=dwarf_id, sd=session_dir:
                                          ui.navigate.to(f"/Mosaic?{urlencode({'DwarfId': d, 'mode': 'Repair', 'failed': sd})}")
                                          ).props("dense flat no-caps size=sm")
                    if repair_row and repair_row["status"] == "REPAIRED":
                        with ui.item():
                            with ui.row().classes("items-center gap-2"):
                                ui.badge("🔧 REPAIRED", color="green").classes("text-sm")
                                if repair_row["session_dir_master"]:
                                    ui.item(f"Repaired from: {repair_row['session_dir_master']}").classes("text-xs text-gray-500")

                # --- Merge in progress badge (from repairInfo.json on disk) ---
                repair_info_path = os.path.join(os.path.dirname(full_path), "repairInfo.json")
                if not self.session_offline and os.path.exists(repair_info_path):
                    try:
                        import json as _json
                        with open(repair_info_path, "r", encoding="utf-8") as _f:
                            repair_info = _json.load(_f)
                        if repair_info.get("type") == "MERGE":
                            sessions_list = repair_info.get("sessions", [])
                            with ui.item():
                                with ui.row().classes("items-center gap-2"):
                                    ui.badge("🔀 MERGE IN PROGRESS", color="orange").classes("text-sm")
                                with ui.column().classes("gap-0 ml-2"):
                                    ui.label(t("sessions_merged")).classes("text-xs text-gray-500")
                                    for s in sessions_list:
                                        ui.label(f"  • {s}").classes("text-xs font-mono text-gray-600")
                    except Exception:
                        pass

                # add Mosaic Panel Info
                #for data_detail in details:
                #   ui.item(data_detail)

                # --- Session Notes ---
                if _be_id:
                    with ui.item():
                        session_notes_widget(self.conn, backup_entry_id=_be_id)

            self.preview_image_path = full_path
            await self.update_preview(full_path)
            if self.current_session_row is not row:
                return   # another session chosen meanwhile
            self.update_preview_icons()

    def on_identify_target_click(self, dwarf_data: DwarfData, descriptiondb, backup_entry_id=None):
        #dwarf_data = DwarfData.from_row(row)
        #dwarf_data_id = row[0]
        #target = row[13]
        #dec = row[14]
        #ra = row[15]
        #astro_object_id = row[17]
        #astro_group_id = row[18]

        on_done = lambda: self.update_classified_label(dwarf_data.astro_object_id, dwarf_data.target, "")
        show_unknown_target_dialog(self.conn, dwarf_data, self.dso_catalog, False, on_done,
                                   solve_entry=("backup", backup_entry_id) if backup_entry_id else None)

    # Function to update classified label
    def update_classified_label(self, object_id, target, descriptiondb = "", text_only = False):
        classified = ""
        classified_text = ""
        print(f"object_id: {object_id} target: {target} descriptiondb: {descriptiondb}")
        if not descriptiondb:
            descriptiondb = get_astro_object_description(self.conn, object_id)
        if descriptiondb and descriptiondb != self.selected_object_description and descriptiondb != target:
            classified = descriptiondb
        elif self.selected_object_description and self.selected_object_description != target and self.selected_object_description != ALL_SESSIONS:
            classified = self.selected_object_description.rsplit(" [")[0]

        # Update the label text or text
        if classified:
            classified_text = f"{t('classified_as')} {classified}"

        if not text_only and self.classified_label:
            self.classified_label.set_text(classified_text)

        return classified_text, descriptiondb

    def get_hover_class(self):
        return 'hover:bg-gray-700' if app.storage.user.get('ui_mode', 0) == 'dark' else 'hover:bg-gray-300'

    def toggle_favorite_ui_label(self, entry_id, label_element, mode, select_index, update = False):

        # Call the API function directly
        new_favorite = toggle_favorite(self.conn, entry_id, mode)
        
        # Update the favorite data row_file UI based on the new state
        self.all_files_rows[select_index][12] = new_favorite
        # Update the UI based on the new state
        star_icon = '⭐ ' if new_favorite else '☆ '
        label_text = label_element.text.split(' ', 1)[1]  # Remove existing star
        label_element.set_text(f"{star_icon}{label_text}")
        # Set the tooltip text based on the favorite state
        tooltip_text = "Click to Remove from Favorites" if new_favorite else "Click to Add to Favorites"
        # Add tooltip
        label_element.props(f'title="{tooltip_text}"')
        #label_element.classes('text-yellow-500' if new_favorite else 'text-gray-400')
        if update:
            label_element.update()
        ui.notify(t("favorite_updated"), type="positive")

        return new_favorite

    def toggle_favorite_ui(self, entry_id, label_element, mode):
        selected_value = self.file_list.value

        if not selected_value:
            return

        # Do update only the label if only one option
        if len(self.file_list.options) <= 1:
            self.toggle_favorite_ui_label(entry_id, label_element, mode, 0, True)
            return

        # Get the selected Index on the list
        # the index begin at 0, but "Select a session" use it 
        selection_index = self.label_to_index.get(selected_value)

        # Call the API function directly
        new_favorite = self.toggle_favorite_ui_label(entry_id, label_element, mode, selection_index, True)

        # Build new label with star icon
        star_icon = '⭐ ' if new_favorite else '☆ '
        select_text = selected_value.split(' ', 1)[-1]  # Remove old star if any
        new_select_text = f"{star_icon}{select_text}"

        # Update mapping
        options = list(self.file_list.options)
        if selection_index is not None:
            # Add zero-width suffix if needed
            count = 0
            while new_select_text in self.label_to_index:
                count += 1
                new_select_text = new_select_text + ("\u200b" * count)

            self.label_to_index[new_select_text] = selection_index

            # Update the options list
            # need to add +1 to the selected Index
            # the index begin at 0, but not included "Select a session"
            options[selection_index+1] = new_select_text
            self.file_list.set_options(options, value=new_select_text)

    async def update_preview(self, preview_image_path ):
        details_preview = []
        self.details_preview.clear()
        self.preview_image_type = get_extension(preview_image_path)
        self.preview_image_path = preview_image_path
        self._preview_request = None   # a conversion still running is dropped

        if self.session_offline:
            self.nb_fits_files = self.nb_failed_fits_files = None
            self.nb_tiff_files = self.nb_failed_tiff_files = None
            self.nb_trash_frames = 0
            self.fullscreen_image.visible = False
            self.preview_image.visible = False
            drive = os.path.splitdrive(preview_image_path)[0]
            self.no_image_label.text = t('explore_drive_offline', drive=drive)
            with self.details_preview:
                ui.item_label(t('explore_drive_offline', drive=drive)).props('header').classes('text-red-600 text-bold p-4')
                ui.item(f"{t('filename')}: {preview_image_path}").classes('text-sm py-0 min-h-0 leading-tight')
                self.get_details_presence_label(preview_image_path, "")
            return

        # convert Fits for preview
        self._preview_request = request = object()
        if self.preview_image_path.lower().endswith('.fits'):
            # A few seconds: not the previous session's image meanwhile
            self.preview_image.visible = False
            self.fullscreen_image.visible = False
            self.no_image_label.text = t('loading')
        preview_image_path = await self.set_preview(self.preview_image_path)
        if self._preview_request is not request:
            return   # another preview asked during the conversion: that one is shown
        file_path = get_file_path(preview_image_path, self.base_folder)

        size_dir_kb = None
        size_dir_mb = None
        size_kb = None
        size_mb = None
        self.nb_fits_files = None
        self.nb_failed_fits_files = None
        self.nb_tiff_files = None
        self.nb_failed_tiff_files = None
        self.nb_trash_frames = 0
        restacked_session = False
        size_dir_bytes = None
        try:
            directory = os.path.dirname(self.preview_image_path)
            restacked_session = is_Restacked(os.path.basename(directory))
            size_dir_bytes = get_directory_size(directory)
            size_dir_kb = size_dir_bytes / 1024
            size_dir_mb = size_dir_kb / 1024
            size_kb = os.path.getsize(self.preview_image_path) / 1024
            size_mb = size_kb / 1024
            self.nb_fits_files = count_fits_files(directory)
            self.nb_failed_fits_files = count_failed_fits_files(directory)
            self.nb_tiff_files = count_tiff_files(directory)
            self.nb_failed_tiff_files = count_failed_tiff_files(directory)
            # Frames deleted from a backup copy, waiting in its trash (components/frame_review.py)
            self.nb_trash_frames = frame_review.trash_count(directory)

            # Store size in SessionQuality if not already stored
            be_id = self.current_session_row[22] if self.current_session_row else None

            if be_id and size_dir_bytes is not None:
                existing = get_folder_size_bytes(self.conn, be_id)
                if not existing or existing[0] is None:
                    insert_session_quality_folder_data(self.conn, be_id, size_dir_bytes)

        except FileNotFoundError:
            print("File not found")
            pass
        except Exception as e:
            print(f"Unexpected error: {e}")
            size_dir_kb = None
            size_dir_mb = None
            size_kb = None
            size_mb = None

        details_fits_files = ""
        details_failed_fits_files = ""
        details_tiff_files = ""
        details_failed_tiff_files = ""
        details_directory_size = ""
        details_size_file = ""

        if self.nb_fits_files is not None and self.nb_fits_files == 1:
            details_fits_files = f" - {t('found_one_fits')}"
        if self.nb_fits_files is not None and self.nb_fits_files > 1:
            details_fits_files = f" - {self.nb_fits_files} {t('found_fits_images')}"
        if self.nb_failed_fits_files is not None and self.nb_failed_fits_files == 1:
            details_failed_fits_files = f" - Found one failed image on the disk"
        if self.nb_failed_fits_files is not None and self.nb_failed_fits_files > 1:
            details_failed_fits_files = f" - {self.nb_failed_fits_files} {t('found_failed_images')}"

        if self.nb_tiff_files is not None and self.nb_tiff_files == 1:
            details_tiff_files = f" - Found one tiff image on the disk"
        if self.nb_tiff_files is not None and self.nb_tiff_files > 1:
            details_tiff_files = f" - Found {self.nb_tiff_files} tiff images on the disk"
        if self.nb_failed_tiff_files is not None and self.nb_failed_tiff_files == 1:
            details_failed_tiff_files = f" - Found one failed image on the disk"
        if self.nb_failed_tiff_files is not None and self.nb_failed_tiff_files > 1:
            details_failed_tiff_files = f" - Found {self.nb_failed_tiff_files} failed images on the disk"

        if size_dir_kb is not None and size_dir_mb < 2:
            details_directory_size = f"{t('directory_size')}: {size_dir_kb:.2f} KB"
        if size_dir_kb is not None and size_dir_mb >= 2:
            details_directory_size = f"{t('directory_size')}: {size_dir_mb:.2f} MB"

        # The frames left on the disk (some deleted after a review): their total
        # exposure, next to the Dwarf's own stacked count - nothing written
        # (user-asked Nov 2026: the session's quality at a glance)
        details_exposure_on_disk = ""
        try:
            exp_s = parse_exposure(f"{self.current_session_row[2]}s") if self.current_session_row else 0
        except (TypeError, IndexError):
            exp_s = 0
        if self.nb_fits_files and exp_s and not restacked_session:
            details_exposure_on_disk = " - " + t("exposure_on_disk", total=format_seconds_hms(self.nb_fits_files * exp_s),
                                                 count=self.nb_fits_files, exp=f"{exp_s:g}")

        _dir_line = (f"{details_directory_size}{details_fits_files}{details_exposure_on_disk}"
                     f"{details_failed_fits_files}{details_tiff_files}{details_failed_tiff_files}")
        if _dir_line:
            details_preview.append(_dir_line.removeprefix(" - "))

        if size_kb is not None and size_mb < 2:
            details_size_file = f"{t('size_label')}: {size_kb:.2f} KB"
        if size_kb is not None and size_mb >= 2:
            details_size_file = f"{t('size_label')}: {size_mb:.2f} MB"
        if size_kb is not None:
            details_preview.append(f"{t('filename')}: {self.preview_image_path} [{details_size_file}]")
        else:
            details_preview.append(f"{t('filename')}: {self.preview_image_path}")
        print(self.preview_image_path)

        # Check if the file is an image
        if not self.preview_image_path:
            self.fullscreen_image.visible = False
            self.preview_image.visible = False
            self.no_image_label.text = t('explore_image_missing')
            details_preview.append(f"Image File Path is empty - Preview is disable")

        elif not os.path.isfile(self.preview_image_path):
            self.fullscreen_image.visible = False
            self.preview_image.visible = False
            # Drive / folder not available; on the Dwarf, most likely not connected
            self.no_image_label.text = t('explore_image_unreachable_dwarf' if self.mode == "dwarf"
                                         else 'explore_image_unreachable', path=self.preview_image_path)
            details_preview.append(f"Image File is not reachable - Preview is disable")

        elif file_path.lower().endswith(('.jpg', '.jpeg', '.png', '.tiff')):
            # To show a local file, we need to serve it. Quick way:
            #url_path = f'/preview/{quote(file_path.replace("\\", "/"))}'
            url_path = build_preview_url(file_path)
            self.preview_image.visible = True
            self.preview_image.source = url_path
            self.fullscreen_image.visible = True
            self.fullscreen_image.source = url_path

        else:
            self.preview_image.visible = False
            self.no_image_label.text = t('explore_image_missing')

        with self.details_preview:
            if not self.mode == "backup" and is_path_local_dwarf_dir(preview_image_path):
                ui.item(f"DWARF device not connected. Using offline session archive").props('header').classes('text-bold').classes('text-red-600')

            toggle = ui.toggle({True: t('show_details'), False: t('hide_details')}, value=True).classes("m-4")

            with ui.column().classes('gap-1').bind_visibility_from(toggle, 'value'):

                # wraps on a phone: flex-nowrap squeezed the labels and buttons letter by letter
                with ui.row().classes("w-full justify-center items-center flex-wrap gap-x-4 gap-y-2 my-2"):
                    if "_MOSAIC_" in file_path:
                        panels = get_mosaic_panels(os.path.dirname(self.preview_image_path))
                        if len(panels) > 1:
                            ui.label(f'📦 {len(panels)} {t("panels_found")}').classes('text-base whitespace-nowrap')

                            # --- Mosaic layout / scale info (from shotsInfo.json) ---
                            mosaic_dir = os.path.dirname(self.preview_image_path)
                            # load_mosaic_info() expects an image path shaped like
                            # MOSAIC_DIR/Panel_x/xxx.png (it walks up 2 levels to find
                            # shotsInfo.json), so we build a fake sub-path pointing at
                            # our known mosaic_dir.
                            fake_panel_image_path = os.path.join(mosaic_dir, "Panel_1", "dummy.png")
                            mosaic_info = load_mosaic_info(fake_panel_image_path)
                            if mosaic_info:
                                view_cols = mosaic_info.get("viewCols")
                                view_rows = mosaic_info.get("viewRows")
                                view_scale_x = mosaic_info.get("viewScaleX")
                                view_scale_y = mosaic_info.get("viewScaleY")
                                if view_cols is not None and view_rows is not None:
                                    layout_txt = f'🧩 {view_cols} × {view_rows}'
                                    if view_scale_x is not None and view_scale_y is not None:
                                        layout_txt += f'  —  {t("mosaic_scale")}: {view_scale_x} × {view_scale_y}'
                                    ui.label(layout_txt).classes('text-sm whitespace-nowrap')

                            ui.button(t("show_mosaic_gallery"), on_click=lambda: self.open_gallery_dialog(os.path.dirname(self.preview_image_path),panels))

                        panels_png = get_mosaic_panels(os.path.dirname(self.preview_image_path), img_type="png")
                        panels_fits = get_mosaic_panels(os.path.dirname(self.preview_image_path), img_type="fits")
                        if len(panels_png) > 1:
                            ui.button(t("create_mosaic"), on_click=lambda: self.create_and_show_panorama(os.path.dirname(self.preview_image_path),panels, panels_png, panels_fits))

                for data_detail in details_preview:
                    ui.item(data_detail).classes('text-sm py-0 min-h-0 leading-tight')

                if self.nb_trash_frames:
                    with ui.row().classes("items-center gap-2 pl-4"):
                        ui.icon("delete").classes("text-orange-8")
                        ui.label(t("trash_in_session", count=self.nb_trash_frames)).classes("text-sm text-orange-8")
                        ui.button(t("trash_view"), icon="visibility", on_click=self._open_frame_trash) \
                            .props("flat dense no-caps")
                        ui.button(t("trash_empty_btn"), icon="delete_forever", on_click=self._empty_frame_trash) \
                            .props("flat dense no-caps color=negative")

            if not restacked_session and (self.nb_fits_files is None or self.nb_fits_files == 0):
                ui.item_label(t("no_fits_on_disk")).classes("text-red-600").classes("pl-4 pr-4 pb-4").props('header').classes('text-bold')
            self.get_details_presence_label(self.preview_image_path, file_path)

    def _presence_header(self, text: str, url: str | None, extra: str = ""):
        """The "available on" line, with View: the session opened in Explore
        on that copy - the Dwarf's from a backup, the backup from the Dwarf
        (user-requested Oct 2026)."""
        with ui.row().classes(f"items-center gap-2 no-wrap pl-4 pr-4 {extra}") as row:
            ui.item_label(text).classes("text-green-600 text-bold").props('header').classes('p-0')
            if url:
                ui.button(t("explore_view_copy"), icon="open_in_new", on_click=lambda: ui.navigate.to(url)) \
                    .props("flat dense no-caps color=positive").tooltip(t("explore_view_copy_tip"))
        return row

    @staticmethod
    def _dwarf_copy_url(result_on_dwarf) -> str | None:
        """get_session_present_in_Dwarf's row -> its Explore page, Dwarf mode."""
        if not result_on_dwarf or len(result_on_dwarf) < 5 or not result_on_dwarf[4]:
            return None
        return f"/Explore/?DwarfId={result_on_dwarf[0]}&mode=dwarf&SessionId={result_on_dwarf[4]}&only_already_backed=1"

    @staticmethod
    def _backup_copy_url(result_on_backup) -> str | None:
        """get_session_present_in_backupDrive's row -> its Explore page, Backup mode."""
        if not result_on_backup or len(result_on_backup) < 7 or not result_on_backup[5]:
            return None
        url = f"/Explore/?BackupDriveId={result_on_backup[0]}&SessionId={result_on_backup[5]}&mode=backup"
        return url + (f"&DwarfId={result_on_backup[6]}" if result_on_backup[6] else "")

    def get_details_presence_label(self, preview_image_path: str, file_path):
        self.path_result_on_dwarf = None
        self.path_result_on_backupDrive = None
        self.session_backed_up = False
        if preview_image_path:
            session_dir = os.path.basename(os.path.dirname(preview_image_path))

            if self.mode == "backup":
                result_on_Dwarf = get_session_present_in_Dwarf(self.conn, session_dir)
                print(f"result_on_Dwarf: {result_on_Dwarf}")
                if result_on_Dwarf:
                    dwarf_full_path = get_Backup_fullpath (self.conn, result_on_Dwarf[2], "", result_on_Dwarf[3], self.get_selected_dwarf_id(),
                                                           skip_offline=True)   # "": its drive doesn't answer
                    print(f"dwarf_full_path: {dwarf_full_path}")
                    if is_path_local_dwarf_dir(dwarf_full_path):
                        return {
                            self._presence_header(f"DWARF device not connected. Actually available on offline session archive for {result_on_Dwarf[1]}", self._dwarf_copy_url(result_on_Dwarf), "pb-4"),
                            ui.label(f"{os.path.dirname(dwarf_full_path)}") \
                            .on('click', lambda: self.open_folder(os.path.dirname(dwarf_full_path))) \
                            .classes("text-green-600 pl-4 pr-4 pb-4 cursor-pointer hover:underline")
                        }
                    elif dwarf_full_path and os.path.isdir(os.path.dirname(dwarf_full_path)):
                        self.path_result_on_dwarf = os.path.dirname(dwarf_full_path)
                        return {
                            self._presence_header(f"Actually available on {result_on_Dwarf[1]}", self._dwarf_copy_url(result_on_Dwarf), "pb-4"),
                            ui.label(f"{os.path.dirname(dwarf_full_path)}") \
                            .on('click', lambda: self.open_folder(os.path.dirname(dwarf_full_path))) \
                            .classes("text-green-600 pl-4 pr-4 pb-4 cursor-pointer hover:underline")
                        }
                    else:
                        return {
                            self._presence_header(f"Actually available on {result_on_Dwarf[1]}", self._dwarf_copy_url(result_on_Dwarf), "pb-4")
                        }
            else:
                result_on_backupDrive = get_session_present_in_backupDrive(self.conn, session_dir)
                # Frames deleted from the Dwarf: into the backup copy's trash (_frame_review)
                self.session_backed_up = bool(result_on_backupDrive)

                if result_on_backupDrive:
                    backup_full_path = get_Backup_fullpath(
                        self.conn, 
                        result_on_backupDrive[2],
                        "",
                        result_on_backupDrive[4],
                        skip_offline=True
                    )
                    if not backup_full_path:   # its network drive doesn't answer: the path only
                        backup_full_path = os.path.join(result_on_backupDrive[2] or "", result_on_backupDrive[4])
                    elif os.path.isdir(os.path.dirname(backup_full_path)):
                        self.path_result_on_backupDrive = os.path.dirname(backup_full_path)
                    return {
                        self._presence_header(t("backup_available_on"), self._backup_copy_url(result_on_backupDrive)),
                        ui.label(f"{os.path.dirname(backup_full_path)}") \
                        .on('click', lambda: self.open_folder(os.path.dirname(backup_full_path))) \
                        .classes("text-green-600 pl-4 pr-4 pb-4 cursor-pointer hover:underline")
                    }
        return ui.item_label("")

    def reset_preview_icons(self):
        self.show_gallery_icon.disable()
        self.show_gallery_icon.visible = False
        self.open_folder_icon.disable()
        self.fullscreen_icon.disable()
        self.fullscreen_icon.visible = False
        self.backup_session_icon.disable()
        self.backup_session_icon.visible = False
        self.delete_session_icon.disable()
        self.delete_session_icon.visible = False
        self.score_session_icon.visible = False
        self.siril_json_icon.visible = False
        if getattr(self, "photometry_auto_icon", None):
            self.photometry_auto_icon.visible = False
        self.action_fits_files_icon.disable()
        if self.linked_manual_session_icon:
            self.linked_manual_session_icon.visible = False
        if getattr(self, "frame_review_icon", None):
            self.frame_review_icon.visible = False
        if getattr(self, "wcs_mosaic_icon", None):
            self.wcs_mosaic_icon.visible = False
        if getattr(self, "fg_fix_icon", None):
            self.fg_fix_icon.visible = False
        if getattr(self, "tab_fixed", None):
            self._show_fixed_tab(None)
        if getattr(self, "tab_photometry", None):
            self._show_photometry_tab(None)
        self.selected_path = ""
        self.current_session_row = None
        # Delete old icons from UI
        for icon in self.preview_icons.values():
            icon.delete()
        self.preview_icons.clear()

    def update_gallery_icon(self):
        with self.icon_row:
            if not self.show_gallery_icon:
                self.show_gallery_icon = ActionIcon(t("show_gallery"), "collections", lambda: self.show_gallery())
            if len(self.all_files_rows) > 1 and not self.selected_path and self.test_slideshow_image_data():
                self.show_gallery_icon.visible = True
                self.show_gallery_icon.enable()
            else:
                self.show_gallery_icon.visible = False
                self.show_gallery_icon.disable()

            if len(self.all_files_rows) > 1 and not self.selected_path and self.mode != "dwarf":
                self.score_session_icon.visible = True
            else:
                self.score_session_icon.visible = False

            # Siril JSON button — shown in backup mode when a session is selected OR multi-selected
            if hasattr(self, 'siril_json_icon') and self.siril_json_icon:
                if self.mode == "backup":
                    print(f" selected_path: {self.selected_path}")
                    if len(self.all_files_rows) > 1:
                        # Multi-selection → megastack mode
                        self.siril_json_icon.visible = True
                        self.siril_json_icon.enable()
                    else:
                        self.siril_json_icon.visible = False
                        self.siril_json_icon.disable()
                else:
                    self.siril_json_icon.visible = False
                    self.siril_json_icon.disable()

    def update_preview_icons(self):
        with self.icon_row:
            if not self.open_folder_icon:
                self.open_folder_icon = ActionIcon(t("open_folder_icon"), "folder_open", lambda: self.open_folder())
            elif self.selected_path and path_isdir(self.selected_path):
                self.open_folder_icon.enable()
            else:
                self.open_folder_icon.disable()

            if not self.fullscreen_icon:
                self.fullscreen_icon = ActionIcon(t("show_fullscreen_img"), "fullscreen", self.image_dialog.open)
            elif self.selected_path and path_isdir(self.selected_path):
                self.fullscreen_icon.visible = True
                self.fullscreen_icon.enable()
            else:
                self.fullscreen_icon.visible = False
                self.fullscreen_icon.disable()

            # Delete any existing format icons before recreating them
            for icon in self.preview_icons.values():
                icon.delete()
            self.preview_icons.clear()

            for fmt, path in self.astro_files.items():
                using = (
                    fmt not in {"thumbnail", "zip"} 
                )
                exists = (
                    path is not None 
                    and os.path.isfile(path)
                )
                if using:
                    icon = ui.image(f'image/image-{fmt}.png').classes(
                        'w-16 h-16 cursor-pointer hover:opacity-80' if exists else 'w-16 h-16 opacity-30'
                    ).tooltip(f"{fmt.upper()} {'available' if exists else 'missing'}")

                    if exists:
                        icon.on('click', lambda e, p=path: self.update_preview(p))
                    self.preview_icons[fmt] = icon

            if not self.backup_session_icon:
                self.backup_session_icon = ActionIcon(t("backup_session"), "backup", lambda: self._navigate_backup())

            # If multi-sessions are checked AND conditions match
            has_multi = (
                bool(self.selected_sessions_multi)
                and (
                    (
                        self.mode != "backup"
                        and bool(self.only_on_dwarf and self.only_on_dwarf.value)
                        and bool(self.get_selected_dwarf_id())
                    ) or (
                        self.mode == "backup"
                        and bool(self.only_on_backup and self.only_on_backup.value)
                        and bool(self.BackupDriveId)
                        and bool(self.get_selected_dwarf_id())
                    )
                )
            )
            if has_multi:
                self.backup_session_icon.visible = False
                self.backup_session_icon.disable()
                if self.transfer_multi_btn:
                    self.transfer_multi_btn.visible = True
                    self.transfer_multi_btn.enable()
            else:
                if self.transfer_multi_btn:
                    self.transfer_multi_btn.visible = False
                    self.transfer_multi_btn.disable()
                # Refresh from DB so newly added drives are detected
                self.backup_options = get_backupDrive_Names(self.conn)
                has_backup_drives = bool(self.backup_options)
                if self.mode != "backup" and self.only_on_dwarf.value and self.selected_path:
                    if has_backup_drives:
                        self.backup_session_icon.set_text(t("backup_session_label"))
                        self.backup_session_icon.icon = "backup"
                        self.backup_session_icon.visible = True
                        self.backup_session_icon.enable()
                    else:
                        # No backup drive configured — show hint button instead
                        self.backup_session_icon.set_text(t("no_backup_drive"))
                        self.backup_session_icon.icon = "cloud_off"
                        self.backup_session_icon.visible = True
                        self.backup_session_icon.enable()
                elif self.mode == "backup" and self.BackupDriveId and self.only_on_backup.value and self.selected_path:
                    self.backup_session_icon.set_text(t("restore_session_label"))
                    self.backup_session_icon.icon = "settings_backup_restore"
                    self.backup_session_icon.visible = True
                    self.backup_session_icon.enable()
                else:
                    self.backup_session_icon.visible = False
                    self.backup_session_icon.disable()

            # Siril JSON button — shown in backup mode when a session is selected OR multi-selected
            if hasattr(self, 'siril_json_icon') and self.siril_json_icon:
                print(f" all_files_rows: {self.all_files_rows}")
                print(f" selected_path: {self.selected_path}")

                if self.mode == "backup" and self.selected_path:
                    # siril mode
                    self.siril_json_icon.visible = True
                    self.siril_json_icon.enable()
                else:
                    self.siril_json_icon.visible = False
                    self.siril_json_icon.disable()
            if getattr(self, "photometry_auto_icon", None):
                # One session, not a mosaic
                self.photometry_auto_icon.visible = bool(
                    self.mode == "backup" and self.selected_path and "_MOSAIC_" not in str(self.selected_path).upper())

            if not self.delete_session_icon:
                self.delete_session_icon = ActionIcon(t("delete_session"), "delete", lambda: self.delete_directory(), danger=True).classes('ml-4')
            elif self.mode == "backup" and self.selected_path and path_isdir(self.selected_path):
                self.delete_session_icon.visible = True
                self.delete_session_icon.enable()
            else:
                self.delete_session_icon.visible = False
                self.delete_session_icon.disable()

            # Show the "View linked Manual session" button only in backup mode when
            # at least one ManualSessionEntry references the current BackupEntry.
            if not self.linked_manual_session_icon:
                self.linked_manual_session_icon = ActionIcon(
                    t("view_linked_manual"), "link", self.navigate_to_linked_manual_session)

            if (
                self.mode == "backup"
                and self.selected_path
                and self.selected_DeleteEntryInfo
                and self.selected_DeleteEntryInfo.backup_drive_id
                and self.selected_DeleteEntryInfo.dwarf_id
                and self.selected_DeleteEntryInfo.dwarf_data_id
                and has_related_manual_sessions(
                    self.conn,
                    self.selected_DeleteEntryInfo.backup_drive_id,
                    self.selected_DeleteEntryInfo.dwarf_id,
                    self.selected_DeleteEntryInfo.dwarf_data_id,
                )
            ):
                self.linked_manual_session_icon.visible = True
                self.linked_manual_session_icon.enable()
                # Disabel delete also
                self.delete_session_icon.visible = False
                self.score_session_icon.visible = False
                self.delete_session_icon.disable()
            else:
                self.linked_manual_session_icon.visible = False
                self.linked_manual_session_icon.disable()

            if not self.action_fits_files_icon:
                self.action_fits_files_icon = ActionIcon("", "cleaning_services", lambda: self.cleanup_fits())
            elif self.mode != "backup" and self.only_on_backup.value and self.selected_path and path_isdir(self.selected_path):
                print(f"nb fits files: {self.nb_fits_files}")
                print(f"nb_failed fits files: {self.nb_failed_fits_files}")
                if (self.nb_fits_files and self.nb_fits_files > 0) or (self.nb_failed_fits_files and self.nb_failed_fits_files > 0):
                    print(f"Clean UP FITS files")
                    # FITS exist → allow cleanup
                    self.cleanup_fits_files_action = True
                    self.restore_needs_usb = False
                    self.action_fits_files_icon.props("color=primary")
                    self.action_fits_files_icon.text = "🧹 Cleanup FITS"
                    self.action_fits_files_icon.icon = "cleaning_services"
                    self.action_fits_files_icon.visible = True
                    self.action_fits_files_icon.enable()
                else:
                    # No FITS — allow restore from backup, but not for RESTACKED sessions
                    # (RESTACKED only has stacked-16_*.fits, no raw FITS to restore)
                    session_dir = os.path.basename(os.path.normpath(self.selected_path))
                    if is_Restacked(session_dir):
                        self.action_fits_files_icon.visible = False
                        self.action_fits_files_icon.disable()
                    else:
                        print(f"Restore UP FITS files")
                        self.cleanup_fits_files_action = False
                        # The Dwarf's local copy, not the Dwarf: restoring there
                        # doesn't put the FITS back on the Dwarf (a megastack needs
                        # them there) - explained on a click instead (a disabled
                        # button shows no tooltip)
                        self.restore_needs_usb = is_path_local_dwarf_dir(self.selected_path)
                        if self.restore_needs_usb:
                            self.action_fits_files_icon.text = t("restore_fits_usb_needed")
                            self.action_fits_files_icon.icon = "usb"
                            self.action_fits_files_icon.props("color=grey")
                        else:
                            self.action_fits_files_icon.text = "♻️ Restore FITS"
                            self.action_fits_files_icon.icon = "restore_page"
                            self.action_fits_files_icon.props("color=primary")
                        self.action_fits_files_icon.visible = True
                        self.action_fits_files_icon.enable()
            else:
                self.action_fits_files_icon.visible = False
                self.action_fits_files_icon.disable()

            self._update_frame_review_icon()

    async def set_preview(self, path: str):
        if path.lower().endswith('.fits'):
            path = await run.io_bound(generate_fits_preview,path)
        return path

    def test_slideshow_image_data(self):

        # --- slideshow ---
        self.current_file_index = 0
        self.slideshow_image_data = []
        self.slideshow_image_full = False

        for idx, row in enumerate(self.all_files_rows):
            # extract DB Values
            file_path = row[1]
            exp_time = row[2]
            gainDB = row[3]
            IR_filter  = row[4]
            stacks = row[5] if row[5] is not None else 0
            backup_path = row[6]  # location from BackupDrive or USB Dwarf
            session_date = row[7]
            session_dir = row[8]
            dwarf_name = row[9]
            descriptionDB = row[19]

            lens = "(W) " if ("_WIDE_") in session_dir else ""
            exp = f"{exp_time}s" if exp_time is not None else "N/A"
            exp_value = parse_exposure(exp) if exp != "N/A" else 0
            gain = gainDB if gainDB is not None else "N/A"
            astro_filter = f"{IR_filter}" if IR_filter else "No Filter"

            info_stack = t("restack") if is_Restacked(session_dir) else t("taken")
            details_session = f"⚙️ Exp {exp}, Gain {gain}, {astro_filter} 📊 Stacks {stacks}"

            full_path = get_Backup_fullpath (self.conn, backup_path, "", file_path, self.get_selected_dwarf_id(),
                                             skip_offline=True)
            base_folder = full_path.replace("\\", "/").rsplit(file_path.replace("\\", "/"), 1)[0]
            object_name,_ =  get_name_object(descriptionDB)

            url_path = build_preview_url(file_path)
            if os.path.exists(full_path):
                self.slideshow_image_data.append({
                    "url": url_path,
                    "object_name": object_name or "Unknown Object",
                    "dwarf_name": dwarf_name or "Unknown Device",
                    "session_date": show_date_session(session_date),
                    "type_session": info_stack,
                    "details_session": details_session,
                    "file_path": full_path,
                    "base_folder": base_folder,
                    "row_index": idx,
                })
                return True

        return False

    def get_slideshow_image_data(self):

        if self.slideshow_image_full:
            return

        # --- slideshow ---
        self.current_file_index = 0
        self.slideshow_image_data = []
        self.slideshow_image_full = False

        for idx, row in enumerate(self.all_files_rows):
            # extract DB Values
            file_path = row[1]
            exp_time = row[2]
            gainDB = row[3]
            IR_filter  = row[4]
            stacks = row[5] if row[5] is not None else 0
            backup_path = row[6]  # location from BackupDrive or USB Dwarf
            session_date = row[7]
            session_dir = row[8]
            dwarf_name = row[9]
            descriptionDB = row[19]

            lens = "(W) " if ("_WIDE_") in session_dir else ""
            exp = f"{exp_time}s" if exp_time is not None else "N/A"
            exp_value = parse_exposure(exp) if exp != "N/A" else 0
            gain = gainDB if gainDB is not None else "N/A"
            astro_filter = f"{IR_filter}" if IR_filter else "No Filter"

            info_stack = t("restack") if is_Restacked(session_dir) else t("taken")
            details_session = f"⚙️ Exp {exp}, Gain {gain}, {astro_filter} 📊 Stacks {stacks}"

            full_path = get_Backup_fullpath (self.conn, backup_path, "", file_path, self.get_selected_dwarf_id(),
                                             skip_offline=True)
            base_folder = full_path.replace("\\", "/").rsplit(file_path.replace("\\", "/"), 1)[0]
            object_name,_ =  get_name_object(descriptionDB)

            url_path = build_preview_url(file_path)
            if os.path.exists(full_path):
                self.slideshow_image_data.append({
                    "url": url_path,
                    "object_name": object_name or "Unknown Object",
                    "dwarf_name": dwarf_name or "Unknown Device",
                    "session_date": show_date_session(session_date),
                    "type_session": info_stack,
                    "details_session": details_session,
                    "file_path": full_path,
                    "base_folder": base_folder,
                    "row_index": idx,
                })

        print (f"slideshow found {len(self.slideshow_image_data)} images")

        if self.slideshow_image_data and len(self.slideshow_image_data) > 0:
            self.slideshow_image_full = True

    # ── Gallery slideshow — persistent dialog, class-level methods ──────────

    def _build_persistent_dialog(self):
        """Persistent gallery dialog created once in the main page slot context."""
        with ui.dialog() as self.gallery_dialog:
            with ui.card().classes("w-full p-4").style("max-width: 2600px; margin: auto"):
                with ui.row().classes('w-full justify-center'):
                    ui.label(t("astro_gallery2")).classes("text-center mt-2 text-lg font-semibold")
                    ui.button(t("close"), on_click=self.gallery_dialog.close).classes("mt-4 ml-auto")
                with ui.column().classes("w-full items-center"):
                    self.gallery_spinner = ui.spinner(size="lg")
                    self.gallery_img     = ui.image("").classes(
                        "w-full h-auto max-w-screen-xl rounded-lg shadow-md "
                        "transition-opacity duration-1000 opacity-100"
                    ).props("no-spinner no-transition")
                    self.gallery_info    = ui.label("").classes("text-center mt-2 text-sm")
                    self.gallery_detail  = ui.label("").classes("text-center text-xs text-gray-400")
                    with ui.row().classes("gap-4 mt-2 mb-4"):
                        self._gallery_btn_prev   = ui.button(t("previous_arrow"), on_click=self._gallery_on_prev)
                        self._gallery_btn_select = ui.button(t("select"),         on_click=self._gallery_select)
                        self._gallery_btn_next   = ui.button(t("next_arrow"),     on_click=self._gallery_on_next)
                    # the sessions next to the one shown, their thumbnails loaded ahead (the wheel)
                    with ui.element("div").classes("hidden"):
                        self._gallery_preload = [ui.element("img") for _ in range(GALLERY_PRELOAD * 2)]
        # The mouse wheel goes through the sessions (user-requested Oct 2026, All
        # sessions: hundreds): a notch one, spun faster several, their small
        # stacked_thumbnail.jpg meanwhile; stopped, the session's image and the
        # automatic slideshow again. Paused while it turns.
        self._gallery_wheel_acc = 0.0
        self._gallery_wheel_last = 0.0
        self.gallery_dialog.on("wheel.prevent", self._gallery_on_wheel, ["deltaY", "deltaMode"])
        # closed: no slideshow going on behind it
        self.gallery_dialog.on_value_change(lambda e: None if e.value else self._gallery_stop_auto())

        self.slideshow_timer     = ui.timer(10,  self._gallery_next_auto, active=False, immediate=False, once=False)
        self.slideshow_timer_anim = ui.timer(0.2, self._gallery_do_update, active=False, immediate=False, once=False)
        self._gallery_wheel_idle = ui.timer(0.2, self._gallery_wheel_settled, active=False, immediate=False, once=False)

    def _gallery_stop_auto(self):
        self.slideshow_timer_anim.active = False
        if self.slideshow_timer:
            self.slideshow_timer.active = False
        if getattr(self, "_gallery_wheel_idle", None):
            self._gallery_wheel_idle.active = False

    def _gallery_info_text(self, entry):
        position = f"{self.current_file_index + 1} / {len(self.slideshow_image_data)}  " \
            if len(self.slideshow_image_data) > 1 else ""
        self.gallery_info.text = (
            f"{position}"
            f"🛰️ {entry['object_name']} "
            f"🔭 {entry['type_session']} on {entry['dwarf_name']} "
            f"{entry['details_session']} "
            f"📅 {entry['session_date']}"
        )
        self.gallery_detail.text = entry['file_path']

    @staticmethod
    def _gallery_thumb_url(entry):
        """The session's small stacked_thumbnail.jpg (the wheel), else None."""
        if "thumb_url" not in entry:
            thumb = os.path.join(os.path.dirname(entry["file_path"]), "stacked_thumbnail.jpg")
            entry["thumb_url"] = frame_review.serve_file(thumb) if os.path.isfile(thumb) else None
        return entry["thumb_url"]

    def _gallery_on_wheel(self, e):
        data = self.slideshow_image_data
        if not data or not self.gallery_dialog.value:
            return
        dy = float(e.args.get("deltaY") or 0)
        if e.args.get("deltaMode") == 1:        # lines (Firefox): ~33 px each
            dy *= 33
        self._gallery_wheel_acc += dy
        steps = int(self._gallery_wheel_acc / GALLERY_WHEEL_STEP_PX)
        if not steps:
            return
        self._gallery_wheel_acc -= steps * GALLERY_WHEEL_STEP_PX
        # the automatic slideshow paused while it turns (_gallery_wheel_settled)
        self._gallery_stop_auto()
        self._gallery_wheel_last = time.monotonic()
        self._gallery_wheel_idle.active = True
        index = min(max(self.current_file_index + steps, 0), len(data) - 1)
        if index == self.current_file_index:
            return
        self.current_file_index = index
        entry = data[index]
        thumb = self._gallery_thumb_url(entry)
        if thumb:
            self.gallery_img.source = thumb
        else:
            set_base_folder(entry['base_folder'])
            self.gallery_img.source = entry['url']
        self.gallery_img.classes(remove='opacity-5', add='opacity-95')
        self._gallery_info_text(entry)
        ahead = data[index + 1:index + 1 + GALLERY_PRELOAD] + data[max(0, index - GALLERY_PRELOAD):index]
        for img, near in zip(self._gallery_preload, ahead):
            url = self._gallery_thumb_url(near)
            if url:
                img.props(f'src="{url}"')

    def _gallery_wheel_settled(self):
        """The wheel stopped: the session's own image, the slideshow again."""
        if time.monotonic() - self._gallery_wheel_last < GALLERY_WHEEL_SETTLE_S:
            return
        self._gallery_wheel_idle.active = False
        if not self.gallery_dialog.value:
            return
        self._gallery_do_update()
        self._gallery_reset_auto()

    def _gallery_do_update(self):
        self.slideshow_timer_anim.active = False
        if not self.slideshow_image_data:
            return
        entry = self.slideshow_image_data[self.current_file_index]
        set_base_folder(entry['base_folder'])
        self.gallery_img.source = entry['url']
        self.gallery_img.classes(remove='opacity-5', add='opacity-95')
        self._gallery_info_text(entry)

    def _gallery_show_with_fade(self):
        self.gallery_img.classes(remove='opacity-95', add='opacity-5')
        self.slideshow_timer_anim.active = True

    def _gallery_next_auto(self):
        if not self.slideshow_image_data:
            return
        self.current_file_index = (self.current_file_index + 1) % len(self.slideshow_image_data)
        self._gallery_show_with_fade()

    def _gallery_reset_auto(self):
        self.slideshow_timer_anim.active = False
        if self.slideshow_timer:
            self.slideshow_timer.cancel()
            self.slideshow_timer = None
        self.slideshow_timer = ui.timer(10, self._gallery_next_auto, active=True, immediate=False, once=False)

    def _gallery_on_next(self):
        if getattr(self, '_gallery_nav_lock', False):
            return
        self._gallery_nav_lock = True
        self._gallery_reset_auto()
        self.current_file_index = (self.current_file_index + 1) % len(self.slideshow_image_data)
        self._gallery_show_with_fade()
        ui.timer(0.5, lambda: setattr(self, '_gallery_nav_lock', False), once=True)

    def _gallery_on_prev(self):
        if getattr(self, '_gallery_nav_lock', False):
            return
        self._gallery_nav_lock = True
        self._gallery_reset_auto()
        self.current_file_index = (self.current_file_index - 1) % len(self.slideshow_image_data)
        self._gallery_show_with_fade()
        ui.timer(0.5, lambda: setattr(self, '_gallery_nav_lock', False), once=True)

    def _gallery_select(self):
        current = self.slideshow_image_data[self.current_file_index]
        row_index = current["row_index"]
        if self.all_files_rows:
            options = list(self.file_list.options)
            self.file_list.value = options[row_index + 1]
        self.gallery_dialog.close()

    async def show_gallery(self):
        if not self.test_slideshow_image_data():
            return False

        # Reset state
        self.slideshow_timer_anim.active = False
        if self.slideshow_timer:
            self.slideshow_timer.cancel()
            self.slideshow_timer = None

        self.current_file_index = 0
        self.gallery_spinner.set_visibility(True)
        self.gallery_dialog.open()
        self._gallery_do_update()
        self.slideshow_timer = ui.timer(10, self._gallery_next_auto, active=True, immediate=False, once=False)

        await run.io_bound(self.get_slideshow_image_data)
        self.gallery_spinner.set_visibility(False)

        if not self.slideshow_image_data or len(self.slideshow_image_data) == 0:
            self.gallery_dialog.close()


    def open_stitch_params(self):
        with ui.dialog() as d, ui.card():
            StitchParamsEditor(
                self.conn,
                on_change=lambda p: setattr(self, 'stitch_params', p)
            )
            # Apply closes dialog
        d.open()

    async def create_and_show_panorama(self, directory: str, panels: list, panels_png: list, panels_fits: list):
        pano_tmp_path_jpg = os.path.join(directory, "_mosaic_tmp.jpg")
        pano_tmp_path_png = os.path.join(directory, "_mosaic_tmp.png")
        pano_final_path_jpg = os.path.join(directory, "stacked.jpg")
        pano_final_path_thumbnail = os.path.join(directory, "stacked_thumbnail.jpg")
        try:
            pano_final_path_png = os.path.join(directory, get_png_name_from_zip(directory))
        except FileNotFoundError:
            # ZIP missing — the Dwarf didn't finish compressing the mosaic panels.
            # panels_fits are still available so we can stitch directly.
            # Rebuild Zip or Use a default output name and warn the user.
            output_zip = get_mosaic_zip(directory, panels_fits)
            if output_zip:
                ui.notify(t("zip_missing_panels_ok"), type="warning")
                output_zip = await run.io_bound(
                        rebuild_mosaic_zip,
                        output_zip,
                        panels_fits)
                if output_zip:
                    pano_final_path_png = output_zip.replace(".zip", ".png")
                else:
                    pano_final_path_png = os.path.join(directory, "stacked.png")
                    ui.notify(t("zip_missing_no_panels"), type="negative")
            else:
                pano_final_path_png = os.path.join(directory, "stacked.png")
                ui.notify(t("zip_missing_no_panels"), type="negative")
        pano_existing_jpg = pano_final_path_jpg  # original before save
        has_existing = os.path.isfile(pano_existing_jpg)
        mosaic_image = None

        with ui.context.client.layout:
            # --- Progress dialog ---
            with ui.dialog().props('persistent') as progress_dialog, ui.card().classes("w-full max-w-screen-xl items-center gap-4 p-6"):
                ui.label(t("stitching")).classes("text-lg font-semibold")
                ui.spinner(size="lg")
                main_log = ui.log(max_lines=6).classes('w-full').style('height: 100px; overflow: hidden;')
                log = ui.log(max_lines=20).classes('w-full').style('height: 400px; overflow: hidden;')
    
            # --- FITS progress dialog ---
            with ui.dialog().props('persistent') as fits_progress_dialog, ui.card().classes("items-center gap-4 p-6"):
                ui.label(t("creating_fits")).classes("text-lg font-semibold")
                ui.spinner(size="lg")
    
            # --- Error dialog ---
            with ui.dialog().props('persistent') as error_dialog, ui.card().classes("p-6 gap-4 w-full max-w-2xl"):
                ui.label(t("stitching_failed")).classes("text-xl font-bold text-red-500")
                error_message = ui.label("").classes("text-sm text-gray-300 whitespace-pre-wrap")
    
                with ui.row().classes("justify-end gap-2 mt-4 w-full"):
                    def on_error_params():
                        self.open_stitch_params()  # reuse the same params dialog
    
                    def on_error_retry():
                        error_dialog.close()
                        # re-trigger stitching — user changed params and wants to retry
                        ui.timer(
                            0,
                            lambda: self.create_and_show_panorama(directory, panels, panels_png, panels_fits),
                            once=True,
                        )
    
                    ui.button(t("discard"), on_click=error_dialog.close).props("flat color=negative")
                    ui.button(t("change_params"), on_click=on_error_params).props("flat")
                    ui.button(t("retry"), on_click=on_error_retry).props("color=positive")
    
            # --- Result dialog ---
            with ui.dialog().props('maximized') as result_dialog, ui.card().classes("w-full h-full p-4 gap-2"):
    
                # Title row
                with ui.row().classes("w-full items-center justify-between mb-2"):
                    ui.label(t("mosaic_result")).classes("text-xl font-bold")
                    with ui.row().classes("gap-2"):
                        btn_show_panels = ui.button(
                            t("show_panels"),
                            on_click=lambda: self.open_gallery_dialog(directory, panels)
                        ).props("flat")
                        btn_discard = ui.button(t("discard")).props("flat color=negative")
                        btn_save    = ui.button(t("save")).props("color=positive")
                        btn_fits    = ui.button(t("create_fits_close")).props("color=primary").classes("hidden")
                        btn_close   = ui.button(t("close_x")).props("flat").classes("hidden")
    
                # Images — side by side if original exists, full width otherwise
                if has_existing:
                    with ui.row().classes("w-full gap-4 items-start"):
                        with ui.column().classes("flex-1 items-center"):
                            ui.label(t("original")).classes("text-sm font-semibold text-gray-400 mb-1")
                            ui.image(pano_existing_jpg) \
                                .classes("w-full h-auto object-contain rounded-xl cursor-pointer hover:opacity-80") \
                                .on('click', lambda: self.show_full_image(pano_existing_jpg))
                        with ui.column().classes("flex-1 items-center"):
                            ui.label(t("new_stitch")).classes("text-sm font-semibold text-green-400 mb-1")
                            result_mosaic_image = ui.image() \
                                .classes("w-full h-auto object-contain rounded-xl cursor-pointer hover:opacity-80") \
                                .on('click', lambda: self.show_full_image(pano_tmp_path_jpg))
                else:
                    with ui.column().classes("w-full items-center"):
                        ui.label(t("new_stitch")).classes("text-sm font-semibold text-green-400 mb-1")
                        result_mosaic_image = ui.image() \
                            .classes("w-full h-auto object-contain rounded-xl cursor-pointer hover:opacity-80") \
                            .on('click', lambda: self.show_full_image(pano_tmp_path_jpg))
    
            # Run stitching
        progress_dialog.open()
        try:
            png_images_path = [path for _, path in panels_png]
            fits_images_path = [path for _, path in panels_fits]
            png_images = [load_image(win_long_path(path)) for _, path in panels_png]
            result, mosaic_image, _ = await generate_panorama(
                png_images_path, png_images,
                pano_tmp_path_png, pano_tmp_path_jpg,
                main_log=main_log, log=log,
                stitch_params=self.stitch_params
            )
            failed = not result
            progress_dialog.close()
            if result:
                result_mosaic_image.source = pano_tmp_path_jpg
                result_dialog.open()
            else:
                ui.notify(t("mosaic_stitch_failed"), type="negative")
                error_message.text = "Stitching returned no result.\nTry adjusting alignment parameters (lower detection sigma, increase padding)."
                error_dialog.open()

        except Exception as ex:
            progress_dialog.close()
            ui.notify(t("mosaic_failed", error=ex), type="negative")
            return

        def switch_to_post_save_buttons():
            btn_discard.classes(add="hidden")
            btn_save.classes(add="hidden")
            btn_fits.classes(remove="hidden")
            btn_close.classes(remove="hidden")

        def on_discard():
            # The temporary images removed (_err_path() was never imported
            # here: the NameError, silenced, left a failed stitch's images
            # behind) - each on its own, one missing doesn't keep the other
            try:
                for tmp in (pano_tmp_path_png, pano_tmp_path_jpg):
                    path = _err_path(tmp) if failed else tmp
                    try:
                        os.remove(path)
                    except OSError:
                        pass
            finally:
                result_dialog.close()
                ui.notify(t("mosaic_discarded"), type="warning")

        def on_save():
            try:
                self.ensure_conn()
                shutil.move(pano_tmp_path_jpg, pano_final_path_jpg)
                shutil.move(pano_tmp_path_png, pano_final_path_png)
                create_thumbnail_mosaic(pano_final_path_thumbnail, mosaic_image)

                self.astro_files = check_files(pano_final_path_thumbnail)
                preview_image_path = self.preview_image_path
                url_path = build_preview_url(preview_image_path)
                self.preview_image.source = url_path
                save_selected_path = self.selected_path
                save_current_row = self.current_session_row
                self.reset_preview_icons()
                self.selected_path = save_selected_path
                self.current_session_row = save_current_row
                self.update_preview_icons()
                ui.notify(t("mosaic_saved"), type="positive")
                if len(panels_fits) > 0:
                    switch_to_post_save_buttons()
                else:
                    result_dialog.close()
            except Exception as ex:
                ui.notify(t("save_failed", error=ex), type="negative")

        async def on_create_fits():
            fits_progress_dialog.open()
            try:
                self.ensure_conn()
                try:
                    pano_final_path_fits = os.path.join(directory, get_fits_name_from_zip(directory))
                except FileNotFoundError:
                    # ZIP missing — the Dwarf didn't finish compressing the mosaic panels.
                    # fits_images_path (individual panel FITS) is still available so
                    # stitch_fits_from_transforms can proceed with a default output name.
                    # Rebuild Zip or Use a default output name and warn the user.
                    output_zip = get_mosaic_zip(directory, panels_fits)
                    if output_zip:
                        ui.notify(t("zip_missing_panels_ok"), type="warning")
                        output_zip = await run.io_bound(
                                rebuild_mosaic_zip,
                                output_zip,
                                panels_fits)
                        if not output_zip:
                            pano_final_path_fits = os.path.join(directory, "stacked.fits")
                    else:
                        pano_final_path_fits = os.path.join(directory, "stacked.fits")
                    if not fits_images_path:
                        ui.notify(t("zip_missing_no_panels"), type="negative")
                        fits_progress_dialog.close()
                        return
                await run.io_bound(
                    stitch_fits_from_transforms,
                    fits_images_path,
                    pano_final_path_fits,
                    normalise=True,
                    crop=True,
                )
                # Refresh astro_files so the new FITS icon appears
                self.astro_files = check_files(pano_final_path_fits)
                preview_image_path = self.preview_image_path
                url_path = build_preview_url(preview_image_path)
                self.preview_image.source = url_path
                save_selected_path = self.selected_path
                save_current_row = self.current_session_row
                self.reset_preview_icons()
                self.selected_path = save_selected_path
                self.current_session_row = save_current_row
                self.update_preview_icons()
                ui.notify(t("mosaic_fits_created"), type="positive")
            except Exception as ex:
                ui.notify(t("fits_creation_failed", error=ex), type="negative")
            finally:
                fits_progress_dialog.close()
                result_dialog.close()

        def on_close():
            result_dialog.close()

        btn_discard.on("click", on_discard)
        btn_save.on("click", on_save)
        btn_fits.on("click", on_create_fits)
        btn_close.on("click", on_close)

    def select_single_session(self, label: str, checkboxes: list):
        """Select a single session for detail view, clearing any multi-selection."""
        # Uncheck all checkboxes
        for cb in checkboxes:
            cb.value = False
        # Clear multi-selection set and hide transfer button
        self.selected_sessions_multi.clear()
        if self.transfer_multi_btn:
            self.transfer_multi_btn.visible = False
            self.transfer_multi_btn.disable()
        # Now display the selected session detail
        self.file_list.set_value(label)

    def _show_siril_thumbnail_preview(self, url: str, lbl: str, set_checked, initially_checked):
        """Small popup showing a larger thumbnail image, to check the quality
        before (un)checking the session."""

        with ui.dialog() as preview_dialog:
            with ui.card().classes("w-full p-2").style("max-width:95vw; margin:auto"):
                ui.image(url).classes(
                    "w-full h-auto rounded"
                ).style("max-height:95vh; object-fit:contain")

                ui.label(lbl).classes("text-center text-xs text-grey break-all mt-1")

                with ui.row().classes("w-full items-center gap-4 mt-2"):
                    with ui.row().classes("gap-4"):
                        ignore_btn = ui.button(
                            t("ignore"), icon="delete", on_click=lambda: apply_state(False)
                        )
                        select_btn = ui.button(
                            t("select"), icon="check", on_click=lambda: apply_state(True)
                        )
                    ui.button(t("close"), on_click=preview_dialog.close).classes("ml-auto")

                def refresh_buttons(state: bool):
                    if state:
                        select_btn.props("color=positive")
                        ignore_btn.props("color=grey flat")
                    else:
                        ignore_btn.props("color=negative")
                        select_btn.props("color=grey flat")

                def apply_state(state: bool):
                    set_checked(lbl, state)
                    refresh_buttons(state)

                refresh_buttons(initially_checked)

        preview_dialog.open()
    
    def _get_session_images(self, labels, dwarf_id):
        """{label: (small image, image)} of these sessions, None for the ones
        without. Reads the disks: to be run with run.io_bound()."""
        return {lbl: self._get_session_image(lbl, self.label_to_index.get(lbl), dwarf_id) for lbl in labels}

    def _get_session_image(self, lbl, idx, dwarf_id):
        if idx is None or idx >= len(self.all_files_rows):
            return None
        row = self.all_files_rows[idx]
        file_path = row[1]
        backup_path = row[6]
        try:
            full_path = get_Backup_fullpath(
                self.conn, backup_path, "", file_path, dwarf_id, skip_offline=True
            )
            if full_path and os.path.exists(full_path):
                small = os.path.join(os.path.dirname(full_path), "stacked_thumbnail.jpg")
                return (small if os.path.exists(small) else full_path), full_path
        except Exception as ex:
            print(f"[siril_picker] thumbnail resolution failed for {lbl}: {ex}")
        return None

    async def open_siril_session_picker_dialog(self):
        """Open a dialog listing all sessions for the current object, each with
        a checkbox (same label presentation as the main session list), plus
        Select all / Deselect all buttons. On confirm, generates the Siril
        megastack JSON from the checked sessions.

        SIRIL_PICKER_PAGE sessions are shown at a time: with all of them and
        their images (957 sessions, user-reported Dec 2026) the page froze,
        then lost its connection.
        """
        labels = self._session_labels or list(self.label_to_index.keys())
        if len(labels) < 2:
            ui.notify(t("siril_megastack_min2"), type="warning")
            return

        checked = set()       # of all the pages
        checkboxes = {}       # of the page shown
        stack_mode_holder = {"value": "raw"}

        with ui.dialog() as dialog, ui.card().classes("p-4 gap-3 w-full max-w-screen-lg").style("min-height: 80vh;"):
            session_text = (
                t('sessions_found') if len(labels) > 1 else t('session_found')
            ).split(',')[0]

            ui.label(
                f"🧩 {t('prepare_siril')} — {len(labels)} {session_text}"
            ).classes("font-semibold")
            ui.separator()

            with ui.row().classes("items-center gap-4"):
                select_all_cb = ui.checkbox(t("select_all"), on_change=lambda e: toggle_all(e.value))
                ui.button(t("deselect_all"), on_click=lambda: toggle_all(False)).props("flat dense")
                count_label = ui.label(f"0 / {len(labels)}").classes("text-sm text-grey")

            def toggle_all(state: bool):
                checked.clear()
                if state:
                    checked.update(labels)
                select_all_cb.value = state
                for cb in checkboxes.values():
                    cb.value = state
                count_label.text = f"{len(checked)} / {len(labels)}"

            def set_checked(lbl, state):
                if state:
                    checked.add(lbl)
                else:
                    checked.discard(lbl)
                if lbl in checkboxes:
                    checkboxes[lbl].value = state   # updates the display of the box
                count_label.text = f"{len(checked)} / {len(labels)}"

            with ui.scroll_area().classes("w-full").style("max-height: 65vh; min-height: 500px;") as scroll:
                rows_area = ui.column().classes("w-full gap-2")

            async def show_page(number):
                first = (number - 1) * SIRIL_PICKER_PAGE
                page_labels = labels[first:first + SIRIL_PICKER_PAGE]
                checkboxes.clear()
                rows_area.clear()
                image_slots = {}
                with rows_area:
                    for lbl in page_labels:
                        with ui.row().classes("items-center gap-2 flex-nowrap"):
                            checkboxes[lbl] = ui.checkbox(
                                value=lbl in checked, on_change=lambda e, l=lbl: set_checked(l, e.value)
                            ).classes("shrink-0")
                            # keeps the lines aligned, also without an image
                            image_slots[lbl] = ui.element("div").classes("w-16 h-16 shrink-0")
                            # The label remains clickable for checking/unchecking.
                            ui.label(lbl).classes("break-all cursor-pointer").on(
                                "click", lambda e, l=lbl: set_checked(l, l not in checked)
                            )
                scroll.scroll_to(percent=0)

                images = await run.io_bound(self._get_session_images, page_labels, self.get_selected_dwarf_id())
                for lbl, found in (images or {}).items():
                    slot = image_slots[lbl]
                    if not found or slot.is_deleted:    # another page shown meanwhile
                        continue
                    with slot:
                        ui.image(found[0]).classes(
                            "w-16 h-16 rounded object-cover cursor-pointer"
                        ).props("fit=cover loading=lazy").on(
                            "click",
                            lambda e, url=found[1], l=lbl: self._show_siril_thumbnail_preview(url, l, set_checked, l in checked),
                        )

            if len(labels) > SIRIL_PICKER_PAGE:
                ui.pagination(
                    1, (len(labels) - 1) // SIRIL_PICKER_PAGE + 1, direction_links=True,
                    on_change=lambda e: show_page(e.value),
                ).props("max-pages=7").classes("self-center")

            ui.separator()

            # Stacking mode — "stacked_panels" uses each session's (or each
            # mosaic panel's) own already-stacked FITS instead of raw
            # lights, skipping dark calibration.
            with ui.column().classes("gap-1"):
                ui.label(t("siril_megastack_mode_label")).classes("text-sm font-medium")
                stack_mode_radio = ui.radio(
                    {
                        "raw": t("siril_megastack_mode_raw"),
                        "stacked_panels": t("siril_megastack_mode_stacked_panels"),
                    },
                    value="raw",
                ).props("inline")
                stack_mode_radio.on_value_change(lambda e: stack_mode_holder.update(value=e.value))
                ui.label(t("siril_megastack_mode_hint")).classes("text-xs text-grey")

            ui.separator()
            with ui.row().classes("w-full justify-end gap-2"):
                ui.button(t("cancel"), on_click=dialog.close).props("flat color=grey")

                async def on_confirm():
                    selected = [lbl for lbl in labels if lbl in checked]
                    if len(selected) < 2:
                        ui.notify(t("siril_megastack_min2"), type="warning")
                        return
                    dialog.close()
                    await self.prepare_siril_megastack_json(selected, stack_mode=stack_mode_holder["value"])

                ui.button(t("prepare_siril"), on_click=on_confirm).props("color=primary")

        dialog.open()
        await show_page(1)

    async def prepare_siril_json(self):
        """Generate siril JSON for the current object's session(s).

        - If only one session is available for the selected object, generate
          the single-session JSON directly (current behavior).
        - If several sessions are available, open a picker dialog listing all
          of them (same label presentation as the session list), with
          checkboxes and Select all / Deselect all buttons, and generate the
          megastack JSON from the sessions the user checks.
        """
        if not self.selected_path and len(self.all_files_rows) > 1:
            await self.open_siril_session_picker_dialog()
            return

        if self.current_session_row is None:
            ui.notify(t("no_session_selected"), type="warning")
            return

        import json, webview, os
        from pathlib import Path

        self.loading_spinner.set_visibility(True)
        try:
            data = await generate_siril_session_json(
                self.conn,
                self.current_session_row,
                self.current_backup_location or "",
                session_full_dir=self.current_session_full_dir or "",
            )
        except Exception as e:
            ui.notify(t("fits_json_error", error=e), type="negative")
            self.loading_spinner.set_visibility(False)
            return
        self.loading_spinner.set_visibility(False)

        if not data.get("session", {}).get("path_accessible", True):
            ui.notify(t("folder_not_exist", path=data["session"].get("session_dir", "")), color="negative")

        json_str = json.dumps(data, indent=2, ensure_ascii=False)

        # Suggest a filename
        target = data["session"].get("target", "session").replace(" ", "_")
        date   = data["session"].get("date", "")[:10].replace("-", "")
        default_name = f"siril_{target}_{date}.json"

        # Ask user where to save
        # The system dialog: in Scope Archive's window only (not from a phone)
        if not await desktop_only():
            return
        if hasattr(webview, 'FileDialog'):
            save_mode = webview.FileDialog.SAVE
        else:
            save_mode = webview.SAVE_DIALOG

        try:
            dest = await app.native.main_window.create_file_dialog(
                save_mode,
                save_filename=default_name,
                file_types=("JSON files (*.json)",),
            )
            if dest:
                out_path = dest[0] if isinstance(dest, (list, tuple)) else dest
                with open(out_path, "w", encoding="utf-8") as f:
                    f.write(json_str)
                ui.notify(t("save_ok", name=os.path.basename(out_path)), type="positive")

                # Summary notification
                lights = len(data.get("lights", []))
                darks  = data["darks"]["count"]
                status = data["darks"]["status"]
                bias   = "✅" if data.get("bias_file") or data.get("bias_dir") else "❌"
                flat   = "✅" if data.get("flat_file") or data.get("flat_dir") else "❌"
                ui.notify(
                    f"📋 {lights} lights · 🎯 {darks} darks ({status}) · "
                    f"bias {bias} · flat {flat}",
                    type="info", timeout=8000
                )
        except Exception as e:
            ui.notify(t("save_failed", error=e), type="negative")

    async def prepare_siril_megastack_json(self, selected_labels=None, stack_mode="raw"):
        """Generate siril_megastack.json from the given session labels.

        Args:
            selected_labels: iterable of session labels (as shown in the
                session list) to include. Falls back to
                self.selected_sessions_multi for backward compatibility.
            stack_mode: "raw" (default) to stack the raw light frames of
                mosaic panels as usual, or "stacked_panels" to use each
                mosaic panel's own already-stacked FITS directly (no darks
                looked up — they were already applied at capture time).
                Non-mosaic sessions are unaffected either way.
        """
        labels = selected_labels if selected_labels is not None else self.selected_sessions_multi
        if len(labels) < 2:
            ui.notify(t("siril_megastack_min2"), type="warning")
            return

        import json, webview, os
        from api.dwarf_backup_db_api import generate_siril_megastack_json

        # Resolve labels to rows using the authoritative label -> index map
        selected_rows = []
        for lbl in labels:
            idx = self.label_to_index.get(lbl)
            if idx is not None and idx < len(self.all_files_rows):
                selected_rows.append(self.all_files_rows[idx])

        if not selected_rows:
            ui.notify(t("no_session_selected"), type="warning")
            return

        self.loading_spinner.set_visibility(True)
        try:
            backup_location = self.current_backup_location or ""

            def _generate():
                # In a thread, with its own connection: it reads every
                # session's folder, the page stays connected meanwhile
                conn = connect_db(self.database)
                try:
                    return asyncio.run(generate_siril_megastack_json(
                        conn, selected_rows, backup_location, stack_mode=stack_mode))
                finally:
                    close_db(conn)

            data = await run.io_bound(_generate)
        except Exception as e:
            ui.notify(t("fits_json_error", error=e), type="negative")
            self.loading_spinner.set_visibility(False)
            return
        self.loading_spinner.set_visibility(False)

        unreachable = data.get("unreachable_sessions", [])
        if unreachable:
            if len(unreachable) == 1:
                ui.notify(t("folder_not_exist", path=unreachable[0].get("session_dir", "")), color="negative")
            else:
                paths = ", ".join(s.get("session_name", "") for s in unreachable[:5])
                if len(unreachable) > 5:
                    paths += f"… (+{len(unreachable) - 5})"
                ui.notify(t("folder_not_exist", path=paths), color="negative")

        json_str = json.dumps(data, indent=2, ensure_ascii=False)
        target   = data.get("object", "session").replace(" ", "_")
        filters  = "_".join(data.get("filters", []))
        default_name = f"siril_megastack_{target}_{filters}.json"

        # The system dialog: in Scope Archive's window only (not from a phone)
        if not await desktop_only():
            return
        if hasattr(webview, 'FileDialog'):
            save_mode = webview.FileDialog.SAVE
        else:
            save_mode = webview.SAVE_DIALOG

        try:
            dest = await app.native.main_window.create_file_dialog(
                save_mode,
                save_filename=default_name,
                file_types=("JSON files (*.json)",),
            )
            if dest:
                out_path = dest[0] if isinstance(dest, (list, tuple)) else dest
                with open(out_path, "w", encoding="utf-8") as f:
                    f.write(json_str)
                ui.notify(t("save_ok", name=os.path.basename(out_path)), type="positive")

                n_sessions = sum(len(v) for v in data.get("sessions_by_filter", {}).values())
                n_filters  = len(data.get("filters", []))
                hint       = data.get("combination_hint") or "—"
                single     = data.get("single_filter", True)
                mode_tag   = f" · {t('siril_megastack_stacked_tag')}" if data.get("stack_mode") == "stacked_panels" else ""
                msg = (
                    t("siril_megastack_summary", sessions=n_sessions, filters=n_filters) + " · "
                    + (t("siril_megastack_single") if single else f"{t('siril_megastack_multi')} → {hint}")
                    + mode_tag
                )
                ui.notify(f"📋 {msg}", type="info", timeout=8000)
        except Exception as e:
            ui.notify(t("save_failed", error=e), type="negative")

    def navigate_to_linked_manual_session(self):
        """
        Navigate to /ManualExplore/ and auto-select the ManualSessionEntry that
        was imported alongside the currently displayed BackupEntry.
        When exactly one manual session is linked, navigate directly.
        When several are linked (same backup session imported multiple times, e.g.
        different session types), show a small picker dialog so the user can choose
        which one to open.
        """
        if not self.selected_DeleteEntryInfo:
            return

        rows = get_ManualSession_by_backup_entry_id(
            self.conn,
            self.selected_DeleteEntryInfo.backup_drive_id,
            self.selected_DeleteEntryInfo.dwarf_id,
            self.selected_DeleteEntryInfo.dwarf_data_id
        )
        if not rows:
            ui.notify(t("no_linked_manual"), type="info")
            return

        def _go(entry_id, backup_entry_id):
            back=f"/Explore/?BackupDriveId={self.selected_DeleteEntryInfo.backup_drive_id}&SessionId={backup_entry_id}&mode=backup"
            back_encoded = urllib.parse.quote(back)

            url = f"/ManualExplore/?BackupDriveId={self.selected_DeleteEntryInfo.backup_drive_id}&SessionId={entry_id}"
            if self.selected_DeleteEntryInfo.dwarf_id:
                url += f"&DwarfId={self.selected_DeleteEntryInfo.dwarf_id}"
            url += f"&back_url={back_encoded}"
            ui.navigate.to(url)

        if len(rows) == 1:
            # Single linked session — navigate directly
            # col[0]=ManualSessionEntry.id, col[23]=backup_entry_id (FK to BackupEntry)
            _go(rows[0][0], rows[0][23])
            return

        # Multiple linked sessions — show a picker dialog
        # col [0] = ManualSessionEntry.id, [1] = session_name, [2] = session_type, [14] = session_date, col [23] is backup_entry_id
        with ui.dialog() as dialog, ui.card().classes("p-4 gap-3").style("min-width: 60%;"):
            ui.label(f"🔗 {len(rows)} linked Manual sessions — choose one:").classes("font-semibold")
            ui.separator()
            for row in rows:
                entry_id   = row[0]
                name       = row[1] or "—"
                stype      = row[2] or ""
                backup_entry_id = row[23] or ""  # col[23]=backup_entry_id
                date_str   = show_short_date_session(row[15])
                label      = f"📁 {name}  |  {stype}  |  📅 {date_str}"
                ui.button(
                    label,
                    on_click=lambda eid=entry_id, bid=backup_entry_id: (dialog.close(), _go(eid, bid)),
                ).props("flat align=left").classes("w-full text-left")
            ui.separator()
            ui.button(t("cancel"), on_click=dialog.close).props("flat color=grey")
        dialog.open()

    def _navigate_backup(self):
        # Reload fresh from DB in case user just added a drive
        self.backup_options = get_backupDrive_Names(self.conn)
        if not self.backup_options:
            with ui.dialog() as dlg, ui.card():
                ui.label(t("no_backup_drive")).classes("text-lg font-bold")
                ui.label(t("need_backup_drive")).classes("text-gray-600 mt-2")
                with ui.row().classes("mt-4 gap-4"):
                    ui.button(t("go_backup_settings"), on_click=lambda: (dlg.close(), ui.navigate.to("/Backup")))
                    ui.button(t("cancel"), on_click=dlg.close)
            dlg.open()
            return
        url = self.get_backup_url()
        if url:
            ui.navigate.to(url)

    def _back_session_param(self) -> str:
        """"&SessionId=<id>" of the session shown (BackupEntry.id in backup
        mode, DwarfEntry.id in dwarf mode - get_ObjectSelect_*'s row[22] /
        row[24]), for the Transfer page's Back to show it again (user-
        reported Oct 2026: Back showed no session); "" when none."""
        row = getattr(self, "current_session_row", None) or []
        entry_id = (row[22] if len(row) > 22 else None) if self.mode == "backup" else (row[24] if len(row) > 24 else None)
        return f"&SessionId={entry_id}" if entry_id else ""

    def get_backup_url(self):
        ui.notify(t("launch_backup"))
        explore_url = ""
        if self.mode != "backup":
            dwarf_id = self.get_selected_dwarf_id()

            if dwarf_id == t('all_dwarfs'):
                ui.notify(t("please_select_dwarf"), color="warning")

            elif self.selected_path:
                session = os.path.basename(self.selected_path)
                back = urllib.parse.quote(f"/Explore?DwarfId={dwarf_id}&mode=dwarf{self._back_session_param()}", safe='')
                explore_url = f"/Transfer?DwarfId={dwarf_id}&session={session}&mode=Archive&back_url={back}"
            else:
                back = urllib.parse.quote(f"/Explore?DwarfId={dwarf_id}&mode=dwarf", safe='')
                explore_url = f"/Transfer?DwarfId={dwarf_id}&mode=Archive&back_url={back}"

        elif self.mode == "backup":
            if not self.BackupDriveId:
                ui.notify(t("no_backup_drive_sel"), color="warning")

            else:
                dwarf_id = self.get_selected_dwarf_id()

                if dwarf_id == t('all_dwarfs'):
                    ui.notify(t("please_select_dwarf"), color="warning")

                elif self.selected_path:
                    session = self.selected_path
                    back = urllib.parse.quote(f"/Explore?BackupDriveId={self.BackupDriveId}&DwarfId={dwarf_id}&mode=backup"
                                              f"{self._back_session_param()}", safe='')
                    explore_url = f"/Transfer?DwarfId={dwarf_id}&session={session}&mode=Restore&BackupId={self.BackupDriveId}&back_url={back}"
                else:
                    back = urllib.parse.quote(f"/Explore?BackupDriveId={self.BackupDriveId}&DwarfId={dwarf_id}&mode=backup", safe='')
                    explore_url = f"/Transfer?DwarfId={dwarf_id}&mode=Restore&BackupId={self.BackupDriveId}&back_url={back}"

        print(explore_url)
        return explore_url if explore_url else None

    async def _megastack(self):
        """Megastack on the Dwarf, through Dwarfium Lite: a picker of the
        object's sessions that can be (components/dwarf_megastack.py)."""
        from components import dwarf_megastack

        dwarf_id = self.get_selected_dwarf_id()
        if not dwarf_id or dwarf_id == t('all_dwarfs'):
            ui.notify(t("please_select_dwarf"), color="warning")
            return
        self.ensure_conn()
        rows, paths = [], []
        for row in self.all_files_rows:
            full_path = get_Backup_fullpath(self.conn, row[6], "", row[1], dwarf_id, skip_offline=True)
            rows.append(row)
            paths.append(full_path or "")
        await dwarf_megastack.open_picker(self.conn, dwarf_id, rows, paths)

    def _update_frame_review_icon(self):
        """Frames: a session with frames, on a backup drive or on the Dwarf
        plugged in USB - its local copy (Dwarf_Local) isn't the Dwarf:
        explained on a click instead."""
        icon = getattr(self, "frame_review_icon", None)
        if icon is None:
            return
        path = self.selected_path
        session_dir = os.path.basename(os.path.normpath(path)) if path else ""
        if not path or not path_isdir(path) or is_Restacked(session_dir) or not frame_review.has_frames(path):
            icon.visible = False
            return
        self.frame_review_needs_usb = self.mode != "backup" and is_path_local_dwarf_dir(path)
        if self.frame_review_needs_usb:
            icon.text = t("frames_usb_needed")
            icon.props("color=grey")
        else:
            icon.text = t("frames_title")
            icon.props("color=primary")
        icon.visible = True

    async def _after_frames_changed(self):
        """Frames deleted, moved or restored: the session's sizes measured
        again, like Cleanup FITS, and the session shown again."""
        self.ensure_conn()
        be_id = get_backup_entry_id_by_dwarf_data(self.conn, self._get_current_dwarf_data_id())
        if be_id:
            await run.io_bound(scan_folder_sizes, self.database, [be_id], None, True, None)
            await run.io_bound(scan_dwarf_session_sizes, self.database, None, None, True, None, [be_id])
        await self.on_file_selected()

    def _wcs_mosaic(self):
        """The Mosaic page's Milky Way tab on the selected tile's mosaic (the
        tiles named alike on its drive, components/wcs_mosaic.py)."""
        row = self.current_session_row
        if not row:
            return
        q = urllib.parse.quote
        back = q(f"/Explore/?BackupDriveId={row[20]}&SessionId={row[22]}&mode=backup", safe="")
        ui.navigate.to(f"/Mosaic?mode=MilkyWay&DwarfId={row[21]}&BackupId={row[20]}"
                       f"&tile={q(str(row[13] or row[8] or ''))}&tile_date={q(str(row[7] or ''))}&back_url={back}")

    def _fix_foreground(self):
        """The selected wide session's foreground fixed from its raw subs
        (components/foreground_repair.py)."""
        path = self.selected_path
        if not path or not path_isdir(path):
            ui.notify(t("folder_not_exist", path=path), color="negative")
            return
        foreground_repair.open_repair_dialog(path, on_fixed=lambda res: self._show_fixed_tab(path, select=True))

    def _show_fixed_tab(self, session_dir="", select=False):
        """The "Fixed" tab: the session's repaired foreground's preview, when it
        was repaired (_FIXED_FOREGROUND at the archive's root, or next to the
        session for older repairs), hidden otherwise."""
        import base64
        session_dir = self.selected_path if session_dir == "" else session_dir
        fixed = foreground_fix.existing_output(session_dir) if session_dir else None
        preview = Path(str(fixed)[:-len(".fits")] + "_preview.jpg") if fixed else None
        if not preview or not preview.is_file():
            if self.view_tabs.value == 'fixed':
                self.view_tabs.value = 'image'
            self.tab_fixed.set_visibility(False)
            return
        try:
            data = base64.b64encode(preview.read_bytes()).decode()
        except OSError:
            self.tab_fixed.set_visibility(False)
            return
        self.fixed_image.set_source(f"data:image/jpeg;base64,{data}")
        self.fixed_label.text = str(fixed)
        self.tab_fixed.set_visibility(True)
        if select:
            self.view_tabs.value = 'fixed'

    def _show_photometry_tab(self, session_dir=""):
        """The "Photometry" tab: the session's light curves and field surveys,
        as the Siril script archived them (_PHOTOMETRY at the archive's root,
        api/photometry_results.py), hidden when there are none."""
        import base64
        session_dir = self.selected_path if session_dir == "" else session_dir
        results = photometry_results.find_results(session_dir) if session_dir else []
        self.photometry_box.clear()
        if not results:
            if self.view_tabs.value == 'photometry':
                self.view_tabs.value = 'image'
            self.tab_photometry.set_visibility(False)
            return

        def _png(path):
            try:
                return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()
            except OSError:
                return None

        with self.photometry_box:
            for res in results:
                ui.label(res["star"]).classes('text-md font-semibold px-2')
                # Its times of maximum / minimum (the script's extrema_<star>.csv)
                for ext in res.get("extrema") or []:
                    kind = {"max": "photometry_extremum_max", "II": "photometry_extremum_min2"}.get(
                        ext.get("type"), "photometry_extremum_min")
                    text = t(kind, time=(ext.get("local") or "")[11:], hjd=ext.get("HJD_UTC", ""),
                             err=ext.get("err_min") or "?", mag=ext.get("mag", ""))
                    if ext.get("O_C_min"):
                        text += " · " + t('photometry_o_c', o_c=ext["O_C_min"])
                    ui.label(text).classes('text-sm px-2')
                self._show_oc_diagram(res, _png)
                keys = ["curve_png", "survey_png"]
                if res["combined_png"]:   # all the star's sessions put together, first
                    ui.label(t('photometry_combined', count=res["sessions"])).classes('text-sm text-gray-600 px-2')
                    keys.insert(0, "combined_png")
                for key in keys:
                    src = _png(res[key]) if res[key] else None
                    if src:
                        # A click opens it in the system's viewer
                        ui.image(src).classes('w-full h-auto cursor-pointer').props('fit=contain') \
                            .on('click', lambda _e=None, p=res[key]: wcs_mosaic.open_file(p)) \
                            .tooltip(t('photometry_open_image'))
                with ui.row().classes('w-full items-center gap-2 px-2'):
                    ui.label(str(res["curve_csv"].parent)).classes('text-xs text-gray-500 break-all')
                    ui.button(t('photometry_open_csv'), icon='table_view',
                              on_click=lambda _e=None, p=res["curve_csv"]: wcs_mosaic.open_file(p)).props('flat dense no-caps')
                    ui.button(t('wcs_mosaic_open_folder'), icon='folder_open',
                              on_click=lambda _e=None, p=res["curve_csv"]: wcs_mosaic.show_in_folder(p)) \
                        .props('flat dense no-caps')
                    ui.button(t('photometry_refresh'), icon='refresh',
                              on_click=lambda _e=None: self._show_photometry_tab()).props('flat dense no-caps')
                    # The AAVSO's AID file (api/aavso_export.py): measured with its sequence only
                    from api import aavso_export
                    aavso_btn = ui.button(t('aavso_export'), icon='upload_file',
                                          on_click=lambda _e=None, r=res: self._aavso_export_dialog(r)) \
                        .props('flat dense no-caps')
                    if not aavso_export.chart_of(res["curve_csv"]):
                        aavso_btn.disable()
                        aavso_btn.tooltip(t('aavso_export_no_chart'))
        self.tab_photometry.set_visibility(True)

    async def _auto_photometry_dialog(self):
        """The session's photometry with Siril in the background (user-asked
        Oct 2026, api/photometry_auto.py): the star, the working folder on
        this PC, siril-cli and the options (remembered), then the run - its
        steps, progress and log, a Stop button - and the Photometry tab."""
        from api import photometry_auto
        if self.current_session_row is None or not self.selected_path:
            ui.notify(t("no_session_selected"), type="warning")
            return
        if "_MOSAIC_" in str(self.selected_path).upper():
            ui.notify(t("photometry_auto_mosaic"), type="warning")
            return
        if not await desktop_only():
            return
        if not photometry_auto.pysiril_available():
            ui.notify(t("photometry_auto_no_pysiril"), type="negative")
            return
        job = getattr(self, "_auto_photometry_job", None)
        if job is not None and not job.finished:
            self._auto_photometry_progress(ui.context.client, job)
            return
        store = app.storage.general
        client = ui.context.client
        target = (self.current_session_row[13] or "") if len(self.current_session_row) > 13 else ""
        with ui.dialog() as dialog, ui.card().classes("w-full max-w-xl"):
            ui.label(t("photometry_auto_title")).classes("text-base font-medium")
            ui.label(t("photometry_auto_hint")).classes("text-xs text-gray-500")
            star = ui.input(t("photometry_auto_star"), value=target).classes("w-full")
            with ui.row().classes("w-full items-end no-wrap gap-1"):
                work = ui.input(t("photometry_auto_workdir"),
                                value=store.get("photometry_work_dir") or photometry_auto.default_work_root()) \
                    .classes("grow")

                async def _pick():
                    folder = await choose_folder(ui.context.client, work.value or None)
                    if folder:
                        work.value = folder
                ui.button(icon="folder_open", on_click=_pick).props("flat dense")
            siril = ui.input(t("photometry_auto_siril"),
                             value=photometry_auto.find_siril(store.get("siril_cli", "")) or store.get("siril_cli", "")) \
                .classes("w-full")
            aavso = ui.checkbox(t("photometry_auto_aavso"), value=store.get("photometry_auto_aavso", True))
            saturated = ui.checkbox(t("photometry_auto_saturated"), value=False)
            new_list = ui.checkbox(t("photometry_auto_new_list"), value=False)
            again = ui.checkbox(t("photometry_auto_again"), value=False)

            async def _start():
                exe = photometry_auto.find_siril((siril.value or "").strip())
                if not exe:
                    ui.notify(t("photometry_auto_no_siril"), type="warning", multi_line=True)
                    return
                if not (star.value or "").strip():
                    return
                store["siril_cli"] = exe
                store["photometry_work_dir"] = (work.value or "").strip()
                store["photometry_auto_aavso"] = bool(aavso.value)
                dialog.close()
                # Awaited here, not in a background task: the progress window
                # and notifications need the page (user-reported Nov 2026: no
                # sign the run had started)
                await self._run_auto_photometry(client, star.value, work.value, exe, aavso.value,
                                                saturated.value, new_list.value, again.value)

            with ui.row().classes("w-full justify-end gap-2 mt-2"):
                ui.button(t("cancel"), on_click=dialog.close).props("flat")
                ui.button(t("photometry_auto_start"), icon="play_arrow", on_click=_start).props("color=primary")
        dialog.open()

    async def _run_auto_photometry(self, client, star, work_root, siril_exe, aavso, keep_saturated, new_list, again):
        from api import photometry_auto
        with client.layout:
            ui.notify(t("photometry_auto_preparing"), type="ongoing", timeout=4000)
            try:
                data = await generate_siril_session_json(
                    self.conn, self.current_session_row, self.current_backup_location or "",
                    session_full_dir=self.current_session_full_dir or "")
            except Exception as e:
                ui.notify(t("fits_json_error", error=e), type="negative")
                return
        job = photometry_auto.AutoPhotometry(
            data, star, (work_root or "").strip(), siril_exe, aavso=aavso, keep_saturated=keep_saturated,
            new_comparison_list=new_list, start_again=again)
        job.session_dir = self.selected_path
        self._auto_photometry_job = job
        job.start()
        self._auto_photometry_progress(client, job)

    def _auto_photometry_progress(self, client, job):
        """The run's window: step, progress, its last log lines; Stop, then
        the results. In the page's layout (client), whatever called it."""
        with client.layout:
            self._auto_photometry_window(job)

    def _auto_photometry_window(self, job):
        steps = {"copy": "photometry_auto_step_copy", "siril": "photometry_auto_step_siril",
                 "platesolve": "photometry_auto_step_platesolve", "photometry": "photometry_auto_step_photometry",
                 "analysis": "photometry_auto_step_analysis"}
        with ui.dialog().props("persistent") as dialog, ui.card().classes("w-full max-w-2xl"):
            ui.label(f'{t("photometry_auto_title")} - {job.star}').classes("text-base font-medium")
            step = ui.label("").classes("text-sm")
            # Siril's latest line: where it is
            siril_line = ui.label("").classes("text-xs text-gray-500 break-all")
            bar = ui.linear_progress(value=0, show_value=False).classes("w-full")
            log = ui.log(max_lines=400).classes("w-full h-64 text-xs")
            for line in job.lines:
                log.push(line)
            shown = {"n": job.line_count, "end": False}
            with ui.row().classes("w-full justify-end gap-2"):
                stop = ui.button(t("photometry_auto_stop"), icon="stop",
                                 on_click=lambda: (job.stop(), ui.notify(t("photometry_auto_stopping")))) \
                    .props("flat color=negative")
                show = ui.button(t("photometry_auto_show"), icon="show_chart")
                show.set_visibility(False)
                ui.button(t("close"), on_click=dialog.close).props("flat")

            def _show():
                dialog.close()
                if os.path.normpath(str(self.selected_path or "")) == os.path.normpath(str(job.session_dir or "")):
                    self._show_photometry_tab()
                    self.view_tabs.value = "photometry"
            show.on_click(_show)

            def _tick():
                # The lines added since the last tick (the job keeps its last 400)
                new = job.line_count - shown["n"]
                for line in (job.lines[-new:] if 0 < new <= len(job.lines) else job.lines if new > 0 else []):
                    log.push(line)
                shown["n"] = job.line_count
                label = t(steps[job.step]) if job.step in steps else job.step
                elapsed = int(time.monotonic() - job.step_started)
                step.text = (f"{label}: {job.done} / {job.total}" if job.total
                             else f"{label} - {elapsed // 60} min {elapsed % 60:02d} s")
                siril_line.text = job.siril_last
                bar.value = (job.done / job.total) if job.total else 0
                if job.finished and not shown["end"]:
                    shown["end"] = True
                    timer.deactivate()
                    stop.set_visibility(False)
                    if job.ok:
                        step.text = t("photometry_auto_done")
                        bar.value = 1
                        show.set_visibility(True)
                        ui.notify(t("photometry_auto_done"), type="positive")
                    else:
                        step.text = t("photometry_auto_failed", error=job.error)
                        ui.notify(t("photometry_auto_failed", error=job.error), type="warning", multi_line=True)
            timer = ui.timer(0.5, _tick)
        dialog.open()

    def _aavso_export_dialog(self, res):
        """The light curve as the AAVSO's AID file (api/aavso_export.py): the
        observer code (kept), the star's AAVSO name, then aavso_<star>.txt
        next to the light curve - to upload on the AAVSO's portal, File mode."""
        from api import aavso_export
        try:
            meta, _ = aavso_export.read_curve(res["curve_csv"])
        except OSError as e:
            ui.notify(str(e), type="negative")
            return
        target = (meta.get("target") or res["star"]).split()
        star_name = " ".join(target[:-2]) if len(target) > 2 else res["star"]
        with ui.dialog() as dialog, ui.card().classes("w-full max-w-md"):
            ui.label(t("aavso_export_title")).classes("text-base font-medium")
            ui.label(t("aavso_export_hint", chart=meta.get("aavso_chart", ""))).classes("text-xs text-gray-500")
            code = ui.input(t("aavso_obscode"), value=app.storage.general.get("aavso_obscode", "")).classes("w-full")
            starid = ui.input(t("aavso_starid"), value=star_name).classes("w-full")

            def _go():
                if not (code.value or "").strip():
                    ui.notify(t("aavso_obscode_missing"), type="warning")
                    return
                app.storage.general["aavso_obscode"] = code.value.strip().upper()
                try:
                    from pages.astro_settings import _get_app_version
                    version = _get_app_version()
                except Exception:
                    version = ""
                try:
                    path, written, skipped = aavso_export.write(
                        res["curve_csv"], code.value, starid.value or star_name,
                        f"Dwarfium Archive Selector (Siril) / Dwarfium Scope Archive {version}".strip())
                except (OSError, ValueError) as e:
                    ui.notify(t("aavso_export_failed", error=e), type="negative", multi_line=True)
                    return
                dialog.close()
                ui.notify(t("aavso_export_done", count=written, skipped=skipped, path=str(path)),
                          type="positive", multi_line=True, timeout=10000)
                wcs_mosaic.show_in_folder(path)

            with ui.row().classes("w-full justify-end gap-2 mt-2"):
                ui.button(t("cancel"), on_click=dialog.close).props("flat")
                ui.button(t("aavso_export"), icon="upload_file", on_click=_go).props("color=primary")
        dialog.open()

    def _show_oc_diagram(self, res, _png):
        """The star's O-C diagram across all its sessions, every drive
        (user-asked Oct 2026, api/oc_diagram.py): the plot, the mean O-C or
        the fitted line, and corrected elements - to type in Astro Dwarf
        Session. Written next to the star's sessions (oc_<star>.png / .csv)."""
        from api import oc_diagram
        from api.archive_paths import all_astronomy_roots
        star_dir = res["curve_csv"].parent.parent
        try:
            roots = list(all_astronomy_roots()) + [str(star_dir.parent.parent)]
            result = oc_diagram.diagram(res["star"], roots)
        except Exception as e:
            print(f"[O-C] {res['star']}: {e}")
            return
        if not result or not result["points"]:
            return
        name = res["curve_csv"].stem[len("light_curve_"):]
        png, csv_path = star_dir / f"oc_{name}.png", star_dir / f"oc_{name}.csv"
        try:
            oc_diagram.write_csv(result, csv_path)
        except OSError:
            pass
        f, el = result["fit"], result["elements"]
        nights = len({p["session"] for p in result["points"]})
        ui.label(t("oc_title", count=len(result["points"]), nights=nights, source=el["source"])) \
            .classes('text-sm font-medium px-2 mt-2')
        if f["slope"] is None:
            ui.label(t("oc_mean", oc=f"{f['oc_mean']:+.2f}", err=f"{f['oc_err']:.2f}")).classes('text-sm px-2')
        else:
            ui.label(t("oc_slope", slope=f"{f['slope'] * 60:+.3f}", err=f"{f['slope_err'] * 60:.3f}")) \
                .classes('text-sm px-2')
        ui.label(t("oc_elements", epoch=f"{f['epoch']:.5f}", epoch_err=f"{f['epoch_err'] * 1440:.1f}",
                   period=f"{f['period']:.7f}",
                   period_err="" if f["period_err"] is None else f" ± {f['period_err']:.7f}")) \
            .classes('text-sm px-2')
        if f["slope"] is None:
            ui.label(t("oc_more_nights")).classes('text-xs text-gray-500 px-2')
        if oc_diagram.plot(result, png):
            src = _png(png)
            if src:
                ui.image(src).classes('w-full h-auto cursor-pointer').props('fit=contain') \
                    .on('click', lambda _e=None, p=png: wcs_mosaic.open_file(p)).tooltip(t('photometry_open_image'))

    def _open_fixed_preview(self):
        """The Image Fix tab's preview (the JPEG next to the fixed FITS) in the
        system's image viewer."""
        if self.fixed_label.text:
            wcs_mosaic.open_file(self.fixed_label.text[:-len(".fits")] + "_preview.jpg")

    async def _frame_review(self):
        """The selected session's frames (components/frame_review.py): on the
        Dwarf deleted for good - into the trash of its backup copy -, on a
        backup drive into the session's trash."""
        if getattr(self, "frame_review_needs_usb", False):
            ui.notify(t("frames_usb_hint"), type="warning", multi_line=True, timeout=10000)
            return
        path = self.selected_path
        if not path or not path_isdir(path):
            ui.notify(t("folder_not_exist", path=path), color="negative")
            return
        on_dwarf = self.mode != "backup"
        await frame_review.open_review(
            path, self._after_frames_changed, on_dwarf=on_dwarf,
            backed_up=on_dwarf and bool(getattr(self, "session_backed_up", False)),
            backup_path=self.path_result_on_backupDrive if on_dwarf else None,
            # a backup copy whose session is on the Dwarf plugged in USB: deleted there too, if asked
            dwarf_path=None if on_dwarf else getattr(self, "path_result_on_dwarf", None),
        )

    async def _open_frame_trash(self):
        """The session's trash: restore or delete its frames - restored ones
        copied back onto the Dwarf plugged in USB, when asked."""
        if not self.selected_path:
            return
        dwarf_path = getattr(self, "path_result_on_dwarf", None) if self.mode == "backup" else None
        await frame_review.open_trash(self.selected_path, self._after_frames_changed, dwarf_path=dwarf_path)

    async def _empty_frame_trash(self):
        path = self.selected_path
        if not path:
            return
        count = await run.io_bound(frame_review.trash_count, path)
        if not await frame_review.ask(t("trash_empty_btn"), t("trash_empty_confirm", count=count),
                                       [(t("trash_empty_btn"), "delete_forever", "negative", True)]):
            return
        done = await run.io_bound(frame_review.empty_trash, path)
        ui.notify(t("frames_deleted", count=done), type="positive")
        await self._after_frames_changed()

    def get_multi_transfer_url(self):
        """Build a Transfer URL with all selected sessions (multi-selection mode)."""
        import urllib.parse

        if not self.selected_sessions_multi:
            ui.notify(t("no_sessions_selected"), color="warning")
            return ""

        dwarf_id = self.get_selected_dwarf_id()
        if not dwarf_id or dwarf_id == t('all_dwarfs'):
            ui.notify(t("please_select_dwarf"), color="warning")
            return ""

        # Resolve each selected label to its row and extract the session path
        session_names = []
        for label in self.selected_sessions_multi:
            idx = self.label_to_index.get(label)
            if idx is not None and idx < len(self.all_files_rows):
                row = self.all_files_rows[idx]
                if self.mode == "backup":
                    # Restore: pass the full backup path of the session directory
                    file_path = row[1]
                    backup_path = row[6]
                    full_path = get_Backup_fullpath(self.conn, backup_path, "", file_path, dwarf_id, skip_offline=True)
                    session_path = os.path.dirname(full_path)
                    if session_path and session_path not in session_names:
                        session_names.append(session_path)
                else:
                    # Archive: pass the session dir name only
                    session_dir = row[8]
                    if session_dir and session_dir not in session_names:
                        session_names.append(session_dir)

        if not session_names:
            ui.notify(t("could_not_resolve"), color="warning")
            return ""

        ui.notify(t("launching_restore", count=len(session_names)) if self.mode == "backup"
                  else f"Launching transfer for {len(session_names)} session(s)...", color="positive")

        sessions_param = urllib.parse.quote("|".join(session_names))

        if self.mode == "backup":
            back = urllib.parse.quote(f"/Explore?BackupDriveId={self.BackupDriveId}&DwarfId={dwarf_id}&mode=backup", safe='')
            explore_url = f"/Transfer?DwarfId={dwarf_id}&session={sessions_param}&mode=Restore&BackupId={self.BackupDriveId}&back_url={back}"
        else:
            back = urllib.parse.quote(f"/Explore?DwarfId={dwarf_id}&mode=dwarf", safe='')
            explore_url = f"/Transfer?DwarfId={dwarf_id}&session={sessions_param}&mode=Archive&back_url={back}"

        print(explore_url)
        return explore_url