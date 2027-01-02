# components/locales/de.py
"""
Dwarfium Scope Archive — German translations.

This file was generated from the English source as a translation template.
Replace each value with the German translation.
Lines marked # TODO have not been translated yet.
"""

# Label shown in the language selector (Settings page).
LANGUAGE_NAME = "🇩🇪 Deutsch"
# Set to True once the translation is ready: the language then appears in the
# selector after restarting the application (no code change needed).
ENABLED = False

TRANSLATIONS: dict[str, str] = {

    # ── Common actions ────────────────────────────────────────────────────────────
    "save":                         "💾 Save",  # TODO
    "cancel":                       "Cancel",  # TODO
    "confirm":                      "Confirm",  # TODO
    "close":                        "Close",  # TODO
    "delete":                       "🗑️ Delete",  # TODO
    "add":                          "Add",  # TODO
    "remove":                       "Remove",  # TODO
    "edit":                         "Edit",  # TODO
    "update":                       "Update",  # TODO
    "select":                       "Select",  # TODO
    "deselect_all":                 "Deselect All",  # TODO
    "select_all":                   "Select All",  # TODO
    "connect":                      "Connect",  # TODO
    "disconnect":                   "Disconnect",  # TODO
    "refresh":                      "Refresh",  # TODO
    "back":                         "← Back",  # TODO
    "search":                       "Search",  # TODO
    "filter":                       "Filter",  # TODO
    "export":                       "Export",  # TODO
    "import":                       "Import",  # TODO
    "yes":                          "Yes",  # TODO
    "no":                           "No",  # TODO
    "loading":                      "Loading...",  # TODO
    "error":                        "Error",  # TODO
    "success":                      "Success",  # TODO
    "warning":                      "Warning",  # TODO
    "next":                         "Next",  # TODO
    "next_arrow":                   "Next ➡",  # TODO
    "previous":                     "Previous",  # TODO
    "previous_arrow":               "⬅ Previous",  # TODO
    "later":                        "Later",  # TODO
    "ignore":                       "Ignore",  # TODO
    "ignore_file":                  "Ignore File",  # TODO
    "stay_here":                    "Stay here",  # TODO
    "retry":                        "🔄 Retry",  # TODO
    "top":                          "↑ Top",  # TODO
    "help":                         "Help: ",  # TODO
    "apply":                        "✅ Apply",  # TODO
    "accept_close":                 "✅ Accept & Close",  # TODO
    "save_continue":                "✅ Save and continue",  # TODO
    "close_x":                      "✖️ Close",  # TODO
    "cancel_x":                     "❌ Cancel",  # TODO
    "discard":                      "🗑️ Discard",  # TODO
    "name_required":                "Name is required",  # TODO
    "please_select":                "Please select",  # TODO
    "tag":                          "Tag:",  # TODO
    "on_label":                     "on",  # TODO
    "with_label":                   "with",  # TODO
    "size_label":                   "Size",  # TODO
    "no_data":                      "No data available",  # TODO
    "refresh_label":                "Refresh",  # TODO
    "back_btn":                     "Back",  # TODO

    # ── Navigation / Menu ─────────────────────────────────────────────────────────
    "menu_home":                    "Home",  # TODO
    "menu_explore":                 "Explore",  # TODO
    "menu_backup":                  "Backup",  # TODO
    "menu_transfer":                "Transfer",  # TODO
    "menu_settings":                "Settings",  # TODO
    "menu_catalog":                 "Catalog",  # TODO
    "menu_darks":                   "Dark Library",  # TODO
    "menu_mosaic":                  "Mosaic",  # TODO
    "menu_dwarf_settings":          "Dwarfs Settings",  # TODO
    "menu_backup_settings":         "Backup Setting",  # TODO
    "menu_manual_sessions":         "Manual Sessions",  # TODO
    "menu_add_session":             "Add Session",  # TODO
    "menu_mtp":                     "MtpDevice",  # TODO
    "menu_report":                  "Storage Report",  # TODO  
    "menu_dark_mode":               "🌙 Dark Mode",  # TODO
    "menu_light_mode":              "☀️ Light Mode",  # TODO
    "menu_help":                    "❓ Help",  # TODO
    "scanning":                     "🔍 Scanning...",  # TODO
    "syncing_db":                   "Syncing database...",  # TODO
    "transfer_done":                "✅ Transfer done",  # TODO
    "transfer_error":               "❌ Transfer error",  # TODO

    # ── Page titles ───────────────────────────────────────────────────────────────
    "page_home":                    "Home",  # TODO
    "page_dwarf":                   "Dwarf Configuration",  # TODO
    "page_backup":                  "Backup Configuration",  # TODO
    "page_darks":                   "Dark Library",  # TODO
    "page_explore":                 "Explore",  # TODO
    "page_manual_explore":          "Explore Manual Session",  # TODO
    "page_manual_add":              "Add Manual Session",  # TODO
    "page_manual_exit":             "Edit Manual Session",  # TODO
    "page_transfer":                "Session Transfer",  # TODO
    "page_usb_transfer":            "Session USB Transfer",  # TODO
    "page_mosaic":                  "Mosaic Merge / Repair / Milky Way",  # TODO
    "page_mtp":                     "DWARF II MTP Device Manager",  # TODO
    "page_catalog":                 "Catalog Edition",  # TODO
    "page_settings":                "Settings",  # TODO

    # ── Status & UI feedback ──────────────────────────────────────────────────────
    "idle":                         "Idle...",  # TODO
    "starting":                     "Starting...",  # TODO
    "starting_analysis":            "Starting Analysis ...",  # TODO
    "starting_sync":                "Starting Local Sync ...",  # TODO
    "initializing_db":              "Initializing database...",  # TODO
    "ready":                        "Ready ✅",  # TODO
    "new_session":                  "New session",  # TODO
    "session_name":                 "Session:",  # TODO
    "please_select_entry":          "Please select an entry first.",  # TODO
    "please_select_dir":            "Please select a valid directory.",  # TODO
    "please_select_valid_dir":      "Please select a valid existing directory.",  # TODO
    "fill_location":                "Fill Location first.",  # TODO
    "please_session_name":          "Please provide or select a session name.",  # TODO
    "folder_not_found":             "Folder not found!",  # TODO
    "no_folder_selected":           "No folder selected!",  # TODO
    "no_session_error":             "No error session selected.",  # TODO
    "session_repair_on_dwarf":       "Repair of a session: both sessions must be read on the Dwarf (USB or network)",  # TODO
    "session_repair_mixed":         "One session is a mosaic, the other not: a mosaic is repaired with a mosaic, a capture with a capture",  # TODO
    "session_repair_dwarf_not_reachable": "Repair: the Dwarf's folder isn't reachable - connect the Dwarf (USB or network), then choose the Dwarf again",  # TODO
    "session_repair_prefilled":      "Repair: the repair session (primary) and the failed capture (secondary) found on the Dwarf - check them, then Start Repair",  # TODO
    "session_repair_not_found":      "Repair: {target} not found on the Dwarf for the program started at {when} - choose that session by hand",  # TODO
    "failed_capture_badge":          "⚠️ FAILED CAPTURE",  # TODO
    "failed_capture_hint":           "no stacked FITS: not in the Dwarf's Album nor its Megastack",  # TODO
    "failed_capture_repair":         "Repair",  # TODO
    "session_repair_not_on_dwarf":   "Repair: {name} isn't on the Dwarf (connected by USB or network?)",  # TODO
    "session_repair_secondary_set":  "Repair: the failed capture is the secondary session - choose as primary a short session of the same settings (2 images), then Start Repair",  # TODO
    "session_repair_backup":         "The new session's files replaced are saved first in {folder}",  # TODO
    "session_repair_no_backup":      "No backup of the new session's files (choose a work directory below to keep one)",  # TODO
    "session_repair_title":          "Repair a failed session",  # TODO
    "session_repair_plan":           "Failed session: {failed}\nNew session (2 images, same settings): {new}\n\n{removed} image(s) of the new session removed, {copied} file(s) of the failed one copied into it (images, thumbnails, shotsInfo.json, and its stacked image / stacked-16 PNG or FITS when there), renamed to its name and date - their time kept. The failed session is left as it is.",  # TODO
    "session_repair_start":          "Repair",  # TODO
    "session_repair_running":        "Copying the failed session's images...",  # TODO
    "session_repair_failed":         "Repair failed: {error}",  # TODO
    "session_repair_done":           "Session repaired - reboot the Dwarf, then run a Megastack on this session in the Dwarf app: its Album keeps the small session's figures (images, exposure) saved by the Dwarf, the Megastack stacks all the images",  # TODO
    "no_location":                  "No location selected.",  # TODO
    "no_files_loaded":              "No files loaded",  # TODO
    "no_manual_entries":            "No manual entries found for this drive.",  # TODO
    "no_prev_actions":              "No previous actions found for this session.",  # TODO
    "previous_actions":             "Previous actions found",  # TODO
    "no_report":                    "No report generated yet",  # TODO
    "select_directory":             "Select Directory",  # TODO
    "select_folder":                "Select Folder",  # TODO
    "select_output":                "📁 Select Output Folder",  # TODO
    "output_dir":                   "📤 Output (Temporary) Directory",  # TODO
    "create_temp_folder":           "🗂️ Create Temp Folder",  # TODO
    "no_output_dir":                "❌ Please select or create an Output directory.",  # TODO
    "db_removal_failed":            "DB removal failed.",  # TODO
    "failed_update_object":         "❌ Failed to update object",  # TODO
    "delete_failed":                "❌ Delete failed.",  # TODO
    "entry_not_found":              "❌ Entry not found.",  # TODO
    "entry_removed":                "✅ Entry removed from history.",  # TODO
    "remove_history":               "Remove this entry from history?",  # TODO
    "no_coords":                    "❌ No coordinates available — link a session first or add an API key.",  # TODO
    "no_nearby_dso":                "❌ No nearby DSO found in your catalog",  # TODO
    "target_known":                 "⚠️ Target is already known: {target}",  # TODO
    "target_known_short":           "⚠️ Target is already known: {target}",  # TODO
    "no_error_access":              "❌ Error accessing local Dwarf Directory",  # TODO
    "custom_description2":          "🔤 Enter a custom description",  # TODO
    "please_description":           "⚠️ Please enter a description",  # TODO
    "total_sessions_zero":          "Total matching sessions: 0",  # TODO
    "no_error_session":             "No error session selected.",  # TODO
    "no_report_yet":                "No report generated yet",  # TODO
    "select_astro_dir":             "You can select a specific subfolder where your astrophotography session images are stored.",  # TODO
    "main_file_info":               "Main File Session Information (From First Fits file uploaded)",  # TODO
    "select_this_session":          "☑ Select this session",  # TODO
    "local_data_size":              "Local Data size:",  # TODO
    "local_archive_size":           "Local Archive size:",  # TODO
    "local_free_size":              "Local Free space:",  # TODO                                                     
    "restoring_fits":               "Restoring FITS files...",  # TODO
    "downloading_fits":             "⏳ Downloading FITS file...",  # TODO
    "clean_fits":                   "Clean Up FITS files...",  # TODO
    "no_filter":                    "No filter",  # TODO
    "temp_label":                   "Temp",  # TODO
    "list_objects":                 "List Objects",  # TODO
    "all_sessions_display":         "[ALL SESSIONS]",  # TODO

    # ── Form field labels ─────────────────────────────────────────────────────────
    "dwarf_name_label":             "Dwarf Name",  # TODO
    "description":                  "Description",  # TODO
    "type_label":                   "Type",  # TODO
    "astronomy_dir":                "Astronomy Directory",  # TODO
    "ip_sta_mode":                  "IP Address STA Mode",  # TODO
    "session_ip":                   "Session IP",  # TODO
    "session_ip_hint":              "Second FTP IP of this Dwarf, kept on this PC only (not in the database) - e.g. its IP on a remote site reached through Tailscale. The FTP pages use whichever of the two IPs answers.",  # TODO
    "dwarf_ble_id":                 "Dwarf ID (end of its MAC)",  # TODO
    "dwarf_ble_id_hint":            "The last 6 characters of the MAC address printed on the Dwarf - also the end of its Bluetooth name (DWARF3_A1B2C3). You can paste the whole MAC address. Dwarfium-Hub uses it to link this Dwarf to the same one in Dwarfium Lite.",  # TODO
    "dwarf_ble_id_invalid":         "6 hexadecimal characters (0-9, A-F), or the whole MAC address",  # TODO
    "dwarf_ble_id_read":            "Read from the Dwarf",  # TODO
    "dwarf_ble_id_read_hint":       "Asks the Dwarf at its IP (Wi-Fi on) for its name",  # TODO
    "dwarf_ble_id_no_ip":           "No IP for this Dwarf: type the end of the MAC address printed on it instead",  # TODO
    "dwarf_ble_id_no_answer":       "The Dwarf didn't answer at {ip}: is it on and on the network? Otherwise type the end of the MAC address printed on it.",  # TODO
    "dwarf_ble_id_read_ok":         "Dwarf {name}",  # TODO
    "dwarf_ble_id_changed":         "Not the same Dwarf as before: {old} → {new}. Check the IP.",  # TODO
    "dwarf_ble_id_type_mismatch":   "The Dwarf at this IP is a {model}: check the type",  # TODO
    "dwarf_ble_id_save":            "Save to keep it",  # TODO
    "dwarf_identify":               "Identify",  # TODO
    "dwarf_identify_hint":          "The Dwarf's ring light flashes, to see which one it is - through Dwarfium Lite (running, 3.2.4 or later)",  # TODO
    "dwarf_identify_no_lite":       "Identify goes through Dwarfium Lite (Astro Dwarf Session): start it, then try again",  # TODO
    "dwarf_identify_running":       "Identifying the Dwarf: watch its ring light…",  # TODO
    "dwarf_identify_ok":            "The Dwarf at {ip} flashed its ring light 3 times",  # TODO
    "dwarf_identify_busy":          "The Dwarf at {ip} is busy (capture, goto, program…): not identified, the light would spoil the frames",  # TODO
    "dwarf_identify_no_answer":     "No Dwarf answered at {ip}: is it on and on the network?",  # TODO
    "dwarf_identify_occupied":      "The Dwarf at {ip} is held by another app (DwarfLab…): close it there first",  # TODO
    "dwarf_identify_failed":        "The Dwarf at {ip} didn't accept the light command",  # TODO
    "dwarf_identify_lite_old":      "This Dwarfium Lite can't identify a Dwarf yet: update it (3.2.4 or later)",  # TODO
    "dwarf_identify_lite_unreachable":"Dwarfium Lite didn't answer: is it still running?",  # TODO
    "link_ip_title":                "Dwarf IP from Astro Dwarf Session",  # TODO
    "link_ip_text":                 "Astro Dwarf Session reaches this Dwarf at {ip}.\nFTP IP set here: {configured}.",  # TODO
    "link_ip_save":                 "Save as FTP IP",  # TODO
    "link_ip_session":              "Use as session IP",  # TODO
    "link_ip_ignore":               "Ignore",  # TODO
    "last_scan":                    "Last Scan on:",  # TODO
    "backup_drive_name":            "Backup Drive Name",  # TODO
    "backup_drive_loc":             "Backup Drive Location",  # TODO
    "library_name":                 "Library Name",  # TODO
    "library_location":             "Library Location",  # TODO
    "session_name_label":           "Session Name",  # TODO
    "target_name":                  "Target Name",  # TODO
    "object_name":                  "Object Name",  # TODO
    "ra_label":                     "Right Ascension",  # TODO
    "dec_label":                    "Declination",  # TODO
    "exposure_label":               "Exposure (s)",  # TODO
    "gain_label":                   "Gain",  # TODO
    "filter_label":                 "Filter",  # TODO
    "date_label":                   "Date",  # TODO
    "notes_label":                  "Notes",  # TODO
    "cali_frame_location":          "CALI_FRAME Location",  # TODO
    "drive_description":            "Drive Description",  # TODO
    "location_label":               "Location",  # TODO
    "select_a_folder":              "Select a folder",  # TODO
    "api_key":                      "API key",  # TODO
    "DWARF_LOCAL_PATH":             "DWARF_LOCAL_PATH",  # TODO
    "session_date":                 "Date",  # TODO
    "session":                      "Session",  # TODO
    "target_label":                 "Target",  # TODO
    "lens_label":                   "Lens",  # TODO
    "folder_label":                 "Folder",  # TODO
    "drive_label":                  "Drive",  # TODO
    "dwarf_label":                  "Dwarf",  # TODO
    "session_label":                "Session",  # TODO

    # ── Settings ──────────────────────────────────────────────────────────────────
    "settings_title":               "⚙️ Settings",  # TODO
    "settings_app_info":            "ℹ️ Application Info",  # TODO
    "settings_version":             "Version",  # TODO
    "settings_lan_access":          "📡 LAN access",  # TODO
    "settings_lan_disabled":        "📡 LAN access: disabled",  # TODO
    "settings_language":            "🌐 Language",  # TODO
    "settings_dwarf_path":          "🔭 Dwarf Local Directory",  # TODO
    "settings_nova":                "🔭 NOVA Astrometry",  # TODO
    "settings_mosaic":              "🔭 Mosaic & Stitch",  # TODO
    "settings_export_pdf":          "📄 Export PDF Report",  # TODO
    "settings_open_report":         "📂 Open",  # TODO
    "lang_label":                   "🌐 Language / Langue :",  # TODO
    "path_saved":                   "Path saved successfully!",  # TODO
    "nova_config":                  "🔭 Configuration of NOVA Astrometry",  # TODO
    "nova_online":                  "🌐 Online mode (Astrometry.net)",  # TODO
    "nova_local":                   "💻 Local Mode (ASTAP / Solve-Field)",  # TODO
    "nova_local_astap":             "💻 Local Mode (ASTAP)",  # TODO
    "nova_create_key":              "Create an API key on Astrometry.net",  # TODO
    "nova_install":                 "Install solve-field localy",  # TODO
    "nova_no_key":                  "⚠️ No Astrometry API key — NOVA astrometry resolution skipped.",  # TODO
    "nova_go_settings":             "Go to Settings to register a NOVA_ASTRO_API key.",  # TODO
    "solve_not_found":              "❌ solve-field not found.",  # TODO
    "solve_field_no_terminal":      "No terminal found. Run this command in a terminal: {cmd}",  # TODO
    "solve_available":              "✅ solve-field is available on this system.",  # TODO
    "install_not_supported":        "Automatic installation not supported for this system.",  # TODO
    "dwarf_config":                 "🔭 Configuration of Dwarf Local Parent directory",  # TODO
    "first_local_config_message1":  "Before using Dwarfium Scope Archive, you need to select a folder to store your local session index.\n",  # TODO
    "first_local_config_message2":  "This folder will contain processed images (FITS, JPG, PNG) and metadata.\n",  # TODO
    "first_local_config_message3":  "Make sure you choose a location with enough free space (can exceed 10GB).",  # TODO
    "redirect_to_settings":         "Redirecting to settings...",  # TODO
    "select_dwarf_dir":             "Select a directory to store Dwarf data locally for offline use.",  # TODO
    "save_key":                     "💾 Save key",  # TODO
    "dwarf_local_disk":             "⚠️ This folder stores a local index of your sessions\n— stacked results only (FITS, PNG, JPG) not the individual raw frames.\nDepending on the number of sessions this can still reach 10 GB or more.\nChoose a drive with enough free space.",  # TODO
    "astap_path":                   "✅ ASTAP found: {path}",  # TODO
    "astap_path_not_found":         "⚠️ ASTAP not found.",  # TODO
    "astap_download_link":          "Download ASTAP (fast local solver, recommended for Windows)",  # TODO
    "astap_db_label":               "narrow FOV (<5°)",  # TODO
    "astap_wide_db_label":          "wide FOV (>5°)",  # TODO
    "settings_db_backup":           'Database Backup',  # TODO
    "settings_db_auto_bak":         'Startup backup (.bak)',  # TODO
    "settings_db_last_bak":         'Last shutdown backup (.last)',  # TODO
    "settings_db_no_bak":           'No backup yet',  # TODO
    "settings_db_backup_folder":    'Backup destination folder',  # TODO
    "settings_db_backup_now":       '💾 Backup now',  # TODO
    "settings_db_backup_ok":        'Database saved: {name}',  # TODO
    "settings_db_backup_no_folder": 'Please select a destination folder first',  # TODO
    "settings_db_backup_error":     'Backup failed',  # TODO
    "settings_select_dwarf_local":  'Select a directory to store Dwarf data locally for offline use.',  # TODO
    "settings_detected_system":     "Detected System:",  # TODO
    
    # ── Dwarf device ──────────────────────────────────────────────────────────────
    "dwarf_device":                 "Dwarf Device",  # TODO
    "dwarf_connect":                "Dwarf Connect",  # TODO
    "dwarf_not_connected":          "Dwarf Device not connected",  # TODO
    "dwarf_deleted":                "Dwarf deleted.",  # TODO
    "add_dwarf":                    "➕ Add New Dwarf",  # TODO
    "add_dwarf2":                   "➕ Add New Dwarf",  # TODO
    "dwarf_ip":                     "Enter Dwarf IP Address:",  # TODO
    "dwarf_ip_long":                "Enter the Dwarf IP Address, you can find it on the My Device Page on the Dwarflab App.",  # TODO
    "detect_mtp":                   "Detect MTP Dwarf",  # TODO
    "mtp_devices":                  "Connected MTP Devices:",  # TODO
    "mtp_device":                   "MTP Device",  # TODO
    "save_update_dwarf":            "Save / Update Dwarf",  # TODO
    "delete_dwarf":                 "🗑️ Delete Dwarf",  # TODO
    "delete_dwarf_entries":         "🗑️ Delete Dwarf Entries",  # TODO
    "select_existing_dwarf":        "Select Existing Dwarf",  # TODO
    "fill_fields_save_dwarf":       "Fill all fields and save a Dwarf first.",  # TODO
    "invalid_dwarf":                "Invalid dwarf selection",  # TODO
    "no_dwarf_selected":            "No Dwarf selected",  # TODO
    "select_dwarf":                 "Select Dwarf:",  # TODO
    "select_dwarf_label":           "Select Dwarf",  # TODO
    "first_run":                    "First run detected. Connect your Dwarf via USB, then follow the Help panel to register it.",  # TODO
    "first_setup":                  "🚀 First Setup Required",  # TODO
    "dwarf_data_deleted":           "DwarfData entries deleted.",  # TODO
    "cannot_delete_dwarf":          "Cannot delete: this Dwarf is still linked to one or more backup entries.",  # TODO
    "dwarf_target":                 "Dwarf Target",  # TODO

    # ── MTP Devices ───────────────────────────────────────────────────────────────
    "unsupported_device":           "Unsupported Device",  # TODO
    "unsupported_conn":             "Unsupported connection mode",  # TODO
    "mtp_unavailable":              "MTP functions are not available!",  # TODO
    "mtp_connected":                "✅ MTP Connected",  # TODO
    "mtp_not_connected":            "❌ MTP not Connected",  # TODO
    "saved_mtp":                    "Saved MTP Devices:",  # TODO
    "mtp_copy_failed":              "Copy from the Dwarf incomplete: {copied}/{total} files. {reason}",  # TODO
    "mtp_copy_done":                "{total} files copied and checked.",  # TODO
    "mtp_file_not_received":        "{file} was not received completely: is the Dwarf still connected?",  # TODO
    "mtp_session_unreachable":      "The session can't be reached on the Dwarf: check that it is connected in MTP mode.",  # TODO
    "mtp_stay_on_page":             "⚠️ Copy in progress: stay on this page until it ends, otherwise its progress and result are no longer shown.",  # TODO
    "mtp_dest_folder":              "Another folder",  # TODO
    "mtp_store_in_folder":          "Store in {folder}",  # TODO
    "mtp_drive_other_dwarf":        "{drive} is the backup drive of {dwarf}, not of this Dwarf.",  # TODO
    "mtp_session_registered":       "The session is registered on {drive}.",  # TODO
    "mtp_session_not_registered":   "But the analysis did not register the session on {drive}: run an analysis from Backup Settings.",  # TODO

    # ── Backup Drive configuration ────────────────────────────────────────────────
    "backup_drive":                 "Backup Drive",  # TODO
    "backup_drive_saved":           "Backup drive saved.",  # TODO
    "backup_drive_deleted":         "BackupDrive deleted.",  # TODO
    "backup_destination":           "Destination: Backup Drive",  # TODO
    "select_destination":           "Select Destination",  # TODO
    "destination_dir":              "Destination Directory:",  # TODO
    "destination_dir2":             "Destination Directory",  # TODO
    "add_backup_drive":             "➕ Add New BackupDrive",  # TODO
    "go_backup_settings":           "➕ Go to Backup Settings",  # TODO
    "save_update_drive":            "Save / Update Backup Drive",  # TODO
    "delete_backup_drive":          "🗑️ Delete Backup Drive",  # TODO
    "delete_backup_entries":        "🗑️ Delete Backup Entries",  # TODO
    "backup_entries_deleted":       "Backup entries and DwarfData deleted.",  # TODO
    "invalid_backup_drive":         "Invalid backup Drive selection.",  # TODO
    "this_folder_registered":       "This folder is already registered.",  # TODO
    "no_backup_drive_loc":          "No BackupDrive registered at this location.",  # TODO
    "no_backup_drive":              "No Backup Drive configured yet.",  # TODO
    "no_backup_selected":           "No Backup Drive selected.",  # TODO
    "need_backup_drive":            "You need to add a Backup Drive before you can backup sessions.",  # TODO
    "backup_drive_saved2":          "✅ Backup Drive saved!",  # TODO
    "select_backup_drive":          "Please select a Backup Drive.",  # TODO
    "select_existing_drive":        "Select Existing BackupDrive",  # TODO
    "select_backup_session":        "Select Backup Session:",  # TODO
    "analyze_drive":                "🔍 Analyze Current Drive",  # TODO
    "analyze_dwarf_drive":          "🔍 Analyze Dwarf Drive",  # TODO
    "drive_in_use_backup":          "This Backup Drive is still in use by one or more backup entries. Please delete them first.",  # TODO
    "drive_in_use_manual":          "This Backup Drive is still in use by one or more manual entries. Please delete them first.",  # TODO
    "backup_info_updated":          "BackupDrive info updated",  # TODO
    "backup_drive_used_manual":     "Dieses Sicherungslaufwerk wird noch von manuellen Sitzungen verwendet: zuerst entfernen.",
    "backup_drive_used_entries":    "Dieses Sicherungslaufwerk hat noch Sitzungen in der Datenbank: zuerst seine Einträge löschen, dann das Laufwerk.",
    "backup_sessions_moved":        "{count} Sitzung(en) dieses Laufwerks seinem neuen Dwarf zugeordnet.",
    "no_backup_drive_sel":          "No backup drive selected.",  # TODO
    "dest_already_exists":          "The destination:\n'{dest_path}' already exists.\nAre you sure you want to continue?",  # TODO
    "notify_dest_already_exists":   "The destination: '{dest_path}' already exists!",  # TODO
    "please_backup_dir":            "Please choose the main backup directory for your Dwarf astrophotography images or dark files.",  # TODO
    "please_astro_dir":             "Please select the Astronomy directory within the mapped USB drive.",  # TODO
    "select_astro_info":            "You can select a specific subfolder where your astrophotography session images are stored.",  # TODO
    "scanning_backup_location":     "🔍 Scanning: {location}, please wait...",  # TODO
    "button_end_analysis_errors":   "Close and Show Results",  # TODO

    # ── Backup operations ─────────────────────────────────────────────────────────
    "launch_backup":                "Launch Backup Dwarf Data...",  # TODO
    "start_backup":                 "Start Backup",  # TODO
    "cancel_backup":                "Cancel Backup",  # TODO
    "backup_complete":              "✅ Backup completed successfully!",  # TODO
    "backup_verified":              "✅ Backup complete and verified!",  # TODO
    "backup_incomplete":            "⚠️ Backup incomplete due to failures.",  # TODO
    "backup_cancelled":             "❌ Backup cancelled by user.",  # TODO
    "show_backup_data":             "🗂️ Show Backup Data",  # TODO
    "show_dwarf_data":              "🗂️ Show Dwarf Data",  # TODO
    "backup_selected":              "📦 Backup Selected Sessions",  # TODO
    "showing_backup":               "Showing Backup Data...",  # TODO
    "restore_selected":             "📦 Restore Selected Sessions",  # TODO
    "go_explore_backup":            "Would you like to go to Explore now to back up your Dwarf sessions?",  # TODO
    "offer_backup_msg":             "Would you like to go to Explore now to back up your Dwarf sessions? Sessions not yet backed up will be shown automatically.",  #TODO                                                                                                                                                                      "delete_entries_sessions":      "Delete entries AND sessions",  # TODO
    "delete_entries_sessions":      "Delete entries AND sessions",  # TODO
    "delete_entries_only":          "Delete entries only",  # TODO
    "manual_session_info":          "ManualSession records hold the metadata (RA/Dec, description, file paths).",  # TODO
    "select_session_for":           "Select a session for",  # TODO
    "session_previous":             "Vorherige Sitzung",
    "session_next":                 "Nächste Sitzung",
    "select_a_session":             "Select a session",  # TODO
    "backup_available_on":          "Backup Available on:",  # TODO
    "all_backups":                  "(All Backups)",  # TODO
    "all_dwarfs":                   "(All Dwarfs)",  # TODO
    "all_sessions":                 "[ALL SESSIONS]",  # TODO
    "total_matching":               "Total matching sessions:",  # TODO
    "sessions_found":               "sessions were found, totaling",  # TODO
    "session_found":                "session was found, totaling",  # TODO
    "stacks_exp":                   "stacks and a total exposure time of",  # TODO
    "stack_exp":                    "stack and a total exposure time of",  # TODO
    "no_session_found":             "No Session found.",  # TODO

    # ── Transfer ──────────────────────────────────────────────────────────────────
    "transfer":                     "Transfer",  # TODO
    "transfer_mode":                "Transfer Mode",  # TODO
    "source_dir":                   "Source Directory:",  # TODO
    "source_directory":             "Source Directory:",  # TODO
    "select_source":                "Select Source",  # TODO
    "source_usb":                   "Source: Dwarf USB Drive",  # TODO
    "stop_transfer":                "🛑 Stop Transfer",  # TODO
    "transfer_running":             "🔄 Transfer running — you can browse other pages and come back.",  # TODO
    "transfer_warning":             "⚠️ Transfer in progress",  # TODO
    "transfer_close_warn":          "⚠️ Transfer in progress — closing the app will stop the transfer.",  # TODO
    "transfer_reset":               "Transfer state reset — you can start a new transfer.",  # TODO
    "transfer_history":             "📋 Transfer History",  # TODO
    "transfer_history_log":         "📋 Transfer History Log",  # TODO
    "cancel_import":                "Cancel Import",  # TODO
    "cancel_restore":               "Cancel Restore",  # TODO
    "cancel_transfer":              "Cancel Transfer",  # TODO
    "backup_session":               "Backup Session",  # TODO
    "check_integrity":              "Check Session Integrity",  # TODO
    "data_source":                  "Data source:",  # TODO
    "before":                       "Before",  # TODO
    "after":                        "After",  # TODO
    "no_source_dir":                "No source Directory selected.",  # TODO
    "no_dest_dir":                  "No destination Directory selected.",  # TODO
    "cancel_transfer_warn":         "⚠️ Closing the app will stop the transfer.",  # TODO
    "transfer_cancellation":        "🛑 Transfer cancellation requested...",  # TODO
    "no_usb_location":              "No USB location selected",  # TODO
    "usb_inaccessible":             "USB Directory is inaccessible.",  # TODO
    "select_usb_folder":            "Select USB Folder",  # TODO
    "select_sub_folder":            "Select Sub Folder",  # TODO
    "wait_complete":                "Please wait for it to complete before starting a new one.",  # TODO
    "select_src_dir":               "Select a Source Directory",  # TODO
    "select_dst_dir":               "Select a Destination Directory",  # TODO
    "start_restore":                "Start Restore",  # TODO
    "start_repair_transfer":        "Start Repair Mosaic Transfer",  # TODO
    "start_merge_transfer":         "Start Merge Mosaic Transfer",  # TODO
    "transfer_background":          "💡 Transfer runs in the background — you can navigate to other pages and return. Closing the app will stop the transfer.",  # TODO
    "copy_complete":                "Copy complete ({copied}/{total} files)",  # TODO
    "db_sync_progress":             "Database sync in progress.",  # TODO
    "ftp_read_only":                "FTP is read-only: Restore not allowed.",  # TODO
    "transferring":                 "Transferring",  # TODO
    "syncing_session_files":        "🔄 Syncing session files...",  # TODO
    "transfer_complete":            "Transfer complete: {copied}/{total} files copied successfully",  # TODO
    "transfer_cancelled":           "Transfer cancelled after {copied}/{total} files",  # TODO
    "transfer_error_msg":           "Error after {copied}/{total}: {error}",  # TODO
    "last_transfer_ok":             "Last transfer OK — {mode} | {dwarf} → {backup} | {session} ({copied}/{total} files) at {ts}",  # TODO
    "last_transfer_interrupted":    "Last transfer interrupted — {mode} | {dwarf} → {backup} | {session} ({copied}/{total} files) at {ts}",  # TODO
    "transfer_already_running":     "A transfer is already running ({copied}/{total} files copied).",  # TODO
    "transfer_interrupted":         "⚠️ Last transfer was interrupted: {copied}/{total} files copied from {src}. You can restart the transfer to complete it.",  # TODO
    "disk_space_short":             "Not enough free space: {needed} GB needed, {free} GB free ({path})",  # TODO
    "sessions_partly_transferred":  "{done} of {total} session(s) transferred",  # TODO
    "disk_full":                    "Disk full ({file})",  # TODO
    "disk_full_msg":                "❌ Disk full — transfer stopped after {verified}/{total} files.",  # TODO
    "sessions_indexed":             "✅ {copied}/{total} files — {dwarf} dwarf + {backup} backup sessions indexed",  # TODO
    "force_reset_transfer":         "⚠️ Force Reset Transfer State",  # TODO
    "no_connection_available":      "No connection available",  # TODO
    "source_dwarf_ftp":             "Source: Dwarf Drive (FTP)",  # TODO
    "source_dwarf":                 "Source: Dwarf Drive",  # TODO
    "source_cali_ftp":              "Source: Dwarf CALI_FRAME (FTP)",  # TODO
    "source_cali":                  "Source: Dwarf CALI_FRAME",  # TODO
    "source_dark_ftp":              "Source: Dwarf DWARF_DARK (FTP)",  # TODO
    "source_dark":                  "Source: Dwarf DWARF_DARK",  # TODO
    "source_repaired_mosaic":       "Source: Repaired Mosaic Temp Directory",  # TODO
    "source_merged_mosaic":         "Source: Merged Mosaic Temp Directory",  # TODO
    "source_backup_drive":          "Source: Backup Drive",  # TODO
    "dest_backup_drive":            "Destination: Backup Drive",  # TODO
    "dest_dwarf_ftp":               "Destination: Dwarf Drive (FTP)",  # TODO
    "dest_dwarf":                   "Destination: Dwarf Drive",  # TODO
    "the_dwarf_dir":                "the Dwarf directory!",  # TODO
    "the_backup_dir":               "the backup directory!",  # TODO
    "scanning_backup_drive":        "🔍 Scanning Backup drive, please wait...",  # TODO
    "scanning_dwarf_drive":         "🔍 Scanning Dwarf drive, please wait...",  # TODO
    "end_scanning_backup":          "End of Scanning Backup drive",  # TODO
    "end_scanning_dwarf":           "End of Scanning Dwarf drive",  # TODO
    "scanning_dwarf":               "🔍 Scanning Dwarf drive, please wait...",  # TODO
    "analysing_backup_drive":       "🔍 Analysing backup drive...",  # TODO
    "no_local_dwarf_dir":           "No local Dwarf directory",  # TODO
    "archive_mode":                 "Archive",  # TODO
    "restore_mode":                 "Restore",  # TODO
    "ftp_not_connected":            "❌ FTP Error: not connected",  # TODO
    "ftp_connected_dwarf2":         "✅ Connected to Dwarf2 FTP",  # TODO
    "ftp_connected":                "✅ Connected to FTP",  # TODO
    "ftp_not_dwarf":                "❌ Connected to FTP (not Dwarf)",  # TODO
    "ftp_no_ip":                    "❌ Please enter an IP address",  # TODO
    "ftp_disconnected":             "FTP disconnected",  # TODO
    "no_restacked":                 "No RESTACKED or STARTRAILS folder found on FTP or access failed",  # TODO

    # ── Explore / Sessions ────────────────────────────────────────────────────────
    "session_dir":                  "Directory",  # TODO
    "identify_target":              "🖼️ Identify Target",  # TODO
    "show_details":                 "Show Details",  # TODO
    "hide_details":                 "Hide Details",  # TODO
    "show_gallery":                 "🖼️ Show Gallery",  # TODO
    "show_fullscreen":              "Show fullscreen",  # TODO
    "open_folder":                  "📂 Browse",  # TODO
    "open_folder_icon":             "🗁 Open",  # TODO
    "open_folder_btn":              "🗁 Open",  # TODO
    "view_session":                 "🔭 View Session in Explore",  # TODO
    "no_stacked":                   "(no stacked found on Dwarf)",  # TODO
    "no_thumbnail":                 "(no thumbnail available)",  # TODO
    "favorite_add":                 "Click to Add to Favorites",  # TODO
    "favorite_remove":              "Click to Remove from Favorites",  # TODO
    "confirm_favorite_remove":      "Are you sure you want to remove this image from your favorites?",  # TODO
    "press_esc":                    "Press ESC to close the image",  # TODO
    "show_fullscreen_img":          "Show Fullscreen Image",  # TODO
    "show_fullscreen_btn":          "Show fullscreen",  # TODO
    "open_in_aladin":               "🌌 Open in Aladin",  # TODO
    "open_in_explorer":             "🔎 Open in Explorer",  # TODO
    "original":                     "📷 Original",  # TODO
    "astro_gallery":                "⭐ Astro Gallery ⭐",  # TODO
    "astro_gallery2":               "🧩 Astro Gallery",  # TODO
    "favorites_gallery":            "⭐ My Favorite images ⭐",  # TODO
    "no_images_object":             "No images found for this object.",  # TODO
    "no_images":                    "No images found.",  # TODO
    "no_fav_images":                "No favorite images found.",  # TODO
    "go_explore":                   "🔭 Go to Explore",  # TODO
    "session_list":                 "Session List",  # TODO
    "no_session_selected":          "No session selected.",  # TODO
    "favorite_updated":             "Favorite updated.",  # TODO
    "session_removed":              "Session removed from database.",  # TODO
    "session_not_found":            "Session not found",  # TODO
    "session_not_found_db":         "Session not found in database.",  # TODO
    "delete_session":               "🗑️ Delete Session",  # TODO
    "delete_session_btn":           "🗑️ Delete session",  # TODO
    "delete_manual_entries":        "🗑️ Delete Manual Entries",  # TODO
    "also_delete_manual":           "🗑️ Also delete ManualSession records?",  # TODO
    "no_linked_manual":             "No linked Manual session found.",  # TODO
    "no_linked_dwarf":              "No linked Dwarf session for this import.",  # TODO
    "session_registered":           "✅ Session registered in database.",  # TODO
    "resolution_complete":          "✅ Resolution completed",  # TODO
    "analyzing_fits":               "🔍 Analysing Fits Image...",  # TODO
    "no_fits_resolve":              "No FITS files to resolve.",  # TODO
    "no_info_fits":                 "No info found in FITS file!",  # TODO
    "not_fits_url":                 "Not a FITS file URL",  # TODO
    "resolve_file":                 "🪐 Resolve File",  # TODO
    "resolve_files":                "🪐 Resolve Files",  # TODO
    "only_backed_up":               "Only show backed up sessions present on selected Dwarf",  # TODO
    "only_backed_not_dwarf":        "Only show backed up sessions but deleted on selected Dwarf",  # TODO
    "only_duplicates":              "Only show duplicates backed up sessions",  # TODO
    "only_not_backed":              "Only show sessions not yet backed up on selected Dwarf",  # TODO
    "only_already_backed":          "Only show sessions already backed up on selected Dwarf",  # TODO
    "prepare_siril":                "📡 Prepare for Siril",  # TODO
    "prepare_siril_megastack":      "📡 Megastack for Siril",  # TODO
    "siril_megastack_min2":         "Select at least 2 sessions for a Megastack",  # TODO
    "siril_megastack_single":       "Single filter — simple Megastack",  # TODO
    "siril_megastack_multi":        "Multi-filter combination",  # TODO
    "siril_megastack_mode_label":   "Stacking mode",  # TODO
    "siril_megastack_mode_raw":     "Raw files",  # TODO
    "siril_megastack_mode_stacked_panels":   "Already-stacked panels",  # TODO
    "siril_megastack_mode_hint":    "Bereits gestackt: nutzt das vom Dwarf gestackte Bild, eines pro Session (oder pro Mosaik-Panel)",
    "siril_megastack_summary":      "{sessions} Sessions · {filters} Filter",
    "siril_megastack_stacked_tag":  "bereits gestackte Bilder",
    "filter_objects":               "🔍 Filter objects...",  # TODO
    "view_linked_manual":           "🔗 View linked Manual session",  # TODO
    "show_panels":                  "🧩 Show Current Panels",  # TODO
    "show_panel":                   "Show Panel",  # TODO
    "generate_panorama":            "Generate Panorama",  # TODO
    "manual_sessions_found":        "manual sessions found.",  # TODO
    "manual_session_found":         "manual session found.",  # TODO
    "last_scan_label":              "Last Scan on:",  # TODO
    "taken":                        "Taken",  # TODO
    "restack":                      "Restack",  # TODO
    "stacked_shots":                "stacked shots for a total exposure time of",  # TODO
    "stacked_shots_one":            "stacked shot for a total exposure time of",  # TODO
    "classified_as":                "Classified as:",  # TODO
    "directory_size":               "Directory Size",  # TODO
    "filename":                     "Filename",  # TODO
    "panels_found":                 "panel(s) found",  # TODO
    "images_found":                 "images found",  # TODO
    "fits_files_in_folder":         "FITS file(s) in session folder",  # TODO
    "no_fits_on_disk":              "No sub-exposure fits files were found on the disk",  # TODO
    "folder_not_exist":             "Folder does not exist:\n{path}",  # TODO
    "backup_folder_unreachable":    "Folder not reachable (drive disconnected?): {path}", # TODO
    "folder_deleted":               "Folder deleted:\n{path}",  # TODO
    "error_deleting_folder":        "Error deleting folder:\n{e}",  # TODO
    "fits_cleanup_confirm_title":   "Confirm FITS Cleanup on Dwarf",  # TODO
    "fits_cleanup_confirm_msg":     "⚠️ Are you sure you want to clean up FITS files on the Dwarf for this session?\n\nAll raw FITS files will be permanently removed.\nThe final stacked FITS file will be kept.\n\n",  # TODO
    "fits_restore_confirm_title":   "Confirm FITS Cleanup on Dwarf",  # TODO
    "fits_restore_confirm_msg":     "⚠️ Are you sure you want to restore FITS files on the Dwarf for this session?\n\n",  # TODO
    "image_quality":                "Images quality: ",  # TODO
    "zip_missing_panels_ok":        "ZIP file missing (Dwarf did not finish compressing) — using panel FITS directly to reconstruct",  # TODO
    "zip_missing_no_panels":        "ZIP file missing and no panel FITS found — cannot reconstruct the mosaic",  # TODO

    # ── Manual Session ────────────────────────────────────────────────────────────
    "add_manual_session":           "Add Manual Session",  # TODO
    "edit_manual_session":          "Edit Manual Session",  # TODO
    "enter_new_session_name":       "Enter new session name",  # TODO
    "backup_files":                 "Backup {mode} Files",  # TODO
    "import_files":                 "Import Files",  # TODO
    "upload_files":                 "Upload {type}",  # TODO
    "update_session_files":         "Update Session Files",  # TODO
    "select_fits_files":            "Select {mode} FITS file(s)",  # TODO
    "fits_files_list":              "Added FITS files list",  # TODO
    "choose_failed":                "Choose Failed session",  # TODO
    "choose_new":                   "Choose new session",  # TODO
    "edit_session":                 "✏️ Edit session",  # TODO
    "view_linked_dwarf":            "🔗 View linked Dwarf session",  # TODO
    "identify_target_btn":          "🖼️ Identify target",  # TODO
    "select_local_fits":            "Select Local FITS Files (optional)",  # TODO
    "select_local_jpg":             "Select Local JPG Files (optional)",  # TODO
    "select_local_png":             "Select Local PNG Files (optional)",  # TODO
    "files_already_session":        "Files already in session (edit mode)",  # TODO
    "primary_fits_deleted":         "Primary FITS deleted — please upload a replacement.",  # TODO
    "db_saved_failed":              "⚠️ Files saved but database registration failed.",  # TODO
    "tag_optional":                 "Help: Tag is Optional. Leave empty for a single version.\nUse a tag (e.g. 'v2', 'Siril') to keep multiple imports of the same session side by side.\n",  # TODO
    "tag_help_optional":            "Help: Tag is Optional. Leave empty for a single version.\nUse a tag (e.g. 'v2', 'Siril') to keep multiple imports of the same session side by side.\n",  # TODO
    "tag_optional_tooltip":         "Tag is Optional. The files will be saved in a sub-folder: session_name / tag",  # TODO
    "exists_add_tag":               "⚠️ Already exists — add a Tag to create a new version or files will be added to the existing one",  # TODO
    "already_exists_add_tag":       "⚠️ '{dirname}/{tag}' already exists — choose a different tag or files will be added to the existing one",  # TODO
    "add_a_tag":                    "Add a tag",  # TODO
    "change_tag":                   "Change tag",  # TODO
    "new_session_tag":              "new {mode} session (tag: {tag})",  # TODO
    "new_session_no_tag":           "new {mode} session",  # TODO
    "fits_optional_tooltip":        "First FITS → renamed to stacked-16_{session}.fits\nAdditional FITS → original filename kept\n(e.g. Cave_Nebula_Starless.fits stays as-is)",  # TODO
    "enter_fits_URL":               "Enter FITS file URL (https://...)",  # TODO
    "tooltip_fits_URL":             "Suffix added to the filename for Stellar Studio files.\nLeave empty for the first/main stack.",  # TODO
    "stars_only":                   "Stars Only",  # TODO
    "starless":                     "Starless",  # TODO
    "update_session_files":         "Update Session Files",  # TODO
    "folder_not_in_loc":            "Selected folder is not inside the Location folder.",  # TODO
    "fits_icon_clicked":            "FITS icon clicked",  # TODO
    "jpg_icon_clicked":             "JPG icon clicked",  # TODO
    "png_icon_clicked":             "PNG icon clicked",  # TODO
    "copy_fits_jpg":                "Copy Fits/JPG Session Files, Check it to do Megastack on Dwarf",  # TODO
    "please_select_session":        "Please select a session",  # TODO
    "set_cali_loc":                 "Please set a CALI_FRAME location.",  # TODO
    "please_select_dwarf":          "Please select a Dwarf first",  # TODO
    "empty_archive":                "🗑️ Empty Local Archive",  # TODO
    "remove_all_files":             "🗑️ Remove all files",  # TODO
    "resolving_image":              '🔍 Resolving Image, please wait..',  # TODO
    "no_files_remaining_reset":     "⚠️ Upload widget was reset. No files remaining in session.",  # TODO
    "no_files_remaining":           "No files remaining in session folder.",  # TODO
    "no_files_to_backup":           "No files to backup.",  # TODO
    "no_files_to_copy":             "No files to copy.",  # TODO
    "session_taken":                "Session taken on",  # TODO
    "total_exposure":               "for a total exposure time of",  # TODO
    "unresolved":                   "UNRESOLVED",  # TODO
    "fits_read":                    "✅ FITS read:",  # TODO
    "original_fallback":            "⚠️ Coordinates from the original linked session were used as fallback.",  # TODO
    "no_coordinates_found":         "⚠️ No coordinates found in the FITS file — ",  # TODO
    "original_fallback_end":        "Coordinates from the original linked session were used as fallback.",  # TODO
    "destination_not_found":        "❌ Destination path not found:",  # TODO
    "no_permission":                "❌ No permission to create:",   # TODO
    "os_error_creating":            "❌ OS error while creating",  # TODO
    "all_files_saving":             "✅ All files saved in:",  # TODO
    "files_copied":                 "✅ Copied:",  # TODO
    "files_copied_result":          "files Copied:",  # TODO
    "files_copied_failed":          "⚠️ Failed to copy",  # TODO
    "backup_partial":               "⚠️ Backup partially completed",  # TODO
    "database_error":               "⚠️ Database error:",  # TODO
    "error_backup":                 "❌ Unexpected error during backup:",  # TODO

    # ── DSO Catalog ───────────────────────────────────────────────────────────────
    "catalog":                      "Catalog",  # TODO
    "assign_dso":                   "Assign/Change DSO",  # TODO
    "dso_assigned":                 "DSO assigned/updated!",  # TODO
    "delete_unused":                "Delete Astro Objects not used anymore",  # TODO
    "astro_purged":                 "AstroObject data have been purged!",  # TODO
    "export_csv":                   "Export Associations to CSV",  # TODO
    "constellation_exact":          "Constellation (exact)",  # TODO
    "type_exact":                   "Type (exact)",  # TODO
    "custom_description":           "Edit or enter custom description",  # TODO
    "select_dso":                   "Select DSO",  # TODO
    "search_dso":                   "Search (designation, name, constellation, type)",  # TODO
    "dso_astro_assoc":              "AstroObject to DSO Association",  # TODO
    "error_astro_purge":            "Error occurs during AstroObject purge!",  # TODO
    "dso_wizard_open":              "Link objects without DSO",  # TODO
    "dso_wizard_title":             "🔗 Link objects without DSO",  # TODO
    "dso_wizard_loading":           "Loading catalog and objects…",  # TODO
    "dso_wizard_load_error":        "Loading error: {error}",  # TODO
    "dso_wizard_progress":          "Object {current} / {total}",  # TODO
    "dso_wizard_session_n":         "Session {current} / {total}",  # TODO
    "dso_wizard_no_image":          "No stacked image found for this session.",  # TODO
    "dso_wizard_proposal":          "Proposal: {designation} — {name} ({sep}° away)",  # TODO
    "dso_wizard_no_proposal":       "No catalog object within 1°: pick a nearby one below or search manually.",  # TODO
    "dso_wizard_candidate":         "Catalog object to link",  # TODO
    "dso_wizard_name_match":        "name match",  # TODO
    "dso_wizard_update_desc":       "Replace the description with the catalog one",  # TODO
    "dso_wizard_yes":               "Yes, link",  # TODO
    "dso_wizard_no":                "No, next",  # TODO
    "dso_wizard_manual":            "Search manually…",  # TODO
    "dso_wizard_stop":              "Stop",  # TODO
    "dso_wizard_summary":           "Done: {linked} object(s) linked, {skipped} skipped, {no_coords} without session coordinates.",  # TODO
    "dso_check_open":               "Check session consistency",  # TODO
    "dso_check_title":              "🧭 Objects whose sessions do not match their DSO",  # TODO
    "dso_check_intro":              "Finds the objects having sessions whose RA/DEC is far from the catalog position of the linked DSO (wrong DSO chosen, Unknown object linked to the wrong neighbour…). The object of a session comes from its folder name and is kept: the fix is to link the object to the right DSO, which survives a rescan.",  # TODO
    "dso_check_threshold":          "Maximum distance (°)",  # TODO
    "dso_check_run":                "Analyse",  # TODO
    "dso_check_none":               "No inconsistent object found.",  # TODO
    "dso_check_progress":           "Object {current} / {total}",  # TODO
    "dso_check_relink":             "Link the object to this DSO",  # TODO
    "dso_check_other_sessions":     "{count} other session(s) of this object match {designation}.",  # TODO
    "dso_check_separation":         "This session is {sep}° away from {designation}.",  # TODO
    "dso_check_summary":            "Done: {relinked} object(s) linked to a new DSO, {skipped} skipped.",  # TODO
    "dso_check_mode_objects":       "⭐ Objects: sessions far from their object's DSO",  # TODO
    "dso_check_mode_groups":        "✨ Groups: sessions filed in the wrong sub-folder",  # TODO
    "groups_check_intro":           "Checks every group (sub-folder) at once and lists only the sessions far from the group: its DSO, or the position of most of its sessions for a group without DSO. Unknown / MOSAIC_Unknown / Manual are not checked.",  # TODO
    "groups_check_title":           "✨ Sessions filed in the wrong group",  # TODO
    "groups_check_reference":       "reference: {reference}",  # TODO
    "groups_check_count":           "{count} session(s)",  # TODO
    "groups_check_summary":         "{count} misfiled session(s) in {groups} group(s).",  # TODO
    "groups_check_none":            "No misfiled session found.",  # TODO
    "catalog_filter_all":           "All",  # TODO
    "catalog_filter_objects":       "⭐ Objects",  # TODO
    "catalog_filter_groups":        "✨ Groups",  # TODO
    "check_summary":                "{count} inconsistent session(s) — reference: {reference}",  # TODO
    "check_ref_medoid":             "position of most sessions",  # TODO
    "check_ref_name":               "{designation} (from the group name)",  # TODO
    "check_split":                  "Group mixing several targets (no clear majority): no session singled out, check the detected objects.",  # TODO
    "groups_check_split_count":     "{count} group(s) mixing several targets.",  # TODO
    "check_no_reference":           "No reference (group without DSO and fewer than 3 sessions, or default group): detection only.",  # TODO
    "check_no_coords":              "No coordinates",  # TODO
    "check_nothing_nearby":         "no catalog object nearby",  # TODO
    "check_detected":               "Detected: {detected}",  # TODO
    "check_distance":               "{sep}° from the reference",  # TODO
    "preview_image":                "View the image",  # TODO
    "open_in_explore":              "Open in Explore (identify the target…)",  # TODO
    "position_solved":              "📐 solved position",  # TODO
    "position_goto":                "goto position",  # TODO
    "position_goto_offset":         "(goto {offset}° away)",  # TODO
    "use_plate_solving":            "Use plate solving (ignore the goto coordinates)",  # TODO
    "plate_solving_running":        "Blind plate solving in progress (can take a few minutes)…",  # TODO
    "plate_solving_existing":       "Existing plate solving ({solver}, {date})",  # TODO
    "plate_solving_redo":           "Astrometrie wiederholen",
    "plate_solving_redo_hint":      "Löst das Bild erneut und ersetzt die vorhandene Lösung. Schlägt dies fehl, bleibt die vorhandene erhalten.",
    "plate_solving_redone":         "Astrometrie wiederholt",
    "plate_solving_kept":           "vorhandene Lösung bleibt erhalten.",
    "plate_solved_position":        "📐 Solved position: RA {ra}, DEC {dec} — {offset}° from the goto coordinates",  # TODO
    "solve_err_not_found":          "Session not found.",  # TODO
    "solve_err_mosaic":             "Raw mosaic: solved panel by panel by the astrometry scan.",  # TODO
    "solve_err_no_image":           "No image to solve for this session.",  # TODO
    "solve_err_failed":             "Plate solving failed",  # TODO
    "move_sessions_btn":            "Sessions",  # TODO
    "move_sessions_tip":            "Archive sessions (move)",  # TODO
    "move_sessions_title":          "📁 Archive sessions — {name}",  # TODO
    "move_no_session":              "No archive session for this object.",  # TODO
    "move_button":                  "Move",  # TODO
    "move_in_archive":              "Move in the archive…",  # TODO
    "move_title":                   "📦 Move the session in the archive",  # TODO
    "move_current":                 "Currently: {drive} · {location}",  # TODO
    "move_archive":                 "Destination archive",  # TODO
    "move_unavailable":             "not available",  # TODO
    "move_root":                    "Archive root (no group)",  # TODO
    "move_existing":                "Existing sub-folder",  # TODO
    "move_new":                     "New sub-folder",  # TODO
    "move_existing_folder":         "Sub-folder (★ = already holds sessions of this object)",  # TODO
    "move_new_folder":              "Name of the new sub-folder",  # TODO
    "move_attached_warning":        "{notes} note(s) and {wcs} plate solving result(s) of this session are kept with it.",  # TODO
    "move_scan_info":               "The session folder is not renamed. After the move, only this folder is analysed, as after a transfer: the sub-folder gives the group, the folder name keeps the object.",  # TODO
    "move_done":                    "Session moved to {path}",  # TODO
    "move_err_name":                "Invalid sub-folder name.",  # TODO
    "move_err_not_found":           "Session not found in the database.",  # TODO
    "move_err_other_dwarf":         "The destination archive belongs to another Dwarf.",  # TODO
    "move_err_manual":              "A manual session is built on this session: it cannot be moved.",  # TODO
    "move_err_src_missing":         "The session folder is not available (drive disconnected?).",  # TODO
    "move_err_dst_missing":         "The destination archive is not available.",  # TODO
    "move_err_same":                "The session is already there.",  # TODO
    "move_err_exists":              "A folder with this name already exists at the destination.",  # TODO
    "move_err_io":                  "The move failed (see the log).",  # TODO
    "move_err_scan":                "Folder moved, but the analysis did not register it: run an analysis from Backup Settings.",  # TODO

    # ── Session Notes ─────────────────────────────────────────────────────────────
    "notes_title":                  "🔭 Session Observations",  # TODO
    "notes_moon":                   "Moon:",  # TODO
    "notes_seeing":                 "Seeing:",  # TODO
    "notes_location":               "📍 Observation site",  # TODO
    "notes_summary":                "Summary (shown directly)",  # TODO
    "notes_summary_ph":             "e.g. Great night, light wind, good transparency",  # TODO
    "notes_detail":                 "Detailed notes",  # TODO
    "notes_detail_ph":              "Conditions, equipment, observations...",  # TODO
    "notes_add_btn":                "📋 Add observations",  # TODO
    "notes_edit_tooltip":           "Edit observations",  # TODO
    "notes_saved":                  "Observations saved ✓",  # TODO
    "notes_after_import":           "Observations can be added after the session is imported.",  # TODO
    "notes_section":                "📋 Observations (optional)",  # TODO

    # ── Moon phases ───────────────────────────────────────────────────────────────
    "moon_new":                     "New Moon",  # TODO
    "moon_waxing_crescent":         "Waxing Crescent",  # TODO
    "moon_first_quarter":           "First Quarter",  # TODO
    "moon_waxing_gibbous":          "Waxing Gibbous",  # TODO
    "moon_full":                    "Full Moon",  # TODO
    "moon_waning_gibbous":          "Waning Gibbous",  # TODO
    "moon_last_quarter":            "Last Quarter",  # TODO
    "moon_waning_crescent":         "Waning Crescent",  # TODO

    # ── Dark Library ──────────────────────────────────────────────────────────────
    "dark_library":                 "Dark Library",  # TODO
    "dark_inventory":               "Dark Inventory",  # TODO
    "dark_library_deleted":         "Dark Library deleted.",  # TODO
    "save_update_library":          "Save / Update Library",  # TODO
    "delete_library":               "🗑️ Delete Library",  # TODO
    "add_library":                  "➕ Add New Library",  # TODO
    "select_existing_lib":          "Select Existing Dark Library",  # TODO
    "dark_lib_saved":               "✅ Dark Library saved.",  # TODO
    "dark_lib_failed":              "❌ Failed to save library.",  # TODO
    "scan_library":                 "🔍 Scan Library",  # TODO
    "download_darks":               "📥 Download Darks",  # TODO
    "show_all_libraries":           "📋 Show All Libraries",  # TODO
    "no_library_selected":          "No library selected.",  # TODO
    "no_dark_files":                "⚠️ No dark files found matching the naming convention.",  # TODO
    "expected_format":              "Expected format",  # TODO
    "total_dark_files":             "✅ {total} dark file(s) found.",  # TODO
    "set_cali_first":               "Please set a CALI_FRAME location first.",  # TODO
    "save_lib_first":               "Save the library first to set the CALI_FRAME location.",  # TODO
    "no_subfolders":                "No subdirectories found in Astronomy folder.",  # TODO
    "darks_matched_range":          "dark(s) matched (temp in range)",  # TODO
    "darks_matched_closest":        "dark(s) matched (closest temp)",  # TODO
    "legacy_darks_title":           "✅ Raw darks without a master (DWARF_DARK): {n} frame(s)",  # TODO
    "legacy_darks_hint":            "Raw frames with no CALI_FRAME master (a newer firmware makes none, an older session at a temperature redone since, a master deleted): used for a session like a master - Siril builds the master from them.",  # TODO
    "legacy_darks_undated":         "undated",  # TODO
    "legacy_darks_unknown":         "⚠️ {n} folder(s) of DWARF_DARK not recognised",  # TODO
    "darks_legacy":                 "(DWARF_DARK raw frames)",  # TODO
    "darks_files_temp":             "file(s)  temps:",  #TODO
    "darks_master_raws":            " ({n} raw, {date}, firmware {fw})",  # TODO
    "missing_darks_btn":            "Missing darks",  # TODO
    "missing_darks_btn_hint":       "Compares the Dwarf's sessions with the darks of its libraries",  # TODO
    "missing_darks_title":          "Missing darks",  # TODO
    "missing_darks_running":        "Reading the libraries...",  # TODO
    "missing_darks_legend_none":    "no dark of these settings",  # TODO
    "missing_darks_legend_temp":    "darks, but not at the temperature",  # TODO
    "missing_darks_summary":        "{dwarf} : {n} {lib_sessions}, {ok} covered by the darks of {libs} {lib_label}, {partial} with no dark at their temperature, {none} with no dark of their settings",  # TODO
    "session_singular":             "session",  # TODO
    "session_plural":               "sessions",  # TODO
    "library_singular":             "library",  # TODO
    "library_plural":               "libraries",  # TODO
    "missing_darks_skipped":        "{n} {lib_sessions} without exposure or gain left out",  # TODO
    "missing_darks_all_ok":         "No dark missing for these sessions",  # TODO
    "missing_darks_hint":           "Darks to take (same exposure, gain and binning as the sessions, at about the temperature given):",  # TODO
    "missing_darks_status_none":    "no dark of these settings",  # TODO
    "missing_darks_status_temp":    "darks only at {have}",  # TODO
    "missing_darks_n_sessions":     "{n} {lib_sessions}",  # TODO
    "missing_darks_no_dwarf":       "Select a Dwarf first",  # TODO
    "missing_darks_no_library":     "This Dwarf has no saved Dark Library",  # TODO
    "wcs_mosaic_btn":               "Mosaic (astrometry)",  # TODO
    "wcs_mosaic_title":             "Mosaic by astrometry",  # TODO
    "wcs_mosaic_hint":              "The tiles ticked are assembled: each stacked FITS placed where its sky is (its WCS, else plate solved), refit on the bright stars, its foreground (roof, trees) left out, levelled to its neighbours. The result is linear: background extraction, colour calibration and stretch in Siril.",  # TODO
    "wcs_mosaic_no_fits":           "no stacked FITS",  # TODO
    "wcs_mosaic_output":            "Output FITS",  # TODO
    "wcs_mosaic_open_folder":      "Open the folder",  # TODO
    "wcs_mosaic_folder_missing":   "No folder yet: {path} (made by the first assembly)",  # TODO
    "fg_fix_btn":                  "Fix the foreground",  # TODO
    "fg_fix_title":                "Fix the foreground (trees, roof) from the raw frames",  # TODO
    "fg_fix_hint":                 "Before DWARF 3 V1.5.3.9 / DWARF mini V1.1.4.4, the Dwarf stacked on the stars and the foreground, turning 15° an hour against the sky, came out smeared. From the session's raw frames: the sky stacked on the stars without the foreground, the foreground stacked on itself, both blended - whatever the tracking (EQ or alt-az, the field's turn taken into the registration). The session is untouched.",  # TODO
    "fg_fix_session":              "Session: {name} - {n} raw frames (40 at most used, spread over the session)",  # TODO
    "fg_fix_output":               "Written to: {path} (and its _preview.jpg, _sky.tif, _ground.tif)",  # TODO
    "fg_fix_start":                "Fix",  # TODO
    "fg_fix_open_image":           "Open the image",  # TODO
    "fg_fix_running":              "Fixing the foreground...",  # TODO
    "fg_fix_banner":               "Fixing the foreground of {name}, please wait... ({time})",  # TODO
    "fg_fix_busy":                 "A foreground repair is already running",  # TODO
    "fg_fix_done":                 "Foreground fixed: {path}",  # TODO
    "fg_fix_failed":               "Foreground not fixed: {error}",  # TODO
    "fg_fix_files":                "{subs} frames stacked, foreground {fg}% of the frame. Next to it: the preview, the sky alone (_sky.tif) and the foreground alone (_ground.tif), 16-bit with transparency for an image editor.",  # TODO
    "wcs_mosaic_run":               "Assemble",  # TODO
    "wcs_mosaic_running":           "Assembling... (a few minutes)",  # TODO
    "wcs_mosaic_min2":              "Tick at least two tiles.",  # TODO
    "wcs_mosaic_skipped":           "Left out: {name} ({reason})",  # TODO
    "wcs_mosaic_failed":            "Mosaic not made: {error}",  # TODO
    "wcs_mosaic_tile_line":         "{name}: {stars} catalogue stars, residual {rms}, sky {sky}%",  # TODO
    "wcs_mosaic_done":              "Mosaic written: {path} (and its _preview.jpg)",  # TODO
    "wcs_mosaic_tiff":              "Sky alone, foreground transparent (16-bit TIFF, to lay over a foreground shot in Affinity, Photoshop...): {path}",  # TODO
    "wcs_mosaic_banner":            "Mosaic being assembled, please wait... ({time}) - {step}",  # TODO
    "wcs_mosaic_steps":             "Steps",  # TODO
    "wcs_mosaic_busy":              "A mosaic is already being assembled: wait for it to end.",  # TODO
    "milky_way_mode":               "Milky Way",  # TODO
    "milky_way_desc":               "Tiles of a mosaic (Astro Dwarf Session's Milky Way planner: MW Tile R1C1, R1C2...) assembled by astrometry. Result in a _WCS_MOSAIC folder at the root of the archive (the level of RESTACKED).",  # TODO
    "wcs_mosaic_found":             "Mosaics found on this backup drive",  # TODO
    "wcs_mosaic_add_folder":        "Choose a folder...",  # TODO
    "wcs_mosaic_group":             "{name} - {date} - {n} tile(s)",  # TODO
    "wcs_mosaic_none_found":        "No mosaic tile on this backup drive (session names with R<row>C<col>). Choose a folder of FITS instead.",  # TODO
    "wcs_mosaic_folder_empty":      "No FITS in this folder (or stacked FITS in its subfolders).",  # TODO
    "no_darks_found":               "❌ No matching darks found",  # TODO
    "min_temp":                     "MinTemp",  # TODO
    "eq_mode_label":                "EQ",  # TODO
    "eq_mode_on":                   "ja",  # TODO
    "eq_mode_off":                  "nein",  # TODO
    "fits_filter_label":            "FITS on the Dwarf",  # TODO
    "fits_filter_all":              "All",  # TODO
    "fits_filter_with":             "With",  # TODO
    "fits_filter_without":          "Without",  # TODO
    "fits_filter_tooltip":          "The sessions whose raw FITS are still on the Dwarf (a megastack needs them), or not - from the Storage Report's measure (Measure the Dwarf): a session never measured, or not backed up yet, is in neither.",  # TODO
    "report_backup_missing":        "not found",  # TODO
    "report_backup_missing_hint":   "The drive is connected but this session's folder isn't on it (moved, or put back on another drive): analyze the drive again to remove this old entry.",  # TODO
    "restore_fits_usb_needed":      "Restore FITS: plug the Dwarf in USB",  # TODO
    "restore_fits_usb_hint":        "This is the Dwarf's local copy, not the Dwarf: to put the FITS back on the Dwarf (a megastack needs them), plug it in USB - its FTP is read-only (writing over the network: Dwarf 2 only, SFTP). Then select the session again: Restore FITS copies them from the backup drive.",  # TODO
    "megastack_title_short":         "Megastack on the Dwarf",  # TODO
    "megastack_one_target":          "The sessions must be of one target (here: {targets}).",  # TODO
    "megastack_lite_not_running":    "Dwarfium Lite is not running: it is the one that talks to the Dwarf.",  # TODO
    "megastack_dwarf_unreachable":   "Dwarfium Lite doesn't answer.",  # TODO
    "megastack_dwarf_unknown":       "Dwarfium Lite doesn't know this Dwarf (Dwarf ID or IP).",  # TODO
    "megastack_dwarf_offline":       "The Dwarf is not connected in Dwarfium Lite.",  # TODO
    "megastack_confirm":             "{count} session(s) of {target} ({shots} images) stacked by the Dwarf into Astronomy/RESTACKED/.\nThe Dwarf is busy meanwhile (about 1 h for 600 images): follow it on its page in Dwarfium Lite.",  # TODO
    "megastack_pick_hint":           "Click the sessions of a target to stack together (only one: the Dwarf restacks it).",  # TODO
    "megastack_pick_none":           "No session of this object can be stacked on the Dwarf.",  # TODO
    "megastack_pick_skipped":        "{count} session(s) not offered: megastack results, or no FITS left on the Dwarf.",  # TODO
    "megastack_pick_stacked":        "{count} stacked",  # TODO
    "megastack_mixed":               "Single captures or mosaics, not mixed.",  # TODO
    "megastack_start":               "Start",  # TODO
    "megastack_started":             "Megastack started on the Dwarf: {count} session(s) of {target} - followed in Dwarfium Lite.",  # TODO
    "megastack_lite_old":            "This Dwarfium Lite version can't do it: update it (3.2.6+).",  # TODO
    "megastack_refused":             "Megastack not started: {error}",  # TODO
    "explore_view_copy":             "View",  # TODO
    "explore_view_copy_tip":         "Open this session in Explore on that copy",  # TODO
    "frames_title":                  "Frames",  # TODO
    "frames_counts":                 "{count} frame(s), {rejected} rejected by the Dwarf",  # TODO
    "frames_hint":                   "The Dwarf's JPG of each frame (Thumbnail folder). Click to enlarge (arrows or the mouse wheel: previous / next - spun faster, faster; space: tick); tick the bad ones: their FITS and JPG go, so a megastack or restack takes only the good ones. Red: rejected by the Dwarf (failed_).",  # TODO
    "frames_rejected":               "rejected",  # TODO
    "frames_no_fits":                "no FITS",  # TODO
    "frames_mark":                   "Delete",  # TODO
    "frames_clear_selection":        "Untick all",  # TODO
    "frames_delete":                 "Delete",  # TODO
    "frames_to_trash":               "Move to the trash",  # TODO
    "frames_delete_selected":        "Delete the ticked frames ({count})",  # TODO
    "frames_delete_rejected":        "Delete the rejected frames ({count})",  # TODO
    "frames_confirm_to_trash":       "{count} frame(s): their FITS and JPG are moved to the session's trash (its .trash folder). Restore them or delete them for good from Explore: \"in the trash\", under the session's FITS.",  # TODO
    "frames_confirm_dwarf_not_backed":"{count} frame(s): deleted for good from the Dwarf.\nThis session isn't backed up: they can't be got back.",  # TODO
    "frames_confirm_dwarf_backup_offline":"{count} frame(s): deleted for good from the Dwarf.\nThe session is backed up but its drive isn't connected: they stay in the backup copy (not in its trash).",  # TODO
    "frames_confirm_dwarf_backed":   "{count} frame(s): deleted for good from the Dwarf, and moved to the trash of the backup copy:\n{path}\nRestore them or delete them for good from Explore, Backup mode.",  # TODO
    "frames_also_dwarf":             "Also delete them from the Dwarf, for good (plugged in USB: {path}) - else a later backup of the session brings them back",  # TODO
    "frames_dwarf_deleted":          "{count} frame(s) deleted from the Dwarf.",  # TODO
    "frames_backup_trashed":         "{count} frame(s) moved to the backup copy's trash.",  # TODO
    "frames_deleted":                "{count} frame(s) deleted.",  # TODO
    "frames_trashed":                "{count} frame(s) moved to the trash.",  # TODO
    "frames_errors":                 "{count} file(s) not done: {first}",  # TODO
    "frames_none":                   "No frame in this session (no Thumbnail folder, no FITS).",  # TODO
    "frames_usb_needed":             "Frames: plug the Dwarf in USB",  # TODO
    "frames_usb_hint":               "This is the Dwarf's local copy, not the Dwarf: to review and delete its frames, plug the Dwarf in USB - its FTP is read-only. Then select the session again.",  # TODO
    "trash_title":                   "Trash of the session",  # TODO
    "trash_hint":                    "The frames deleted from this backup copy. Mark each one Restore (back into the session) or Delete (for good); done when you leave or with Apply. Enlarged: arrows or the mouse wheel previous / next, R restore, D delete.",  # TODO
    "trash_counts":                  "{count} frame(s)",  # TODO
    "trash_restore":                 "Restore",  # TODO
    "trash_delete":                  "Delete for good",  # TODO
    "trash_all_restore":             "Restore all",  # TODO
    "trash_apply":                   "Apply",  # TODO
    "trash_apply_counts":            "Apply ({restore} restored, {delete} deleted)",  # TODO
    "trash_leave":                   "{restore} frame(s) marked Restore, {delete} marked Delete: apply before leaving?",  # TODO
    "trash_leave_discard":           "Leave without applying",  # TODO
    "trash_restored":                "{count} frame(s) restored into the session.",  # TODO
    "trash_restore_dwarf":           "The Dwarf is plugged in USB with this session on it:\n{path}\nCopy the {count} frame(s) restored back onto it too? (Else the session's restore, Restore FITS, puts them back later.)",  # TODO
    "trash_restore_dwarf_btn":       "Copy onto the Dwarf",  # TODO
    "trash_dwarf_delete_btn": "Delete them from the Dwarf too ({count})",  # TODO
    "trash_dwarf_delete_confirm": "{count} of these frames are still on the Dwarf ({path}). Delete them from it for good (FITS and thumbnail)? Its Megastack then leaves them out - restart the Dwarf first, as after a repair. They stay in this trash.",  # TODO
    "trash_dwarf_deleted": "{count} frame(s) deleted from the Dwarf",  # TODO
    "trash_copied_dwarf":            "{count} frame(s) copied back onto the Dwarf.",  # TODO
    "trash_empty_btn":               "Empty the trash",  # TODO
    "trash_empty_confirm":           "{count} frame(s): their FITS and JPG are deleted for good.",  # TODO
    "trash_empty":                   "The trash is empty.",  # TODO
    "trash_in_session":              "{count} frame(s) in the trash",  # TODO
    "trash_view":                    "View",  # TODO
    "max_temp":                     "MaxTemp",  # TODO
    "found_one_fits":               "Found one fits image on the disk",  # TODO
    "found_fits_images":            "fits images on the disk",  # TODO
    "exposure_on_disk": "Total exposure on the disk {total} ({count} × {exp} s)",  # TODO
    "found_failed_images":          "failed images on the disk",  # TODO

    # ── Mosaic ────────────────────────────────────────────────────────────────────
    "mosaic_result":                "🌅 Mosaic Result",  # TODO
    "create_mosaic":                "🖼️ Create Mosaic",  # TODO
    "show_mosaic_gallery":          "🖼️ Show Mosaic Gallery",  # TODO
    "mosaic_gallery":               "🧩 Mosaic Gallery",  # TODO
    "new_stitch":                   "✨ New Stitch",  # TODO
    "stitch_params":                "🔭 Stitch Parameters",  # TODO
    "create_fits_close":            "🔭 Create FITS & Close",  # TODO
    "stitching_failed":             "❌ Stitching Failed",  # TODO
    "stitching":                    "⚙️ Stitching Mosaic...",  # TODO
    "creating_fits":                "⚙️ Creating FITS Mosaic...",  # TODO
    "mosaic_accepted":              "✅ Mosaic accepted!",  # TODO
    "mosaic_saved":                 "✅ Mosaic saved to session!",  # TODO
    "mosaic_discarded":             "Mosaic discarded.",  # TODO
    "mosaic_discarded_restored":    "Mosaic discarded — files restored.",  # TODO
    "mosaic_fits_created":          "✅ FITS mosaic created!",  # TODO
    "mosaic_in_error":              "🔴 Mosaic Sessions in Error",  # TODO
    "no_mosaic_dir":                "Directory does not contain MOSAIC",  # TODO
    "primary_not_mosaic":           "⚠️ Primary does not contain MOSAIC.",  # TODO
    "mosaic_params":                "🔭 Mosaic & Stitch Parameters",  # TODO
    "settings_session":           "🌙 Session", # TODO
    "settings_max_sessions":      "Sessions per night (tonight's plan)", # TODO
    "settings_max_sessions_hint": "Targets in tonight's plan at most (1-10), each one a session on the Dwarf", # TODO
    "settings_day_change_hour":   "Day change hour", # TODO
    "settings_day_change_hour_hint": "Before this hour, \"tonight\" is still the night in progress (e.g. 08:00: at 2 am, last evening's night; at 10 am, the coming one)", # TODO
    "settings_session_hint":      "Used by Recommended tonight (default date) and tonight's plan (Recommended tonight, Explore).", # TODO
    "settings_saved":             "Saved", # TODO
    "change_params":                "⚙️ Change Parameters",  # TODO
    "params_applied":               "✅ Parameters applied for this run",  # TODO
    "stitch_params_saved":          "✅ Stitch parameters saved",  # TODO
    "reset_defaults":               "↺ Reset to defaults",  # TODO
    "verify_orientation":           "Verify orientation before merge",  # TODO
    "start_merge":                  "🔀 Start Merge",  # TODO
    "repair_transfer":              "🔧 Repair Transfer (Temp → Dwarf)",  # TODO
    "merge_transfer":               "🔧 Merge Transfer (Temp → Dwarf)",  # TODO
    "repair_mosaic":                "Repair Mosaic Session",  # TODO
    "select_primary":               "📁 Select Primary Session",  # TODO
    "select_secondary":             "📁 Select Secondary Session",  # TODO
    "primary_session":              "📂 Primary Session (base mosaic)",  # TODO
    "secondary_session":            "📂 Secondary Session (Additional Data to Merge)",  # TODO
    "no_primary":                   "❌ Please select a Primary Session.",  # TODO
    "no_secondary":                 "❌ Please select a Secondary Session.",  # TODO
    "sessions_different":           "⚠️ Primary and Secondary sessions must be different.",  # TODO
    "failed_session":               "Failed Session",  # TODO
    "could_not_resolve":            "Could not resolve selected sessions",  # TODO
    "sessions_merged":              "Sessions merged:",  # TODO
    "merge_aborted":                "⚠️ Could not create backup — merge aborted.",  # TODO
    "no_sessions_selected":         "No sessions selected",  # TODO
    "sessions_in_error":            "⚠️ Sessions in Error",  # TODO
    "no_sessions_error":            "✅ No Sessions in error.",  # TODO
    "sessions_error_title":         "Sessions in Error",  # TODO
    "merge_mode":                   "Merge",  # TODO
    "repair_mode":                  "Repair",  # TODO
    "mosaic_merge_desc":            "Primary = base mosaic. Secondary = session whose data will be merged into it. Result goes to the work directory.",  # TODO
    "mosaic_repair_desc":           "Primary = reference mosaic (small but correct). Secondary = session to repair. Result goes to the work directory.",  # TODO
    "primary_session_dir":          "Primary Session Directory:",  # TODO
    "secondary_session_dir":        "Secondary Session Directory:",  # TODO
    "path_detected":                "✅ Path detected.",  # TODO
    "path_not_detected":            "❌ Path not detected.",  # TODO
    "primary_session_repair":       "📂 Primary Session (reference — correct mosaic)",  # TODO
    "secondary_session_repair":     "📂 Secondary Session (session to repair)",  # TODO
    "confirm_continue":             "Confirm and continue",  # TODO
    "no_thumbnail_check":           "No thumbnail available — check orientation manually",  # TODO
    "output_directory":             "Output Directory:",  # TODO
    "select_session_repair":        "Select a session to repair:",  # TODO
    "copy_to_dwarf":                "📁 Copy to Dwarf now",  # TODO
    "use_as_secondary":             "🔧 Use as Secondary Session",  # TODO
    "mosaic_stitch_failed":         "Mosaic stitching has failed!",  # TODO
    "no_sessions_error":            "No Sessions in error.",  # TODO
    "mosaic_scale":                 "Scale",  # TODO
    "mosaic_repair_back_to_dwarf":  "The mosaic has been repaired on the DWARF. Restart the device to make it appear in the album.",  # TODO
    "mosaic_dwarf_copy_failed":     "Repaired files not all copied to the Dwarf ({copied}/{total}), the session stays in error: {error}",  # TODO
    "mosaic_copy_failed_notify":    '❌ Copy failed: {e}',  # TODO
    "mosaic_error_notify":          '❌ Error: {e}',  # TODO
    "mosaic_done_result_shown":     '✅ Done! Result image displayed below.',  # TODO
    "mosaic_no_result_produced":    '⚠️ Process finished but no result image was produced.',  # TODO

    # ── SkyBot / Comet search ─────────────────────────────────────────────────────
    "comet_expansion_title":        "☄️ Nearby comets & asteroids (SkyBot / IMCCE)",  # TODO
    "col_type":                     "Type",  # TODO
    "col_mag":                      "Mag (V)",  # TODO
    "searching_comets":             "⏳ Searching comets…",  # TODO
    "no_session_date_skybot":       "⚠️ No session date available — cannot query SkyBot.",  # TODO
    "comet_position_solved":        "📐 Suche um die gelöste Position",
    "comet_position_goto":          "Suche um die Goto-Position",
    "comet_goto_warning":           "kann weit vom tatsächlich aufgenommenen Feld entfernt sein: Plate Solving verwenden",
    "comet_error":                  "☄️ Unexpected error:",  # TODO
    "comets_found_searching":       "comet(s) found — searching asteroids…",  # TODO
    "no_comets_searching":          "⏳ No comets found — searching asteroids…",  # TODO
    "no_comets_asteroids":          "✅ No comets or asteroids found within 4° at the time of this session.",  # TODO
    "comet_copied":                 "copied to description — click 💾 Save to confirm.",  # TODO
    "max_magnitude":                "Max magnitude",  # TODO
    "apply_filter":                 "Apply filter",  # TODO
    "objects_shown":                "object(s) shown",  # TODO
    "click_to_use":                 "click ➕ to use as description",  # TODO
    "objects_fainter":              "object(s) found but all fainter than mag {limit:.1f} — try increasing the limit.",  # TODO
    "mag_tooltip":                  "Objects fainter than this value are excluded (Dwarf II ≈ mag 13–15)",  # TODO

    # ── Notifications ─────────────────────────────────────────────────────────────
    "notif_api_key_saved":          "API key saved successfully!",  # TODO
    "notif_backup_saved":           "Backup drive saved.",  # TODO
    "notif_dwarf_deleted":          "Dwarf deleted.",  # TODO
    "notify_archive_cleaned":       "Archive cleanup completed",  # TODO
    "notif_db_failed":              "DB removal failed.",  # TODO
    "notif_backup_entries_deleted": "Backup entries and DwarfData deleted.",  # TODO
    "notif_select_dso_first":       "Please select a DSO first.",  # TODO
    "notif_no_folder":              "No folder selected!",  # TODO
    "notif_cannot_remove_fits":     "Cannot remove main FITS while others are present!",  # TODO
    # ── Observation Locations ─────────────────────────────────────────────────
    "loc_title":                    'Observation Locations',  # TODO
    "loc_add":                      '➕ Add Location',  # TODO
    "loc_edit":                     'Edit Location',  # TODO
    "loc_name":                     'Name',  # TODO
    "loc_latitude":                 'Latitude',  # TODO
    "loc_longitude":                'Longitude',  # TODO
    "loc_address":                  'Address',  # TODO
    "loc_comment":                  'Comment',  # TODO
    "loc_set_default":              '⭐ Set as default',  # TODO
    "loc_is_default":               '⭐ Default',  # TODO
    "loc_open_map":                 '🗺️ Map',  # TODO
    "loc_timezone": "Timezone",  # TODO
    "loc_timezone_hint": "IANA name of the site's timezone (e.g. Europe/Paris, Pacific/Auckland). The DWARF's FITS files carry no timezone: their DATE-OBS is the site's local time. Empty = this PC's time.",  # TODO
    "loc_timezone_guess": "Guess from the coordinates",  # TODO
    "loc_timezone_guess_failed": "Could not guess the timezone from the coordinates (optional package 'timezonefinder' not installed?) - type it, e.g. Europe/Paris.",  # TODO
    "loc_timezone_invalid": "Unknown timezone: {tz} (expected an IANA name such as Europe/Paris).",  # TODO
    "loc_no_locations":             'No observation locations yet.',  # TODO
    "loc_confirm_delete":           'Delete this location?',  # TODO
    "loc_saved":                    'Location saved.',  # TODO
    "loc_deleted":                  'Location deleted.',  # TODO
    "loc_name_required":            'Name is required.',  # TODO
    "loc_apply_session":            '📍 Apply to session',  # TODO
    "loc_manage":                   'Manage locations',  # TODO
    "loc_none":                     '(no location)',  # TODO

    "loc_detect":                   'Detect my location',  # TODO
    "loc_detecting":                'Detecting...',  # TODO
    "loc_detect_failed":            'Location detection failed.',  # TODO

    # ── Sky Position Search ─────────────────────────────────────────────────────
    "sky_search_title":             'Find sessions near an object',  # TODO
    "sky_search_catalog":           'DSO Catalog',  # TODO
    "sky_search_online":            'Search online (Simbad)',  # TODO
    "sky_search_constellation":     'Constellation',  # TODO
    "sky_search_type":              'Type',  # TODO
    "sky_search_name":              'Object name...',  # TODO
    "sky_search_simbad_ph":         'e.g. Betelgeuse, HD 12345...',  # TODO
    "sky_search_not_found":         'Object not found in Simbad.',  # TODO
    "sky_search_radius":            'Radius',  # TODO
    "sky_search_found":             'Found {n} object(s) within {r:.1f}° of {label}',  # TODO
    "sky_search_none":              'No sessions within {r:.1f}° of {label}',  # TODO
    "sky_search_show":              'Show sessions',  # TODO

    # ── FITS / Restore / Mosaic notifications ─────────────────────────────────
    "fits_cleanup_running":         "Running cleanup on Dwarf Dir: '{path}'",  # TODO
    "fits_deleted_count":           '{count} FITS files on Dwarf have been deleted.',  # TODO
    "fits_deleted_one":             'One FITS file on Dwarf has been deleted.',  # TODO
    "fits_deleted_none":            'No FITS files on Dwarf have been deleted.',  # TODO
    "fits_cleanup_error":           'Error cleanup folder:\n{error}',  # TODO
    "fits_creation_failed":         'FITS creation failed: {error}',  # TODO
    "fits_json_error":              '❌ Failed to generate JSON: {error}',  # TODO
    "restore_cancelled":            'Restore cancelled at {restored} restored on {total} total files, {skipped} skipped',  # TODO
    "restore_completed":            'Restore completed ✅ {restored} restored on {total} total files, {skipped} skipped',  # TODO
    "restore_error":                'Error restoring files:\n{error}',  # TODO
    "mosaic_failed":                'Mosaic failed: {error}',  # TODO
    "save_failed":                  '❌ Save failed: {error}',  # TODO
    "save_ok":                      '✅ Saved: {name}',  # TODO
    "launching_restore":            'Launching restore for {count} session(s)...',  # TODO
    "launching_backup":             'Launching backup for {count} session(s)...',  # TODO
    "folder_delete_error":          'Error deleting folder:\n{error}',  # TODO

    # ── Extra notification keys ────────────────────────────────────────────────
    "item_deleted":                 '🗑️ Deleted: {name}',  # TODO
    "auto_install_unsupported":     'Automatic installation not supported on this system.',  # TODO

    # ── Notifications — file, scan, dwarf, mosaic, transfer ──────────────────
    "file_delete_error":            'Could not delete {name}: {error}',  # TODO
    "file_not_found_disk":          'File not found on disk: {name}',  # TODO
    "file_open_error":              'Cannot open file: {error}',  # TODO
    "file_upload_ok":               '✅ Uploaded {name}',  # TODO
    "folder_selected":              '✅ Selected Folder: {path}',  # TODO
    "folder_delete_error":          'Error deleting folder:\n{error}',  # TODO
    "temp_file_deleted":            '🧹 Deleted temp file: {path}',  # TODO
    "temp_file_delete_error":       'Error deleting temp file: {error}',  # TODO
    "temp_folder_created":          '✅ Temp folder created: {path}',  # TODO
    "output_folder_selected":       '✅ Output folder: {path}',  # TODO
    "access_denied_outside":        '❌ Access denied: You cannot navigate outside {path}',  # TODO
    "access_denied_source":         '❌ Access denied: source must be inside the backup directory ({path})',  # TODO
    "edit_mode_loaded":             "✏️ Edit mode: session '{name}' loaded.",  # TODO
    "fits_read_error":              'Error reading FITS: {error}',  # TODO
    "scanning_location":            '🔍 Scanning: {location}',  # TODO
    "analysis_complete":            '✅ Analysis Complete: {total} new sessions found, {deleted} sessions deleted.',  # TODO
    "page_analyze_all":              "Analyze everything",  # TODO
    "menu_analyze_all":              "Analyze everything",  # TODO
    "analyze_all_intro":             "Analyzes the local copy of every Dwarf (the Dwarf needs not be connected) and every backup drive of the database, one after the other: the database then matches the files again - after another Scope Archive installation sharing these folders imported, transferred or deleted sessions, or a folder moved by hand. Untick what you don't want analyzed.",  # TODO
    "analyze_all_dwarfs":            "DWARFS - LOCAL COPY",  # TODO
    "analyze_all_backups":           "BACKUP DRIVES",  # TODO
    "analyze_all_unreachable":       "not reachable",  # TODO
    "analyze_all_last":              "last analysis: {date}",  # TODO
    "analyze_all_start":             "Analyze the ticked folders",  # TODO
    "analyze_all_none":              "Nothing ticked (or reachable) to analyze.",  # TODO
    "analyze_all_progress":          "Analyzing {i}/{n}: {name}…",  # TODO
    "analyze_all_done":              "✅ {n} folder(s) analyzed: {total} new session(s), {deleted} removed.",  # TODO
    "analyze_all_stop":               "Stop",  # TODO
    "analyze_all_stopping":           "Stopping at the next object's folder…",  # TODO
    "analyze_all_stopped_folder":     "stopped - what was found kept, nothing removed",  # TODO
    "analyze_all_stopped":            "⏹ Stopped: {done} of {n} folder(s) analyzed in full - {total} new session(s), {deleted} removed.",  # TODO
    "analyze_all_running":            "An analysis is already running.",  # TODO
    "analyze_all_open_log":         "Open the log",  # TODO
    "analyze_all_open_folder":      "Its folder",  # TODO
    "analyze_all_lines_skipped":    "… {n} more line(s) - in the log file",  # TODO
    "log_lines_skipped":            "… {n} more line(s)",  # TODO
    "analysis_complete_backup":     '✅ Analysis Complete: {total} new sessions found on backup.',  # TODO
    "analysis_complete_dwarf":      '✅ Analysis Complete: {total} new sessions found on dwarf.',  # TODO
    "analysis_errors_found":        '✅ Analysis Complete: {count} sessions with errors found.',  # TODO
    "dwarf_updated":                "Dwarf '{name}' updated.",  # TODO
    "dwarf_created":                "Dwarf '{name}' created with ID {id}",  # TODO
    "dwarf_local_path_saved":       'Dwarf Local Parent path saved: {path}',  # TODO
    "dwarf_local_dir_error":        '❌ Error accessing local Dwarf Directory: {path}',  # TODO
    "dwarf_local_dir_create_error": "❌ Error: can't create Local Dwarf Directory",  # TODO
    "primary_session_set":          '✅ Primary session: {name}',  # TODO
    "secondary_session_set":        '✅ Secondary session: {name}',  # TODO
    "primary_source_set":           '✅ Primary source → {source}: {path}',  # TODO
    "secondary_source_set":         '✅ Secondary source → {source}: {path}',  # TODO
    "no_dir_available":             '⚠️ No {label} directory available.',  # TODO
    "manual_sessions_relinked":     '🔗 {count} manual session(s) re-linked.',  # TODO
    "manual_sessions_unmatched":    '⚠️ {count} manual session(s) could not be matched.',  # TODO
    "error_generic":                '❌ Error: {error}',  # TODO
    "report_saved":                 'Report saved: {name}',  # TODO
    "export_failed":                'Export failed: {error}',  # TODO

    # ── Quality filter ──────────────────────────────────────────────────────────
    "quality_filter_label":         'Quality:',  # TODO
    "quality_filter_tooltip":       'Filter by quality score — 🌐 all · 🟢 good (≥65) · 🟡 fair (≥40)\nUnscored sessions always shown',  # TODO

    # ── Quality scoring ─────────────────────────────────────────────────────────
    "score_session_btn":            '🌟 Score', # TODO
    "score_no_sessions":            'No sessions to score for this object.', # TODO
    "score_running":                'Scoring {count} session(s)...', # TODO
    "score_done":                   '✅ {count} session(s) scored.', # TODO

    # ── DSO Catalog ─────────────────────────────────────────────────────────────
    "confirm_delete_astro":         'Delete this object? Sessions linked to it will lose their object assignment.', # TODO
    "astro_deleted":                '✅ Object deleted.', # TODO

    "confirm_clear_dso":            'Remove the DSO association from this object?', # TODO
    "dso_cleared":                  '✅ DSO association removed.', # TODO
    "clear":                        'Clear', # TODO

    "no_unused_astro":              'No unused objects to delete.', # TODO
    "confirm_delete_unused_astro":  '{count} unused object(s) will be permanently deleted. Continue?', # TODO
    "confirm_update":                       'Confirm Update', # TODO
    "confirm_update_location":              'This location already exists. Do you want to update its data?', # TODO
    "confirm_deletion":                     'Confirm Deletion', # TODO
    "confirm_delete_session":               '⚠️ Are you sure you want to delete this session?\n\nThe following folder will be completely removed!\n\n{folder_path}', # TODO
    "confirm_delete_dwarf":                 'Are you sure you want to delete this Dwarf?', # TODO
    "confirm_reset_defaults":               'Are you sure you want to reset to defaults?', # TODO
    "confirm_delete_dwarf_archive":         'Are you sure you want to delete the old Dwarf archive data from your local drive?\n(These files are no longer present on your Dwarf device.)', # TODO
    "confirm_delete_backup_drive":          'Are you sure you want to delete this Backup Drive?', # TODO
    "confirm_delete_backup_entries":        'This will delete all backup entries and associated DwarfData for the selected BackupDrive.\nAre you sure?', # TODO
    "confirm_delete_manual_entries":        'Confirm Delete Manual Entries', # TODO
    "confirm_delete_manual_entries_msg":    'This will delete all ManualSessionEntry rows for this backup drive.\n\nThe ManualSession records (metadata + file paths) will be kept.\nAfter deleting the backup drive and recreating it, run Analyze Drive\nto automatically re-link them from the shotsInfo.json files on disk.\n\nAre you sure you want to continue?', # TODO
    "confirm_delete_manual_sessions_msg":   'ManualSession records contain metadata (RA/Dec, description, paths). Keep them if you want the rebuild from shotsInfo.json to restore everything. Delete them only if you want to start from scratch.', # TODO
    "confirm_delete_dark_library":          'Confirm Delete',
    "confirm_delete_dark_library_msg":      'Delete this Dark Library record?\n(Dark files on disk are NOT deleted.)', # TODO
    "confirm_delete_manual_session":        '⚠️ Are you sure you want to delete this session?\n\nThe following folder will be permanently removed:\n{folder}\n\nThe database record will also be deleted.', # TODO
    "confirm_delete_manual_session_no_dir": '⚠️ Are you sure you want to delete this session?\n\nThe database record will also be deleted.', # TODO

    # ── Transfer / Mosaic / MTP status messages ────────────────────────────────
    "ftp_readonly":                 'FTP is read-only.',  # TODO
    "transfer_canceled":            'Backup canceled.',  # TODO
    "no_files_to_copy":             'No files to copy.',  # TODO
    "starting_copy":                'Starting copying {total} files...',  # TODO
    "full_backup_starting":         'Full Backup, Starting copying {total} files...',  # TODO
    "end_of_backup":                'End of Backup',  # TODO
    "backup_interrupted":           'Backup interrupted!',  # TODO
    "status_idle":                  'Idle...',  # TODO
    "status_checking":              'Check Files...',  # TODO
    "status_starting":              'Starting...',  # TODO
    "status_copying":               'Copy...',  # TODO
    "status_end":                   'End...',  # TODO
    "copied_files":                 'Copied {copied}/{total} files',  # TODO
    "select_dest_dir":              'Select a destination Directory.',  # TODO
    "select_src_dir_msg":           'Select a source directory.',  # TODO
    "dest_backup_drive_label":      'Destination: Backup Drive',  # TODO
    "view_session_explore":         '🔭 View Session in Explore',  # TODO
    "backup_session_label":         'Backup Session',  # TODO
    "restore_session_label":        'Restore Session',  # TODO
    "mosaic_copying":               '📋 Copying primary session to work directory…',  # TODO
    "mosaic_copy_failed":           '❌ Copy failed.',  # TODO
    "mosaic_running":               '🚀 Running Mosaic process on work directory…',  # TODO
    "mosaic_complete":              '✅ Process complete.',  # TODO
    "mosaic_failed_cancelled":      '❌ Process failed or was cancelled.',  # TODO
    "transfer_successful":          '✅ {mode} successful!',  # TODO

    # ── Sky Map Features ───────────────────────────────────────────────────────
    "sky_map_menu":                 "Sky Map", # TODO
    "sky_map_title":                "Sky Map — Solved Sessions", # TODO
    "sky_map_open_browser":         "Open the Sky Map web page", # TODO
    "sky_map_open_hint":            "Opens the interactive sky map in your web browser", # TODO
    "sky_map_min_quality":          "Min quality:", # TODO
    "sky_map_best_only":             "Best session per object",  # TODO
    "sky_map_best_only_hint":        "Only the best-scored session of each object (the newest on a tie) - hidden sessions left out",  # TODO
    "sky_map_show_hidden":           "Show hidden",  # TODO
    "sky_map_hide":                  "Hide from the Sky Map",  # TODO
    "sky_map_unhide":                "Show on the Sky Map again",  # TODO
    "sky_map_ov_opacity":           "On the map",  # TODO
    "sky_map_ov_unsolved":          "Not placed on the map: this session has no plate solving yet.",  # TODO
    "sky_map_ov_not_solved":        "Not placed on the map: this mosaic was solved tile by tile.",  # TODO
    "sky_map_ov_no_image":          "Not placed on the map: image not found.",  # TODO
    "sky_map_ov_offline":           "Not placed on the map: the network drive did not answer, try again in a moment.",  # TODO
    "sky_map_ov_load":              "Not placed on the map: the image could not be loaded.",  # TODO
    "sky_map_ov_placing":           "Placing the image on the map...",  # TODO
    "sky_map_ov_framing":           "Not placed on the map: the image and the solved FITS don't have the same framing, and their stars could not be matched.",  # TODO
    "sky_map_hidden_done":           "Hidden from the Sky Map (still solved: not solved again by the next scan)",  # TODO
    "sky_map_shown_done":            "Shown on the Sky Map again",  # TODO
    "score_clear":                   "Clear the quality score",  # TODO
    "score_cleared":                 "Quality score cleared - “Score” scores it again",  # TODO
    "sky_map_sessions_ready":       "{n} sessions ready • ASTAP: {astap} • Nova: {nova}", # TODO
    "sky_map_col_dwarf":            "Dwarf", # TODO
    "sky_map_col_total":            "Total", # TODO
    "sky_map_col_solved":           "Solved", # TODO
    "sky_map_col_pending":          "Pending", # TODO
    "sky_map_col_no_score":         "No score", # TODO
    "sky_map_btn_scan":             "Scan", # TODO
    "sky_map_mosaic_centers":       "Mosaic centers", # TODO

    # ── Video export ────────────────────────────────────────────────────────────
    "export_video":                 'Export Video', # TODO
    "signature_name":               'Your name', # TODO
    "your_name":                    'e.g. John Doe', # TODO
    "signature_text":               'Custom text (optional)', # TODO
    "optional_text":                'e.g. My astrophotography gallery', # TODO
    "font_choice":                  'Font', # TODO
    "font_size":                    'Font size', # TODO
    "duration_per_photo":           'Duration per photo (sec)', # TODO
    "video_extra_info":             'Add Imaging Session Details', # TODO
    "video_resolution":             'Resolution', # TODO
    "video_generating":             'Generating video...', # TODO
    "video_saved":                  'Video saved', # TODO
    "generate":                     'Generate', # TODO

    "filter_favorites_only":        'Show favorites only', # TODO

    # ── Video music ─────────────────────────────────────────────────────────────
    "background_music":             'Background music', # TODO
    "no_music":                     'No music', # TODO
    "my_music":                     'My music', # TODO
    "music_file_path":              'Music file path', # TODO
    "browse_music":                 'Browse...', # TODO
    "music_copyright_warning":      'Make sure you have the rights to use this music for sharing', # TODO

    # ── FFmpeg ──────────────────────────────────────────────────────────────────
    "ffmpeg_config":                'FFmpeg (Video/Audio)', # TODO
    "ffmpeg_used_for_music":        'Used for adding background music to exported videos.', # TODO
    "ffmpeg_needed_for_music":      'Install ffmpeg to add background music to your videos.', # TODO
    "ffmpeg_install_hint":          '→ Extract and place ffmpeg.exe in extern/windows/', # TODO

    "music_folder":                'Music folder', # TODO
    "upload_music":                'Upload music file', # TODO
    "music_uploaded":              'added to music folder', # TODO

    # Disk space widget
    "disk_offline":                'Drive offline', # TODO
    "disk_offline_cached":         'last seen', # TODO
    "disk_free":                   'free', # TODO
    "disk_free_short":             'free', # TODO
    "disk_used":                   'Used', # TODO

    # Report page
    "page_report":                 'Storage Report', # TODO
    "report_select_drive":         'Select a drive', # TODO
    "report_biggest":              'Biggest sessions', # TODO
    "report_latest":               'Latest sessions', # TODO
    "report_session":              'Session', # TODO
    "report_date":                 'Date', # TODO
    "report_size":                 "Backup",  # TODO
    "report_object":               'Object', # TODO
    "report_quality":              'Quality', # TODO
    "report_dwarf_size":           "On the Dwarf",  # TODO
    "report_dwarf_no_fits":        "Dwarf without FITS",  # TODO
    "report_calc_sizes":           "Measure the backup",  # TODO
    "report_calc_sizes_force":     "Measure again all the sessions of this drive",  # TODO
    "report_force_warning":        '⚠️ This will recalculate sizes for ALL sessions on this drive. This may take a while. Continue?', # TODO
    "report_calc_dwarf_sizes":     "Measure the Dwarf",  # TODO
    "report_calc_sizes_hint":       "Size of each session's folder on the backup drive (Backup column) - only the ones not measured yet.",  # TODO
    "report_calc_dwarf_sizes_hint": "Size of each session's folder on the Dwarf - plugged in USB, else its local copy - with and without its raw FITS (Dwarf columns): no difference, no FITS left. Only the ones not measured yet.",  # TODO
    "report_calc_running":         'Calculating…', # TODO
    "report_no_sizes":             "No size measured yet — click Measure the backup",  # TODO
    "report_sized":                '{n} session(s) measured', # TODO
    "report_drive_info":           'Drive information', # TODO
    "report_show":                 'Show top', # TODO
    "report_all":                  'All', # TODO
    "dwarf_type_mismatch":         '⚠️ {name}: configured as {configured} but sessions detected as {detected}. Please select the correct Dwarf before scanning.', # TODO
    "dwarf_type_mismatch_scan":    '⚠️ {name}: configured as {configured} but sessions detected as {detected} — please check Dwarf type in settings.', # TODO
    "dwarf_type_mismatch_calc":    '⚠️ {name}: configured as {configured} but sessions detected as {detected}. Please correct the Dwarf type before calculating.', # TODO
    "mismatch_ignore_warning":      'The warning above may be incorrect. Do you want to continue anyway?', # TODO
    "dwarf_identity_ip_mismatch":   "⚠️ {name}: the Dwarf at this IP is {found}, not the Dwarf {expected} chosen. The IP may now belong to another Dwarf.",  # TODO
    "dwarf_identity_sessions_other":"⚠️ {name}: {count} of the {total} sessions on this drive are already archived under {other}, none under {name}. This looks like {other}'s drive.",  # TODO
    "dwarf_identity_continue":      "Select the right Dwarf before scanning, or continue if you are sure. Continue anyway?",  # TODO
    "yes_continue":                 'Yes, continue anyway', # TODO

    # Recommend Tonight Page
    "page_recommend_tonight":       "What to shoot tonight", # TODO
    "tonight_menu":                 "Tonight's Targets", # TODO
    "tonight_title":                "What to shoot tonight!", # TODO
    "tonight_location":             "Location", # TODO
    "tonight_refresh":              "Refresh", # TODO
    "tonight_max_magnitude":        "Max magnitude", # TODO
    "tonight_type":                 "Type", # TODO
    "tonight_hide_covered":         "Hide 'Well covered'", # TODO
    "tonight_no_locations":         "No observation location configured — add one in Settings.", # TODO
    "tonight_select_location":      "Select a location first.", # TODO
    "tonight_no_results":           "Select a location to see recommendations.", # TODO
    "tonight_no_results_filtered":  "No targets match the current filters.", # TODO
    "tonight_new_targets":          "New targets", # TODO
    "tonight_incomplete_targets":   "To complete", # TODO
    "tonight_well_covered_targets": "Well covered", # TODO
    "tonight_never_shot":           "Never shot", # TODO
    "tonight_mosaic_never_shot":    "Mosaic never shot", # TODO
    "tonight_integration_cumulated":       "{minutes:.0f} min cumulated integration ({count} session(s))", # TODO
    "tonight_integration_cumulated_short": "{minutes:.0f} min cumulated", # TODO
    "tonight_weakest_panel":        "Weakest panel: {minutes:.0f} min ({count} complete session(s)) — plan a new full session", # TODO
    "tonight_weakest_panel_short":  "Weakest panel: {minutes:.0f} min", # TODO
    "tonight_max_alt":              "Max alt", # TODO
    "tonight_visible_for":          "Visible", # TODO
    "tonight_best_time":            "Best time", # TODO
    "tonight_date":                 "Date", # TODO
    "tonight_view_aladin":          "View in Aladin", # TODO
    "tonight_plan_on_dwarf":        "Plan on the Dwarf (Astro Dwarf Session)", # TODO
    "tonight_ads_not_running":      "Astro Dwarf Session is not running (it says hello to this app every 30 s once started)", # TODO
    "tonight_plan_window":        "Window tonight", # TODO
    "tonight_plan_this":          "Plan this target tonight", # TODO
    "tonight_plan_add":           "Add to tonight's plan", # TODO
    "tonight_plan_other_night":   "Tonight's plan is for {night} at {site}. Start a new list with this target?", # TODO
    "tonight_plan_new_list":      "New list", # TODO
    "tonight_plan_already":       "{name} is already in tonight's plan", # TODO
    "tonight_plan_full_send":     "{n} targets: plan these targets in Astro Dwarf Session", # TODO
    "tonight_plan_replace":       "Tonight's plan is full ({n} targets). Replace one with {name}:", # TODO
    "tonight_plan_title":         "Tonight's plan", # TODO
    "tonight_plan_send":          "Plan these targets", # TODO
    "tonight_plan_clear":         "Clear", # TODO
    "tonight_plan_remove":        "Remove from the plan", # TODO
    "tonight_plan_expand":          "Open tonight's plan", # TODO
    "tonight_plan_collapse":        "Fold tonight's plan", # TODO
    "explore_plan_tonight":       "Plan tonight", # TODO
    "explore_tab_infos":          "Infos", # TODO
    "explore_tab_image":          "Image", # TODO
    "explore_tab_fixed":          "Image Fix", # TODO
    "explore_tab_photometry":     "Photometry", # TODO
    "photometry_open_image":      "Open the image", # TODO
    "photometry_open_csv":        "Open the CSV", # TODO
    "photometry_refresh":         "Refresh",  # TODO
    "photometry_extremum_max":   "Maximum at {time} - HJD {hjd} ± {err} min, mag {mag}",  # TODO
    "photometry_extremum_min":   "Minimum at {time} - HJD {hjd} ± {err} min, mag {mag}",  # TODO
    "photometry_extremum_min2":  "Secondary minimum at {time} - HJD {hjd} ± {err} min, mag {mag}",  # TODO
    "photometry_o_c":            "O–C {o_c} min",  # TODO
    "oc_title":                      "O-C diagram: {count} times of maximum / minimum, {nights} session(s), against the elements {source}",  # TODO
    "oc_mean":                       "Mean O-C {oc} ± {err} min",  # TODO
    "oc_slope":                      "O-C changing by {slope} ± {err} s per cycle: the period to correct",  # TODO
    "oc_elements":                   "Corrected elements (to type in Astro Dwarf Session): epoch HJD {epoch} (± {epoch_err} min), period {period}{period_err} d",  # TODO
    "oc_more_nights":                "The period is checked once the nights span about 50 cycles or more (a few weeks for a short period)",  # TODO
    "aavso_export":                  "Export for the AAVSO",  # TODO
    "aavso_export_no_chart":         "Measured without the AAVSO sequence: tick 'AAVSO sequence' in the Siril script and measure again",  # TODO
    "photometry_auto": "Photometry (auto)",  # TODO
    "photometry_auto_title": "Automatic photometry",  # TODO
    "photometry_auto_preparing": "Preparing the session…",  # TODO
    "photometry_auto_hint": "Siril runs in the background (no window): calibration, green channel, plate solve, comparison stars, light curve. Results in the Photometry tab.",  # TODO
    "photometry_auto_star": "Variable star",  # TODO
    "photometry_auto_workdir": "Working folder (on this PC - deleted when the run succeeds)",  # TODO
    "photometry_auto_siril": "siril-cli (Siril 1.4 or later)",  # TODO
    "photometry_auto_aavso": "AAVSO sequence (else the other comparison stars, not exportable to the AAVSO)",  # TODO
    "photometry_auto_saturated": "Keep the target's saturated images (flagged)",  # TODO
    "photometry_auto_new_list": "New list of comparison stars (not the star's last one)",  # TODO
    "photometry_auto_again": "Start again (an earlier stopped run is otherwise resumed)",  # TODO
    "photometry_auto_start": "Start",  # TODO
    "photometry_auto_stop": "Stop",  # TODO
    "photometry_auto_stopping": "Stopping after the current Siril command…",  # TODO
    "photometry_auto_no_siril": "siril-cli not found: give its path (Siril 1.4 or later, e.g. C:\\Program Files\\Siril\\bin\\siril-cli.exe)",  # TODO
    "photometry_auto_no_pysiril": "pySiril is missing in this installation of Scope Archive",  # TODO
    "photometry_auto_mosaic": "A mosaic session can't be measured",  # TODO
    "photometry_auto_done": "Photometry done",  # TODO
    "photometry_auto_failed": "Photometry not finished: {error}",  # TODO
    "photometry_auto_show": "Show the results",  # TODO
    "photometry_auto_running": "An automatic photometry is already running",  # TODO
    "photometry_auto_step_copy": "Copying the session",  # TODO
    "photometry_auto_step_siril": "Siril",  # TODO
    "photometry_auto_step_platesolve": "Plate solve",  # TODO
    "photometry_auto_step_photometry": "Measuring",  # TODO
    "photometry_auto_step_analysis": "Analysis: zero points, comparison stars, extrema, plots",  # TODO
    "aavso_export_title":            "Light curve as an AAVSO AID file",  # TODO
    "aavso_export_hint":             "Extended format, green channel (TG), untransformed, ensemble of the AAVSO chart {chart}; cloudy and saturated images left out. Upload the file on the AAVSO's portal, File mode, then check it before Submit.",  # TODO
    "aavso_obscode":                 "Your AAVSO observer code",  # TODO
    "aavso_starid":                  "Star (its AAVSO name)",  # TODO
    "aavso_obscode_missing":         "Your AAVSO observer code is needed (your AAVSO profile)",  # TODO
    "aavso_export_failed":           "AAVSO file not written: {error}",  # TODO
    "aavso_export_done":             "{count} measures written ({skipped} left out: clouds, saturation) - {path}",  # TODO
    "photometry_combined":        "All {count} sessions of the star, put together:",  # TODO
    "explore_no_image":           "Pick a session to see its image", # TODO
    "explore_image_missing":        "This session has no image to show", # TODO
    "explore_drive_offline":        "Drive {drive} is disconnected: the session's files can't be read.", # TODO
    "explore_image_unreachable":    "Image not available: path not found: {path}", # TODO
    "explore_image_unreachable_dwarf": "Image not available: path not found (Dwarf not connected?): {path}", # TODO
    "explore_plan_no_coords":     "No coordinates for this object (sessions, object or catalog)", # TODO
    "tonight_plan_no_location":   "No observation location: add one in the Locations settings first", # TODO
    "tonight_plan_computing":     "Computing tonight's visibility…", # TODO
    "tonight_plan_not_visible":   "Not above 25° in the dark window tonight ({alt}) · {site}", # TODO
    "tonight_combinable_with":      "combinable in one frame with", # TODO
    "tonight_ephemeris_unavailable": "Ephemeris data (de421.bsp) unavailable — connect to the internet once to download it, then it will be cached for offline use.", # TODO
    "tonight_show_images":          "Show images", # TODO
    "tonight_show_images_hint":     "Fetches a photo of each target from Wikimedia Commons (needs internet the first time per target; cached afterwards). Only free-licensed images are used, with credit shown below each photo.", # TODO
    "tonight_image_credit_unknown": "Wikimedia Commons", # TODO
    "tonight_size":                 "Size", # TODO
    "tonight_chart_title": "Altitude tonight",  # TODO
    "tonight_chart_night_of": "Night of {date} (this PC's local time)",  # TODO
    "tonight_chart_night": "Night",  # TODO
    "tonight_chart_best": "Best slot",  # TODO
    "tonight_chart_target": "Target",  # TODO
    "tonight_chart_moon": "Moon ({pct}%)",  # TODO
    "tonight_chart_sun": "Sun",  # TODO
    "tonight_chart_compass": "N,NE,E,SE,S,SW,W,NW",  # TODO
    "tonight_chart_culmination": "Highest at {time} ({alt}°, {direction})",  # TODO
    "tonight_chart_dark_window": "dark {start} → {end}",  # TODO
    "tonight_chart_never_dark": "no full darkness this night",  # TODO
    "tonight_chart_best_slot": "best slot {start} → {end}",  # TODO
    "tonight_chart_no_slot": "never above {alt}° in the dark",  # TODO
    "tonight_chart_moon_info": "Moon {pct}% at {sep}°",  # TODO
    "tonight_chart_night_of_tz": "Night of {date} (site timezone: {tz})",  # TODO


    # ── Import one session (from Astro Dwarf Session) ──
    "page_import_session":          "Import a Session",  # TODO
    "import_session_title":         "Importing session {session}",  # TODO
    "import_session_running":       "Reading the session on the Dwarf and registering it...",  # TODO
    "import_session_done":          "Session registered - opening the Transfer page.",  # TODO
    "import_session_failed":        "Import failed - see the log.",  # TODO
    "import_session_missing_params": "Missing DwarfId or session in the address.",  # TODO
    "import_session_unknown_dwarf": "Unknown Dwarf: check its DwarfId in Dwarf Configuration.",  # TODO
    "import_session_not_connected": "Dwarf not reachable: connect it by USB, or check its IP (FTP) in Dwarf Configuration.",  # TODO
    "import_session_not_found":     "Session not found on the Dwarf.",  # TODO
    "import_session_usb_missing":   "⚠️ Not found on the USB drive (a folder the Dwarf made while plugged in shows only after replugging) - trying FTP.",  # TODO
    "import_session_local_dir_error": "Couldn't create the local Dwarf folder.",  # TODO
    "import_session_db_error":      "Couldn't open the database.",  # TODO
    "import_session_open_transfer": "Open the Transfer page anyway",  # TODO
    "import_session_already_backed": "This session is already backed up:",  # TODO
    "import_session_backup_present": "folder present",  # TODO
    "import_session_backup_missing": "folder not found on the drive",  # TODO
    "import_session_see_backups":   "See it in the backups",  # TODO
    "import_session_import_anyway": "Import and transfer anyway",  # TODO


    # ── Folder picker (pages shown in a browser) ──
    "folder_picker_title":          "Choose a folder",  # TODO
    "folder_picker_choose":         "Choose this folder",  # TODO
    "desktop_only":                 "Nur auf dem Desktop verfügbar.",
    "pc_only":                      "Nur auf dem Desktop verfügbar.",
    "folder_picker_empty":          "No subfolder",  # TODO

}