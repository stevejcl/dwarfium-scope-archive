import os
import sys
import sqlite3
from datetime import datetime, timezone
from io import StringIO
import csv

from api.dwarf_backup_db import commit_db
from api.dark_library_legacy import fits_firmware, folder_firmware
from api.drive_access import network_drive_offline

# Global list and dictionary
DEFAULT_GROUP_NAMES = ["Unknown", "MOSAIC_Unknown", "Manual"]
DEFAULT_GROUP_IDS = {}

def generate_order_case(field: str, names: list[str], priority=0, else_val=1) -> str:
    lower_names = "', '".join(name.lower() for name in names)
    return f"""CASE
    WHEN LOWER({field}) IN ('{lower_names}') THEN {priority}
    ELSE {else_val}
END"""

########################
# Settings functions
########################

def set_setting_text(conn: sqlite3.Connection, parameter, value):
    try:
        cursor = conn.cursor()

        if get_setting_text(conn, parameter) is None : 
            cursor.execute("INSERT INTO Settings (parameter, type, valueText, valueInt) VALUES (?, ?, ?, ?)", (parameter, "TEXT", value , 0))
        else :
            cursor.execute("UPDATE Settings SET type=?, valueText=?, valueInt=0  WHERE parameter=?",
                           ("TEXT", value, parameter))
        commit_db(conn)
        return True
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch text setting for parameter: {parameter}: {e}")
        return None

def get_setting_text(conn: sqlite3.Connection, parameter):
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT valueText FROM Settings WHERE parameter = ?", (parameter,))
        result = cursor.fetchone()
        return result[0] if result else None
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch text setting for parameter: {parameter}: {e}")
        return None

def set_setting_int(conn: sqlite3.Connection, parameter, value):
    try:
        cursor = conn.cursor()

        if get_setting_text(conn, parameter) is None : 
            cursor.execute("INSERT INTO Settings (parameter, type, valueText, valueInt) VALUES (?, ?, ?, ?)", (parameter, "INT", "", value))
        else :
            cursor.execute("UPDATE Settings SET type=?, valueText='', valueInt=?  WHERE parameter=?",
                           ("INT", value, parameter))
        commit_db(conn)
        return True
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch text setting for parameter: {parameter}: {e}")
        return None

def get_setting_int(conn: sqlite3.Connection, parameter):
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT valueInt FROM Settings WHERE parameter = ?", (parameter,))
        result = cursor.fetchone()
        return result[0] if result else None
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch integer setting for parameter: {parameter}: {e}")
        return None

########################
# Local Dir DB function
########################
# ------------------------------------------
# ✅ Ensure DWARF_LOCAL_PATH is configured
# ------------------------------------------
def ensure_dwarf_local_path(conn: sqlite3.Connection):
    cursor = conn.cursor()
    cursor.execute("SELECT valueText FROM Settings WHERE parameter = ?", ("DWARF_LOCAL_PATH",))
    row = cursor.fetchone()

    if row is None:
        # Try to auto-detect old folder next to the app
        default_path = os.path.abspath("./Dwarf_Local")
        if os.path.isdir(default_path):
            cursor.execute(
                "INSERT INTO Settings (parameter, type, valueText, valueInt) VALUES (?, ?, ?, ?)",
                ("DWARF_LOCAL_PATH", "TEXT", os.path.dirname(default_path), 0)
            )
            conn.commit()
            print(f"[INFO] Detected existing Dwarf_Local at {default_path}")
            return True
        else:
            print("[INFO] Fresh install — user must select a Dwarf_Local path.")
            return False

    value = row[0]
    if not value or value == "Not Defined":
        return False

    # Parent directory must exist
    if not os.path.isdir(value):
        return False

    # Auto-create the Dwarf_Local subfolder if parent exists but subdir doesn't
    dwarf_local = os.path.join(value, "Dwarf_Local")
    if not os.path.isdir(dwarf_local):
        try:
            os.makedirs(dwarf_local, exist_ok=True)
            print(f"[INFO] Created Dwarf_Local at {dwarf_local}")
        except Exception as e:
            print(f"[ERROR] Could not create Dwarf_Local: {e}")
            return False

    return True

def get_db_local_dwarf_dir(conn: sqlite3.Connection):
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT valueText FROM Settings WHERE parameter = ?", ("DWARF_LOCAL_PATH",))
        result = cursor.fetchone()  # Fetch one
        return result[0] if result else "."
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch local_dwarf_dir: {e}")
        return None

def get_db_path(conn: sqlite3.Connection) -> str:
    """File of the database behind this connection ("" if unknown) - to open
    a connection of its own in a worker thread."""
    try:
        row = conn.execute("PRAGMA database_list").fetchone()
        return row[2] if row else ""
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch database path: {e}")
        return ""

##################
# Dwarf functions
##################

def is_dwarf_exists(conn: sqlite3.Connection, dwarf_id=None):
    try:
        if dwarf_id:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM Dwarf WHERE id = ?", (dwarf_id,))
            return cursor.fetchone()[0]
        else:
            return False
    except Exception as e:
        print(f"[DB ERROR] Failed to verify is dwarf exists {dwarf_id}: {e}")
        return False

def get_dwarf_Names(conn: sqlite3.Connection):
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id, name FROM Dwarf ORDER BY name")
        return cursor.fetchall()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch dwarfs: {e}")
        return []

def get_dwarf_detail(conn: sqlite3.Connection, dwarf_id=None):
    try:
        if dwarf_id:
            cursor = conn.cursor()
            cursor.execute("SELECT name, description, usb_astronomy_dir, type, last_scan_date, ip_sta_mode, mtp_id FROM Dwarf WHERE id = ?", (dwarf_id,))
            return cursor.fetchone()
        else:
           return []

    except Exception as e:
        print(f"[DB ERROR] Failed to fetch dwarf detail: {e}")
        return []

def set_dwarf_detail(conn: sqlite3.Connection, name, desc, usb_astronomy_dir, dtype, ip_sta_mode, mtp_id, dwarf_id=None):
    try:
        if dwarf_id:
            cursor = conn.cursor()
            cursor.execute("UPDATE Dwarf SET name=?, description=?, usb_astronomy_dir=?, type=?, ip_sta_mode=?, mtp_id=?  WHERE id=?",
                           (name, desc, usb_astronomy_dir, dtype, ip_sta_mode, mtp_id, dwarf_id))
            commit_db(conn)
            return True
        else:
            return False

    except Exception as e:
        print(f"[DB ERROR] Failed to update dwarf detail: {e}")
        return False

def add_dwarf_detail(conn: sqlite3.Connection, name, desc, usb_astronomy_dir, dtype, ip_sta_mode, mtp_id = None):
    try:
        cursor = conn.cursor()
        cursor.execute("INSERT INTO Dwarf (name, description, usb_astronomy_dir, type, ip_sta_mode, mtp_id) VALUES (?, ?, ?, ?, ?, ?)",
                       (name, desc, usb_astronomy_dir, dtype, ip_sta_mode, mtp_id))
        if cursor.rowcount > 0:
            dwarf_id = cursor.lastrowid
            commit_db(conn)
            return dwarf_id
        else:
            print("Error Insert ignored : add_dwarf_detail")
            return None

    except Exception as e:
        print(f"[DB ERROR] Failed to add dwarf detail: {e}")
        return None

def get_dwarf_ble_id(conn: sqlite3.Connection, dwarf_id=None) -> str:
    """The Dwarf's identifier (6 hex digits, see api/dwarf_identity.py), "" if unknown."""
    try:
        row = conn.execute("SELECT ble_id FROM Dwarf WHERE id = ?", (dwarf_id,)).fetchone() if dwarf_id else None
        return (row[0] or "") if row else ""
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch dwarf ble_id: {e}")
        return ""

def set_dwarf_ble_id(conn: sqlite3.Connection, dwarf_id, ble_id: str) -> bool:
    try:
        conn.execute("UPDATE Dwarf SET ble_id = ? WHERE id = ?", (ble_id or None, dwarf_id))
        commit_db(conn)
        return True
    except Exception as e:
        print(f"[DB ERROR] Failed to update dwarf ble_id: {e}")
        return False

def set_dwarf_scan_date(conn: sqlite3.Connection, dwarf_id=None):
    try:
        if dwarf_id:
            date_scan = datetime.now().isoformat(sep=' ', timespec='seconds')  # e.g., '2025-05-05 12:34:56'
            cursor = conn.cursor()
            cursor.execute("UPDATE Dwarf SET last_scan_date=? WHERE id=?",
                           (date_scan, dwarf_id))
            commit_db(conn)
            return True
        else:
            return False

    except Exception as e:
        print(f"[DB ERROR] failed to set dwarf backup last_scan_date: {e}")
        return False

def set_dwarf_mtp_id(conn: sqlite3.Connection, dwarf_id=None, mtp_id = None):
    try:
        if dwarf_id and mtp_id:
            cursor = conn.cursor()
            cursor.execute("UPDATE Dwarf SET mtp_id=? WHERE id=?",
                           (mtp_id, dwarf_id))
            commit_db(conn)
            return True
        else:
            return False

    except Exception as e:
        print(f"[DB ERROR] failed to set dwarf set_dwarf_mtp_id: {e}")
        return False

def get_dwarf_mtp_drive(conn: sqlite3.Connection, path = None):
    try:
        if path:
            cursor = conn.cursor()
            cursor.execute("SELECT Dwarf.id, name, mtp_id FROM Dwarf, MtpDevices WHERE mtp_id = MtpDevices.id and MtpDevices.mtp_drive_id = ? ORDER BY name",
                            (str(path),))
            return cursor.fetchall()

        else:
            return []

    except Exception as e:
        print(f"[DB ERROR] failed to get dwarf get_dwarf_mtp_drive: {e}")
        return []

###################
# Backup functions
###################

def get_backupDrive_Names(conn: sqlite3.Connection):
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id, name FROM BackupDrive ORDER BY name")
        return cursor.fetchall()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch backup drives: {e}")
        return []

def get_backupDrive_detail(conn: sqlite3.Connection, backupDrive_id=None):
    try:
        if backupDrive_id:
            cursor = conn.cursor()
            cursor.execute("SELECT BackupDrive.name, BackupDrive.description, BackupDrive.location, BackupDrive.astronomy_dir, Dwarf.name, BackupDrive.last_backup_scan_date FROM BackupDrive, Dwarf WHERE BackupDrive.id = ? and BackupDrive.dwarf_id = Dwarf.id", (backupDrive_id,))
            return cursor.fetchone()
        else:
           return []

    except Exception as e:
        print(f"[DB ERROR] Failed to fetch backup drive detail {backupDrive_id}: {e}")
        return []

def get_backupDrive_id_from_location(conn: sqlite3.Connection, location=None):
    try:
        if location:
            cursor = conn.cursor()
            cursor.execute("SELECT id, dwarf_id FROM BackupDrive WHERE location=?", (location,))
            return cursor.fetchone()
        else:
           return []

    except Exception as e:
        print(f"[DB ERROR] Failed to fetch backup drive from location {location}: {e}")
        return []

def get_backupDrive_id_from_backupEntry(conn: sqlite3.Connection, backupEntry=None):
    try:
        if backupEntry:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT backup_drive_id FROM BackupEntry WHERE id=?", (backupEntry,)
            )
            return cursor.fetchone()
        else:
           return []

    except Exception as e:
        print(f"[DB ERROR] Failed to fetch backup drive from backupEntry {backupEntry}: {e}")
        return []

def get_backupDrive_list(conn: sqlite3.Connection):
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, description, location, astronomy_dir, dwarf_id, last_backup_scan_date FROM BackupDrive")
        return cursor.fetchall()

    except Exception as e:
        print(f"[DB ERROR] Failed to fetch backupDrive list: {e}")
        return []

def get_backupDrive_list_dwarfId(conn: sqlite3.Connection, dwarf_id = None):
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, description, location, astronomy_dir, dwarf_id FROM BackupDrive WHERE dwarf_id = ?", (dwarf_id,))
        return cursor.fetchall()

    except Exception as e:
        print(f"[DB ERROR] Failed to fetch backupDrive list dwarfId: {e}")
        return []

def reassign_backup_drive_dwarf(conn: sqlite3.Connection, location, dwarf_id) -> int:
    """The sessions of the drive at `location` (backup and manual entries)
    moved to the drive's new Dwarf (user-reported Oct 2026: a drive given to
    another Dwarf kept its sessions on the first one - an analysis only adds
    the new ones). Returns how many moved; 0 when the Dwarf is unchanged."""
    if not location or not dwarf_id:
        return 0
    try:
        row = conn.execute("SELECT id, dwarf_id FROM BackupDrive WHERE location = ?", (location,)).fetchone()
        if not row:
            return 0
        drive_id = row[0]
        cursor = conn.cursor()
        # OR IGNORE: a session already there for the new Dwarf is kept as it is
        cursor.execute("UPDATE OR IGNORE BackupEntry SET dwarf_id = ? WHERE backup_drive_id = ? AND dwarf_id IS NOT ?",
                       (dwarf_id, drive_id, dwarf_id))
        moved = cursor.rowcount
        # Left behind: a session the new Dwarf already had - the old copy merged
        # into it (its manual entries pointed at the one kept, then removed)
        twins = cursor.execute("""
            SELECT old.id, new.id FROM BackupEntry old JOIN BackupEntry new
              ON new.backup_drive_id = old.backup_drive_id AND new.dwarf_data_id = old.dwarf_data_id
             AND new.dwarf_id = ?
            WHERE old.backup_drive_id = ? AND old.dwarf_id IS NOT ?
        """, (dwarf_id, drive_id, dwarf_id)).fetchall()
        for old_id, new_id in twins:
            cursor.execute("UPDATE ManualSessionEntry SET backup_entry_id = ? WHERE backup_entry_id = ?", (new_id, old_id))
            cursor.execute("DELETE FROM BackupEntry WHERE id = ?", (old_id,))
        moved += len(twins)
        cursor.execute("UPDATE OR IGNORE ManualSessionEntry SET dwarf_id = ? "
                       "WHERE backup_drive_id = ? AND dwarf_id IS NOT ?", (dwarf_id, drive_id, dwarf_id))
        moved += cursor.rowcount
        commit_db(conn)
        return max(moved, 0)
    except Exception as e:
        print(f"[DB ERROR] Failed to move the sessions of {location} to Dwarf {dwarf_id}: {e}")
        return 0


def set_backupDrive_detail(conn: sqlite3.Connection, name, desc, astroDir, dwarf_id, location=None):
    try:
        if location:
            reassign_backup_drive_dwarf(conn, location, dwarf_id)   # its sessions follow its Dwarf
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE BackupDrive SET name=?, description=?, astronomy_dir=?, dwarf_id=? WHERE location=?
            """, (name, desc, astroDir, dwarf_id, location))
            commit_db(conn)
            return True
        else:
            return False

    except Exception as e:
        print(f"[DB ERROR] Failed to set backupDrive detail: {e}")
        return False

def add_backupDrive_detail(conn: sqlite3.Connection, name, desc, location, astroDir, dwarf_id=None):
    try:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO BackupDrive (name, description, location, astronomy_dir, dwarf_id)
            VALUES (?, ?, ?, ?, ?)
        """, (name, desc, location, astroDir, dwarf_id))

        if cursor.rowcount > 0:
            backupDrive_id = cursor.lastrowid
            commit_db(conn)
            return backupDrive_id
        else:
            print("Error Insert ignored : add_backupDrive_detail")
            return None

    except Exception as e:
        print(f"[DB ERROR] Failed to add backupDrive detail: {e}")
        return None

def set_backup_scan_date(conn: sqlite3.Connection, backupDrive_id=None):
    try:
        if backupDrive_id:
            date_scan = datetime.now().isoformat(sep=' ', timespec='seconds')  # e.g., '2025-05-05 12:34:56'
            cursor = conn.cursor()
            cursor.execute("UPDATE BackupDrive SET last_backup_scan_date=? WHERE id=?",
                           (date_scan, backupDrive_id))
            commit_db(conn)
            return True
        else:
            return False

    except Exception as e:
        print(f"[DB ERROR] Failed to set backup last_backup_scan_date: {e}")
        return False

def get_backup_drive_roots(conn: sqlite3.Connection):
    """(location, astronomy_dir) of every backup drive with a location."""
    try:
        return conn.execute(
            "SELECT location, astronomy_dir FROM BackupDrive WHERE location IS NOT NULL").fetchall()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch backup drive roots: {e}")
        return []

###################
# Delete functions
###################

def del_dwarf(conn: sqlite3.Connection, dwarf_id=None):
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        cursor = conn.cursor()
        cursor.execute("DELETE FROM Dwarf WHERE id = ?", (dwarf_id,))
        commit_db(conn)
        return True

    except Exception as e:
        print(f"[DB ERROR] Failed to delete Dwarf {dwarf_id}: {e}")
        return False

def del_backupDrive(conn: sqlite3.Connection, backupDrive_id=None):
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        cursor = conn.cursor()
        cursor.execute("DELETE FROM BackupDrive WHERE id = ?", (backupDrive_id,))
        commit_db(conn)
        return True

    except Exception as e:
        print(f"[DB ERROR] Failed to delete backupDrive {backupDrive_id}: {e}")
        return False

def count_unused_astro_objects(conn: sqlite3.Connection) -> int:
    """Count AstroObjects not linked to any session."""
    try:
        row = conn.execute("""
            SELECT COUNT(*) FROM AstroObject
            WHERE id NOT IN (
                SELECT astro_object_id FROM BackupEntry WHERE astro_object_id IS NOT NULL
                UNION
                SELECT astro_object_id FROM DwarfEntry WHERE astro_object_id IS NOT NULL
                UNION
                SELECT astro_object_id FROM ManualSessionEntry WHERE astro_object_id IS NOT NULL
                UNION
                SELECT astro_group_id FROM BackupEntry WHERE astro_group_id IS NOT NULL
                UNION
                SELECT astro_group_id FROM DwarfEntry WHERE astro_group_id IS NOT NULL
                UNION
                SELECT astro_group_id FROM ManualSessionEntry WHERE astro_group_id IS NOT NULL
            )
        """).fetchone()
        return row[0] if row else 0
    except Exception as e:
        print(f"[DB ERROR] count_unused_astro_objects: {e}")
        return 0

def delete_unused_astro_objects(conn: sqlite3.Connection) -> bool:
    try:
        conn.execute("""
            DELETE FROM AstroObject
            WHERE id NOT IN (
                SELECT astro_object_id FROM BackupEntry WHERE astro_object_id IS NOT NULL
                UNION
                SELECT astro_object_id FROM DwarfEntry WHERE astro_object_id IS NOT NULL
                UNION
                SELECT astro_object_id FROM ManualSessionEntry WHERE astro_object_id IS NOT NULL
                UNION
                SELECT astro_group_id FROM BackupEntry WHERE astro_group_id IS NOT NULL
                UNION
                SELECT astro_group_id FROM DwarfEntry WHERE astro_group_id IS NOT NULL
                UNION
                SELECT astro_group_id FROM ManualSessionEntry WHERE astro_group_id IS NOT NULL
            )
        """)
        commit_db(conn)
        print("Unused AstroObject entries deleted.")
        return True
    except Exception as e:
        print(f"[DB ERROR] Failed to delete unused astro objects: {e}")
        return False

def can_delete_astro_object(conn: sqlite3.Connection, astro_id: int) -> bool:
    for table, column in [
        ('BackupEntry', 'astro_object_id'),
        ('DwarfEntry', 'astro_object_id'),
        ('ManualSessionEntry', 'astro_object_id'),
        ('BackupEntry', 'astro_group_id'),
        ('DwarfEntry', 'astro_group_id'),
        ('ManualSessionEntry', 'astro_group_id'),
    ]:
        query = f"SELECT 1 FROM {table} WHERE {column} = ? LIMIT 1"
        if conn.execute(query, (astro_id,)).fetchone():
            return False
    return True

def del_astroObjectId(conn: sqlite3.Connection, astro_id: int ) -> bool:
    try:
        if can_delete_astro_object(conn, astro_id):
            conn.execute("DELETE FROM AstroObject WHERE id = ?", (astro_id,))
            commit_db(conn)
            return True
        else:
            print("[FAIL] Cannot delete: AstroObject is still in use.")
            return False

    except Exception as e:
        print(f"[DB ERROR] Failed to delete astro_object {astro_id}: {e}")
        return False

def del_astroObjects(conn: sqlite3.Connection):
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        cursor = conn.cursor()
        cursor.execute("DELETE FROM AstroObject")
        commit_db(conn)
        return True

    except Exception as e:
        print(f"[DB ERROR] Failed to delete astro_object: {e}")
        return False

####################################
# Dwarf- Backup Relations functions
####################################

def get_backupDrive_dwarfId(conn: sqlite3.Connection, backup_drive_id=None):
    try:
        if backup_drive_id:
            cursor = conn.cursor()
            # Get the dwarf_id for the given BackupDrive
            cursor.execute("SELECT dwarf_id FROM BackupDrive WHERE id = ?", (backup_drive_id,))
            result = cursor.fetchone()
            return result[0] if result else None
        else:
            return None
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch backupDrive dwarfId: {e}")
        return []

def get_backupDrive_dwarfNames(conn: sqlite3.Connection, backup_drive_id=None):
    try:
        if backup_drive_id:
            cursor = conn.cursor()
            # Fetch dwarfs linked to this backup
            cursor.execute("""
                SELECT DISTINCT Dwarf.id, Dwarf.name
                FROM Dwarf
                JOIN BackupDrive ON BackupDrive.dwarf_id = Dwarf.id
                WHERE BackupDrive.id = ?
                ORDER BY Dwarf.name
            """, (backup_drive_id,))
            return cursor.fetchall()
        else:
            return None
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch backupDrive dwarfNames: {e}")
        return []

display_name_expr = """
CASE 
    WHEN AstroObject.description IS NOT NULL AND TRIM(AstroObject.description) != '' 
    THEN AstroObject.description || ' [' || AstroObject.name || ']' 
    ELSE AstroObject.name 
END
"""

group_display_expr = """
CASE 
    WHEN AstroGroup.description IS NOT NULL AND TRIM(AstroGroup.description) != '' 
    THEN AstroGroup.description || ' [' || AstroGroup.name || ']' 
    ELSE AstroGroup.name 
END
"""

def get_Objects_backup(conn: sqlite3.Connection, backup_drive_id=None, dwarf_id=None, only_on_dwarf=None, only_on_backup=None, filter_object=None, min_quality=None):
    try:
        cursor = conn.cursor()

        query = f"""
            SELECT DISTINCT 
                AstroObject.id, 
                {display_name_expr} AS display_name,
                AstroObject.dso_id,
                AstroObject.is_group
            FROM AstroObject
            JOIN BackupEntry
                ON (
                    (AstroObject.id = BackupEntry.astro_object_id AND BackupEntry.astro_group_id IS NULL)
                    OR
                    (AstroObject.id = BackupEntry.astro_object_id AND BackupEntry.astro_group_id IS NOT NULL AND (AstroObject.description != '' AND AstroObject.description IS NOT NULL) )
                    OR
                    (AstroObject.id = BackupEntry.astro_group_id AND BackupEntry.astro_object_id IS NOT NULL AND AstroObject.is_group = 1)
                )
            JOIN BackupDrive ON BackupEntry.backup_drive_id = BackupDrive.id
            JOIN DwarfData ON BackupEntry.dwarf_data_id = DwarfData.id
            LEFT JOIN SessionQuality ON BackupEntry.id = SessionQuality.backup_entry_id
        """
        conditions = []
        params = []

        if backup_drive_id:
            conditions.append("BackupEntry.backup_drive_id = ?")
            params.append(backup_drive_id)

        if dwarf_id:  # not "(All Dwarfs)"
            conditions.append("BackupEntry.dwarf_id = ?")
            params.append(dwarf_id)

            if only_on_dwarf and not only_on_backup:
                # Filter BackupEntry to only those with session_dir present in DwarfEntry for same dwarf
                conditions.append("""
                    BackupEntry.session_dir IN (
                        SELECT session_dir FROM DwarfEntry WHERE dwarf_id = ?
                    )
                """)
                params.append(dwarf_id)

            if only_on_backup and not only_on_dwarf:
                # Filter BackupEntry to only those with session_dir not present in DwarfEntry for same dwarf
                conditions.append("""
                    BackupEntry.session_dir NOT IN (
                        SELECT session_dir FROM DwarfEntry WHERE dwarf_id = ?
                    )
                """)
                params.append(dwarf_id)

        if filter_object:
            conditions.append("LOWER(display_name) LIKE ?")
            params.append(f"%{filter_object.lower()}%")

        if min_quality is not None:
            # Include sessions with score >= min_quality OR no score (NULL = unscored, keep visible)
            conditions.append("(SessionQuality.quality_score IS NULL OR SessionQuality.quality_score >= ?)")
            params.append(min_quality)
    
        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        order_case_sql = generate_order_case("display_name", DEFAULT_GROUP_NAMES)
        query += f"""
            ORDER BY 
                {order_case_sql},
                display_name
        """

        cursor.execute(query, params)

        return cursor.fetchall()

    except Exception as e:
        print(f"[DB ERROR] Failed to fetch get_Objects_backup: {e}")
        return []

def get_Objects_duplicate_backup(conn: sqlite3.Connection, backup_drive_id=None, dwarf_id=None, only_on_dwarf=None, only_on_backup=None, filter_object=None, min_quality=None):
    try:
        cursor = conn.cursor()

        query = f"""
            SELECT DISTINCT 
                AstroObject.id, 
                {display_name_expr} AS display_name,
                AstroObject.dso_id,
                AstroObject.is_group
            FROM AstroObject
            JOIN BackupEntry
                ON (
                    (AstroObject.id = BackupEntry.astro_object_id AND BackupEntry.astro_group_id IS NULL)
                    OR
                    (AstroObject.id = BackupEntry.astro_object_id AND BackupEntry.astro_group_id IS NOT NULL AND (AstroObject.description != '' AND AstroObject.description IS NOT NULL) )
                    OR
                    (AstroObject.id = BackupEntry.astro_group_id AND BackupEntry.astro_object_id IS NOT NULL AND AstroObject.is_group = 1)
                )
            JOIN BackupDrive ON BackupEntry.backup_drive_id = BackupDrive.id
            JOIN DwarfData ON BackupEntry.dwarf_data_id = DwarfData.id
            LEFT JOIN SessionQuality ON BackupEntry.id = SessionQuality.backup_entry_id
        """
        conditions = []
        params = []

        # Filter Duplicates Sessions
        conditions.append("""
            BackupEntry.session_dir IN (
                SELECT session_dir
                FROM BackupEntry
                GROUP BY session_dir
                HAVING COUNT(*) > 1
            ) 
        """)

        if backup_drive_id:
            conditions.append("BackupEntry.backup_drive_id = ?")
            params.append(backup_drive_id)

        if dwarf_id:  # not "(All Dwarfs)"
            conditions.append("BackupEntry.dwarf_id = ?")
            params.append(dwarf_id)

            if only_on_dwarf and not only_on_backup:
                # Filter BackupEntry to only those with session_dir present in DwarfEntry for same dwarf
                conditions.append("""
                    BackupEntry.session_dir IN (
                        SELECT session_dir FROM DwarfEntry WHERE dwarf_id = ?
                    )
                """)
                params.append(dwarf_id)

            if only_on_backup and not only_on_dwarf:
                # Filter BackupEntry to only those with session_dir not present in DwarfEntry for same dwarf
                conditions.append("""
                    BackupEntry.session_dir NOT IN (
                        SELECT session_dir FROM DwarfEntry WHERE dwarf_id = ?
                    )
                """)
                params.append(dwarf_id)

        if filter_object:
            conditions.append("LOWER(display_name) LIKE ?")
            params.append(f"%{filter_object.lower()}%")

        if min_quality is not None:
            # Include sessions with score >= min_quality OR no score (NULL = unscored, keep visible)
            conditions.append("(SessionQuality.quality_score IS NULL OR SessionQuality.quality_score >= ?)")
            params.append(min_quality)
    
        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        order_case_sql = generate_order_case("display_name", DEFAULT_GROUP_NAMES)
        query += f"""
            ORDER BY 
                {order_case_sql},
                display_name
        """

        cursor.execute(query, params)

        return cursor.fetchall()

    except Exception as e:
        print(f"[DB ERROR] Failed to fetch get_Objects_duplicate_backup: {e}")
        return []

def _fits_condition(conn: sqlite3.Connection, fits):
    """Explore, Dwarf mode: a session's raw FITS still on the Dwarf, from
    the Storage Report's measure (SessionQuality.dwarf_size_bytes /
    dwarf_size_no_fits_bytes, stored on the session's backup copies) -
    one query, no folder read. fits: "with" / "without" (None: no filter).
    A session never measured (or never backed up) matches neither."""
    if fits not in ("with", "without"):
        return None
    cols = {r[1] for r in conn.execute("PRAGMA table_info(SessionQuality)").fetchall()}
    for col in ("dwarf_size_bytes", "dwarf_size_no_fits_bytes"):
        if cols and col not in cols:
            conn.execute(f"ALTER TABLE SessionQuality ADD COLUMN {col} INTEGER")
            conn.commit()
    compare = ">" if fits == "with" else "<="
    return f"""
        EXISTS (
            SELECT 1 FROM BackupEntry AS FitsCopy
            JOIN SessionQuality AS FitsSize ON FitsSize.backup_entry_id = FitsCopy.id
            WHERE FitsCopy.session_dir = DwarfEntry.session_dir
              AND FitsCopy.dwarf_id = DwarfEntry.dwarf_id
              AND FitsSize.dwarf_size_bytes IS NOT NULL
              AND FitsSize.dwarf_size_bytes {compare} FitsSize.dwarf_size_no_fits_bytes
        )
    """

def get_measured_fits(conn: sqlite3.Connection, dwarf_id, session_dir: str):
    """The Storage Report's measure (Measure the Dwarf): True when the
    session's raw FITS are still on the Dwarf, False when gone, None when
    never measured (or an older database without the measure's columns)."""
    try:
        row = conn.execute(
            """
            SELECT MAX(q.dwarf_size_bytes > q.dwarf_size_no_fits_bytes)
            FROM BackupEntry b JOIN SessionQuality q ON q.backup_entry_id = b.id
            WHERE b.session_dir = ? AND b.dwarf_id = ? AND q.dwarf_size_bytes IS NOT NULL
            """,
            (session_dir, dwarf_id),
        ).fetchone()
    except Exception:  # an older database without the measure's columns
        return None
    return None if not row or row[0] is None else bool(row[0])


def get_Objects_dwarf(conn: sqlite3.Connection, dwarf_id=None, only_on_dwarf=None, only_on_backup=None, filter_object=None, min_quality=None, fits=None):
    try:
        cursor = conn.cursor()

        query = f"""
            SELECT DISTINCT 
                AstroObject.id, 
                {display_name_expr} AS display_name,
                AstroObject.dso_id,
                AstroObject.is_group
            FROM AstroObject
            JOIN DwarfEntry
                ON (
                    (AstroObject.id = DwarfEntry.astro_object_id AND DwarfEntry.astro_group_id IS NULL)
                    OR
                    (AstroObject.id = DwarfEntry.astro_object_id AND DwarfEntry.astro_group_id IS NOT NULL AND (AstroObject.description != '' AND AstroObject.description IS NOT NULL) )
                    OR
                    (AstroObject.id = DwarfEntry.astro_group_id AND DwarfEntry.astro_object_id IS NOT NULL AND AstroObject.is_group = 1)
                )
            JOIN DwarfData ON DwarfEntry.dwarf_data_id = DwarfData.id
        """
        conditions = []
        params = []

        if dwarf_id:  # not "(All Dwarfs)"
            conditions.append("DwarfEntry.dwarf_id = ?")
            params.append(dwarf_id)

            if only_on_dwarf and not only_on_backup:
                # Filter DwarfEntry to only those with session_dir not present in BackupEntry for same dwarf
                conditions.append("""
                    DwarfEntry.session_dir NOT IN (
                        SELECT session_dir FROM BackupEntry WHERE dwarf_id = ?
                    )
                """)
                params.append(dwarf_id)

            if only_on_backup and not only_on_dwarf:
                # Filter DwarfEntry to only those with session_dir present in BackupEntry for same dwarf
                conditions.append("""
                    DwarfEntry.session_dir IN (
                        SELECT session_dir FROM BackupEntry WHERE dwarf_id = ?
                    )
                """)
                params.append(dwarf_id)

        fits_sql = _fits_condition(conn, fits)
        if fits_sql:
            conditions.append(fits_sql)

        if filter_object:
            conditions.append("LOWER(display_name) LIKE ?")
            params.append(f"%{filter_object.lower()}%")

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        order_case_sql = generate_order_case("display_name", DEFAULT_GROUP_NAMES)
        query += f"""
            ORDER BY 
                {order_case_sql},
                display_name
        """

        cursor.execute(query, params)

        return cursor.fetchall()

    except Exception as e:
        print(f"[DB ERROR] Failed to fetch get_Objects_dwarf: {e}")
        return []

def get_countObjects_backup(conn: sqlite3.Connection, backup_drive_id=None, dwarf_id=None, only_on_dwarf=None, only_on_backup=None, filter_object=None, min_quality=None):
    try:
        cursor = conn.cursor()

        query = """
                SELECT COUNT(*)
                FROM BackupEntry
                JOIN BackupDrive ON BackupEntry.backup_drive_id = BackupDrive.id
                JOIN DwarfData ON BackupEntry.dwarf_data_id = DwarfData.id
                JOIN AstroObject ON BackupEntry.astro_object_id = AstroObject.id
                LEFT JOIN AstroObject AS AstroGroup ON BackupEntry.astro_group_id = AstroGroup.id
                LEFT JOIN SessionQuality ON BackupEntry.id = SessionQuality.backup_entry_id
        """
        conditions = []
        params = []

        if backup_drive_id:
            conditions.append("BackupEntry.backup_drive_id = ?")
            params.append(backup_drive_id)

        if dwarf_id:  # not "(All Dwarfs)"
            conditions.append("BackupEntry.dwarf_id = ?")
            params.append(dwarf_id)

            if only_on_dwarf and not only_on_backup:
                # Filter BackupEntry to only those with session_dir present in DwarfEntry for same dwarf
                conditions.append("""
                    BackupEntry.session_dir IN (
                        SELECT session_dir FROM DwarfEntry WHERE dwarf_id = ?
                    )
                """)
                params.append(dwarf_id)

            if only_on_backup and not only_on_dwarf:
                # Filter BackupEntry to only those with session_dir not present in DwarfEntry for same dwarf
                conditions.append("""
                    BackupEntry.session_dir NOT IN (
                        SELECT session_dir FROM DwarfEntry WHERE dwarf_id = ?
                    )
                """)
                params.append(dwarf_id)

        if filter_object:
            conditions.append(f"(LOWER({display_name_expr}) LIKE ? OR LOWER({group_display_expr}) LIKE ?)")
            params.append(f"%{filter_object.lower()}%")
            params.append(f"%{filter_object.lower()}%")

        if min_quality is not None:
            # Include sessions with score >= min_quality OR no score (NULL = unscored, keep visible)
            conditions.append("(SessionQuality.quality_score IS NULL OR SessionQuality.quality_score >= ?)")
            params.append(min_quality)
    
        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        cursor.execute(query, params)

        return cursor.fetchone()[0]

    except Exception as e:
        print(f"[DB ERROR] Failed to fetch get_countObjects_backup: {e}")
        return []

def get_countObjects_duplicate_backup(conn: sqlite3.Connection, backup_drive_id=None, dwarf_id=None, only_on_dwarf=None, only_on_backup=None, filter_object=None, min_quality=None):
    try:
        cursor = conn.cursor()

        query = """
                SELECT COUNT(*)
                FROM BackupEntry
                JOIN BackupDrive ON BackupEntry.backup_drive_id = BackupDrive.id
                JOIN DwarfData ON BackupEntry.dwarf_data_id = DwarfData.id
                JOIN AstroObject ON BackupEntry.astro_object_id = AstroObject.id
                LEFT JOIN AstroObject AS AstroGroup ON BackupEntry.astro_group_id = AstroGroup.id
                LEFT JOIN SessionQuality ON BackupEntry.id = SessionQuality.backup_entry_id
        """
        conditions = []
        params = []

        # Filter Duplicates Sessions
        conditions.append("""
            BackupEntry.session_dir IN (
                SELECT session_dir
                FROM BackupEntry
                GROUP BY session_dir
                HAVING COUNT(*) > 1
            ) 
        """)

        if backup_drive_id:
            conditions.append("BackupEntry.backup_drive_id = ?")
            params.append(backup_drive_id)

        if dwarf_id:  # not "(All Dwarfs)"
            conditions.append("BackupEntry.dwarf_id = ?")
            params.append(dwarf_id)

            if only_on_dwarf and not only_on_backup:
                # Filter BackupEntry to only those with session_dir present in DwarfEntry for same dwarf
                conditions.append("""
                    BackupEntry.session_dir IN (
                        SELECT session_dir FROM DwarfEntry WHERE dwarf_id = ?
                    )
                """)
                params.append(dwarf_id)

            if only_on_backup and not only_on_dwarf:
                # Filter BackupEntry to only those with session_dir not present in DwarfEntry for same dwarf
                conditions.append("""
                    BackupEntry.session_dir NOT IN (
                        SELECT session_dir FROM DwarfEntry WHERE dwarf_id = ?
                    )
                """)
                params.append(dwarf_id)

        if filter_object:
            conditions.append(f"(LOWER({display_name_expr}) LIKE ? OR LOWER({group_display_expr}) LIKE ?)")
            params.append(f"%{filter_object.lower()}%")
            params.append(f"%{filter_object.lower()}%")

        if min_quality is not None:
            # Include sessions with score >= min_quality OR no score (NULL = unscored, keep visible)
            conditions.append("(SessionQuality.quality_score IS NULL OR SessionQuality.quality_score >= ?)")
            params.append(min_quality)
        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        cursor.execute(query, params)

        return cursor.fetchone()[0]

    except Exception as e:
        print(f"[DB ERROR] Failed to fetch get_countObjects_duplicate_backup: {e}")
        return []

def get_countObjects_dwarf(conn: sqlite3.Connection, dwarf_id=None, only_on_dwarf=None, only_on_backup=None, filter_object=None, min_quality=None, fits=None):
    try:
        cursor = conn.cursor()

        query = """
            SELECT COUNT(*)
            FROM DwarfEntry
            JOIN DwarfData ON DwarfEntry.dwarf_data_id = DwarfData.id
            JOIN AstroObject ON DwarfEntry.astro_object_id = AstroObject.id
            LEFT JOIN AstroObject AS AstroGroup ON DwarfEntry.astro_group_id = AstroGroup.id
        """
        conditions = []
        params = []

        if dwarf_id:  # not "(All Dwarfs)"
            conditions.append("DwarfEntry.dwarf_id = ?")
            params.append(dwarf_id)

            if only_on_dwarf and not only_on_backup:
                # Filter DwarfEntry to only those with session_dir not present in BackupEntry for same dwarf
                conditions.append("""
                    DwarfEntry.session_dir NOT IN (
                        SELECT session_dir FROM BackupEntry WHERE dwarf_id = ?
                    )
                """)
                params.append(dwarf_id)

            if only_on_backup and not only_on_dwarf:
                # Filter DwarfEntry to only those with session_dir present in BackupEntry for same dwarf
                conditions.append("""
                    DwarfEntry.session_dir IN (
                        SELECT session_dir FROM BackupEntry WHERE dwarf_id = ?
                    )
                """)
                params.append(dwarf_id)

        fits_sql = _fits_condition(conn, fits)
        if fits_sql:
            conditions.append(fits_sql)

        if filter_object:
            conditions.append(f"(LOWER({display_name_expr}) LIKE ? OR LOWER({group_display_expr}) LIKE ?)")
            params.append(f"%{filter_object.lower()}%")
            params.append(f"%{filter_object.lower()}%")
        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        cursor.execute(query, params)

        return cursor.fetchone()[0]

    except Exception as e:
        print(f"[DB ERROR] Failed to fetch get_countObjects_dwarf: {e}")
        return []

def get_ObjectSelect_backup(conn: sqlite3.Connection, object_id = None, dso_id = None, backup_drive_id=None, dwarf_id=None, only_on_dwarf=None, only_on_backup=None, is_group = False, filter_object=None, session_id = None, entry_ids=None, min_quality=None):
    try:
        cursor = conn.cursor()

        query = f"""
            SELECT 
                DwarfData.id,
                DwarfData.file_path,
                DwarfData.exp_time,
                DwarfData.gain,
                DwarfData.ircut,
                DwarfData.shotsStacked,
                BackupDrive.location,
                BackupEntry.session_date,
                BackupEntry.session_dir,
                Dwarf.name,
                DwarfData.minTemp,
                DwarfData.maxTemp,
                BackupEntry.favorite,
                DwarfData.target,
                DwarfData.dec,
                DwarfData.ra,
                DwarfData.binning,
                BackupEntry.astro_object_id,
                BackupEntry.astro_group_id,
                {display_name_expr} AS object_display_name,
                BackupEntry.backup_drive_id,
                BackupEntry.dwarf_id,
                BackupEntry.id          AS backup_entry_id,
                SessionQuality.quality_score
            FROM BackupEntry
            JOIN DwarfData ON BackupEntry.dwarf_data_id = DwarfData.id
            JOIN BackupDrive ON BackupEntry.backup_drive_id = BackupDrive.id
            JOIN Dwarf ON BackupDrive.dwarf_id = Dwarf.id
            JOIN AstroObject ON BackupEntry.astro_object_id = AstroObject.id
            LEFT JOIN AstroObject AS AstroGroup ON BackupEntry.astro_group_id = AstroGroup.id
            LEFT JOIN SessionQuality ON BackupEntry.id = SessionQuality.backup_entry_id
        """

        where_clauses = []
        params = []

        if object_id is not None:
            if not is_group :
                where_clauses.append("BackupEntry.astro_object_id = ?")
            else:
                where_clauses.append("BackupEntry.astro_group_id = ?")
            params.append(object_id)

        elif dso_id is not None:
            if not is_group :
                where_clauses.append("""
                    BackupEntry.astro_object_id IN (
                        SELECT id FROM AstroObject WHERE dso_id = ?
                    )
                """)
            else:
                where_clauses.append("""
                    BackupEntry.astro_group_id IN (
                        SELECT id FROM AstroObject WHERE dso_id = ?
                    )
                """)
            params.append(dso_id)

        if backup_drive_id:
            where_clauses.append("BackupEntry.backup_drive_id = ?")
            params.append(backup_drive_id)

        if dwarf_id:  # not "(All Dwarfs)"
            where_clauses.append("BackupEntry.dwarf_id = ?")
            params.append(dwarf_id)

            if only_on_dwarf and not only_on_backup:
                # Filter BackupEntry to only those with session_dir present in DwarfEntry for same dwarf
                where_clauses.append("""
                    BackupEntry.session_dir IN (
                        SELECT session_dir FROM DwarfEntry WHERE dwarf_id = ?
                    )
                """)
                params.append(dwarf_id)

            if only_on_backup and not only_on_dwarf:
                # Filter BackupEntry to only those with session_dir not present in DwarfEntry for same dwarf
                where_clauses.append("""
                    BackupEntry.session_dir NOT IN (
                        SELECT session_dir FROM DwarfEntry WHERE dwarf_id = ?
                    )
                """)
                params.append(dwarf_id)

        if filter_object:
            where_clauses.append(f"(LOWER(object_display_name) LIKE ? OR LOWER({group_display_expr}) LIKE ?)")
            params.append(f"%{filter_object.lower()}%")
            params.append(f"%{filter_object.lower()}%")

        if session_id:
            where_clauses.append("BackupEntry.id = ?")
            params.append(session_id)

        # Sky position filter — restrict to specific BackupEntry ids
        if entry_ids is not None and len(entry_ids) > 0:
            placeholders = ",".join("?" * len(entry_ids))
            where_clauses.append(f"BackupEntry.id IN ({placeholders})")
            params.extend(entry_ids)

        if min_quality is not None:
            # Include sessions with score >= min_quality OR no score (NULL = unscored, keep visible)
            where_clauses.append("(SessionQuality.quality_score IS NULL OR SessionQuality.quality_score >= ?)")
            params.append(min_quality)

        if where_clauses:
            query += " WHERE " + " AND ".join(where_clauses)

        query += " ORDER BY BackupEntry.session_date DESC"

        cursor.execute(query, params)

        return cursor.fetchall()

    except Exception as e:
        print(f"[DB ERROR] Failed to fetch get_ObjectSelect_backup: {e}")
        return []

def get_ObjectSelect_duplicate_backup(conn: sqlite3.Connection, object_id = None, dso_id = None, backup_drive_id=None, dwarf_id=None, only_on_dwarf=None, only_on_backup=None, is_group = False, filter_object=None, session_id = None, entry_ids=None, min_quality=None):
    try:
        cursor = conn.cursor()

        query = f"""
            SELECT 
                DwarfData.id,
                DwarfData.file_path,
                DwarfData.exp_time,
                DwarfData.gain,
                DwarfData.ircut,
                DwarfData.shotsStacked,
                BackupDrive.location,
                BackupEntry.session_date,
                BackupEntry.session_dir,
                Dwarf.name,
                DwarfData.minTemp,
                DwarfData.maxTemp,
                BackupEntry.favorite,
                DwarfData.target,
                DwarfData.dec,
                DwarfData.ra,
                DwarfData.binning,
                BackupEntry.astro_object_id,
                BackupEntry.astro_group_id,
                {display_name_expr} AS object_display_name,
                BackupEntry.backup_drive_id,
                BackupEntry.dwarf_id,
                BackupEntry.id          AS backup_entry_id,
                SessionQuality.quality_score
            FROM BackupEntry
            JOIN DwarfData ON BackupEntry.dwarf_data_id = DwarfData.id
            JOIN BackupDrive ON BackupEntry.backup_drive_id = BackupDrive.id
            JOIN Dwarf ON BackupDrive.dwarf_id = Dwarf.id
            JOIN AstroObject ON BackupEntry.astro_object_id = AstroObject.id
            LEFT JOIN AstroObject AS AstroGroup ON BackupEntry.astro_group_id = AstroGroup.id
            LEFT JOIN SessionQuality ON BackupEntry.id = SessionQuality.backup_entry_id
        """

        where_clauses = []
        params = []

        # Filter Duplicates Sessions
        where_clauses.append("""
            BackupEntry.session_dir IN (
                SELECT session_dir
                FROM BackupEntry
                GROUP BY session_dir
                HAVING COUNT(*) > 1
            ) 
        """)

        if object_id is not None:
            if not is_group :
                where_clauses.append("BackupEntry.astro_object_id = ?")
            else:
                where_clauses.append("BackupEntry.astro_group_id = ?")
            params.append(object_id)

        elif dso_id is not None:
            if not is_group :
                where_clauses.append("""
                    BackupEntry.astro_object_id IN (
                        SELECT id FROM AstroObject WHERE dso_id = ?
                    )
                """)
            else:
                where_clauses.append("""
                    BackupEntry.astro_group_id IN (
                        SELECT id FROM AstroObject WHERE dso_id = ?
                    )
                """)
            params.append(dso_id)

        if backup_drive_id:
            where_clauses.append("BackupEntry.backup_drive_id = ?")
            params.append(backup_drive_id)

        if dwarf_id:  # not "(All Dwarfs)"
            where_clauses.append("BackupEntry.dwarf_id = ?")
            params.append(dwarf_id)

            if only_on_dwarf and not only_on_backup:
                # Filter BackupEntry to only those with session_dir present in DwarfEntry for same dwarf
                where_clauses.append("""
                    BackupEntry.session_dir IN (
                        SELECT session_dir FROM DwarfEntry WHERE dwarf_id = ?
                    )
                """)
                params.append(dwarf_id)

            if only_on_backup and not only_on_dwarf:
                # Filter BackupEntry to only those with session_dir not present in DwarfEntry for same dwarf
                where_clauses.append("""
                    BackupEntry.session_dir NOT IN (
                        SELECT session_dir FROM DwarfEntry WHERE dwarf_id = ?
                    )
                """)
                params.append(dwarf_id)

        if filter_object:
            where_clauses.append(f"(LOWER(object_display_name) LIKE ? OR LOWER({group_display_expr}) LIKE ?)")
            params.append(f"%{filter_object.lower()}%")
            params.append(f"%{filter_object.lower()}%")

        if session_id:
            where_clauses.append("BackupEntry.id = ?")
            params.append(session_id)

        # Sky position filter — restrict to specific BackupEntry ids
        if entry_ids is not None and len(entry_ids) > 0:
            placeholders = ",".join("?" * len(entry_ids))
            where_clauses.append(f"BackupEntry.id IN ({placeholders})")
            params.extend(entry_ids)

        if min_quality is not None:
            # Include sessions with score >= min_quality OR no score (NULL = unscored, keep visible)
            where_clauses.append("(SessionQuality.quality_score IS NULL OR SessionQuality.quality_score >= ?)")
            params.append(min_quality)

        if where_clauses:
            query += " WHERE " + " AND ".join(where_clauses)

        query += " ORDER BY BackupEntry.session_date DESC"

        cursor.execute(query, params)

        return cursor.fetchall()

    except Exception as e:
        print(f"[DB ERROR] Failed to fetch get_ObjectSelect_duplicate_backup: {e}")
        return []

def get_ObjectSelect_dwarf(conn: sqlite3.Connection, object_id = None, dso_id = None, dwarf_id=None, only_on_dwarf=None, only_on_backup=None, is_group = False, filter_object=None, session_id = None, entry_ids=None, min_quality=None, fits=None):
    try:
        cursor = conn.cursor()

        query = f"""
            SELECT 
                DwarfData.id,
                DwarfData.file_path,
                DwarfData.exp_time,
                DwarfData.gain,
                DwarfData.ircut,
                DwarfData.shotsStacked,
                Dwarf.usb_astronomy_dir,
                DwarfEntry.session_date,
                DwarfEntry.session_dir,
                Dwarf.name,
                DwarfData.minTemp,
                DwarfData.maxTemp,
                DwarfEntry.favorite,
                DwarfData.target,
                DwarfData.dec,
                DwarfData.ra,
                DwarfData.binning,
                DwarfEntry.astro_object_id,
                DwarfEntry.astro_group_id,
                {display_name_expr} AS object_display_name,
                Null,
                DwarfEntry.dwarf_id,
                Null AS backup_entry_id,
                Null AS quality_score,
                DwarfEntry.id AS dwarf_entry_id
            FROM DwarfEntry
            JOIN DwarfData ON DwarfEntry.dwarf_data_id = DwarfData.id
            JOIN Dwarf ON DwarfEntry.dwarf_id = Dwarf.id
            JOIN AstroObject ON DwarfEntry.astro_object_id = AstroObject.id
            LEFT JOIN AstroObject AS AstroGroup ON DwarfEntry.astro_group_id = AstroGroup.id
        """

        where_clauses = []
        params = []

        if object_id is not None:
            if not is_group :
                where_clauses.append("DwarfEntry.astro_object_id = ?")
            else:
                where_clauses.append("DwarfEntry.astro_group_id = ?")
            params.append(object_id)

        elif dso_id is not None:
            if not is_group :
                where_clauses.append("""
                    DwarfEntry.astro_object_id IN (
                        SELECT id FROM AstroObject WHERE dso_id = ?
                    )
                """)
            else:
                where_clauses.append("""
                    DwarfEntry.astro_group_id IN (
                        SELECT id FROM AstroObject WHERE dso_id = ?
                    )
                """)
            params.append(dso_id)

        if dwarf_id:  # not "(All Dwarfs)"
            where_clauses.append("DwarfEntry.dwarf_id = ?")
            params.append(dwarf_id)

            if only_on_dwarf and not only_on_backup:
                # Filter DwarfEntry to only those with session_dir not present in BackupEntry for same dwarf
                where_clauses.append("""
                    DwarfEntry.session_dir NOT IN (
                        SELECT session_dir FROM BackupEntry WHERE dwarf_id = ?
                    )
                """)
                params.append(dwarf_id)

            if only_on_backup and not only_on_dwarf:
                # Filter DwarfEntry to only those with session_dir present in BackupEntry for same dwarf
                where_clauses.append("""
                    DwarfEntry.session_dir IN (
                        SELECT session_dir FROM BackupEntry WHERE dwarf_id = ?
                    )
                """)
                params.append(dwarf_id)

        fits_sql = _fits_condition(conn, fits)
        if fits_sql:
            where_clauses.append(fits_sql)

        if filter_object:
            where_clauses.append(f"(LOWER(object_display_name) LIKE ? OR LOWER({group_display_expr}) LIKE ?)")
            params.append(f"%{filter_object.lower()}%")
            params.append(f"%{filter_object.lower()}%")

        if session_id:
            where_clauses.append("DwarfEntry.id = ?")
            params.append(session_id)

        if where_clauses:
            query += " WHERE " + " AND ".join(where_clauses)

        query += " ORDER BY DwarfEntry.session_date DESC"

        cursor.execute(query, params)

        return cursor.fetchall()

    except Exception as e:
        print(f"[DB ERROR] Failed to fetch get_ObjectSelect_dwarf: {e}")
        return []


##############################
# ManualSession query functions
##############################

def get_Objects_manual(conn: sqlite3.Connection, backup_drive_id=None, dwarf_id=None, filter_object=None):
    """
    Return the distinct list of AstroObjects that have at least one ManualSessionEntry.
    Mirrors the signature of get_Objects_backup / get_Objects_dwarf so ManualExplore
    can call it the same way.

    Result columns (per row):
        [0] AstroObject.id
        [1] display_name  (description + name, or name alone)
        [2] AstroObject.dso_id
        [3] AstroObject.is_group
    """
    try:
        cursor = conn.cursor()

        query = f"""
            SELECT DISTINCT
                AstroObject.id,
                {display_name_expr} AS display_name,
                AstroObject.dso_id,
                AstroObject.is_group
            FROM AstroObject
            JOIN ManualSessionEntry
                ON (
                    -- Prefer the group label when the object belongs to a named group
                    (AstroObject.id = ManualSessionEntry.astro_object_id AND ManualSessionEntry.astro_group_id IS NULL)
                    OR
                    (AstroObject.id = ManualSessionEntry.astro_object_id AND ManualSessionEntry.astro_group_id IS NOT NULL AND (AstroObject.description != ''  AND AstroObject.description IS NOT NULL))
                    OR
                    (AstroObject.id = ManualSessionEntry.astro_group_id  AND ManualSessionEntry.astro_object_id IS NOT NULL AND AstroObject.is_group = 1)
                )
            JOIN ManualSession ON ManualSessionEntry.manual_session_id = ManualSession.id
        """
        conditions = []
        params = []

        if backup_drive_id:
            conditions.append("ManualSessionEntry.backup_drive_id = ?")
            params.append(backup_drive_id)

        if dwarf_id:
            conditions.append("ManualSessionEntry.dwarf_id = ?")
            params.append(dwarf_id)

        if filter_object:
            conditions.append("LOWER(display_name) LIKE ?")
            params.append(f"%{filter_object.lower()}%")

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        order_case_sql = generate_order_case("display_name", DEFAULT_GROUP_NAMES)
        query += f"""
            ORDER BY
                {order_case_sql},
                display_name
        """

        cursor.execute(query, params)
        return cursor.fetchall()

    except Exception as e:
        print(f"[DB ERROR] Failed to fetch get_Objects_manual: {e}")
        return []


def get_countObjects_manual(conn: sqlite3.Connection, backup_drive_id=None, dwarf_id=None, filter_object=None):
    """
    Return the total number of ManualSessionEntry rows matching the given filters.
    Used to populate the 'Total matching sessions' label in ManualExplore.
    """
    try:
        cursor = conn.cursor()

        query = f"""
            SELECT COUNT(*)
            FROM ManualSessionEntry
            JOIN ManualSession ON ManualSessionEntry.manual_session_id = ManualSession.id
            JOIN AstroObject ON ManualSessionEntry.astro_object_id = AstroObject.id
            LEFT JOIN AstroObject AS AstroGroup ON ManualSessionEntry.astro_group_id = AstroGroup.id
        """
        conditions = []
        params = []

        if backup_drive_id:
            conditions.append("ManualSessionEntry.backup_drive_id = ?")
            params.append(backup_drive_id)

        if dwarf_id:
            conditions.append("ManualSessionEntry.dwarf_id = ?")
            params.append(dwarf_id)

        if filter_object:
            conditions.append(f"(LOWER({display_name_expr}) LIKE ? OR LOWER({group_display_expr}) LIKE ?)")
            params.append(f"%{filter_object.lower()}%")
            params.append(f"%{filter_object.lower()}%")

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        cursor.execute(query, params)
        return cursor.fetchone()[0]

    except Exception as e:
        print(f"[DB ERROR] Failed to fetch get_countObjects_manual: {e}")
        return 0


def get_ObjectSelect_manual(conn: sqlite3.Connection, object_id=None, dso_id=None,
                             backup_drive_id=None, dwarf_id=None,
                             is_group=False, filter_object=None, session_id=None):
    """
    Return all ManualSession rows for a given AstroObject (or group), with every
    piece of data the ManualExplore detail panel needs.

    Result columns (per row) — keep this index table in sync with ManualExploreApp:
        [0]  ManualSession.id
        [1]  ManualSession.session_name        <- base session name
        [2]  ManualSession.session_tag         <- optional tag / sub-folder ('' when unused)
        [3]  ManualSession.session_type        <- 'Stellar Studio' | 'Manual' | ...
        [4]  ManualSession.jpeg_path
        [5]  ManualSession.thumbnail_path
        [6]  ManualSession.description
        [7]  ManualSession.dec
        [8]  ManualSession.ra
        [9]  ManualSession.exp_time
        [10] ManualSession.ircut
        [11] ManualSession.maxTemp
        [12] ManualSession.minTemp
        [13] ManualSession.stacked_png_path
        [14] ManualSession.stacked_fits_path
        [15] ManualSessionEntry.session_date
        [16] ManualSessionEntry.session_dir    <- physical base folder on backup drive
        [17] ManualSessionEntry.favorite
        [18] ManualSessionEntry.astro_object_id
        [19] ManualSessionEntry.astro_group_id
        [20] display_name                      <- AstroObject display name
        [21] ManualSessionEntry.backup_drive_id
        [22] ManualSessionEntry.dwarf_id
        [23] ManualSessionEntry.backup_entry_id <- FK to BackupEntry (may be NULL)
        [24] ManualSessionEntry.id              <- own PK, used for delete / favorite toggle
        [25] Dwarf.name                         <- may be NULL if dwarf not set
        [26] BackupDrive.name                   <- may be NULL if drive not set
        [27] ManualSessionDrive.manualsession_dir
        [28] ManualSessionDrive.location
    """
    try:
        cursor = conn.cursor()

        query = f"""
            SELECT
                ManualSession.id,
                ManualSession.session_name,
                ManualSession.session_tag,
                ManualSession.session_type,
                ManualSession.jpeg_path,
                ManualSession.thumbnail_path,
                ManualSession.description,
                ManualSession.dec,
                ManualSession.ra,
                ManualSession.exp_time,
                ManualSession.ircut,
                ManualSession.maxTemp,
                ManualSession.minTemp,
                ManualSession.stacked_png_path,
                ManualSession.stacked_fits_path,
                ManualSessionEntry.session_date,
                ManualSessionEntry.session_dir,
                ManualSessionEntry.favorite,
                ManualSessionEntry.astro_object_id,
                ManualSessionEntry.astro_group_id,
                {display_name_expr} AS display_name,
                ManualSessionEntry.backup_drive_id,
                ManualSessionEntry.dwarf_id,
                ManualSessionEntry.backup_entry_id,
                ManualSessionEntry.id,
                Dwarf.name,
                BackupDrive.name,
                ManualSessionDrive.manualsession_dir,
                ManualSessionDrive.location
            FROM ManualSessionEntry
            JOIN ManualSession ON ManualSessionEntry.manual_session_id = ManualSession.id
            JOIN AstroObject   ON ManualSessionEntry.astro_object_id  = AstroObject.id
            LEFT JOIN AstroObject AS AstroGroup ON ManualSessionEntry.astro_group_id = AstroGroup.id
            LEFT JOIN Dwarf       ON ManualSessionEntry.dwarf_id       = Dwarf.id
            LEFT JOIN BackupDrive ON ManualSessionEntry.backup_drive_id = BackupDrive.id
            LEFT JOIN ManualSessionDrive ON ManualSessionEntry.manual_session_drive = ManualSessionDrive.id
        """

        where_clauses = []
        params = []

        # --- Object / group filter ---
        if object_id is not None:
            if not is_group:
                where_clauses.append("ManualSessionEntry.astro_object_id = ?")
            else:
                where_clauses.append("ManualSessionEntry.astro_group_id = ?")
            params.append(object_id)

        elif dso_id is not None:
            # Match all AstroObjects sharing the same DSO catalogue entry
            if not is_group:
                where_clauses.append("""
                    ManualSessionEntry.astro_object_id IN (
                        SELECT id FROM AstroObject WHERE dso_id = ?
                    )
                """)
            else:
                where_clauses.append("""
                    ManualSessionEntry.astro_group_id IN (
                        SELECT id FROM AstroObject WHERE dso_id = ?
                    )
                """)
            params.append(dso_id)

        # --- Optional drive / dwarf filters ---
        if backup_drive_id:
            where_clauses.append("ManualSessionEntry.backup_drive_id = ?")
            params.append(backup_drive_id)

        if dwarf_id:
            where_clauses.append("ManualSessionEntry.dwarf_id = ?")
            params.append(dwarf_id)

        # --- Text search across display_name and group name ---
        if filter_object:
            where_clauses.append(f"(LOWER(display_name) LIKE ? OR LOWER({group_display_expr}) LIKE ?)")
            params.append(f"%{filter_object.lower()}%")
            params.append(f"%{filter_object.lower()}%")

        # --- Direct session lookup (e.g. auto-selection from another page) ---
        if session_id:
            where_clauses.append("ManualSessionEntry.id = ?")
            params.append(session_id)

        if where_clauses:
            query += " WHERE " + " AND ".join(where_clauses)

        query += " ORDER BY ManualSessionEntry.session_date DESC"

        cursor.execute(query, params)
        return cursor.fetchall()

    except Exception as e:
        print(f"[DB ERROR] Failed to fetch get_ObjectSelect_manual: {e}")
        return []


def toggle_favorite_manual(conn: sqlite3.Connection, entry_id: int) -> int:
    """
    Toggle the favorite flag on a ManualSessionEntry row (identified by its own PK).
    Returns the new value (0 or 1), or 0 on error.
    """
    try:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE ManualSessionEntry SET favorite = NOT favorite WHERE id = ?",
            (entry_id,)
        )
        commit_db(conn)
        cursor.execute("SELECT favorite FROM ManualSessionEntry WHERE id = ?", (entry_id,))
        row = cursor.fetchone()
        return row[0] if row else 0

    except Exception as e:
        print(f"[DB ERROR] Failed to toggle_favorite_manual for entry_id={entry_id}: {e}")
        return 0


def get_ManualSession_by_entry_id(conn: sqlite3.Connection, entry_id: int):
    """
    Load a single ManualSession + ManualSessionEntry row by ManualSessionEntry.id.
    Used by AddManualSession when opened in edit mode (ManualEntryId URL parameter).

    Returns the same column layout as get_ObjectSelect_manual (29 columns), or [].
    """
    return get_ObjectSelect_manual(conn, session_id=entry_id)


def get_ManualSessionEntry_id(conn: sqlite3.Connection, manual_session_id, backup_drive_id, dwarf_id, backup_entry_id):
    """Id of the ManualSessionEntry of these keys (its unique constraint), or
    None. insert_ManualSessionEntry can't tell it when it updates a row."""
    try:
        row = conn.execute("""
            SELECT id FROM ManualSessionEntry
            WHERE manual_session_id = ? AND backup_drive_id IS ?
              AND dwarf_id IS ? AND backup_entry_id IS ?
            ORDER BY id DESC LIMIT 1""",
            (manual_session_id, backup_drive_id, dwarf_id, backup_entry_id)).fetchone()
        return row[0] if row else None
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch ManualSessionEntry id: {e}")
        return None


def get_ManualSession_by_backup_entry_id(conn: sqlite3.Connection, backup_drive_id: int, dwarf_id: int, dwarf_data_id: int):
    """
    Return ALL ManualSessionEntry rows linked to the BackupEntry identified by
    (backup_drive_id, dwarf_id, dwarf_data_id).

    A single backup session can have multiple linked manual imports (e.g. the same
    target imported at different times or with different session types), so this
    intentionally returns all of them — not just the first one.

    Each row uses the same 29-column layout as get_ObjectSelect_manual.
    Returns [] if nothing is linked or on error.
    """
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT mse.id
            FROM ManualSessionEntry mse
            JOIN BackupEntry be ON be.id = mse.backup_entry_id
            WHERE mse.backup_drive_id = ?
              AND mse.dwarf_id = ?
              AND be.dwarf_data_id = ?
            ORDER BY mse.session_date DESC
        """, (backup_drive_id, dwarf_id, dwarf_data_id))
        entry_ids = [row[0] for row in cursor.fetchall()]
        if not entry_ids:
            return []
        # Build the full rows for each ManualSessionEntry found
        rows = []
        for eid in entry_ids:
            result = get_ObjectSelect_manual(conn, session_id=eid)
            if result:
                rows.append(result[0])
        return rows
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch get_ManualSession_by_backup_entry_id: {e}")
        return []


#####################
# Favorite functions
#####################

def toggle_favorite(conn: sqlite3.Connection, entry_id, mode):
    try:
        cursor = conn.cursor()
        if mode=="backup":
            cursor.execute("UPDATE BackupEntry SET favorite = NOT favorite WHERE BackupEntry.dwarf_data_id = (SELECT id FROM DwarfData WHERE id = ?)", (entry_id,))
        else:
            cursor.execute("UPDATE DwarfEntry SET favorite = NOT favorite WHERE DwarfEntry.dwarf_data_id = (SELECT id FROM DwarfData WHERE id = ?)", (entry_id,))
        commit_db(conn)

        if mode=="backup":
            cursor.execute("SELECT favorite FROM BackupEntry WHERE BackupEntry.dwarf_data_id = (SELECT id FROM DwarfData WHERE id = ?)", (entry_id,))
        else:
            cursor.execute("SELECT favorite FROM DwarfEntry WHERE DwarfEntry.dwarf_data_id = (SELECT id FROM DwarfData WHERE id = ?)", (entry_id,))

        return cursor.fetchone()[0]

    except Exception as e:
        print(f"[DB ERROR] Failed to toggle_favorite: {e}")
        return 0

def get_backup_favorites(conn: sqlite3.Connection):
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT 
                BackupEntry.id,
                BackupEntry.session_date,
                AstroObject.name AS object_name,
                DwarfData.file_path,
                Dwarf.name AS dwarf_name,
                BackupDrive.name AS backup_drive_name,
                BackupDrive.location,
                AstroObject.description AS description,
                DwarfData.exp_time,
                DwarfData.gain,
                DwarfData.ircut,
                DwarfData.shotsStacked,
                DwarfData.id,
                DwarfData.stacked_fits_path
                FROM BackupEntry
            LEFT JOIN AstroObject ON BackupEntry.astro_object_id = AstroObject.id
            LEFT JOIN DwarfData ON BackupEntry.dwarf_data_id = DwarfData.id
            LEFT JOIN Dwarf ON BackupEntry.dwarf_id = Dwarf.id
            LEFT JOIN BackupDrive ON BackupEntry.backup_drive_id = BackupDrive.id
            WHERE BackupEntry.favorite = TRUE
            ORDER BY BackupEntry.id DESC
        """)
        rows = cursor.fetchall()

        return rows
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch backup favorites: {e}")
        return []

def get_dwarf_favorites(conn: sqlite3.Connection):
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT 
                DwarfEntry.id,
                DwarfEntry.session_date,
                AstroObject.name AS object_name,
                DwarfData.file_path,
                Dwarf.name AS dwarf_name,
                BackupDrive.name AS backup_drive_name,
                BackupDrive.location,
                AstroObject.description AS description
            FROM DwarfEntry
            LEFT JOIN AstroObject ON DwarfEntry.astro_object_id = AstroObject.id
            LEFT JOIN DwarfData ON DwarfEntry.dwarf_data_id = DwarfData.id
            LEFT JOIN Dwarf ON DwarfEntry.dwarf_id = Dwarf.id
            LEFT JOIN BackupDrive ON DwarfEntry.backup_drive_id = BackupDrive.id
            WHERE DwarfEntry.favorite = TRUE
            ORDER BY DwarfEntry.id DESC
        """)
        rows = cursor.fetchall()

        return rows
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch dwarf favorites: {e}")
        return []

def get_manual_favorites(conn: sqlite3.Connection):
    """
    Return favorite ManualSessionEntry rows.
    Columns:
        [0] ManualSessionEntry.id
        [1] ManualSessionEntry.session_date
        [2] ManualSession.session_name      (object name)
        [3] ManualSession.jpeg_path
        [4] Dwarf.name
        [5] BackupDrive.name
        [6] BackupDrive.location
        [7] ManualSession.description
        [8] ManualSessionEntry.session_dir
        [9] ManualSession.session_type
        [10] ManualSession.session_tag
        [11] ManualSessionDrive.manualsession_dir
        [12] ManualSessionDrive.location
    """
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT
                mse.id,
                mse.session_date,
                ms.session_name,
                COALESCE(ms.jpeg_path, ms.stacked_png_path) AS jpeg_path,
                d.name   AS dwarf_name,
                bd.name  AS backup_drive_name,
                bd.location,
                ms.description,
                mse.session_dir,
                ms.session_type,
                ms.session_tag,
                ManualSessionDrive.manualsession_dir as manual_session_dir,
                ManualSessionDrive.location as manual_location
            FROM ManualSessionEntry mse
            JOIN ManualSession ms  ON mse.manual_session_id = ms.id
            LEFT JOIN BackupDrive bd ON mse.backup_drive_id = bd.id
            LEFT JOIN Dwarf d        ON mse.dwarf_id        = d.id
            LEFT JOIN ManualSessionDrive ON mse.manual_session_drive = ManualSessionDrive.id
            WHERE mse.favorite = 1
            ORDER BY mse.session_date DESC
        """)
        return cursor.fetchall()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch manual favorites: {e}")
        return []


#########################
# Related data functions
#########################

def has_related_dwarf_entries(conn: sqlite3.Connection, dwarf_id: int) -> bool:
    try:
        cursor = conn.cursor()

        cursor.execute(
            "SELECT 1 FROM DwarfEntry WHERE dwarf_id = ? LIMIT 1",
            (dwarf_id,)
        )
        if cursor.fetchone():
            return True

        cursor.execute(
            "SELECT 1 FROM BackupDrive WHERE dwarf_id = ? LIMIT 1",
            (dwarf_id,)
        )
        return cursor.fetchone() is not None

    except Exception as e:
        print(f"[DB ERROR] Failed to check related entries for dwarf_id {dwarf_id}: {e}")
        return True  # For Security

def has_related_backup_entries(conn: sqlite3.Connection, backup_drive_id: int):
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT 1 FROM BackupEntry WHERE backup_drive_id = ? LIMIT 1",
            (backup_drive_id,)
        )
        return cursor.fetchone() is not None

    except Exception as e:
        print(f"[DB ERROR] Failed to verify has related backup entries: {e}")
        return True  # For Security

def has_related_manual_entries(conn: sqlite3.Connection, backup_drive_id: int):
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT 1 FROM ManualSessionEntry WHERE backup_drive_id = ? LIMIT 1",
            (backup_drive_id,)
        )
        return cursor.fetchone() is not None

    except Exception as e:
        print(f"[DB ERROR] Failed to verify has related manual entries: {e}")
        return True  # For Security

def has_related_manual_sessions(conn: sqlite3.Connection, backup_drive_id: int,  dwarf_id: int, dwarf_data_id: int) -> bool:
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT 1
                FROM ManualSessionEntry mse
                JOIN BackupEntry be ON be.id = mse.backup_entry_id
                WHERE mse.backup_drive_id = ?
                  AND mse.dwarf_id = ?
                  AND be.dwarf_data_id = ?
                LIMIT 1
            """, (backup_drive_id, dwarf_id, dwarf_data_id)
        )
        return cursor.fetchone() is not None

    except Exception as e:
        print(f"[DB ERROR] Failed to verify has related manual sessions: {e}")
        return False


#########################
# Related data functions
#########################

def delete_manual_session_entry(conn: sqlite3.Connection, entry_id: int) -> bool:
    """
    Delete a single ManualSessionEntry row and, if the parent ManualSession has no
    remaining entries, delete the ManualSession record as well.

    Args:
        conn:     active DB connection
        entry_id: ManualSessionEntry.id (the PK of the entry row, NOT ManualSession.id)

    Returns True on success, False on error.
    """
    try:
        cursor = conn.cursor()

        # Retrieve the parent manual_session_id before deleting the entry
        cursor.execute(
            "SELECT manual_session_id FROM ManualSessionEntry WHERE id = ?",
            (entry_id,)
        )
        row = cursor.fetchone()
        if not row:
            print(f"[WARN] ManualSessionEntry id={entry_id} not found.")
            return False

        manual_session_id = row[0]

        # Delete the entry row
        cursor.execute("DELETE FROM ManualSessionEntry WHERE id = ?", (entry_id,))

        # If the parent ManualSession has no more entries, delete it too
        cursor.execute(
            "SELECT COUNT(*) FROM ManualSessionEntry WHERE manual_session_id = ?",
            (manual_session_id,)
        )
        remaining = cursor.fetchone()[0]
        if remaining == 0:
            cursor.execute("DELETE FROM ManualSession WHERE id = ?", (manual_session_id,))
            print(f"[INFO] ManualSession id={manual_session_id} deleted (no more entries).")

        commit_db(conn)
        return True

    except Exception as e:
        print(f"[DB ERROR] Failed to delete_manual_session_entry id={entry_id}: {e}")
        conn.rollback()
        return False


def delete_manual_entries(conn: sqlite3.Connection, backup_drive_id=None):
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        cursor = conn.cursor()

        # Step 1: Collect all ManualSession IDs referenced by entries on this drive
        cursor.execute("""
            SELECT manual_session_id FROM ManualSessionEntry WHERE backup_drive_id = ?
        """, (backup_drive_id,))
        manual_session_ids = [row[0] for row in cursor.fetchall() if row[0] is not None]

        # Step 2: Delete the ManualSessionEntry rows for this backup drive
        cursor.execute(
            "DELETE FROM ManualSessionEntry WHERE backup_drive_id = ?",
            (backup_drive_id,)
        )

        # Step 3: For each parent ManualSession, delete it only if no other
        #         ManualSessionEntry still references it (from another backup drive)
        for manual_session_id in manual_session_ids:
            cursor.execute("""
                SELECT COUNT(*) FROM ManualSessionEntry WHERE manual_session_id = ?
            """, (manual_session_id,))
            count = cursor.fetchone()[0]

            if count == 0:
                cursor.execute(
                    "DELETE FROM ManualSession WHERE id = ?",
                    (manual_session_id,)
                )

        commit_db(conn)
        print(
            f"Deleted {len(manual_session_ids)} ManualSessionEntry rows and "
            f"orphaned ManualSession records for backup_drive_id={backup_drive_id}."
        )
        return True

    except Exception as e:
        print(f"[DB ERROR] Failed to delete manual entries for backup_drive_id={backup_drive_id}: {e}")
        return False
        
def delete_backup_entries_and_dwarf_data(conn: sqlite3.Connection, backup_drive_id=None):
    try:
        conn.execute("PRAGMA foreign_keys = ON")  # Enforce FK rules
        cursor = conn.cursor()

        # Step 1: Get all related DwarfData IDs
        cursor.execute("""
            SELECT dwarf_data_id FROM BackupEntry WHERE backup_drive_id = ?
        """, (backup_drive_id,))
        dwarf_data_ids = [row[0] for row in cursor.fetchall() if row[0] is not None]

        # Step 2: Delete related BackupEntry rows
        cursor.execute("DELETE FROM BackupEntry WHERE backup_drive_id = ?", (backup_drive_id,))

        # Step 3: Delete associated DwarfData rows
        for dwarf_data_id in dwarf_data_ids:
            # Optional check: ensure it's not used elsewhere before deleting
            cursor.execute("""
                SELECT COUNT(*) FROM BackupEntry WHERE dwarf_data_id = ?
            """, (dwarf_data_id,))
            count = cursor.fetchone()[0]

            if count == 0:
                cursor.execute("DELETE FROM DwarfData WHERE id = ?", (dwarf_data_id,))
                cursor.execute("UPDATE BackupDrive SET last_backup_scan_date=NULL WHERE id=?", (backup_drive_id,))

        commit_db(conn)
        print(f"Deleted {len(dwarf_data_ids)} DwarfData entries (if not reused) and all related BackupEntry rows.")

    except Exception as e:
        print(f"[DB ERROR] Failed to delete backup entries and dwarf data for {backup_drive_id}: {e}")
        return False

def delete_dwarf_entries_and_dwarf_data(conn: sqlite3.Connection, dwarf_id=None):
    try:
        conn.execute("PRAGMA foreign_keys = ON")  # Enforce FK rules
        cursor = conn.cursor()

        # Step 1: Get all related DwarfData IDs
        cursor.execute("""
            SELECT dwarf_data_id FROM DwarfEntry WHERE dwarf_id = ?
        """, (dwarf_id,))
        dwarf_data_ids = [row[0] for row in cursor.fetchall() if row[0] is not None]

        # Step 2: Delete related BackupEntry rows
        cursor.execute("DELETE FROM DwarfEntry WHERE dwarf_id = ?", (dwarf_id,))

        # Step 3: Delete associated DwarfData rows
        for dwarf_data_id in dwarf_data_ids:
            # Optional check: ensure it's not used elsewhere before deleting
            cursor.execute("""
                SELECT COUNT(*) FROM DwarfEntry WHERE dwarf_data_id = ?
            """, (dwarf_data_id,))
            count = cursor.fetchone()[0]

            if count == 0:
                cursor.execute("DELETE FROM DwarfData WHERE id = ?", (dwarf_data_id,))
                cursor.execute("UPDATE Dwarf SET last_scan_date=NULL WHERE id=?", (dwarf_id,))

        commit_db(conn)
        print(f"Deleted {len(dwarf_data_ids)} DwarfData entries (if not reused) and all related DwarfEntry rows.")

    except Exception as e:
        print(f"[DB ERROR] Failed to delete dwarf entries and dwarf data for {dwarf_id}: {e}")
        return False

def _dwarf_data_uses(cursor, dwarf_data_id) -> int:
    """How many entries still use a DwarfData row: a backup's and the Dwarf's
    (its local copy) - a session on both. Counting one table only, deleting
    it failed on the other's foreign key, and with it the whole cleanup."""
    return sum(cursor.execute(f"SELECT COUNT(*) FROM {table} WHERE dwarf_data_id = ?",
                              (dwarf_data_id,)).fetchone()[0] for table in ("BackupEntry", "DwarfEntry"))


def delete_notpresent_backup_entries_and_dwarf_data(conn: sqlite3.Connection, backup_drive_id: int, valid_ids: list[int], all_gone: bool = False):
    """The BackupEntry rows of this backup_drive_id whose DwarfData isn't in valid_ids
    deleted, their DwarfData too when no longer used. Returns how many.
    Without valid_ids nothing is deleted - a scan that found nothing may
    have read nothing - unless all_gone: the folder was read and holds
    no session any more (user-reported Oct 2026: the only session of a
    drive deleted, it stayed in the database, the analysis saying False)."""
    try:
        conn.execute("PRAGMA foreign_keys = ON")  # Enforce FK rules
        cursor = conn.cursor()

        if valid_ids or all_gone:
            placeholders = ",".join("?" for _ in valid_ids)
            not_in = f"AND dwarf_data_id NOT IN ({placeholders})" if valid_ids else ""

            # Step 1: Get orphaned dwarf_data_id values for this backup_drive_id (not in valid_ids)
            cursor.execute(f"""
                SELECT dwarf_data_id FROM BackupEntry
                WHERE backup_drive_id = ? AND dwarf_data_id IS NOT NULL {not_in}
            """, (backup_drive_id, *valid_ids))
            dwarf_data_ids = [row[0] for row in cursor.fetchall()]

            # Step 2: Delete obsolete BackupEntry rows for this backup_drive_id
            cursor.execute(f"""
                DELETE FROM BackupEntry
                WHERE backup_drive_id = ? AND dwarf_data_id IS NOT NULL {not_in}
            """, (backup_drive_id, *valid_ids))

            # Step 3: Delete orphaned DwarfData rows (only if not referenced anymore)
            for dwarf_data_id in dwarf_data_ids:
                count = _dwarf_data_uses(cursor, dwarf_data_id)
                print(f" COUNT(*) FROM BackupEntry {count}")
                if count == 0:
                    cursor.execute("DELETE FROM DwarfData WHERE id = ?", (dwarf_data_id,))

            commit_db(conn)
            print(f"Deleted {len(dwarf_data_ids)} unused DwarfData entries and obsolete BackupEntry rows.")
            return len(dwarf_data_ids)

        else:
            print(f"no Deletion made, because valid_ids has not be set for {backup_drive_id}!")
            return 0

    except Exception as e:
        print(f"[DB ERROR] Failed to delete entries for backup_drive_id={backup_drive_id}: {e}")
        return 0

def delete_backup_entry_and_dwarf_data(conn: sqlite3.Connection, backup_drive_id: int,  dwarf_id: int, dwarf_data_id: int) -> bool:
    try:
        cursor = conn.cursor()

        if dwarf_data_id:
            # Delete the backup entry directly
            cursor.execute("""
                DELETE FROM BackupEntry
                WHERE backup_drive_id = ?
                  AND dwarf_id = ?
                  AND dwarf_data_id = ?
            """, (backup_drive_id, dwarf_id, dwarf_data_id))

            if cursor.rowcount > 0:
                # Check if dwarf_data_id is still referenced
                cursor.execute("SELECT COUNT(*) FROM BackupEntry WHERE dwarf_data_id = ?", (dwarf_data_id,))
                count = cursor.fetchone()[0]
                print(f"[DEBUG] Remaining references to dwarf_data_id={dwarf_data_id}: {count}")

                if count == 0:
                    cursor.execute("DELETE FROM DwarfData WHERE id = ?", (dwarf_data_id,))

                conn.commit()
                return True

        return False

    except Exception as e:
        conn.rollback()
        print(f"[DB ERROR] Failed to delete entries for backup_drive_id={backup_drive_id}: {e}")
        return False

def delete_notpresent_dwarf_entries_and_dwarf_data(conn: sqlite3.Connection, dwarf_id: int, valid_ids: list[int], all_gone: bool = False):
    """The DwarfEntry rows of this dwarf_id whose DwarfData isn't in valid_ids
    deleted, their DwarfData too when no longer used. Returns how many.
    Without valid_ids nothing is deleted - a scan that found nothing may
    have read nothing - unless all_gone: the folder was read and holds
    no session any more (user-reported Oct 2026: the only session of a
    drive deleted, it stayed in the database, the analysis saying False)."""
    try:
        conn.execute("PRAGMA foreign_keys = ON")  # Enforce FK rules
        cursor = conn.cursor()

        if valid_ids or all_gone:
            placeholders = ",".join("?" for _ in valid_ids)
            not_in = f"AND dwarf_data_id NOT IN ({placeholders})" if valid_ids else ""

            # Step 1: Get orphaned dwarf_data_id values for this dwarf_id (not in valid_ids)
            cursor.execute(f"""
                SELECT dwarf_data_id FROM DwarfEntry
                WHERE dwarf_id = ? AND dwarf_data_id IS NOT NULL {not_in}
            """, (dwarf_id, *valid_ids))
            dwarf_data_ids = [row[0] for row in cursor.fetchall()]

            # Step 2: Delete obsolete DwarfEntry rows for this dwarf_id
            cursor.execute(f"""
                DELETE FROM DwarfEntry
                WHERE dwarf_id = ? AND dwarf_data_id IS NOT NULL {not_in}
            """, (dwarf_id, *valid_ids))

            # Step 3: Delete orphaned DwarfData rows (only if not referenced anymore)
            for dwarf_data_id in dwarf_data_ids:
                count = _dwarf_data_uses(cursor, dwarf_data_id)

                if count == 0:
                    cursor.execute("DELETE FROM DwarfData WHERE id = ?", (dwarf_data_id,))

            commit_db(conn)
            print(f"Deleted {len(dwarf_data_ids)} unused DwarfData entries and obsolete DwarfEntry rows.")
            return len(dwarf_data_ids)

        else:
            print(f"no Deletion made, because valid_ids has not be set for {dwarf_id}!")
            return 0

    except Exception as e:
        print(f"[DB ERROR] Failed to delete entries for dwarf_id={dwarf_id}: {e}")
        return 0

#########################
# Session data functions
#########################

def get_sessions_backup(conn: sqlite3.Connection, backup_drive_id=None, dwarf_id=None, session_dir=None, session_id=None):
    try:
        cursor = conn.cursor()

        query = """
            SELECT DISTINCT 
                BackupEntry.id, 
                BackupEntry.session_dir, 
                BackupEntry.session_date, 
                BackupEntry.astro_object_id, 
                BackupEntry.astro_group_id,
                DwarfData.stacked_fits_path,
                DwarfData.file_path
            FROM BackupEntry
            JOIN BackupDrive ON BackupEntry.backup_drive_id = BackupDrive.id
            JOIN DwarfData ON BackupEntry.dwarf_data_id = DwarfData.id
        """
        conditions = []
        params = []

        if backup_drive_id:
            conditions.append("BackupEntry.backup_drive_id = ?")
            params.append(backup_drive_id)

        if dwarf_id:  # not "(All Dwarfs)"
            conditions.append("BackupEntry.dwarf_id = ?")
            params.append(dwarf_id)

        if session_dir:
            conditions.append("BackupEntry.session_dir = ?")
            params.append(session_dir)

        if session_id:
            conditions.append("BackupEntry.id = ?")
            params.append(session_id)

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        query += f"""
            ORDER BY BackupEntry.session_date DESC
        """

        cursor.execute(query, params)

        return cursor.fetchall()

    except Exception as e:
        print(f"[DB ERROR] Failed to fetch get_sessions_backup: {e}")
        return []

def get_session_backup_details(conn: sqlite3.Connection, backupEntryId = None):
    try:
        cursor = conn.cursor()

        query = """
            SELECT 
                DwarfData.id,
                DwarfData.file_path,
                DwarfData.exp_time,
                DwarfData.gain,
                DwarfData.ircut,
                DwarfData.shotsStacked,
                BackupDrive.location,
                BackupEntry.session_date,
                BackupEntry.session_dir,
                Dwarf.name,
                DwarfData.minTemp,
                DwarfData.maxTemp,
                BackupEntry.favorite,
                DwarfData.target,
                DwarfData.dec,
                DwarfData.ra,
                BackupEntry.astro_object_id,
                BackupEntry.astro_group_id,
                CASE 
                    WHEN AstroObject.description IS NOT NULL AND TRIM(AstroObject.description) != '' 
                    THEN AstroObject.description || ' [' || AstroObject.name || ']' 
                    ELSE AstroObject.name 
                END AS object_display_name,
                BackupEntry.backup_drive_id,
                BackupEntry.dwarf_id,
                BackupEntry.id          AS backup_entry_id,
                SessionQuality.quality_score
            FROM BackupEntry
            JOIN DwarfData ON BackupEntry.dwarf_data_id = DwarfData.id
            JOIN BackupDrive ON BackupEntry.backup_drive_id = BackupDrive.id
            JOIN Dwarf ON BackupDrive.dwarf_id = Dwarf.id
            JOIN AstroObject ON BackupEntry.astro_object_id = AstroObject.id
            LEFT JOIN SessionQuality ON BackupEntry.id = SessionQuality.backup_entry_id
        """

        where_clauses = []
        params = []

        if backupEntryId is not None:
            where_clauses.append("BackupEntry.id = ?")
            params.append(backupEntryId)

        if where_clauses:
            query += " WHERE " + " AND ".join(where_clauses)

        cursor.execute(query, params)

        return cursor.fetchall()

    except Exception as e:
        print(f"[DB ERROR] Failed to fetch get_session_backup_details: {e}")
        return []

def get_sessions_dwarf(conn: sqlite3.Connection, dwarf_id=None, session_dir=None, session_id=None):
    try:
        cursor = conn.cursor()

        query = """
            SELECT DISTINCT 
                DwarfEntry.id, 
                DwarfEntry.session_dir, 
                DwarfEntry.session_date, 
                DwarfEntry.astro_object_id, 
                DwarfEntry.astro_group_id,
                DwarfData.stacked_fits_path
            FROM DwarfEntry
            JOIN Dwarf ON DwarfEntry.dwarf_id = Dwarf.id
            JOIN DwarfData ON DwarfEntry.dwarf_data_id = DwarfData.id
        """
        conditions = []
        params = []

        if dwarf_id:
            conditions.append("DwarfEntry.dwarf_id = ?")
            params.append(dwarf_id)

        if session_dir:
            conditions.append("DwarfEntry.session_dir = ?")
            params.append(session_dir)

        if session_id:
            conditions.append("DwarfEntry.id = ?")
            params.append(session_id)

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        query += " ORDER BY DwarfEntry.session_date DESC"

        cursor.execute(query, params)
        return cursor.fetchall()

    except Exception as e:
        print(f"[DB ERROR] Failed to fetch get_sessions_dwarf: {e}")
        return []

def get_session_dwarf_details(conn: sqlite3.Connection, dwarfEntryId = None):
    try:
        cursor = conn.cursor()

        query = """
            SELECT 
                DwarfData.id,
                DwarfData.file_path,
                DwarfData.exp_time,
                DwarfData.gain,
                DwarfData.ircut,
                DwarfData.shotsStacked,
                Dwarf.usb_astronomy_dir,
                DwarfEntry.session_date,
                DwarfEntry.session_dir,
                Dwarf.name,
                DwarfData.minTemp,
                DwarfData.maxTemp,
                DwarfEntry.favorite,
                DwarfData.target,
                DwarfData.dec,
                DwarfData.ra,
                DwarfEntry.astro_object_id,
                DwarfEntry.astro_group_id,
                CASE 
                    WHEN AstroObject.description IS NOT NULL AND TRIM(AstroObject.description) != '' 
                    THEN AstroObject.description || ' [' || AstroObject.name || ']' 
                    ELSE AstroObject.name 
                END AS object_display_name,
                DwarfEntry.dwarf_id
            FROM DwarfEntry
            JOIN DwarfData ON DwarfEntry.dwarf_data_id = DwarfData.id
            JOIN Dwarf ON DwarfEntry.dwarf_id = Dwarf.id
            JOIN AstroObject ON DwarfEntry.astro_object_id = AstroObject.id
        """

        where_clauses = []
        params = []

        if dwarfEntryId is not None:
            where_clauses.append("DwarfEntry.id = ?")
            params.append(dwarfEntryId)

        if where_clauses:
            query += " WHERE " + " AND ".join(where_clauses)

        cursor.execute(query, params)

        return cursor.fetchall()

    except Exception as e:
        print(f"[DB ERROR] Failed to fetch get_session_dwarf_details: {e}")
        return []

def is_session_backed_up(conn: sqlite3.Connection, session_dir=None):
    try:
        if session_dir:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT 1 FROM BackupEntry WHERE session_dir = ? LIMIT 1",
               (session_dir,)
            )
            return cursor.fetchone() is not None
        return None

    except Exception as e:
        print(f"[DB ERROR] Failed to verify is session backed up for {session_dir}: {e}")
        return None

def get_session_present_in_Dwarf(conn: sqlite3.Connection, session_dir=None):
    try:
        if session_dir:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT Dwarf.id, Dwarf.name, Dwarf.usb_astronomy_dir, DwarfData.file_path, DwarfEntry.id
                FROM DwarfEntry
                JOIN Dwarf ON DwarfEntry.dwarf_id = Dwarf.id
                JOIN DwarfData ON DwarfEntry.dwarf_data_id = DwarfData.id
                WHERE DwarfEntry.session_dir = ?
                LIMIT 1
            """, (session_dir,))
            result = cursor.fetchone()
            return result

        return []

    except Exception as e:
        print(f"[DB ERROR] Failed to get session present in Dwarf for {session_dir}: {e}")
        return []

def get_session_present_in_backupDrive(conn: sqlite3.Connection, session_dir=None):
    try:
        if session_dir:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT BackupDrive.id, BackupDrive.name, BackupDrive.location, BackupDrive.astronomy_dir, DwarfData.file_path,
                       BackupEntry.id, BackupEntry.dwarf_id
                FROM BackupEntry
                JOIN BackupDrive ON BackupEntry.backup_drive_id = BackupDrive.id
                JOIN DwarfData ON BackupEntry.dwarf_data_id = DwarfData.id
                WHERE BackupEntry.session_dir = ?
                LIMIT 1
            """, (session_dir,))
            result = cursor.fetchone()
            return result

        return []

    except Exception as e:
        print(f"[DB ERROR] Failed to get session present in backupDrive for {session_dir}: {e}")
        return []

def get_backup_entries_for_session(conn: sqlite3.Connection, dwarf_id, session):
    """Backup drives already holding this session (a BackupEntry with this
    session_dir for this Dwarf: the folder's name alone, or a path ending
    with it). Rows: (drive_id, drive_name, location, astronomy_dir,
    session_dir, file_path, backup_entry_id)."""
    try:
        return conn.execute(
            """
            SELECT DISTINCT bd.id, bd.name, bd.location, bd.astronomy_dir, be.session_dir, dd.file_path, be.id
            FROM BackupEntry be JOIN BackupDrive bd ON bd.id = be.backup_drive_id
            LEFT JOIN DwarfData dd ON dd.id = be.dwarf_data_id
            WHERE be.dwarf_id = ? AND (be.session_dir = ? OR be.session_dir LIKE ? OR be.session_dir LIKE ?)
            """,
            (dwarf_id, session, f"%/{session}", f"%\\{session}"),
        ).fetchall()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch backup entries for session {session}: {e}")
        return []

def get_simple_sessions_for_recommendation(conn: sqlite3.Connection):
    """Non-mosaic backed up sessions with their exposure data and the linked
    DSO designation (None when not linked) - "What to shoot tonight".
    Rows: (designation, object name, description, ra (hours), dec, backup_entry_id,
    exp_time, shotsStacked, ircut, session_date)."""
    try:
        return conn.execute("""
            SELECT
                DC.designation,
                AO.name,
                AO.description,
                DD.ra,
                DD.dec,
                BE.id,
                DD.exp_time,
                DD.shotsStacked,
                DD.ircut,
                BE.session_date
            FROM BackupEntry BE
            JOIN DwarfData   DD ON BE.dwarf_data_id = DD.id
            JOIN AstroObject AO ON BE.astro_object_id = AO.id
            LEFT JOIN DsoCatalog DC ON AO.dso_id = DC.id
            WHERE DD.exp_time IS NOT NULL AND DD.shotsStacked IS NOT NULL
              AND BE.session_dir NOT LIKE '%MOSAIC%'
        """).fetchall()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch get_simple_sessions_for_recommendation: {e}")
        return []

def get_mosaic_sessions_for_recommendation(conn: sqlite3.Connection):
    """Mosaic backed up sessions with their exposure data, the linked DSO
    designation and the panel number resolved by SessionWCS (None when
    not resolved) - "What to shoot tonight".
    Rows: (designation, object name, description, ra (hours), dec, backup_entry_id,
    exp_time, shotsStacked, panel_num)."""
    try:
        return conn.execute("""
            SELECT
                DC.designation,
                AO.name,
                AO.description,
                DD.ra,
                DD.dec,
                BE.id,
                DD.exp_time,
                DD.shotsStacked,
                SW.panel_num
            FROM BackupEntry BE
            JOIN DwarfData   DD ON BE.dwarf_data_id = DD.id
            JOIN AstroObject AO ON BE.astro_object_id = AO.id
            LEFT JOIN DsoCatalog DC ON AO.dso_id = DC.id
            LEFT JOIN SessionWCS SW
                   ON SW.entry_type = 'backup' AND SW.entry_id = BE.id AND SW.panel_num > 0
            WHERE BE.session_dir LIKE '%MOSAIC%'
        """).fetchall()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch get_mosaic_sessions_for_recommendation: {e}")
        return []

def get_wcs_sessions(conn: sqlite3.Connection):
    """Every plate-solved session (SessionWCS) of the Sky Map, backup copies
    and manual sessions, ordered by entry then panel. Rows: (entry_type,
    entry_id, panel_num, ra_center, dec_center, plate_scale, orientation,
    solver, solved_at, object_name, session_dir, quality_score, image_path,
    location, crval1, crval2, cd1_1, cd1_2, cd2_1, cd2_2, crpix1, crpix2,
    dwarf_name)."""
    try:
        return conn.execute("""
            SELECT
                sw.entry_type,
                sw.entry_id,
                sw.panel_num,
                sw.ra_center,
                sw.dec_center,
                sw.plate_scale,
                sw.orientation,
                sw.solver,
                sw.solved_at,
                COALESCE(ao_b.name, ao_m.name, 'Unknown')           AS obj_name,
                COALESCE(be.session_dir, me.session_dir, '')          AS session_dir,
                COALESCE(sq.quality_score, 0)                         AS quality_score,
                CASE
                  WHEN sw.entry_type = 'backup'
                  THEN bd.location || '/' || dd.file_path
                  ELSE ms.jpeg_path
                END                                                    AS image_path,
                CASE
                  WHEN sw.entry_type = 'backup'
                  THEN bd.location
                  ELSE ms.jpeg_path
                END                                                    AS location,
                sw.crval1, sw.crval2,
                sw.cd1_1, sw.cd1_2, sw.cd2_1, sw.cd2_2,
                sw.crpix1, sw.crpix2,
                COALESCE(dw.name, 'Unknown')                       AS dwarf_name
            FROM SessionWCS sw
            LEFT JOIN BackupEntry        be   ON sw.entry_type = 'backup' AND sw.entry_id = be.id
            LEFT JOIN DwarfData          dd   ON be.dwarf_data_id = dd.id
            LEFT JOIN BackupDrive        bd   ON be.backup_drive_id = bd.id
            LEFT JOIN AstroObject        ao_b ON be.astro_object_id = ao_b.id
            LEFT JOIN SessionQuality     sq   ON be.id = sq.backup_entry_id
            LEFT JOIN Dwarf              dw   ON be.dwarf_id = dw.id
            LEFT JOIN ManualSessionEntry me   ON sw.entry_type = 'manual' AND sw.entry_id = me.id
            LEFT JOIN ManualSession      ms   ON me.manual_session_id = ms.id
            LEFT JOIN AstroObject        ao_m ON me.astro_object_id = ao_m.id
            ORDER BY sw.entry_id, sw.panel_num
        """).fetchall()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch get_wcs_sessions: {e}")
        return []

def get_wcs_stats_per_dwarf(conn: sqlite3.Connection, min_quality=60):
    """Sky Map, per Dwarf: sessions total, plate-solved, still to solve
    (quality >= min_quality, solar system objects left out) and without a
    quality score. Rows: (dwarf_name, total, solved, pending, no_score)."""
    try:
        return conn.execute("""
            SELECT
                COALESCE(dw.name, 'Unknown')                              AS dwarf_name,
                COUNT(DISTINCT be.id)                                      AS total,
                COUNT(DISTINCT sw.entry_id)                                AS solved,
                COUNT(DISTINCT CASE WHEN sq.quality_score >= ? AND sw.entry_id IS NULL
                                     AND LOWER(COALESCE(ao.name, '')) NOT IN
                                         ('sun','moon','lune','soleil','jupiter','saturn',
                                          'saturne','mars','venus','mercury','mercure',
                                          'uranus','neptune')
                                    THEN be.id END)                        AS pending,
                COUNT(DISTINCT CASE WHEN sq.backup_entry_id IS NULL
                                    THEN be.id END)                        AS no_score
            FROM BackupEntry be
            LEFT JOIN Dwarf          dw  ON be.dwarf_id        = dw.id
            LEFT JOIN SessionQuality sq  ON sq.backup_entry_id = be.id
            LEFT JOIN AstroObject    ao  ON be.astro_object_id = ao.id
            LEFT JOIN SessionWCS     sw  ON sw.entry_type = 'backup'
                                        AND sw.entry_id   = be.id
                                        AND sw.panel_num  = 0
            GROUP BY dw.name
            ORDER BY dw.name
        """, (min_quality,)).fetchall()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch get_wcs_stats_per_dwarf: {e}")
        return []

def count_solved_panels(conn: sqlite3.Connection, entry_type, entry_id) -> int:
    """Number of a mosaic's panels (panel_num > 0) plate-solved so far."""
    try:
        return conn.execute("""
            SELECT COUNT(*) FROM SessionWCS
            WHERE entry_type=? AND entry_id=? AND panel_num > 0
              AND ra_center IS NOT NULL
        """, (entry_type, entry_id)).fetchone()[0]
    except Exception as e:
        print(f"[DB ERROR] Failed to count solved panels for {entry_type} {entry_id}: {e}")
        return 0

def get_drive_sessions_for_mosaic(conn: sqlite3.Connection, backup_drive_id):
    """The sessions of a backup drive (the Milky Way mosaic tab looks among
    them for the tiles). Rows: (backup_entry_id, session_date, session_dir,
    target, stacked_fits_path, file_path, drive_location)."""
    try:
        return conn.execute("""
            SELECT be.id, be.session_date, be.session_dir, dd.target, dd.stacked_fits_path, dd.file_path, bd.location
            FROM BackupEntry be
            JOIN DwarfData dd ON be.dwarf_data_id = dd.id
            JOIN BackupDrive bd ON be.backup_drive_id = bd.id
            WHERE be.backup_drive_id = ?""", (backup_drive_id,)).fetchall()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch get_drive_sessions_for_mosaic: {e}")
        return []

def get_dwarf_name(conn: sqlite3.Connection, dwarf_id):
    """Name of a Dwarf, None if unknown."""
    try:
        row = conn.execute("SELECT name FROM Dwarf WHERE id = ?", (dwarf_id,)).fetchone()
        return row[0] if row else None
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch dwarf name for {dwarf_id}: {e}")
        return None

def count_dwarf_entries_by_session(conn: sqlite3.Connection, session_names):
    """{dwarf_id: number of distinct session folders among session_names
    archived under that Dwarf (DwarfEntry)}; None on a database error."""
    counts = {}
    try:
        for i in range(0, len(session_names), 500):          # SQLite's parameter limit
            chunk = session_names[i:i + 500]
            rows = conn.execute(
                f"SELECT dwarf_id, COUNT(DISTINCT session_dir) FROM DwarfEntry "
                f"WHERE session_dir IN ({','.join('?' * len(chunk))}) GROUP BY dwarf_id", chunk).fetchall()
            for owner, count in rows:
                counts[owner] = counts.get(owner, 0) + count
        return counts
    except Exception as e:
        print(f"[DB ERROR] Failed to count dwarf entries by session: {e}")
        return None

def get_solved_center_row(conn: sqlite3.Connection, entry_type, entry_id):
    """Plate-solved centre of a session (panel 0): (ra_center, dec_center,
    solver, solved_at), the latest one, None when not solved."""
    try:
        return conn.execute("""
            SELECT ra_center, dec_center, solver, solved_at FROM SessionWCS
            WHERE entry_type = ? AND entry_id = ? AND panel_num = 0
              AND ra_center IS NOT NULL AND dec_center IS NOT NULL
            ORDER BY solved_at DESC LIMIT 1
        """, (entry_type, entry_id)).fetchone()
    except Exception:
        return None  # SessionWCS not created yet

def get_solved_wcs_rows(conn: sqlite3.Connection, entry_type, entry_id):
    """Every solved SessionWCS row of a session: (panel_num, ra_center,
    dec_center)."""
    try:
        return conn.execute("""
            SELECT panel_num, ra_center, dec_center FROM SessionWCS
            WHERE entry_type = ? AND entry_id = ?
              AND ra_center IS NOT NULL AND dec_center IS NOT NULL
        """, (entry_type, entry_id)).fetchall()
    except Exception:
        return []  # SessionWCS not created yet

def get_session_solve_row(conn: sqlite3.Connection, entry_type, entry_id):
    """What the plate solving of one session needs, whatever its quality
    score: (entry_type, entry_id, session_date, session_dir, file_path /
    jpeg_path, stacked_fits_path, drive location, object name); entry_type
    'manual' (ManualSessionEntry) or else 'backup' (BackupEntry)."""
    try:
        if entry_type == 'manual':
            return conn.execute("""
                SELECT 'manual', mse.id, mse.session_date, mse.session_dir,
                       ms.jpeg_path, ms.stacked_fits_path, msd.location, ao.name
                FROM ManualSessionEntry mse
                JOIN ManualSession ms ON mse.manual_session_id = ms.id
                LEFT JOIN ManualSessionDrive msd ON mse.manual_session_drive = msd.id
                LEFT JOIN AstroObject ao ON mse.astro_object_id = ao.id
                WHERE mse.id = ?""", (entry_id,)).fetchone()
        return conn.execute("""
            SELECT 'backup', be.id, be.session_date, be.session_dir,
                   dd.file_path, dd.stacked_fits_path, bd.location, ao.name
            FROM BackupEntry be
            JOIN DwarfData dd ON be.dwarf_data_id = dd.id
            JOIN BackupDrive bd ON be.backup_drive_id = bd.id
            LEFT JOIN AstroObject ao ON be.astro_object_id = ao.id
            WHERE be.id = ?""", (entry_id,)).fetchone()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch session to solve {entry_type} {entry_id}: {e}")
        return None

def get_backup_entry_ids_for_data(conn: sqlite3.Connection, dwarf_data_id):
    """Ids of the BackupEntry (archive copies) of a DwarfData."""
    try:
        return [r[0] for r in conn.execute(
            "SELECT id FROM BackupEntry WHERE dwarf_data_id = ?", (dwarf_data_id,)).fetchall()]
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch backup entries of data {dwarf_data_id}: {e}")
        return []

def get_backup_entry_ids_for_object(conn: sqlite3.Connection, astro_object_id):
    """Ids of the archive sessions whose object or group is astro_object_id,
    newest first."""
    try:
        return [r[0] for r in conn.execute("""
            SELECT be.id FROM BackupEntry be
            WHERE be.astro_object_id = ? OR be.astro_group_id = ?
            ORDER BY be.session_date DESC
        """, (astro_object_id, astro_object_id)).fetchall()]
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch backup entries of object {astro_object_id}: {e}")
        return []

def get_backup_entry_ids_in_drive_for_object(conn: sqlite3.Connection, backup_drive_id, astro_object_id):
    """Ids of the sessions of an archive (backup drive) of one object."""
    try:
        return [r[0] for r in conn.execute(
            "SELECT id FROM BackupEntry WHERE backup_drive_id = ? AND astro_object_id = ?",
            (backup_drive_id, astro_object_id)).fetchall()]
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch backup entries of drive {backup_drive_id}: {e}")
        return []

def get_backup_session_row(conn: sqlite3.Connection, backup_entry_id):
    """An archive session with its paths: (id, backup_drive_id, drive name,
    dwarf_id, dwarf_data_id, astro_object_id, object name, group name,
    session_date, drive location, astronomy_dir, file_path, dwarf name, ra,
    dec); None when unknown."""
    try:
        return conn.execute("""
            SELECT be.id, be.backup_drive_id, bd.name, be.dwarf_id, be.dwarf_data_id,
                   be.astro_object_id, ao.name, grp.name, be.session_date,
                   bd.location, bd.astronomy_dir, dd.file_path, dw.name, dd.ra, dd.dec
            FROM BackupEntry be
            JOIN BackupDrive bd ON be.backup_drive_id = bd.id
            JOIN DwarfData dd ON be.dwarf_data_id = dd.id
            LEFT JOIN Dwarf dw ON be.dwarf_id = dw.id
            LEFT JOIN AstroObject ao ON be.astro_object_id = ao.id
            LEFT JOIN AstroObject grp ON be.astro_group_id = grp.id
            WHERE be.id = ?
        """, (backup_entry_id,)).fetchone()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch backup session {backup_entry_id}: {e}")
        return None

def get_backup_drive_location(conn: sqlite3.Connection, backup_drive_id):
    """(id, location, astronomy_dir, dwarf_id) of a backup drive, None if unknown."""
    try:
        return conn.execute(
            "SELECT id, location, astronomy_dir, dwarf_id FROM BackupDrive WHERE id = ?",
            (backup_drive_id,)).fetchone()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch backup drive {backup_drive_id}: {e}")
        return None

def get_dwarf_backup_drives(conn: sqlite3.Connection, dwarf_id):
    """Archives (BackupDrive) of a Dwarf: (id, name, location, astronomy_dir)."""
    try:
        return conn.execute(
            "SELECT id, name, location, astronomy_dir FROM BackupDrive "
            "WHERE dwarf_id = ? ORDER BY name, id", (dwarf_id,)).fetchall()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch backup drives of dwarf {dwarf_id}: {e}")
        return []

def get_backup_entry_candidates(conn: sqlite3.Connection, backup_drive_id, dwarf_id, session_dir):
    """Sessions of an archive with this folder name for a Dwarf: (id, file_path)."""
    try:
        return conn.execute("""
            SELECT be.id, dd.file_path FROM BackupEntry be
            JOIN DwarfData dd ON be.dwarf_data_id = dd.id
            WHERE be.backup_drive_id = ? AND be.dwarf_id = ? AND be.session_dir = ?
        """, (backup_drive_id, dwarf_id, session_dir)).fetchall()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch backup entry candidates for {session_dir}: {e}")
        return []

def count_backup_entry_attachments(conn: sqlite3.Connection, backup_entry_id) -> dict:
    """Data attached to a BackupEntry: {"notes", "wcs", "manual"} counts
    (re-attached to the new entry by a move; ManualSessionEntry blocks it)."""
    def _count(sql):
        try:
            return conn.execute(sql, (backup_entry_id,)).fetchone()[0]
        except Exception:
            return 0
    return {
        "notes": _count("SELECT COUNT(*) FROM SessionNotes WHERE backup_entry_id = ?"),
        "wcs": _count("SELECT COUNT(*) FROM SessionWCS WHERE entry_type = 'backup' AND entry_id = ?"),
        "manual": _count("SELECT COUNT(*) FROM ManualSessionEntry WHERE backup_entry_id = ?"),
    }

def carry_over_backup_entry_data(conn: sqlite3.Connection, old_entry_id, new_entry_id, old_path, new_path):
    """
    Re-attach to the new BackupEntry what was computed or entered for the
    old one (the session is the same, only its folder moved): notes,
    quality / SkyBot scores and plate solving results. Without this they
    would be deleted with the old entry (ON DELETE CASCADE), as for a
    session moved by hand. One transaction; a database error is raised
    (the move must not look done).
    """
    with conn:
        conn.execute("UPDATE SessionNotes SET backup_entry_id = ? WHERE backup_entry_id = ?",
                     (new_entry_id, old_entry_id))
        conn.execute("UPDATE SkyBotResult SET backup_entry_id = ? WHERE backup_entry_id = ?",
                     (new_entry_id, old_entry_id))
        # The scan has just created a quality row (folder size) for the new
        # entry: keep the old one, which also holds the scores
        if conn.execute("SELECT 1 FROM SessionQuality WHERE backup_entry_id = ?",
                        (old_entry_id,)).fetchone():
            size_cols = ("folder_size_bytes", "folder_sized_at", "dwarf_size_bytes",
                         "dwarf_size_no_fits_bytes", "dwarf_sized_at")
            fresh = conn.execute(
                f"SELECT {', '.join(size_cols)} FROM SessionQuality WHERE backup_entry_id = ?",
                (new_entry_id,)).fetchone()
            conn.execute("DELETE FROM SessionQuality WHERE backup_entry_id = ?", (new_entry_id,))
            if fresh:
                # Fill the sizes the old row does not have yet
                conn.execute(
                    f"UPDATE SessionQuality SET "
                    f"{', '.join(f'{c} = COALESCE({c}, ?)' for c in size_cols)} "
                    f"WHERE backup_entry_id = ?", (*fresh, old_entry_id))
            conn.execute("UPDATE SessionQuality SET backup_entry_id = ? WHERE backup_entry_id = ?",
                         (new_entry_id, old_entry_id))
        # Plate solving: same entry, and the .wcs file moved with the folder
        old_prefix = os.path.normpath(old_path) + os.sep
        rows = conn.execute(
            "SELECT id, wcs_file FROM SessionWCS WHERE entry_type = 'backup' AND entry_id = ?",
            (old_entry_id,)).fetchall()
        if rows:
            conn.execute("DELETE FROM SessionWCS WHERE entry_type = 'backup' AND entry_id = ?",
                         (new_entry_id,))
        for wcs_id, wcs_file in rows:
            if wcs_file and os.path.normpath(wcs_file).startswith(old_prefix):
                wcs_file = os.path.join(new_path, os.path.relpath(os.path.normpath(wcs_file),
                                                                  os.path.normpath(old_path)))
            conn.execute("UPDATE SessionWCS SET entry_id = ?, wcs_file = ? WHERE id = ?",
                         (new_entry_id, wcs_file, wcs_id))

def remove_backup_entry_keep_shared_data(conn: sqlite3.Connection, backup_drive_id, dwarf_id, dwarf_data_id):
    """Remove the BackupEntry of a session's old location, as
    delete_backup_entry_and_dwarf_data does when a session folder is deleted
    from Explore; the DwarfData row is kept while the Dwarf entry or another
    archive still uses it. One transaction; a database error is raised."""
    with conn:
        conn.execute(
            "DELETE FROM BackupEntry WHERE backup_drive_id = ? AND dwarf_id = ? AND dwarf_data_id = ?",
            (backup_drive_id, dwarf_id, dwarf_data_id))
        used = conn.execute(
            "SELECT (SELECT COUNT(*) FROM BackupEntry WHERE dwarf_data_id = ?)"
            "     + (SELECT COUNT(*) FROM DwarfEntry WHERE dwarf_data_id = ?)",
            (dwarf_data_id, dwarf_data_id)).fetchone()[0]
        if not used:
            conn.execute("DELETE FROM DwarfData WHERE id = ?", (dwarf_data_id,))

def get_user_groups(conn: sqlite3.Connection):
    """Groups (AstroObject is_group) other than the default ones (Unknown /
    MOSAIC_Unknown / Manual): (id, name), by name."""
    try:
        placeholders = ", ".join(["?"] * len(DEFAULT_GROUP_NAMES))
        return conn.execute(f"""
            SELECT id, name FROM AstroObject
            WHERE is_group = 1 AND name NOT IN ({placeholders})
            ORDER BY name COLLATE NOCASE""", DEFAULT_GROUP_NAMES).fetchall()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch user groups: {e}")
        return []

def get_dso_designation_ids(conn: sqlite3.Connection):
    """(designation, id) of every DsoCatalog row."""
    try:
        return conn.execute("SELECT designation, id FROM DsoCatalog").fetchall()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch DSO designations: {e}")
        return []

def get_astro_object_dso_info(conn: sqlite3.Connection, astro_object_id):
    """(name, is_group, DSO designation or None) of an AstroObject, None if unknown."""
    try:
        return conn.execute("""
            SELECT ao.name, COALESCE(ao.is_group, 0), d.designation
            FROM AstroObject ao LEFT JOIN DsoCatalog d ON ao.dso_id = d.id
            WHERE ao.id = ?""", (astro_object_id,)).fetchone()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch astro object {astro_object_id}: {e}")
        return None

def get_unlinked_astro_objects(conn: sqlite3.Connection) -> list:
    """AstroObjects (not groups) without dso_id: (id, name, description).
    Unknown / MOSAIC_Unknown / Manual objects are included: the scan creates
    one per position, so each can be linked to its own DSO."""
    try:
        return conn.execute("""
            SELECT id, name, description FROM AstroObject
            WHERE dso_id IS NULL
              AND COALESCE(is_group, 0) = 0
            ORDER BY name COLLATE NOCASE, id
        """).fetchall()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch unlinked astro objects: {e}")
        return []

def get_linked_astro_objects(conn: sqlite3.Connection) -> list:
    """AstroObjects (not groups) linked to a DSO:
    (id, name, description, dso_id, designation)."""
    try:
        return conn.execute("""
            SELECT ao.id, ao.name, ao.description, ao.dso_id, d.designation
            FROM AstroObject ao
            JOIN DsoCatalog d ON ao.dso_id = d.id
            WHERE COALESCE(ao.is_group, 0) = 0
            ORDER BY ao.name COLLATE NOCASE, ao.id
        """).fetchall()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch linked astro objects: {e}")
        return []

def get_object_backup_session_rows(conn: sqlite3.Connection, astro_object_id):
    """Archive sessions of an object: (BackupEntry.id, session_date,
    session_dir, DwarfData.id, target, ra, dec, file_path, drive location,
    dwarf_id)."""
    try:
        return conn.execute("""
            SELECT be.id, be.session_date, be.session_dir, dd.id, dd.target, dd.ra, dd.dec,
                   dd.file_path, bd.location, be.dwarf_id
            FROM BackupEntry be
            JOIN DwarfData dd ON be.dwarf_data_id = dd.id
            LEFT JOIN BackupDrive bd ON be.backup_drive_id = bd.id
            WHERE be.astro_object_id = ?
        """, (astro_object_id,)).fetchall()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch backup sessions of object {astro_object_id}: {e}")
        return []

def get_object_dwarf_session_rows(conn: sqlite3.Connection, astro_object_id):
    """Sessions of an object on the Dwarf: (DwarfEntry.id, session_date,
    session_dir, DwarfData.id, target, ra, dec, file_path, usb_astronomy_dir,
    dwarf_id)."""
    try:
        return conn.execute("""
            SELECT de.id, de.session_date, de.session_dir, dd.id, dd.target, dd.ra, dd.dec,
                   dd.file_path, d.usb_astronomy_dir, de.dwarf_id
            FROM DwarfEntry de
            JOIN DwarfData dd ON de.dwarf_data_id = dd.id
            LEFT JOIN Dwarf d ON de.dwarf_id = d.id
            WHERE de.astro_object_id = ?
        """, (astro_object_id,)).fetchall()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch dwarf sessions of object {astro_object_id}: {e}")
        return []

def get_object_manual_session_rows(conn: sqlite3.Connection, astro_object_id):
    """Manual sessions of an object: (ManualSessionEntry.id,
    manual_session_id, session_date, session_name, ra, dec, image path,
    session_dir, backup drive location, manual drive location)."""
    try:
        return conn.execute("""
            SELECT mse.id, mse.manual_session_id, mse.session_date, ms.session_name, ms.ra, ms.dec,
                   COALESCE(ms.jpeg_path, ms.stacked_png_path), mse.session_dir,
                   bd.location, msd.location
            FROM ManualSessionEntry mse
            JOIN ManualSession ms ON mse.manual_session_id = ms.id
            LEFT JOIN BackupDrive bd ON mse.backup_drive_id = bd.id
            LEFT JOIN ManualSessionDrive msd ON mse.manual_session_drive = msd.id
            WHERE mse.astro_object_id = ?
        """, (astro_object_id,)).fetchall()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch manual sessions of object {astro_object_id}: {e}")
        return []

########################
# Insert data functions
########################

def insert_DwarfData(conn: sqlite3.Connection, file_path, mtime, thumbnail_path, file_size,
        dec, ra, target, binning, format, exp_time, gain, shotsToTake, shotsTaken,
        shotsStacked, ircut, maxTemp, minTemp, width, height, media_type, stacked_path, stacked_md5):
    try:

        # Try to fetch existing ID first
        row = conn.execute("SELECT id FROM DwarfData WHERE file_path = ?", (file_path,)).fetchone()
        exist_id = row[0] if row else None

        cursor = conn.execute("""
            INSERT INTO DwarfData (
                file_path, modification_time, thumbnail_path, file_size,
                dec, ra, target, binning, format, exp_time, gain,
                shotsToTake, shotsTaken, shotsStacked, ircut, maxTemp, minTemp,
                width, height, media_type, stacked_fits_path, stacked_fits_md5
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(file_path) DO UPDATE SET
                modification_time = excluded.modification_time,
                thumbnail_path = excluded.thumbnail_path,
                file_size = excluded.file_size,
                dec = excluded.dec,
                ra = excluded.ra,
                target = excluded.target,
                binning = excluded.binning,
                format = excluded.format,
                exp_time = excluded.exp_time,
                gain = excluded.gain,
                ircut = excluded.ircut,
                width = excluded.width,
                height = excluded.height,
                media_type = excluded.media_type,
                stacked_fits_path = excluded.stacked_fits_path,
                stacked_fits_md5 = excluded.stacked_fits_md5
            WHERE excluded.modification_time > DwarfData.modification_time
               OR excluded.target != DwarfData.target
            -- shotsToTake, shotsTaken, shotsStacked, maxTemp, minTemp
            -- intentionally excluded from UPDATE : these belong to the original
            -- session and must never be overwritten by a rescan (e.g. after a
            -- Merge/Megastack replaces the stacked.jpg and shotsInfo.json)
        """, (
            file_path, mtime, thumbnail_path, file_size,
            dec, ra, target, binning, format, exp_time, gain,
            shotsToTake, shotsTaken, shotsStacked, ircut, maxTemp, minTemp,
            width, height, media_type, stacked_path, stacked_md5
        ))

        if cursor.rowcount > 0:
            commit_db(conn)
            if exist_id is None:
                last_id = cursor.lastrowid
                print(f" DwarfData : Adding new Id :{last_id}")
                return last_id, last_id
            else:
                print(f" DwarfData : Updated existing Id : {exist_id}")
                return exist_id, exist_id

        else:
            row = conn.execute("SELECT id FROM DwarfData WHERE file_path = ?", (file_path,)).fetchone()
            exist_id = row[0] if row else None  # Already existed
            print(f" DwarfData : Already Exist Id :{exist_id}")
            return None, exist_id

    except Exception as e:
        print(f"[DB ERROR] Failed to insert or fetch DwarfData: {e}")
        return None, None

def insert_BackupEntry(conn: sqlite3.Connection, backup_drive_id, dwarf_id, astro_object_id, dwarf_data_id, session_dt_str, session_dir, astro_group_id):
    try:
        # Insert entry in BackupEntry
        cursor = conn.execute("""
            INSERT OR IGNORE INTO BackupEntry (
                backup_drive_id, dwarf_id, astro_object_id, dwarf_data_id, session_date, session_dir, astro_group_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(backup_drive_id, dwarf_id, dwarf_data_id)
            DO UPDATE SET
                astro_object_id=excluded.astro_object_id,
                session_date=excluded.session_date,
                session_dir=excluded.session_dir,
                astro_group_id=excluded.astro_group_id
        """, (backup_drive_id, dwarf_id, astro_object_id, dwarf_data_id, session_dt_str, session_dir, astro_group_id))

        if cursor.rowcount > 0:
            backupEntry_id = cursor.lastrowid
            if not backupEntry_id:
                print(f"Backup data updated: {backup_drive_id},{dwarf_id},{dwarf_data_id}")
            commit_db(conn)
            return backupEntry_id
        else:
            print("Error Insert ignored : insert_BackupEntry")
            return None

    except Exception as e:
        print(f"[DB ERROR] Failed to insert BackupEntry: {e}")
        return []

def insert_DwarfEntry(conn: sqlite3.Connection, dwarf_id, astro_object_id, dwarf_data_id, session_dt_str, session_dir, astro_group_id):
    try:
        cursor = conn.execute("""
            INSERT INTO DwarfEntry (
                dwarf_id, astro_object_id, dwarf_data_id, session_date, session_dir, astro_group_id
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(dwarf_id, dwarf_data_id)
            DO UPDATE SET
                astro_object_id=excluded.astro_object_id,
                session_date=excluded.session_date,
                session_dir=excluded.session_dir,
                astro_group_id=excluded.astro_group_id
        """, (dwarf_id, astro_object_id, dwarf_data_id, session_dt_str, session_dir, astro_group_id))

        if cursor.rowcount > 0:
            dwarfEntry_id = cursor.lastrowid
            if not dwarfEntry_id:
                print(f"Dwarf Data updated: {dwarf_id},{dwarf_data_id}")
            commit_db(conn)
            return dwarfEntry_id
        else:
            print("Error Insert ignored : insert_DwarfEntry")
            return None

    except Exception as e:
        print(f"[DB ERROR] Failed to insert DwarfEntry: {e}")
        return []

def insert_ManualSession(conn: sqlite3.Connection, session_name, session_tag, session_type, jpeg_path, modification_time, thumbnail_path, file_size,
        description, dec, ra, exp_time, IR_filter, maxTemp, minTemp, stacked_png_path, stacked_fits_path, stacked_fits_md5):
    try:

        # Try to fetch existing ID first
        row = conn.execute(
            "SELECT id FROM ManualSession WHERE session_name = ? AND session_tag = ? AND session_type = ?",
            (session_name, session_tag, session_type)
        ).fetchone()
        exist_id = row[0] if row else None

        cursor = conn.execute("""
            INSERT INTO ManualSession (
                session_name, session_tag, session_type, jpeg_path, modification_time, thumbnail_path, file_size,
                description, dec, ra, exp_time, ircut, maxTemp, minTemp,
                stacked_png_path, stacked_fits_path, stacked_fits_md5
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(session_name, session_tag, session_type) DO UPDATE SET
                jpeg_path = excluded.jpeg_path,
                modification_time = excluded.modification_time,
                thumbnail_path = excluded.thumbnail_path,
                file_size = excluded.file_size,
                description = excluded.description,
                dec = excluded.dec,
                ra = excluded.ra,
                exp_time = excluded.exp_time,
                ircut = excluded.ircut,
                maxTemp = excluded.maxTemp,
                minTemp = excluded.minTemp,
                stacked_png_path = excluded.stacked_png_path,
                stacked_fits_path = excluded.stacked_fits_path,
                stacked_fits_md5 = excluded.stacked_fits_md5
            WHERE excluded.modification_time > ManualSession.modification_time
               OR excluded.description != ManualSession.description
        """, (
            session_name, session_tag, session_type, jpeg_path, modification_time, thumbnail_path, file_size,
            description, dec, ra, exp_time, IR_filter, maxTemp, minTemp,
            stacked_png_path, stacked_fits_path, stacked_fits_md5
        ))

        if cursor.rowcount > 0:
            commit_db(conn)
            if exist_id is None:
                last_id = cursor.lastrowid
                print(f" ManualSession : Adding new Id :{last_id}")
                return last_id, last_id
            else:
                print(f" ManualSession : Updated existing Id : {exist_id}")
                return exist_id, exist_id

        else:
            row = conn.execute(
                "SELECT id FROM ManualSession WHERE session_name = ? AND session_tag = ? AND session_type = ?",
                (session_name, session_tag, session_type)
            ).fetchone()
            exist_id = row[0] if row else None  # Already existed
            print(f" ManualSession : Already Exist Id :{exist_id}")
            return None, exist_id

    except Exception as e:
        print(f"[DB ERROR] Failed to insert or fetch ManualSession: {e}")
        return None, None

def update_manual_session(conn: sqlite3.Connection, manual_session_id: int,
                          session_name, session_tag, session_type, jpeg_path,
                          modification_time, thumbnail_path, file_size, description,
                          dec, ra, exp_time, IR_filter, maxTemp, minTemp,
                          stacked_png_path, stacked_fits_path, stacked_fits_md5) -> bool:
    """Update an existing ManualSession by id — used in edit mode.

    Unlike insert_ManualSession (which uses ON CONFLICT on session_name),
    this always updates the specific row regardless of name changes.
    """
    try:
        conn.execute("""
            UPDATE ManualSession SET
                session_name      = ?,
                session_tag       = ?,
                session_type      = ?,
                jpeg_path         = ?,
                modification_time = ?,
                thumbnail_path    = ?,
                file_size         = ?,
                description       = ?,
                dec               = ?,
                ra                = ?,
                exp_time          = ?,
                ircut             = ?,
                maxTemp           = ?,
                minTemp           = ?,
                stacked_png_path  = ?,
                stacked_fits_path = ?,
                stacked_fits_md5  = ?
            WHERE id = ?
        """, (session_name, session_tag, session_type, jpeg_path,
              modification_time, thumbnail_path, file_size, description,
              dec, ra, exp_time, IR_filter, maxTemp, minTemp,
              stacked_png_path, stacked_fits_path, stacked_fits_md5,
              manual_session_id))
        commit_db(conn)
        print(f"[DB] ManualSession {manual_session_id} updated.")
        return True
    except Exception as e:
        print(f"[DB ERROR] update_manual_session: {e}")
        return False

def update_manual_session_image(conn: sqlite3.Connection, manual_session_id: int,
                                jpeg_path: str, thumbnail_path: str | None = None) -> bool:
    """Update jpeg_path (and optionally thumbnail_path) for an existing ManualSession.

    Called when the explore page finds an image on disk via fallback scan but the DB
    entry has no jpeg_path recorded (e.g. session imported from a Stellar Studio zip
    before the zip-extraction fix).
    """
    try:
        if thumbnail_path:
            conn.execute(
                "UPDATE ManualSession SET jpeg_path = ?, thumbnail_path = ? WHERE id = ?",
                (jpeg_path, thumbnail_path, manual_session_id)
            )
        else:
            conn.execute(
                "UPDATE ManualSession SET jpeg_path = ? WHERE id = ?",
                (jpeg_path, manual_session_id)
            )
        commit_db(conn)
        print(f"[DB] ManualSession {manual_session_id} jpeg_path updated: {jpeg_path}")
        return True
    except Exception as e:
        print(f"[DB ERROR] update_manual_session_image: {e}")
        return False

def insert_ManualSessionEntry(conn: sqlite3.Connection, manual_session_id, backup_drive_id, dwarf_id, astro_object_id, backup_entry_id, session_dt_str, session_dir, astro_group_id, manual_session_drive=None):
    try:
        # Insert entry in BackupEntry
        cursor = conn.execute("""
            INSERT OR IGNORE INTO ManualSessionEntry (
                manual_session_id, backup_drive_id, dwarf_id, astro_object_id, backup_entry_id, session_date, session_dir, astro_group_id, manual_session_drive
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(manual_session_id, backup_drive_id, dwarf_id, backup_entry_id)
            DO UPDATE SET
                astro_object_id=excluded.astro_object_id,
                session_date=excluded.session_date,
                session_dir=excluded.session_dir,
                astro_group_id=excluded.astro_group_id,
                manual_session_drive=excluded.manual_session_drive
        """, (manual_session_id, backup_drive_id, dwarf_id, astro_object_id, backup_entry_id, session_dt_str, session_dir, astro_group_id, manual_session_drive))

        if cursor.rowcount > 0:
            manualSessionEntry_id = cursor.lastrowid
            if not manualSessionEntry_id :
                print(f"Manual Session data updated: {manual_session_id} {backup_drive_id},{dwarf_id},{backup_entry_id}")
            commit_db(conn)
            return manualSessionEntry_id
        else:
            print("Error Insert ignored : insert_ManualSessionEntry")
            return None

    except Exception as e:
        print(f"[DB ERROR] Failed to insert ManualSessionEntry: {e}")
        return []


##############################
# DarkLibrary functions
##############################

def get_DarkLibrary_list(conn):
    """
    Result columns: [0]id [1]name [2]location [3]backup_drive_id
                    [4]last_scan_date [5]BackupDrive.name [6]BackupDrive.location
                    [7]Dwarf.name [8]Dwarf.id
    """
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT dl.id, dl.name, dl.location, dl.backup_drive_id,
                   dl.last_scan_date, bd.name, bd.location, d.name, d.id
            FROM DarkLibrary dl
            LEFT JOIN BackupDrive bd ON dl.backup_drive_id = bd.id
            LEFT JOIN Dwarf       d  ON bd.dwarf_id        = d.id
            ORDER BY d.name, bd.name
        """)
        return cursor.fetchall()
    except Exception as e:
        print(f"[DB ERROR] get_DarkLibrary_list: {e}")
        return []


def get_or_create_DarkLibrary(conn, location, backup_drive_id, name=None):
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM DarkLibrary WHERE location = ?", (location,))
        row = cursor.fetchone()
        now = datetime.now().isoformat(sep=" ", timespec="seconds")
        if row:
            cursor.execute("""
                UPDATE DarkLibrary
                SET backup_drive_id = COALESCE(?, backup_drive_id),
                    last_scan_date  = ?
                WHERE id = ?
            """, (backup_drive_id, now, row[0]))
            commit_db(conn)
            return row[0]
        effective_name = name or os.path.basename(location) or location
        cursor.execute("""
            INSERT INTO DarkLibrary (name, location, backup_drive_id)
            VALUES (?, ?, ?)
        """, (effective_name, location, backup_drive_id))
        new_id = cursor.lastrowid
        commit_db(conn)
        return new_id
    except Exception as e:
        print(f"[DB ERROR] get_or_create_DarkLibrary: {e}")
        return None


def delete_DarkLibrary(conn, library_id):
    try:
        conn.execute("DELETE FROM DarkLibrary WHERE id = ?", (library_id,))
        commit_db(conn)
        return True
    except Exception as e:
        print(f"[DB ERROR] delete_DarkLibrary: {e}")
        return False


def get_dark_library_locations(conn, dwarf_id):
    """The locations of the Dark Libraries of a Dwarf (through its backup drives)."""
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT dl.location FROM DarkLibrary dl
            JOIN BackupDrive bd ON dl.backup_drive_id = bd.id
            WHERE bd.dwarf_id = ? AND dl.location IS NOT NULL
        """, (dwarf_id,))
        return [r[0] for r in cursor.fetchall()]
    except Exception as e:
        print(f"[DB ERROR] get_dark_library_locations: {e}")
        return []


def get_dwarf_sessions_for_darks(conn, dwarf_id):
    """The sessions of a Dwarf - backed up or still on the Dwarf - with what
    their darks depend on (api/dark_missing.py).
    Result columns: [0]DwarfData.id [1]session_date [2]session_dir [3]exp_time
                    [4]gain [5]binning [6]minTemp [7]maxTemp [8]target"""
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT dd.id, e.session_date, e.session_dir, dd.exp_time, dd.gain,
                   dd.binning, dd.minTemp, dd.maxTemp, dd.target
            FROM (
                SELECT dwarf_data_id, session_date, session_dir FROM BackupEntry WHERE dwarf_id = ?
                UNION
                SELECT dwarf_data_id, session_date, session_dir FROM DwarfEntry WHERE dwarf_id = ?
            ) e
            JOIN DwarfData dd ON dd.id = e.dwarf_data_id
            ORDER BY e.session_date DESC
        """, (dwarf_id, dwarf_id))
        return cursor.fetchall()
    except Exception as e:
        print(f"[DB ERROR] get_dwarf_sessions_for_darks: {e}")
        return []


def find_matching_darks(conn, dwarf_id, exp_s, gain, binning, min_temp, max_temp, cam_name=None,
                        session_date=None, session_firmware=None, raw_scans=None):
    """
    Search all DarkLibrary locations for the given dwarf_id.
    Matching: exact gain+binning, exposure within 2%, same camera when
    cam_name ("cam_0" tele / "cam_1" wide) is given. Candidates: the
    CALI_FRAME masters (one file each, dated by the DWARF_DARK raw frames
    they were built from when found - pair_masters), and the DWARF_DARK raw
    sets left without a master (api/dark_library_legacy.py).
    One is chosen (pick_dark_set): the session's firmware (session_firmware,
    the FIRMWARE of its FITS - folder_firmware), else its era (3 months), then
    the closest temperature, then the date closest to session_date (the master's raws' date, else its
    file date; the DWARF_DARK folder's date); the CALI_FRAME master on a tie.
    raw_scans: a dict kept by the caller for many sessions, so that each
    library's DWARF_DARK is read once (0.4 s) and not for every session.
    Returns: {"status": "matched"|"partial"|"none", "files": [...],
              "count": int, "library": str|None, "temp_match": bool,
              "legacy": bool (DWARF_DARK raw frames)}
    """
    import re as _re
    from pathlib import Path

    DARK_RE = _re.compile(
        r"dark_exp_(?P<exp>[0-9]+\.?[0-9]*)_gain_(?P<gain>[0-9]+)"
        r"_bin_(?P<bin>[0-9]+)_(?P<temp>-?[0-9]+)C(?:_stack_(?P<stack>[0-9]+))?",
        _re.IGNORECASE,
    )

    def parse_dark(name):
        m = DARK_RE.search(name)
        if not m:
            return None
        try:
            return {"exp_s": float(m.group("exp")), "gain": int(m.group("gain")),
                    "binning": int(m.group("bin")), "temp_c": int(m.group("temp")),
                    # _stack_N: the frames it was built from (none on older names)
                    "frames": int(m.group("stack")) if m.group("stack") else None}
        except Exception:
            return None

    def glob_fits(folder):
        p = Path(folder)
        if not p.is_dir():
            return []
        files = []
        for ext in ("*.fit","*.fits","*.fts","*.FIT","*.FITS","*.FTS"):
            files.extend(p.glob(ext))
        return sorted(set(files))

    empty = {"status": "none", "files": [], "count": 0, "library": None, "temp_match": False, "legacy": False}

    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT dl.location FROM DarkLibrary dl
            JOIN BackupDrive bd ON dl.backup_drive_id = bd.id
            WHERE bd.dwarf_id = ? AND dl.location IS NOT NULL
        """, (dwarf_id,))
        libs = [r[0] for r in cursor.fetchall() if not network_drive_offline(r[0])]
    except Exception as e:
        print(f"[DB ERROR] find_matching_darks: {e}")
        return empty

    if not libs:
        return empty

    from datetime import datetime as _dt
    from api.dark_library_legacy import pair_masters, pick_dark_set, scan_legacy_darks

    exp_tol = max(0.05, exp_s * 0.02)
    sets = []

    def settings_match(m):
        return (m["gain"] == gain and m["binning"] == binning
                and abs(m["exp_s"] - exp_s) <= exp_tol)

    for lib_loc in libs:
        masters = []
        _dark_dir = Path(lib_loc) / "dark"
        if not _dark_dir.is_dir():
            _dark_dir = Path(lib_loc) / "CALI_FRAME" / "dark"
        if _dark_dir.is_dir():
            for cam in ("cam_0", "cam_1"):
                if cam_name and cam != cam_name:
                    continue
                for f in glob_fits(str(_dark_dir / cam)):
                    meta = parse_dark(f.name)
                    if not meta or not settings_match(meta):
                        continue
                    try:
                        when = _dt.fromtimestamp(f.stat().st_mtime)
                    except OSError:
                        when = None
                    masters.append({**meta, "cam": cam, "files": [str(f)], "count": 1, "when": when,
                                    "legacy": False, "library": lib_loc})
        raws = []
        try:
            scans = raw_scans if raw_scans is not None else {}
            if lib_loc not in scans:
                scans[lib_loc] = scan_legacy_darks(lib_loc)["sets"]
            raws = [{**s, "library": str(Path(s["folder"]).parent.parent)}
                    for s in scans[lib_loc]
                    if settings_match(s) and (not cam_name or s["cam"] == cam_name)]
        except OSError as e:
            print(f"[dark match] DWARF_DARK: {e}")
        # a master and the raw frames it was built from: the same darks once
        sets.extend(masters)
        sets.extend(pair_masters(masters, raws))

    best, temp_ok = pick_dark_set(sets, min_temp, max_temp, session_date, session_firmware)
    if best is None:
        return empty
    return {"status": "matched" if (temp_ok or min_temp is None) else "partial",
            "files": best["files"], "count": best["count"], "library": best["library"],
            "temp_match": temp_ok, "legacy": best["legacy"], "firmware": best.get("firmware")}


def _resolve_cali_frame_root(location):
    from pathlib import Path
    base = Path(location)
    if (base / "dark").is_dir() or (base / "bias").is_dir() or (base / "flat").is_dir():
        return base
    sub = base / "CALI_FRAME"
    if sub.is_dir():
        return sub
    return None


def _detect_ir_code(ir_str):
    s = (ir_str or "").strip().lower()
    if "astro" in s:                                         return 1
    if any(x in s for x in ("dual","duo","band","narrow")): return 2
    if any(x in s for x in ("none","off","clear","ircut")): return 0
    return None


def _scan_calib_subfolders(parent_dir):
    from pathlib import Path
    result = {}
    p = Path(parent_dir)
    if not p.is_dir():
        return result
    for cam_dir in sorted(p.iterdir()):
        if not cam_dir.is_dir():
            continue
        name = cam_dir.name.lower()
        if name.startswith("cam_0"):
            cam = "cam_0"
        elif name.startswith("cam_1"):
            cam = "cam_1"
        else:
            continue
        files = [f.name for f in sorted(cam_dir.iterdir()) if f.is_file()]
        if files:
            result.setdefault(cam, []).extend(files)
    return result


def scan_dark_library(location):
    """
    Inventory a CALI_FRAME directory — dark, bias and flat frames.
    Returns: {"total": int, "by_cam": {...}, "bias": {...}, "flat": {...},
              "cali_frame_dir": str, "errors": [...]}
    """
    import re as _re
    from pathlib import Path

    DARK_RE = _re.compile(
        r"dark_exp_(?P<exp>[0-9]+\.?[0-9]*)_gain_(?P<gain>[0-9]+)"
        r"_bin_(?P<bin>[0-9]+)_(?P<temp>-?[0-9]+)C",
        _re.IGNORECASE,
    )

    result = {"total": 0, "by_cam": {}, "bias": {}, "flat": {}, "cali_frame_dir": None, "errors": []}

    cali_root = _resolve_cali_frame_root(location)
    if cali_root is None:
        return result
    result["cali_frame_dir"] = str(cali_root)

    dark_root = cali_root / "dark"
    if dark_root.is_dir():
        for cam_dir in sorted(dark_root.iterdir()):
            if not cam_dir.is_dir():
                continue
            entries = []
            files = []
            for ext in ("*.fit","*.fits","*.fts","*.FIT","*.FITS","*.FTS"):
                files.extend(cam_dir.glob(ext))
            for f in sorted(set(files)):
                m = DARK_RE.search(f.name)
                if not m:
                    result["errors"].append(str(f))
                    continue
                try:
                    entries.append({"file": str(f), "exp_s": float(m.group("exp")),
                                    "gain": int(m.group("gain")), "binning": int(m.group("bin")),
                                    "temp_c": int(m.group("temp"))})
                    result["total"] += 1
                except Exception as ex:
                    result["errors"].append(f"{f}: {ex}")
            if entries:
                result["by_cam"][cam_dir.name] = entries

    result["bias"] = _scan_calib_subfolders(cali_root / "bias")
    result["flat"] = _scan_calib_subfolders(cali_root / "flat")
    return result


def find_matching_bias_flat(location, cam_name, ir_filter, gain):
    """Find best matching bias and flat files in CALI_FRAME."""
    from pathlib import Path

    cali_root = _resolve_cali_frame_root(location)
    if cali_root is None:
        return {"bias_file": None, "flat_file": None, "bias_dir": None, "flat_dir": None}

    ir_code = _detect_ir_code(ir_filter)

    def find_flat_file(cam_dir):
        if not cam_dir.is_dir():
            return None
        candidates = []
        for f in sorted(cam_dir.iterdir()):
            if not f.is_file():
                continue
            n = f.name.lower()
            if n.startswith("flat_") and (ir_code is None or f"_ir_{ir_code}" in n):
                candidates.append(str(f))
        return candidates[0] if candidates else None

    def find_bias_file(cam_dir):
        if not cam_dir.is_dir():
            return None
        for f in sorted(cam_dir.iterdir()):
            if not f.is_file():
                continue
            if f.name.lower().startswith("bias_"):
                return str(f)
        return None

    def score_dir(name, ir_code):
        n = name.lower()
        sc = len(n) // 10
        if ir_code is not None:
            if f"ir_{ir_code}" in n:  sc += 10
            elif "ir_" in n:          sc -= 2
        return sc

    flat_file = flat_dir = None
    flat_root = cali_root / "flat"
    if flat_root.is_dir():
        flat_file = find_flat_file(flat_root / cam_name)
        if not flat_file:
            candidates = [p for p in flat_root.iterdir()
                          if p.is_dir() and p.name.lower().startswith(cam_name.lower())]
            if candidates:
                best = sorted(candidates, key=lambda p: score_dir(p.name, ir_code), reverse=True)[0]
                flat_dir = str(best)

    bias_file = bias_dir = None
    bias_root = cali_root / "bias"
    if bias_root.is_dir():
        bias_file = find_bias_file(bias_root / cam_name)
        if not bias_file:
            candidates = [p for p in bias_root.iterdir()
                          if p.is_dir() and p.name.lower().startswith(cam_name.lower())]
            if candidates:
                best = sorted(candidates, key=lambda p: score_dir(p.name, ir_code), reverse=True)[0]
                bias_dir = str(best)

    return {"bias_file": bias_file, "flat_file": flat_file,
            "bias_dir": bias_dir, "flat_dir": flat_dir}


def get_session_timezone(conn, dwarf_data_id) -> str:
    """IANA zone of the session's observation site (its location, else the
    default one), "" when unknown: this PC's time is then used."""
    try:
        r = conn.cursor().execute("""
            SELECT timezone FROM ObservationLocation
            WHERE id = COALESCE((SELECT location_id FROM DwarfData WHERE id = ?),
                                (SELECT id FROM ObservationLocation WHERE is_default = 1 LIMIT 1))
        """, (dwarf_data_id,)).fetchone()
    except Exception:
        return ""
    return (r[0] or "") if r else ""


def _session_site(conn, dwarf_data_id):
    """The session's observation site {"name", "lat", "lon", "timezone"} (its
    location in the archive, else the default one), or None - the Siril
    script's airmass; "timezone" (IANA name, "" = this PC's) is the zone of
    the FITS DATE-OBS, which carries none."""
    try:
        r = conn.cursor().execute("""
            SELECT l.name, l.latitude, l.longitude, l.timezone FROM ObservationLocation l
            WHERE l.id = COALESCE((SELECT location_id FROM DwarfData WHERE id = ?),
                                  (SELECT id FROM ObservationLocation WHERE is_default = 1 LIMIT 1))
        """, (dwarf_data_id,)).fetchone()
    except Exception:
        return None
    if not r or r[1] is None or r[2] is None:
        return None
    return {"name": r[0] or "", "lat": float(r[1]), "lon": float(r[2]), "timezone": r[3] or ""}


def _photometry_roots():
    from api.archive_paths import all_astronomy_roots
    try:
        return all_astronomy_roots()
    except Exception:
        return []


def _astronomy_root(session_dir):
    from api.archive_paths import astronomy_root
    try:
        return str(astronomy_root(session_dir)) if session_dir else ""
    except Exception:
        return ""


# Not raw lights: the Dwarf's results and Siril's files, and the frames the Dwarf
# rejected (failed_: left out of its stack - user-asked Oct 2026, as the
# frame counts, the foreground repair and the mosaics leave them out)
_NOT_LIGHTS = ("stacked", "pp_", "r_pp_", "dsl_", "failed_")


def _coordinate(value, is_ra=False):
    """A session's RA (hours) / DEC (degrees) as a number: some are written
    "0h42m46s"; None when missing or unreadable."""
    from api.dwarf_backup_fct import dms_to_degrees, hms_to_hours
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        return (hms_to_hours if is_ra else dms_to_degrees)(value) or None


async def generate_siril_session_json(conn, row, backup_location, session_full_dir=""):
    """Generate siril_session.json from a session row."""
    import os
    from api.dwarf_backup_fct import parse_exposure, get_Backup_fullpath
    from pathlib import Path
    from datetime import datetime as _dt

    file_path   = row[1]
    exp_time    = row[2];  gain       = row[3];  ir_filter  = row[4]
    stacks      = row[5];  session_dir= row[8];  dwarf_name = row[9]
    min_temp    = row[10]; max_temp   = row[11]; target     = row[13]
    dec         = row[14]; ra         = row[15]; binning_raw = row[16]
    row_location = row[6]
    dwarf_id    = row[21] if len(row) > 21 else None
    try:
        binning = int(str(binning_raw).split("*")[0]) if binning_raw else 1
    except Exception:
        binning = 1

    # Get dwarf_id from BackupDrive when None (row[20] = BackupEntry.backup_drive_id)
    if dwarf_id is None and row[20]:
        try:
            r = conn.cursor().execute("SELECT dwarf_id FROM BackupDrive WHERE id=?", (row[20],)).fetchone()
            if r: dwarf_id = r[0]
        except Exception:
            pass

    cam_name = "cam_1" if (session_dir and "_WIDE_" in str(session_dir).upper()) else "cam_0"

    # Resolve the expected full session path. No approximate fallback to
    # session_dir/backup_location: if the real path can't be determined or
    # isn't reachable (e.g. the drive isn't currently mounted), we keep the
    # real expected path as-is and report it as unreachable, rather than
    # silently substituting a wrong/partial path.
    full_session_dir = ""
    if session_full_dir:
        full_session_dir = session_full_dir
    elif file_path:
        try:
            full_file_path = get_Backup_fullpath(conn, row_location or backup_location, "", file_path, dwarf_id)
            full_session_dir = os.path.dirname(full_file_path)
        except Exception:
            full_session_dir = ""
    if not full_session_dir:
        full_session_dir = session_dir or ""

    path_accessible = os.path.isdir(full_session_dir)

    print(f"[siril_json] full_session_dir={full_session_dir} exists={os.path.isdir(full_session_dir)}")

    # Collect lights
    lights = []
    if os.path.isdir(full_session_dir):
        is_mosaic = "_MOSAIC_" in str(full_session_dir).upper()
        fits_files = []
        if is_mosaic:
            for panel_dir in sorted(Path(full_session_dir).iterdir()):
                if panel_dir.is_dir():
                    for ext in (".fits",".fit",".fts",".FIT",".FITS",".FTS"):
                        fits_files.extend(panel_dir.glob(f"*{ext}"))
        else:
            for ext in (".fits",".fit",".fts",".FIT",".FITS",".FTS"):
                fits_files.extend(Path(full_session_dir).glob(f"*{ext}"))
        for f in sorted(set(fits_files)):
            n = f.name.lower()
            if not any(n.startswith(x) for x in _NOT_LIGHTS):
                lights.append(str(f))

        # No raw lights found (e.g. a RESTACKED_ session that only has the
        # final stacked*.fits result): use that stacked FITS as the single
        # "light" instead of returning an empty list.
        if not lights:
            stacked_fits = sorted(Path(full_session_dir).glob("stacked*.fits"))
            if stacked_fits:
                lights.append(str(stacked_fits[0]))

        print(f"[siril_json] found {len(lights)} light files")

    dark_result = find_matching_darks(
        conn, dwarf_id,
        parse_exposure(f"{exp_time}s") if exp_time else 0,
        int(gain) if gain else 0,
        binning,
        int(min_temp) if min_temp is not None else None,
        int(max_temp) if max_temp is not None else None,
        cam_name=cam_name,
        session_date=row[7],
        session_firmware=fits_firmware(lights[0]) if lights else None,
    )

    bias_dir = flat_dir = bias_file = flat_file = cali_frame_dir = None
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT dl.location FROM DarkLibrary dl
            JOIN BackupDrive bd ON dl.backup_drive_id = bd.id
            WHERE bd.dwarf_id = ? AND dl.location IS NOT NULL
        """, (dwarf_id,))
        for (lib_loc,) in cursor.fetchall():
            bf = find_matching_bias_flat(lib_loc, cam_name, ir_filter, int(gain) if gain else 0)
            if bf["bias_file"] or bf["bias_dir"] or bf["flat_file"] or bf["flat_dir"]:
                bias_dir  = bf.get("bias_dir")
                flat_dir  = bf.get("flat_dir")
                bias_file = bf.get("bias_file")
                flat_file = bf.get("flat_file")
                _base = Path(lib_loc)
                if (_base/"dark").is_dir() or (_base/"bias").is_dir():
                    cali_frame_dir = str(_base)
                elif (_base/"CALI_FRAME").is_dir():
                    cali_frame_dir = str(_base/"CALI_FRAME")
                break
    except Exception as e:
        print(f"[generate_siril_session_json] bias/flat lookup failed: {e}")

    return {
        "generated_by": "Dwarfium Scope Archive",
        "generated_at": _dt.now().strftime("%Y-%m-%d %H:%M:%S"),
        "session": {
            "target": target or "Unknown", "date": str(row[7]) if row[7] else "",
            "session_dir": full_session_dir, "cam": cam_name, "dwarf": dwarf_name or "",
            "exp_s": parse_exposure(f"{exp_time}s") if exp_time else 0,
            "gain": int(gain) if gain else 0, "binning": binning,
            "ir_filter": ir_filter or "",
            "min_temp": int(min_temp) if min_temp is not None else None,
            "max_temp": int(max_temp) if max_temp is not None else None,
            "shots_stacked": int(stacks) if stacks else 0,
            "ra": _coordinate(ra, is_ra=True), "dec": _coordinate(dec),
            "path_accessible": path_accessible,
        },
        # Where results computed from the session are kept (the Siril
        # script's photometry): the archive's root (api/archive_paths.py)
        "astronomy_root": _astronomy_root(full_session_dir),
        # Every backup drive's root: a star's sessions from other DWARFs (each
        # its drive) put together with this one's
        "photometry_roots": _photometry_roots(),
        # Where it was observed (the DWARF's FITS has no site): the airmass
        "site": _session_site(conn, row[0]),
        "lights": lights,
        "darks": {"status": dark_result["status"], "files": dark_result["files"],
                  "count": dark_result["count"], "temp_match": dark_result["temp_match"],
                  "library": dark_result["library"], "legacy": dark_result.get("legacy", False)},
        "bias_file": bias_file, "flat_file": flat_file,
        "bias_dir":  bias_dir,  "flat_dir":  flat_dir,
        "cali_frame_dir": cali_frame_dir,
    }



async def generate_siril_megastack_json(conn, rows, backup_location, stack_mode="raw"):
    """
    Generate a siril_megastack.json from a list of session rows (multi-session).
    Sessions are grouped by filter. If all sessions share the same filter,
    single_filter=True and the script does a simple Megastack.
    If multiple filters are present, single_filter=False and the script
    will stack each filter group separately then combine (e.g. HaRGB, HOO).

    stack_mode:
        "raw"            (default) — collect raw light frames and stack
                          them normally (darks are looked up/applied as
                          usual). For mosaics, lights are pulled from each
                          panel folder.
        "stacked_panels" — skip the raw lights entirely and use the
                          already-stacked FITS instead (e.g.
                          stacked-16.fits): one per panel for a mosaic
                          session, or the session's single stacked FITS for
                          a normal (non-mosaic) session. Darks are NOT
                          looked up in this mode since they were already
                          applied when the file was stacked on capture.
                          Sessions with no stacked*.fits found fall back to
                          contributing no lights (logged as
                          panels_missing_stack).
    """
    import os
    from api.dwarf_backup_fct import parse_exposure, get_Backup_fullpath
    from pathlib import Path
    from datetime import datetime as _dt
    from collections import defaultdict

    if not rows:
        return {}

    # Use first row for object-level metadata (target/RA/DEC are assumed
    # the same across sessions; dwarf is resolved per-session below since
    # a Megastack can mix sessions captured with different Dwarf devices)
    first = rows[0]
    target     = first[13] or "Unknown"
    ra         = first[15]
    dec        = first[14]

    # Group sessions by filter
    groups = defaultdict(list)
    raw_scans = {}   # the dark libraries' raw frames, read once (find_matching_darks)
    dwarf_names_seen = []  # preserves first-seen order, de-duplicated below
    unreachable_sessions = []  # sessions whose folder couldn't be found (e.g. drive not mounted)
    for row in rows:
        file_path   = row[1]
        exp_time    = row[2];  gain       = row[3];  ir_filter  = row[4] or "Unknown"
        stacks      = row[5];  session_dir= row[8]
        row_location= row[6]
        dwarf_name  = row[9] or ""
        min_temp    = row[10]; max_temp   = row[11]
        dec         = row[14]; ra         = row[15]
        binning_raw = row[16]
        try:
            binning = int(str(binning_raw).split("*")[0]) if binning_raw else 1
        except Exception:
            binning = 1

        # Resolve this session's dwarf_id (it may differ from other sessions
        # if the Megastack mixes captures from several Dwarf devices)
        # row[21] = BackupEntry.dwarf_id, row[20] = BackupEntry.backup_drive_id
        dwarf_id = row[21] if len(row) > 21 else None
        if dwarf_id is None and row[20]:
            try:
                r = conn.cursor().execute("SELECT dwarf_id FROM BackupDrive WHERE id=?", (row[20],)).fetchone()
                if r: dwarf_id = r[0]
            except Exception:
                pass

        if dwarf_name and dwarf_name not in dwarf_names_seen:
            dwarf_names_seen.append(dwarf_name)

        # Resolve the expected full session path the same way the rest of
        # the app does (get_Backup_fullpath: location + file_path, with a
        # local-Dwarf fallback via dwarf_id). No approximate fallback to
        # session_dir/backup_location: if the drive isn't reachable, we keep
        # the real expected path and report it as unreachable instead of
        # silently substituting a wrong/partial path.
        full_dir = ""
        if file_path:
            try:
                location = row_location or backup_location
                full_file_path = (get_Backup_fullpath(conn, location, "", file_path, dwarf_id, skip_offline=True)
                                  or os.path.join(location, file_path))   # network drive not answering
                full_dir = os.path.dirname(full_file_path)
            except Exception as e:
                print(f"[siril_megastack_json] get_Backup_fullpath error: {e}")
        if not full_dir:
            full_dir = session_dir or ""

        path_accessible = not network_drive_offline(full_dir) and os.path.isdir(full_dir)
        if not path_accessible:
            unreachable_sessions.append({"session_name": os.path.basename(session_dir or ""), "session_dir": full_dir})
        print(f"[siril_megastack_json] session={os.path.basename(session_dir or '')} full_dir={full_dir} accessible={path_accessible}")

        # Collect light files
        lights = []
        panels_missing_stack = []  # only used in stacked_panels mode
        is_mosaic = "_MOSAIC_" in str(full_dir).upper()
        if path_accessible:
            if stack_mode == "stacked_panels":
                # Use the already-stacked FITS instead of raw lights.
                # Darks/bias/flats were already applied when the file was
                # stacked at capture time, so we don't need to look them
                # up again for this session.
                if is_mosaic:
                    # One stacked FITS per panel sub-folder.
                    for panel_dir in sorted(Path(full_dir).iterdir()):
                        if panel_dir.is_dir():
                            panel_stacked = sorted(panel_dir.glob("stacked*.fits"))
                            if panel_stacked:
                                lights.append(str(panel_stacked[0]))
                            else:
                                panels_missing_stack.append(panel_dir.name)
                else:
                    # Normal (single-panel) session: one stacked FITS
                    # directly in the session folder.
                    session_stacked = sorted(Path(full_dir).glob("stacked*.fits"))
                    if session_stacked:
                        lights.append(str(session_stacked[0]))
                    else:
                        panels_missing_stack.append(os.path.basename(full_dir))
            else:
                fits_files = []
                if is_mosaic:
                    for panel_dir in sorted(Path(full_dir).iterdir()):
                        if panel_dir.is_dir():
                            for ext in (".fits",".fit",".fts",".FIT",".FITS",".FTS"):
                                fits_files.extend(panel_dir.glob(f"*{ext}"))
                else:
                    for ext in (".fits",".fit",".fts",".FIT",".FITS",".FTS"):
                        fits_files.extend(Path(full_dir).glob(f"*{ext}"))
                for f in sorted(set(fits_files)):
                    n = f.name.lower()
                    if not any(n.startswith(x) for x in _NOT_LIGHTS):
                        lights.append(str(f))

                # No raw lights found (e.g. a RESTACKED_ session that was
                # already stacked at capture time and only has the final
                # stacked*.fits result): use that stacked FITS as this
                # session's single "light" so it still contributes to the
                # Megastack instead of being silently dropped.
                if not lights:
                    stacked_fits = sorted(Path(full_dir).glob("stacked*.fits"))
                    if stacked_fits:
                        lights.append(str(stacked_fits[0]))

            if panels_missing_stack:
                print(f"[siril_megastack_json] session={os.path.basename(session_dir or '')} "
                      f"stack_mode=stacked_panels: no stacked*.fits found for panel(s): {panels_missing_stack}")

        used_stacked_panels_mode = (
            path_accessible and stack_mode == "stacked_panels" and bool(lights)
        )

        # Find matching darks for this session — skipped when we're using
        # the already-stacked FITS (per panel, or the session's own single
        # stacked file), since darks/bias/flats were already applied at
        # capture time.
        if used_stacked_panels_mode:
            dark_result = {"status": "not_needed", "files": [], "count": 0,
                            "temp_match": False, "library": None}
        else:
            dark_result = find_matching_darks(
                conn, dwarf_id,
                parse_exposure(f"{exp_time}s") if exp_time else 0,
                int(gain) if gain else 0,
                binning,
                int(min_temp) if min_temp is not None else None,
                int(max_temp) if max_temp is not None else None,
                cam_name="cam_1" if "_WIDE_" in str(session_dir or "").upper() else "cam_0",
                session_date=row[7],
                session_firmware=folder_firmware(full_dir) if path_accessible else None,
                raw_scans=raw_scans,
            )

        is_pre_stacked = (
            used_stacked_panels_mode
            or str(os.path.basename(session_dir or "")).startswith("RESTACKED_")
            or (path_accessible and not lights and bool(
                list(Path(full_dir).glob("stacked*.fits")) if full_dir else []
            ))
        )

        groups[ir_filter].append({
            "session_dir":     full_dir,
            "session_name":    os.path.basename(session_dir or ""),
            "date":            str(row[7]) if row[7] else "",
            "dwarf":           dwarf_name,
            "exp_s":           parse_exposure(f"{exp_time}s") if exp_time else 0,
            "gain":            int(gain) if gain else 0,
            "binning":         binning,
            "shots_stacked":   int(stacks) if stacks else 0,
            "min_temp":        int(min_temp) if min_temp is not None else None,
            "max_temp":        int(max_temp) if max_temp is not None else None,
            "ra":              _coordinate(ra, is_ra=True),
            "dec":             _coordinate(dec),
            "pre_stacked":     is_pre_stacked,
            "is_mosaic":       is_mosaic,
            "path_accessible": path_accessible,
            "lights":          lights,
            "darks": {
                "status":     dark_result["status"],
                "files":      dark_result["files"],
                "count":      dark_result["count"],
                "temp_match": dark_result["temp_match"],
                "library":    dark_result["library"],
                "legacy":     dark_result.get("legacy", False),
            },
        })

    filter_names = list(groups.keys())
    single_filter = len(filter_names) == 1

    # Warn (non-blocking) when a single filter group mixes sessions from
    # different Dwarf devices — dark/bias/flat matching is already done
    # per-session above and remains correct, but this is useful to surface
    # since it affects how lights from that group should be interpreted.
    for flt, sessions in groups.items():
        flt_dwarfs = {s["dwarf"] for s in sessions if s["dwarf"]}
        if len(flt_dwarfs) > 1:
            print(f"[siril_megastack_json] WARNING: filter '{flt}' mixes sessions from multiple Dwarf devices: {sorted(flt_dwarfs)}")

    # Determine combination strategy based on known Dwarf filters:
    # Astro (LP broadband), Dual-Band (Ha+OIII narrowband), UV/IR Cut (full color)
    combination_hint = None
    if not single_filter:
        fl_set = {f.lower().strip() for f in filter_names}
        has_dualband  = any("dual" in f or "duo" in f for f in fl_set)
        has_astro     = any(f in ("astro", "lp") for f in fl_set)
        has_uvir      = any("uv" in f or "ir" in f or f in ("clear", "none", "") for f in fl_set)

        if has_dualband and has_astro:
            # Dual-Band Ha+OIII + Astro LP → classic HaRGB or HOO
            combination_hint = "HaRGB"
        elif has_dualband and has_uvir:
            # Dual-Band + UV/IR Cut → HOO (Ha=R, OIII=G+B) — stars from UV/IR
            combination_hint = "HOO_stars"
        elif has_astro and has_uvir:
            # Astro LP + UV/IR Cut → simple RGB combine / luminance boost
            combination_hint = "RGB_combine"
        else:
            combination_hint = "manual"

    single_dwarf = len(dwarf_names_seen) <= 1

    return {
        "generated_by":    "Dwarfium Scope Archive",
        "generated_at":    _dt.now().strftime("%Y-%m-%d %H:%M:%S"),
        "type":            "megastack",
        "object":          target,
        "ra":              _coordinate(ra, is_ra=True),
        "dec":             _coordinate(dec),
        # Kept for backward compatibility with older Siril script versions
        # that only read this single root-level field. Prefer "dwarfs"
        # (and the per-session "dwarf" field) when multiple devices are mixed.
        "dwarf":           dwarf_names_seen[0] if dwarf_names_seen else "",
        "single_dwarf":    single_dwarf,
        "dwarfs":          dwarf_names_seen,
        "single_filter":   single_filter,
        "filters":         filter_names,
        "combination_hint": combination_hint,
        "stack_mode":      stack_mode,  # "raw" or "stacked_panels" — how mosaic panel lights were collected
        "step":             None,  # updated automatically by Dwarfium_archive_selector as processing progresses
        "unreachable_sessions": unreachable_sessions,
        "sessions_by_filter": {flt: sessions for flt, sessions in groups.items()},
    }


async def generate_siril_megastack_json_manual(conn, rows):
    """Generate a siril_megastack.json from ManualSession rows.

    Equivalent of generate_siril_megastack_json but for sessions coming from
    get_ObjectSelect_manual (Stellar Studio, Manual, or other external tools).

    All these sessions are already fully processed (calibrated + stacked +
    debayered), so every session gets pre_stacked=True and contributes a single
    FITS (stacked_fits_path, row[14]) rather than a folder of raw lights.

    Column index reference (get_ObjectSelect_manual):
        [0]  ManualSession.id
        [1]  ManualSession.session_name
        [2]  ManualSession.session_tag
        [3]  ManualSession.session_type        'Stellar Studio' | 'Manual' | ...
        [7]  ManualSession.dec
        [8]  ManualSession.ra
        [9]  ManualSession.exp_time
        [10] ManualSession.ircut               filter
        [11] ManualSession.maxTemp
        [12] ManualSession.minTemp
        [14] ManualSession.stacked_fits_path   ← the single pre-processed FITS
        [15] ManualSessionEntry.session_date
        [16] ManualSessionEntry.session_dir
        [20] display_name
        [21] ManualSessionEntry.backup_drive_id
        [22] ManualSessionEntry.dwarf_id
        [25] Dwarf.name
        [27] ManualSessionDrive.manualsession_dir
        [28] ManualSessionDrive.location
    """
    import os
    from api.dwarf_backup_fct import parse_exposure, get_Backup_fullpath
    from datetime import datetime as _dt
    from collections import defaultdict

    if not rows:
        return {}

    first  = rows[0]
    target = str(first[20] or first[1] or "Unknown")
    ra     = first[8]
    dec    = first[7]

    groups           = defaultdict(list)
    dwarf_names_seen = []
    unreachable_sessions = []

    for row in rows:
        session_name   = row[1]  or ""
        session_type   = row[3]  or "Manual"
        ir_filter      = row[10] or "Unknown"
        exp_time       = row[9]
        max_temp       = row[11]
        min_temp       = row[12]
        stacked_fits   = row[14]  # direct path to the pre-processed FITS
        session_date   = row[15]
        session_dir    = row[16] or ""
        dwarf_name     = row[25] or ""
        dwarf_id       = row[22]
        backup_drive_id = row[21]
        location       = row[28] or ""
        manualsession_dir = row[27] or ""

        # Resolve dwarf_id fallback
        if dwarf_id is None and backup_drive_id:
            try:
                r = conn.cursor().execute(
                    "SELECT dwarf_id FROM BackupDrive WHERE id=?", (backup_drive_id,)
                ).fetchone()
                if r:
                    dwarf_id = r[0]
            except Exception:
                pass

        if dwarf_name and dwarf_name not in dwarf_names_seen:
            dwarf_names_seen.append(dwarf_name)

        # Resolve the physical folder path
        # (ManualSessionDrive.manualsession_dir is the parent of all the sessions)
        if session_dir:
            full_dir = os.path.join(location, session_dir)
        elif manualsession_dir:
            full_dir = os.path.join(location, manualsession_dir)
        else:
            full_dir = ""

        # Resolve the stacked FITS path (a disconnected network drive isn't waited for)
        if stacked_fits and not network_drive_offline(stacked_fits) and os.path.isfile(stacked_fits):
            fits_path = stacked_fits
        elif stacked_fits and full_dir:
            fits_path = os.path.join(full_dir, os.path.basename(stacked_fits))
        else:
            fits_path = None

        path_accessible = bool(fits_path and not network_drive_offline(fits_path) and os.path.isfile(fits_path))
        if not path_accessible:
            unreachable_sessions.append({
                "session_name": session_name,
                "session_dir":  fits_path or full_dir,
            })

        groups[ir_filter].append({
            "session_dir":     full_dir,
            "session_name":    session_name,
            "session_type":    session_type,
            "date":            str(session_date) if session_date else "",
            "dwarf":           dwarf_name,
            "exp_s":           parse_exposure(f"{exp_time}s") if exp_time else 0,
            "gain":            0,   # not stored for manual sessions
            "binning":         1,
            "shots_stacked":   0,
            "min_temp":        int(float(min_temp)) if min_temp not in (None, "") else None,
            "max_temp":        int(float(max_temp)) if max_temp not in (None, "") else None,
            "ra":              _coordinate(ra, is_ra=True),
            "dec":             _coordinate(dec),
            "pre_stacked":     True,   # always — these are fully processed outputs
            "is_mosaic":       False,  # manual sessions are single-frame stacks
            "path_accessible": path_accessible,
            "lights":          [fits_path] if fits_path and path_accessible else [],
            "darks": {
                "status": "none", "files": [], "count": 0,
                "temp_match": False, "library": None,
            },
        })

    filter_names  = list(groups.keys())
    single_filter = len(filter_names) == 1
    single_dwarf  = len(dwarf_names_seen) <= 1

    # Combination hint — same logic as backup megastack
    fl_set = {f.lower().strip() for f in filter_names}
    has_dualband = any("dual" in f or "duo" in f for f in fl_set)
    has_astro    = any(f in ("astro", "lp") for f in fl_set)
    has_uvir     = any("uv" in f or "ir" in f or f in ("clear", "none", "") for f in fl_set)
    has_ha       = any("ha" in f or "h-alpha" in f for f in fl_set)
    has_oiii     = any("oiii" in f or "o3" in f for f in fl_set)

    if single_filter:
        combination_hint = None
    elif has_dualband and has_astro:
        combination_hint = "HaRGB"
    elif has_dualband and has_uvir:
        combination_hint = "HOO_stars"
    elif has_ha and has_oiii and has_astro:
        combination_hint = "HaRGB"
    elif len(filter_names) > 1 and has_astro:
        combination_hint = "RGB_combine"
    else:
        combination_hint = "manual"

    return {
        "generated_by":    "Dwarfium Scope Archive",
        "generated_at":    _dt.now().strftime("%Y-%m-%d %H:%M:%S"),
        "type":            "megastack",
        "source":          "manual",  # distinguishes from backup megastack
        "object":          target,
        "ra":              _coordinate(ra, is_ra=True),
        "dec":             _coordinate(dec),
        "dwarf":           dwarf_names_seen[0] if dwarf_names_seen else "",
        "single_dwarf":    single_dwarf,
        "dwarfs":          dwarf_names_seen,
        "single_filter":   single_filter,
        "filters":         filter_names,
        "combination_hint": combination_hint,
        "step":            None,
        "unreachable_sessions": unreachable_sessions,
        "sessions_by_filter": {flt: sessions for flt, sessions in groups.items()},
    }


def get_or_create_ManualSessionDrive(conn: sqlite3.Connection, location: str, name: str = None, description: str = None, manualsession_dir: str = None, backup_drive_id: int = None):
    try:
        # Try to fetch existing ID first
        row = conn.execute("SELECT id FROM ManualSessionDrive WHERE location = ?", (location,)).fetchone()
        if row:
            # Row already exists — update backup_drive_id in case it changed after
            # a DB wipe + rescan (the FK was SET NULL but the drive is back)
            if backup_drive_id is not None:
                conn.execute(
                    "UPDATE ManualSessionDrive SET backup_drive_id = ? WHERE id = ?",
                    (backup_drive_id, row[0])
                )
                commit_db(conn)
            return row[0]

        # Insert new one
        cursor = conn.execute("""
            INSERT INTO ManualSessionDrive (location, name, description, manualsession_dir, backup_drive_id)
            VALUES (?, ?, ?, ?, ?)
        """, (location, name, description, manualsession_dir, backup_drive_id))
        commit_db(conn)
        return cursor.lastrowid

    except Exception as e:
        print(f"[DB ERROR] Failed to get or create ManualSessionDrive: {e}")
        return None



def write_missing_shotsInfo(conn) -> dict:
    """
    One-shot utility: write shotsInfo.json into every ManualSession folder
    that does not already have one.
    Returns {"written": N, "skipped": N, "errors": N}
    """
    import json as _json

    written = skipped = errors = 0

    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT
                ms.session_name, ms.session_tag, ms.session_type,
                ms.dec, ms.ra, ms.description,
                mse.session_dir, mse.session_date, mse.backup_entry_id,
                bd.location AS backup_drive_location,
                bd.astronomy_dir,
                d.name AS dwarf_name,
                be.session_dir AS backup_session_dir
            FROM ManualSession ms
            JOIN ManualSessionEntry mse ON mse.manual_session_id = ms.id
            LEFT JOIN BackupDrive bd ON bd.id = mse.backup_drive_id
            LEFT JOIN Dwarf d        ON d.id  = mse.dwarf_id
            LEFT JOIN BackupEntry be ON be.id = mse.backup_entry_id
        """)
        rows = cursor.fetchall()

        for (session_name, session_tag, session_type,
             dec, ra, description,
             session_dir, session_date, backup_entry_id,
             backup_drive_location, astronomy_dir,
             dwarf_name, backup_session_dir) in rows:

            if not session_dir or not os.path.isdir(session_dir):
                skipped += 1
                continue

            shots_path = os.path.join(session_dir, "shotsInfo.json")
            if os.path.isfile(shots_path):
                skipped += 1
                continue

            norm_sd = os.path.normpath(session_dir)
            if session_tag:
                manualsession_dir = os.path.normpath(os.path.dirname(os.path.dirname(norm_sd)))
            else:
                manualsession_dir = os.path.normpath(os.path.dirname(norm_sd))

            try:
                shots_info = {
                    "session_name":          session_name          or "",
                    "session_tag":           session_tag           or "",
                    "session_type":          session_type          or "",
                    "session_dir":           session_dir           or "",
                    "backup_drive_location": backup_drive_location or "",
                    "manualsession_dir":     manualsession_dir,
                    "dwarf_name":            dwarf_name            or "",
                    "backup_session_dir":    backup_session_dir    or "",
                    "session_date":          str(session_date) if session_date else "",
                    "dec":                   dec         or "",
                    "ra":                    ra          or "",
                    "description":           description or "",
                }
                with open(shots_path, "w", encoding="utf-8") as f:
                    _json.dump(shots_info, f, indent=2, ensure_ascii=False)
                written += 1
            except Exception as e:
                print(f"[DB ERROR] write_missing_shotsInfo: failed for '{session_name}': {e}")
                errors += 1

    except Exception as outer_e:
        print(f"[DB ERROR] write_missing_shotsInfo outer failure: {outer_e}")
        errors += 1

    print(f"[INFO] write_missing_shotsInfo — written={written}, skipped={skipped}, errors={errors}")
    return {"written": written, "skipped": skipped, "errors": errors}


def rebuild_manual_session_entries(conn: sqlite3.Connection) -> dict:
    """
    Reconstruct orphaned ManualSessionEntry rows after a DB wipe + backup rescan.

    Strategy
    --------
    After a full DB reset, BackupDrive rows are rebuilt by the backup scanner with
    new primary key ids.  ManualSession rows survive untouched (they hold all
    metadata), but every ManualSessionEntry is gone because its FK targets no
    longer exist.

    ManualSessionDrive is the anchor: it stores the physical location of every
    backup drive that has ever hosted a manual session, independently of BackupDrive.
    For each ManualSession that has no ManualSessionEntry, this function:

      1. Finds which ManualSessionDrive owns the session by prefix-matching
         ManualSession.stacked_fits_path / jpeg_path against ManualSessionDrive.location.
      2. Re-links ManualSessionDrive.backup_drive_id to the new BackupDrive row
         (matched by location).
      3. Looks up the matching BackupEntry by session_dir (optional link).
      4. Re-creates the AstroObject from stored RA/Dec/description.
      5. Inserts the ManualSessionEntry.

    Returns a dict:
        {
            "rebuilt":  int,   # entries successfully created
            "skipped":  int,   # ManualSessions with no matching drive on disk
            "errors":   int,   # unexpected failures
        }
    """
    from api.dwarf_backup_fct import MANUAL, UNKNOWN

    rebuilt = 0
    skipped = 0
    errors  = 0

    try:
        cursor = conn.cursor()

        # ── Step 1: find all ManualSessions with no entry at all ──────────────
        cursor.execute("""
            SELECT
                ms.id,
                ms.session_name,
                ms.session_tag,
                ms.session_type,
                ms.dec,
                ms.ra,
                ms.description,
                ms.jpeg_path,
                ms.stacked_fits_path,
                ms.stacked_png_path
            FROM ManualSession ms
            WHERE NOT EXISTS (
                SELECT 1 FROM ManualSessionEntry mse
                WHERE mse.manual_session_id = ms.id
            )
        """)
        orphans = cursor.fetchall()

        if not orphans:
            print("[INFO] rebuild_manual_session_entries: no orphaned ManualSession rows found.")
            return {"rebuilt": 0, "skipped": 0, "errors": 0}

        print(f"[INFO] rebuild_manual_session_entries: {len(orphans)} orphaned ManualSession(s) to process.")

        # ── Step 2: load ManualSessionDrive rows for prefix matching ──────────
        # Longest location prefix wins — order DESC by length
        cursor.execute("""
            SELECT id, location, manualsession_dir, backup_drive_id
            FROM ManualSessionDrive
            ORDER BY LENGTH(location) DESC
        """)
        drives = cursor.fetchall()

        # ── Step 3: re-link ManualSessionDrive → new BackupDrive ids ──────────
        # BackupDrive was rebuilt by the scanner with new ids; re-match by location
        cursor.execute("SELECT id, location FROM BackupDrive")
        backup_drives = {os.path.normpath(loc): bid for bid, loc in cursor.fetchall() if loc}

        for msd_id, msd_location, msd_dir, old_bd_id in drives:
            norm = os.path.normpath(msd_location)
            new_bd_id = backup_drives.get(norm)
            if new_bd_id and new_bd_id != old_bd_id:
                cursor.execute(
                    "UPDATE ManualSessionDrive SET backup_drive_id = ? WHERE id = ?",
                    (new_bd_id, msd_id)
                )
                print(f"[INFO] ManualSessionDrive id={msd_id}: backup_drive_id updated "
                      f"{old_bd_id} → {new_bd_id}")

        commit_db(conn)

        # Reload drives with updated backup_drive_id values
        cursor.execute("""
            SELECT id, location, manualsession_dir, backup_drive_id
            FROM ManualSessionDrive
            ORDER BY LENGTH(location) DESC
        """)
        drives = cursor.fetchall()

        # ── Step 4: ensure the Manual astro_group exists ──────────────────────
        astro_group_id, _ = insert_astro_group(conn, MANUAL)

        # ── Step 5: process each orphan ───────────────────────────────────────
        for (ms_id, session_name, session_tag, session_type,
             dec, ra, description, jpeg_path,
             stacked_fits_path, stacked_png_path) in orphans:

            try:
                # Find the ManualSessionDrive whose location is a prefix of any
                # stored file path. Try jpeg first, then fits, then png.
                reference_paths = [p for p in (jpeg_path, stacked_fits_path, stacked_png_path) if p]

                matched_msd = None
                for msd_id, msd_location, msd_dir, msd_bd_id in drives:
                    norm_loc = os.path.normpath(msd_location)
                    for ref in reference_paths:
                        if os.path.normpath(ref).startswith(norm_loc):
                            matched_msd = (msd_id, msd_location, msd_dir, msd_bd_id)
                            break
                    if matched_msd:
                        break

                if not matched_msd:
                    print(f"[WARN] rebuild: no ManualSessionDrive matched "
                          f"ManualSession '{session_name}' (id={ms_id}) — skipped.")
                    skipped += 1
                    continue

                msd_id, msd_location, msd_dir, backup_drive_id = matched_msd

                # Reconstruct session_dir from manualsession_dir / name [/ tag]
                session_dir = os.path.join(msd_dir, session_name)
                if session_tag:
                    session_dir = os.path.join(session_dir, session_tag)
                session_dir = os.path.normpath(session_dir)

                if not os.path.isdir(session_dir):
                    print(f"[WARN] rebuild: session folder not found on disk: "
                          f"'{session_dir}' — skipped.")
                    skipped += 1
                    continue

                # dwarf_id comes from the BackupDrive (one drive → one Dwarf)
                cursor.execute(
                    "SELECT dwarf_id FROM BackupDrive WHERE id = ?",
                    (backup_drive_id,)
                )
                bd_row = cursor.fetchone()
                dwarf_id = bd_row[0] if bd_row else None

                # Try to find a matching BackupEntry by session_dir basename
                session_dirname = os.path.basename(
                    os.path.dirname(session_dir) if session_tag else session_dir
                )
                cursor.execute("""
                    SELECT id FROM BackupEntry
                    WHERE backup_drive_id = ?
                      AND session_dir LIKE ?
                    LIMIT 1
                """, (backup_drive_id, f"%{session_dirname}%"))
                be_row = cursor.fetchone()
                backup_entry_id = be_row[0] if be_row else None

                # Re-create or retrieve the AstroObject
                astro_object_id = None
                obj_name = description or session_name
                if obj_name:
                    is_unknown = obj_name.lower() in (UNKNOWN.lower(), "unknown")
                    astro_object_id, _ = insert_astro_object(
                        conn, obj_name, is_unknown, dec, ra
                    )

                # Insert the ManualSessionEntry
                session_dt_str = datetime.now().isoformat(sep=' ', timespec='seconds')
                insert_ManualSessionEntry(
                    conn,
                    manual_session_id       = ms_id,
                    backup_drive_id         = backup_drive_id,
                    dwarf_id                = dwarf_id,
                    astro_object_id         = astro_object_id,
                    backup_entry_id         = backup_entry_id,
                    session_dt_str          = session_dt_str,
                    session_dir             = session_dir,
                    astro_group_id          = astro_group_id,
                    manual_session_drive_id = msd_id,
                )

                print(f"[INFO] rebuild: ManualSessionEntry created for "
                      f"'{{session_name}}' (tag='{{session_tag}}', "
                      f"backup_drive_id={{backup_drive_id}}).")
                rebuilt += 1

            except Exception as inner_e:
                print(f"[DB ERROR] rebuild: failed for ManualSession id={{ms_id}}: {{inner_e}}")
                errors += 1

    except Exception as outer_e:
        print(f"[DB ERROR] rebuild_manual_session_entries: outer failure: {{outer_e}}")
        errors += 1

    print(f"[INFO] rebuild_manual_session_entries complete — "
          f"rebuilt={{rebuilt}}, skipped={{skipped}}, errors={{errors}}")
    return {{"rebuilt": rebuilt, "skipped": skipped, "errors": errors}}


#########################
# Astro Object functions
#########################

def get_astro_objects(conn: sqlite3.Connection):
    placeholders = ', '.join(['?'] * len(DEFAULT_GROUP_NAMES))  # → "?, ?, ?"
    query = f'''
        SELECT id, name, description, dso_id 
        FROM AstroObject 
        WHERE name NOT IN ({placeholders})
    '''
    with conn:
        return conn.execute(query, DEFAULT_GROUP_NAMES).fetchall()

def get_astro_object_by_id(conn: sqlite3.Connection, object_id: int):
    """Return a single AstroObject row (id, name, description, dso_id) by id."""
    with conn:
        return conn.execute(
            "SELECT id, name, description, dso_id FROM AstroObject WHERE id = ?",
            (object_id,)
        ).fetchone()

def get_astro_object_description(conn: sqlite3.Connection, object_id=None):
    with conn:
        result = conn.execute('SELECT description FROM AstroObject Where id = ? ', (object_id,)).fetchone()
        return result[0] if result else None

def get_astro_object_coords(conn: sqlite3.Connection, object_id=None):
    """(name, ra, dec) of an AstroObject, None when not found."""
    try:
        return conn.execute("SELECT name, ra, dec FROM AstroObject WHERE id = ?", (object_id,)).fetchone()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch astro object coords {object_id}: {e}")
        return None

def get_astro_object_groupId(conn: sqlite3.Connection, name):
    with conn:
        result = conn.execute('SELECT id FROM AstroObject Where name = ? and is_group = True', (name,)).fetchone()
        return result[0] if result else None

def update_astro_object_name(conn: sqlite3.Connection, object_id=None, newName=None):
    try:
        with conn:
            if newName:
                cursor = conn.execute("SELECT id FROM AstroObject WHERE id = ?", (object_id,))
                row = cursor.fetchone()
                if row:
                    conn.execute('UPDATE AstroObject SET name=? WHERE id=?', (newName, object_id))
                    return True
                else:
                    print("Error Update no Data : update_astro_object_name")
                    return False
            else: 
                return False

    except Exception as e:
        print(f"[DB ERROR] Failed to update astro object {newName}: {e}")
        return False

def update_astro_object_description(conn: sqlite3.Connection, object_id=None, description=None):
    try:
        with conn:
            if description:
                cursor = conn.execute("SELECT id FROM AstroObject WHERE id = ?", (object_id,))
                row = cursor.fetchone()
                if row:
                    conn.execute('UPDATE AstroObject SET description=? WHERE id=?', (description, object_id))
                    return True
                else:
                    print("Error Update no Data : update_astro_object_description")
                    return False
            else: 
                return False

    except Exception as e:
        print(f"[DB ERROR] Failed to update astro object {name}: {e}")
        return False

def update_astro_object_coord(conn: sqlite3.Connection, astro_id, dec, ra):
    try:
        if astro_id:
            # Check if the object exists
            cursor = conn.execute("SELECT id FROM AstroObject WHERE id = ?", (astro_id,))
            row = cursor.fetchone()
            if row:
                # Now perform the update
                update_cursor = conn.execute(
                    'UPDATE AstroObject SET dec = ?, ra = ? WHERE id = ?',
                    (dec, ra, astro_id)
                )
                if update_cursor.rowcount > 0:
                    commit_db(conn)
                    return astro_id, True  # return the ID updated
                else:
                    print("[WARN] Update skipped: no change or row not found.")
                    return astro_id, False
        return None, False

    except Exception as e:
        print(f"[DB ERROR] Failed to update astro object ID {astro_id}: {e}")
        return None, False

def values_differ(a, b):
    return (a is None) != (b is None) or (a != b and a is not None and b is not None)

def insert_astro_object(conn: sqlite3.Connection, name=None, unknown=False, dec=None, ra=None):
    try:
        if name:
            query = "SELECT id, dec, ra FROM AstroObject WHERE is_group = False AND name = ?"
            params = [name]

            if unknown:
                if dec is None:
                    query += " AND dec IS NULL"
                else:
                    query += " AND dec = ?"
                    params.append(dec)

                if ra is None:
                    query += " AND ra IS NULL"
                else:
                    query += " AND ra = ?"
                    params.append(ra)

            cursor = conn.execute(query, tuple(params))
            row = cursor.fetchone()
            if row:
                astro_id, existing_dec, existing_ra = row

                # Convert for comparison
                if values_differ(dec, existing_dec) or values_differ(ra, existing_ra):
                    update_astro_object_coord(conn, astro_id, dec, ra)

                return astro_id , False
            else:
                cursor = conn.execute("INSERT INTO AstroObject (name, dec, ra, description, is_group) VALUES (?, ?, ?, ?, ?)", (name, dec, ra, "", False))
                if cursor.rowcount > 0:
                    commit_db(conn)
                    return cursor.lastrowid , True
                else:
                    print("Error Insert ignored : insert_astro_object")
                    return None, False
        else: 
            return None, False

    except Exception as e:
        print(f"[DB ERROR] Failed to insert astro object {name}: {e}")
        return None, False

def clear_astro_object(conn: sqlite3.Connection, astro_id = None):
    try:
        if astro_id:
            # Check if the object exists
            cursor = conn.execute("SELECT id FROM AstroObject WHERE id = ?", (astro_id,))
            row = cursor.fetchone()
            if row:

                conn.execute(
                    "UPDATE AstroObject SET dso_id = NULL, description = '' WHERE id = ?",
                    (astro_id,)
                )
                commit_db(conn)

    except Exception as e:
        print(f"[DB ERROR] Failed to clear astro object {astro_id}: {e}")
        return None, False

##########################
# Default group functions
##########################

def insert_default_groups(conn: sqlite3.Connection):
    """Ensure default groups are in DB and store their IDs in DEFAULT_GROUP_IDS."""
    for name in DEFAULT_GROUP_NAMES:
        group_id, _ = insert_astro_group(conn, name)
        if group_id:
            DEFAULT_GROUP_IDS[name] = group_id
        else:
            print(f"[WARN] Could not insert or fetch group: {name}")

def get_default_group_id(name: str):
    """Get the ID of a default group by name."""
    return DEFAULT_GROUP_IDS.get(name)

def get_default_groups(conn: sqlite3.Connection):
    """The default groups (Unknown / MOSAIC_Unknown / Manual) as rows
    (id, name, description), ordered by name."""
    try:
        placeholders = ', '.join(['?'] * len(DEFAULT_GROUP_NAMES))
        return conn.execute(
            f"SELECT id, name, description FROM AstroObject "
            f"WHERE is_group = 1 AND name IN ({placeholders}) ORDER BY name",
            DEFAULT_GROUP_NAMES).fetchall()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch default groups: {e}")
        return []

def insert_astro_group(conn: sqlite3.Connection, name=None):
    try:
        if name:
            cursor = conn.execute("SELECT id FROM AstroObject WHERE is_group = True and name = ?", (name,))
            row = cursor.fetchone()
            if row:
                 return row[0] , False
            else:
                cursor = conn.execute("INSERT INTO AstroObject (name, description, is_group) VALUES (?, ?, ?)", (name, "", True))
                if cursor.rowcount > 0:
                    commit_db(conn)
                    return cursor.lastrowid , True
                else:
                    print("Error Insert ignored : insert_astro_group")
                    return None, False
        else: 
            return None, False

    except Exception as e:
        print(f"[DB ERROR] Failed to insert astro group {name}: {e}")
        return None, None

def get_dso_image_cache_row(conn: sqlite3.Connection, catalog_id):
    """Cached Wikipedia / Commons image of a DSO (DsoImageCache): (catalog_id,
    status, thumb_url, file_page_url, artist, license_short_name, credit,
    fetched_at); None when nothing cached."""
    try:
        return conn.execute(
            "SELECT catalog_id, status, thumb_url, file_page_url, artist, "
            "license_short_name, credit, fetched_at "
            "FROM DsoImageCache WHERE catalog_id = ?",
            (catalog_id,),
        ).fetchone()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch DSO image cache for {catalog_id}: {e}")
        return None

def upsert_dso_image_cache(conn: sqlite3.Connection, row: dict) -> bool:
    """Stores a DSO image lookup (row: the DsoImageCache columns by name)."""
    try:
        conn.execute(
            """
            INSERT INTO DsoImageCache
                (catalog_id, status, thumb_url, file_page_url, artist, license_short_name, credit, fetched_at)
            VALUES (:catalog_id, :status, :thumb_url, :file_page_url, :artist, :license_short_name, :credit, :fetched_at)
            ON CONFLICT(catalog_id) DO UPDATE SET
                status = excluded.status,
                thumb_url = excluded.thumb_url,
                file_page_url = excluded.file_page_url,
                artist = excluded.artist,
                license_short_name = excluded.license_short_name,
                credit = excluded.credit,
                fetched_at = excluded.fetched_at
            """,
            row,
        )
        commit_db(conn)
        return True
    except Exception as e:
        print(f"[DB ERROR] Failed to store DSO image cache for {row.get('catalog_id')}: {e}")
        return False

################
# DSO functions
################

def get_dso_name(conn: sqlite3.Connection, dso_id):
    with conn:
        result = conn.execute('SELECT designation FROM DsoCatalog WHERE id = ?', (dso_id,)).fetchone()
        return result[0] if result else None

def get_dso_registered(conn: sqlite3.Connection, dso_id):
    with conn:
        result = conn.execute('SELECT id, designation, displayName, constellation, type, size, magnitude FROM DsoCatalog WHERE id = ?', (dso_id,)).fetchone()
        return result if result else None

def get_dso_registered_by_designation(conn: sqlite3.Connection, designation):
    with conn:
        result = conn.execute('SELECT id FROM DsoCatalog WHERE designation = ?', (designation,)).fetchone()
        return result[0] if result else None

def get_dso_filtered(conn: sqlite3.Connection, search='', constellation=None, dso_type=None):
    query = 'SELECT id, designation, displayName, constellation, type FROM DsoCatalog WHERE 1=1'
    params = []
    if search:
        query += ' AND (designation LIKE ? OR displayName LIKE ? OR constellation LIKE ? OR type LIKE ?)'
        s = f'%{search}%'
        params.extend([s, s, s, s])
    if constellation:
        query += ' AND constellation = ?'
        params.append(constellation)
    if dso_type:
        query += ' AND type = ?'
        params.append(dso_type)
    query += ' ORDER BY designation'
    with conn:
        return conn.execute(query, params).fetchall()

def update_astro_object_dso(conn: sqlite3.Connection, astro_id, dso_id, description):
    with conn:
        dso = conn.execute('SELECT displayName, constellation, type, size, magnitude FROM DsoCatalog WHERE id = ?', (dso_id,)).fetchone()
        if dso:
            displayName, constellation, type_, size, mag = dso
            descriptionDB = f"{displayName.split(',')[0].strip()} ({type_}) in {constellation}, size: {size or 'N/A'}, mag: {mag or 'N/A'}"
            if not description :
                description = descriptionDB
            conn.execute('UPDATE AstroObject SET dso_id=?, description=? WHERE id=?', (dso_id, description, astro_id))
            commit_db(conn)

def get_dso_description(conn: sqlite3.Connection, dso_id):
    with conn:
        dso = conn.execute('SELECT displayName, constellation, type, size, magnitude FROM DsoCatalog WHERE id = ?', (dso_id,)).fetchone()
        if dso:
            displayName, constellation, type_, size, mag = dso
            description = f"{displayName.split(',')[0].strip()} ({type_}) in {constellation}, size: {size or 'N/A'}, mag: {mag or 'N/A'}"
            return description
        else:
            return None

def export_associations(conn: sqlite3.Connection):
    rows = []
    with conn:
        data = conn.execute('''
            SELECT ao.id, ao.name, ao.description, d.designation, d.displayName
            FROM AstroObject ao
            LEFT JOIN DsoCatalog d ON ao.dso_id = d.id
            ORDER BY ao.id
        ''').fetchall()
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(['AstroObject ID', 'Name', 'Description', 'DSO Designation', 'DSO Display Name'])
    writer.writerows(data)
    output.seek(0)
    return output.read()


def delete_astro_object(conn: sqlite3.Connection, astro_object_id: int) -> bool:
    """Delete an AstroObject and cascade to BackupEntry references."""
    try:
        conn.execute("DELETE FROM AstroObject WHERE id = ?", (astro_object_id,))
        conn.commit()
        return True
    except Exception as e:
        print(f"[DB ERROR] delete_astro_object: {e}")
        return False

def load_catalog_data(conn: sqlite3.Connection):

    try:
        placeholders = ', '.join(['?'] * len(DEFAULT_GROUP_NAMES))
        rows = conn.execute(f"""
            SELECT AO.id, AO.name, AO.description,
                   COALESCE(DSO.designation, '') AS dso_name, AO.is_group
            FROM AstroObject AO
            LEFT JOIN DsoCatalog DSO ON AO.dso_id = DSO.id
            WHERE AO.name NOT IN ({placeholders})
            ORDER BY AO.name
        """, DEFAULT_GROUP_NAMES).fetchall()

        return rows

    except Exception as e:
        print(f"[DB ERROR] load_catalog_data: {e}")
        return []

########################
# MTP DEVICES functions
########################

def device_exists_in_db(conn: sqlite3.Connection, mtp_drive_id):
    try:
        exists = False
        if mtp_drive_id:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM MtpDevices WHERE mtp_drive_id = ?", (mtp_drive_id,))
            exists = cursor.fetchone() is not None
        return exists
    except Exception as e:
        print(f"[DB ERROR] Failed to insert device_exists_in_db: {e}")
        return False

# Add MTP Device to Database
def add_mtp_device_to_db(conn: sqlite3.Connection, device_name, mtp_drive_id):
    try:
        if device_name:
            cursor = conn.cursor()
            conn.execute("SELECT id FROM MtpDevices WHERE device_name = ?", (device_name,))
            row = cursor.fetchone()
            if row:
                 return True
            else:
                cursor.execute("INSERT INTO MtpDevices (device_name, mtp_drive_id) VALUES (?, ?)", (device_name, mtp_drive_id))
                commit_db(conn)
                return True
    except Exception as e:
        print(f"[DB ERROR] Failed to insert add_mtp_device_to_db: {e}")
        return False

def get_mtp_devices(conn: sqlite3.Connection):
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM MtpDevices")
        return cursor.fetchall()
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch MtpDevices: {e}")
        return []

def get_mtp_device(conn: sqlite3.Connection, mtp_id):
    try:
        if mtp_id:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM MtpDevices where id = ?", (mtp_id,))
            result = cursor.fetchall()  # Fetch all results as a list
            return result if result else []  # Return list or empty list
        else: 
            return []
    except Exception as e:
        print(f"[DB ERROR] Failed to fetch MtpDevices: {e}")
        return []

#########################
# DwarfSessionsError
#########################

def insert_dwarf_session_error(conn: sqlite3.Connection, dwarf_id, session_date, session_dir) -> bool:
    """
    Insert a Mosaic session in error (no stacked.jpg but shotsInfo.json present).
    Uses INSERT OR IGNORE on (dwarf_id, session_dir) — safe to call on every scan,
    never overwrites an existing REPAIRED status.
    Returns True if a new row was inserted.
    """
    try:
        session_dt_str = session_date.strftime("%Y-%m-%d %H:%M:%S.%f") if session_date else None
        cursor = conn.execute("""
            INSERT INTO DwarfSessionsError (dwarf_id, session_date, session_dir, status)
            VALUES (?, ?, ?, 'ERROR')
            ON CONFLICT(dwarf_id, session_dir) DO NOTHING
        """, (dwarf_id, session_dt_str, session_dir))
        if cursor.lastrowid:
            commit_db(conn)
            return True
        return False
    except Exception as e:
        print(f"[DB ERROR] insert_dwarf_session_error: {e}")
        return False


def update_dwarf_session_error_repaired(conn: sqlite3.Connection, dwarf_id, session_dir, session_dir_master) -> bool:
    """
    Mark a session error as REPAIRED and record the master session used.
    Called when a repairInfo.json is detected during scan.
    """
    try:
        cursor = conn.execute("""
            UPDATE DwarfSessionsError
            SET status = 'REPAIRED', session_dir_master = ?
            WHERE dwarf_id = ? AND session_dir = ?
        """, (session_dir_master, dwarf_id, session_dir))
        if cursor.rowcount > 0:
            commit_db(conn)
            return True
        return False
    except Exception as e:
        print(f"[DB ERROR] update_dwarf_session_error_repaired: {e}")
        return False


def get_dwarf_sessions_error(conn: sqlite3.Connection, dwarf_id, status=None) -> list:
    """
    Return sessions in error for a given Dwarf.
    Optionally filter by status ('ERROR', 'REPAIRED').
    """
    try:
        if status:
            rows = conn.execute("""
                SELECT id, dwarf_id, session_date, session_dir, session_dir_master, status
                FROM DwarfSessionsError
                WHERE dwarf_id = ? AND status = ?
                ORDER BY session_date DESC
            """, (dwarf_id, status)).fetchall()
        else:
            rows = conn.execute("""
                SELECT id, dwarf_id, session_date, session_dir, session_dir_master, status
                FROM DwarfSessionsError
                WHERE dwarf_id = ?
                ORDER BY session_date DESC
            """, (dwarf_id,)).fetchall()
        return rows if rows else []
    except Exception as e:
        print(f"[DB ERROR] get_dwarf_sessions_error: {e}")
        return []


def get_dwarf_session_error_by_dir(conn: sqlite3.Connection, dwarf_id, session_dir) -> dict | None:
    """
    Return a single DwarfSessionsError row by (dwarf_id, session_dir).
    Used in Explore to check if a session is a REPAIR.
    """
    try:
        row = conn.execute("""
            SELECT id, dwarf_id, session_date, session_dir, session_dir_master, status
            FROM DwarfSessionsError
            WHERE dwarf_id = ? AND session_dir = ?
        """, (dwarf_id, session_dir)).fetchone()
        if not row:
            return None
        return {
            "id": row[0],
            "dwarf_id": row[1],
            "session_date": row[2],
            "session_dir": row[3],
            "session_dir_master": row[4],
            "status": row[5],
        }
    except Exception as e:
        print(f"[DB ERROR] get_dwarf_session_error_by_dir: {e}")
        return None

# ─────────────────────────────────────────────────────────────────────────────
# SessionNotes API
# ─────────────────────────────────────────────────────────────────────────────

def get_session_note(conn, backup_entry_id=None, manual_session_id=None):
    """Return the SessionNote for a BackupEntry or ManualSession, or None."""
    if backup_entry_id:
        with conn:
            return conn.execute(
                "SELECT * FROM SessionNotes WHERE backup_entry_id=?",
                (backup_entry_id,)
            ).fetchone()
    elif manual_session_id:
        with conn:
            return conn.execute(
                "SELECT * FROM SessionNotes WHERE manual_session_id=?",
                (manual_session_id,)
            ).fetchone()
    return None


def save_session_note(conn, summary, note, location_id, moon_phase, seeing,
                      backup_entry_id=None, manual_session_id=None, note_id=None):
    """Create or update a SessionNote. Returns the note id."""
    with conn:
        if note_id:
            conn.execute("""
                UPDATE SessionNotes
                SET summary=?, note=?, location_id=?, moon_phase=?, seeing=?,
                    updated_at=datetime('now')
                WHERE id=?
            """, (summary, note, location_id, moon_phase, seeing, note_id))
            return note_id
        else:
            cur = conn.execute("""
                INSERT INTO SessionNotes
                    (backup_entry_id, manual_session_id, summary, note,
                     location_id, moon_phase, seeing)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (backup_entry_id, manual_session_id, summary, note,
                  location_id, moon_phase, seeing))
            return cur.lastrowid


def delete_session_note(conn, note_id):
    """Delete a SessionNote by id."""
    with conn:
        conn.execute("DELETE FROM SessionNotes WHERE id=?", (note_id,))


def get_backup_entry_id_by_dwarf_data(conn, dwarf_data_id):
    """Get BackupEntry.id from DwarfData.id.
    First tries direct link via BackupEntry.dwarf_data_id,
    then falls back via DwarfEntry.session_dir match."""
    with conn:
        # Direct link
        row = conn.execute(
            "SELECT id FROM BackupEntry WHERE dwarf_data_id=? LIMIT 1",
            (dwarf_data_id,)
        ).fetchone()
        if row:
            return row[0]

        # Fallback: DwarfEntry → session_dir → BackupEntry
        row = conn.execute("""
            SELECT BackupEntry.id
            FROM DwarfEntry
            JOIN BackupEntry ON BackupEntry.session_dir = DwarfEntry.session_dir
            WHERE DwarfEntry.dwarf_data_id = ?
            LIMIT 1
        """, (dwarf_data_id,)).fetchone()
        return row[0] if row else None


# ─────────────────────────────────────────────────────────────────────────────
# Sky position search
# ─────────────────────────────────────────────────────────────────────────────

def _angular_sep_deg(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    """Haversine angular separation in degrees (no astropy dependency)."""
    import math
    r = math.pi / 180
    d_dec = (dec2 - dec1) * r
    d_ra  = (ra2  - ra1)  * r
    a = math.sin(d_dec / 2) ** 2 +         math.cos(dec1 * r) * math.cos(dec2 * r) * math.sin(d_ra / 2) ** 2
    return 2 * math.asin(math.sqrt(min(a, 1.0))) / r


def get_Objects_by_sky_position(
    conn,
    ra_deg: float,
    dec_deg: float,
    radius_deg: float,
    backup_drive_id=None,
    dwarf_id=None,
    min_quality=None
) -> list:
    """
    Return objects in the same format as get_Objects_backup()
    — (astro_object_id, display_name, dso_id, is_group) —
    whose associated DwarfData.ra / DwarfData.dec fall within
    *radius_deg* of (ra_deg, dec_deg).

    SQL pre-filters with a bounding box, then Python applies
    the precise haversine check.
    """
    import math
    try:
        cursor = conn.cursor()

        # Bounding box in degrees (conservative — haversine handles precision)
        # DwarfData.ra is in HOURS → convert search coords to hours for SQL bbox
        ra_hours   = ra_deg / 15.0
        cos_dec    = math.cos(math.radians(dec_deg))
        ra_margin_h  = (radius_deg / max(cos_dec, 0.01)) / 15.0  # degrees → hours
        dec_margin   = radius_deg

        query = """
            SELECT DISTINCT
                AstroObject.id,
                AstroObject.name        AS display_name,
                AstroObject.dso_id,
                AstroObject.is_group,
                CAST(DwarfData.ra  AS REAL) AS ra_val,
                CAST(DwarfData.dec AS REAL) AS dec_val
            FROM AstroObject
            JOIN BackupEntry
                ON (AstroObject.id = BackupEntry.astro_object_id
                    OR AstroObject.id = BackupEntry.astro_group_id)
            JOIN DwarfData ON BackupEntry.dwarf_data_id = DwarfData.id
            LEFT JOIN SessionQuality ON BackupEntry.id = SessionQuality.backup_entry_id
            WHERE DwarfData.ra  IS NOT NULL
              AND DwarfData.dec IS NOT NULL
              AND CAST(DwarfData.dec AS REAL) BETWEEN ? AND ?
              AND (
                  ABS(CAST(DwarfData.ra AS REAL) - ?) <= ?
                  OR (? - CAST(DwarfData.ra AS REAL)) BETWEEN 0 AND ?
              )
        """
        params = [
            dec_deg - dec_margin, dec_deg + dec_margin,
            ra_hours, ra_margin_h,
            ra_hours + 24.0, ra_margin_h,  # wrap-around (near 24h)
        ]

        if backup_drive_id:
            query  += " AND BackupEntry.backup_drive_id = ?"
            params.append(backup_drive_id)
        if dwarf_id:
            query  += " AND BackupEntry.dwarf_id = ?"
            params.append(dwarf_id)
        if min_quality is not None:
            # Include sessions with score >= min_quality OR no score (NULL = unscored, keep visible)
            query += (" AND (SessionQuality.quality_score IS NULL OR SessionQuality.quality_score >= ?)")
            params.append(min_quality)

        cursor.execute(query, params)
        rows = cursor.fetchall()

        # Precise haversine filter
        # NOTE: DwarfData.ra is stored in HOURS (divided by 15 at scan time)
        # → convert to degrees before angular distance calculation
        result = []
        seen   = set()
        for row in rows:
            obj_id, name, dso_id, is_group, ra_val, dec_val = row
            if ra_val is None or dec_val is None:
                continue
            ra_val_deg = ra_val * 15.0  # hours → degrees
            sep = _angular_sep_deg(ra_deg, dec_deg, ra_val_deg, dec_val)
            if sep <= radius_deg and obj_id not in seen:
                seen.add(obj_id)
                result.append((obj_id, name, dso_id, is_group))

        result.sort(key=lambda x: x[1] or "")
        return result

    except Exception as e:
        print(f"[DB ERROR] get_Objects_by_sky_position: {e}")
        return []


def count_sessions_by_sky_position(
    conn,
    ra_deg: float,
    dec_deg: float,
    radius_deg: float,
    backup_drive_id=None,
    dwarf_id=None,
    min_quality=None
) -> int:
    """
    Return the actual number of BackupEntry (sessions) near (ra_deg, dec_deg).
    Uses the same logic as get_Objects_by_sky_position but counts BackupEntry rows.
    """
    import math
    try:
        ra_hours     = ra_deg / 15.0
        cos_dec      = math.cos(math.radians(dec_deg))
        ra_margin_h  = (radius_deg / max(cos_dec, 0.01)) / 15.0
        dec_margin   = radius_deg

        query = """
            SELECT DISTINCT BackupEntry.id,
                CAST(DwarfData.ra  AS REAL) AS ra_val,
                CAST(DwarfData.dec AS REAL) AS dec_val
            FROM BackupEntry
            JOIN DwarfData ON BackupEntry.dwarf_data_id = DwarfData.id
            LEFT JOIN SessionQuality ON BackupEntry.id = SessionQuality.backup_entry_id
            WHERE DwarfData.ra  IS NOT NULL
              AND DwarfData.dec IS NOT NULL
              AND CAST(DwarfData.dec AS REAL) BETWEEN ? AND ?
              AND (
                  ABS(CAST(DwarfData.ra AS REAL) - ?) <= ?
                  OR (? - CAST(DwarfData.ra AS REAL)) BETWEEN 0 AND ?
              )
        """
        params = [
            dec_deg - dec_margin, dec_deg + dec_margin,
            ra_hours, ra_margin_h,
            ra_hours + 24.0, ra_margin_h,
        ]
        if backup_drive_id:
            query  += " AND BackupEntry.backup_drive_id = ?"
            params.append(backup_drive_id)
        if dwarf_id:
            query  += " AND BackupEntry.dwarf_id = ?"
            params.append(dwarf_id)
        if min_quality is not None:
            # Include sessions with score >= min_quality OR no score (NULL = unscored, keep visible)
            query += (" AND (SessionQuality.quality_score IS NULL OR SessionQuality.quality_score >= ?)")
            params.append(min_quality)

        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()

        # Precise haversine filter
        count = 0
        for entry_id, ra_val, dec_val in rows:
            if ra_val is None or dec_val is None:
                continue
            if _angular_sep_deg(ra_deg, dec_deg, ra_val * 15.0, dec_val) <= radius_deg:
                count += 1
        return count

    except Exception as e:
        print(f"[DB ERROR] count_sessions_by_sky_position: {e}")
        return 0


def get_sky_filter_entry_ids(
    conn,
    ra_deg: float,
    dec_deg: float,
    radius_deg: float,
    backup_drive_id=None,
    dwarf_id=None,
) -> list[int]:
    """
    Return list of BackupEntry.id whose sessions fall within radius_deg
    of (ra_deg, dec_deg). Used to restrict ALL_SESSIONS in sky search mode.
    """
    import math
    try:
        ra_hours     = ra_deg / 15.0
        cos_dec      = math.cos(math.radians(dec_deg))
        ra_margin_h  = (radius_deg / max(cos_dec, 0.01)) / 15.0
        dec_margin   = radius_deg

        query = """
            SELECT DISTINCT BackupEntry.id,
                CAST(DwarfData.ra  AS REAL) AS ra_val,
                CAST(DwarfData.dec AS REAL) AS dec_val
            FROM BackupEntry
            JOIN DwarfData ON BackupEntry.dwarf_data_id = DwarfData.id
            WHERE DwarfData.ra  IS NOT NULL
              AND DwarfData.dec IS NOT NULL
              AND CAST(DwarfData.dec AS REAL) BETWEEN ? AND ?
              AND (
                  ABS(CAST(DwarfData.ra AS REAL) - ?) <= ?
                  OR (? - CAST(DwarfData.ra AS REAL)) BETWEEN 0 AND ?
              )
        """
        params = [
            dec_deg - dec_margin, dec_deg + dec_margin,
            ra_hours, ra_margin_h,
            ra_hours + 24.0, ra_margin_h,
        ]
        if backup_drive_id:
            query  += " AND BackupEntry.backup_drive_id = ?"
            params.append(backup_drive_id)
        if dwarf_id:
            query  += " AND BackupEntry.dwarf_id = ?"
            params.append(dwarf_id)

        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()

        entry_ids = []
        for entry_id, ra_val, dec_val in rows:
            if ra_val is not None and dec_val is not None:
                if _angular_sep_deg(ra_deg, dec_deg, ra_val * 15.0, dec_val) <= radius_deg:
                    entry_ids.append(entry_id)
        return entry_ids

    except Exception as e:
        print(f"[DB ERROR] get_sky_filter_entry_ids: {e}")
        return None

# ─────────────────────────────────────────────────────────────────────────────
# Session Quality function
# ─────────────────────────────────────────────────────────────────────────────


def get_folder_size_bytes(conn: sqlite3.Connection, backup_entry_id: int):
    """Return folder_size_bytes value from a backup_entry_id."""
    try:
        with conn:
            return conn.execute(
                "SELECT folder_size_bytes FROM SessionQuality WHERE backup_entry_id=?",
                (backup_entry_id,)
            ).fetchone()

    except Exception as e:
        print(f"[DB ERROR] get_folder_size_bytes: {e}")
        return None


def insert_session_quality_folder_data(conn: sqlite3.Connection, backup_entry_id: int, size_bytes: int):
    try:
        sized_at   = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO SessionQuality
                (backup_entry_id, scored_at, folder_size_bytes, folder_sized_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(backup_entry_id) DO UPDATE SET
                folder_size_bytes = excluded.folder_size_bytes,
                folder_sized_at   = excluded.folder_sized_at
        """, (backup_entry_id, sized_at, size_bytes, sized_at))
        conn.commit()
    except Exception as e:
        print(f"[ERROR] insert_session_quality_folder_data error {backup_entry_id}: {e}")

def insert_session_quality_dwarf_folder_data(conn: sqlite3.Connection, backup_entry_id: int, total_size: int, fits_size:int):
    try:
        sized_at   = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        no_fits_size = total_size - fits_size

        cursor = conn.cursor()
        conn.execute("""
            INSERT INTO SessionQuality
                (backup_entry_id, scored_at, dwarf_size_bytes, dwarf_size_no_fits_bytes, dwarf_sized_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(backup_entry_id) DO UPDATE SET
                dwarf_size_bytes         = excluded.dwarf_size_bytes,
                dwarf_size_no_fits_bytes = excluded.dwarf_size_no_fits_bytes,
                dwarf_sized_at           = excluded.dwarf_sized_at
        """, (backup_entry_id, sized_at, total_size, no_fits_size, sized_at))
        conn.commit()
    except Exception as e:
        print(f"[ERROR] insert_session_quality_folder_data error {backup_entry_id}: {e}")