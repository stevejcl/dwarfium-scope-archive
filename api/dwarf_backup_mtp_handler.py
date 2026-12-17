import platform
import subprocess
import sys
import os
import shutil
import tempfile
import time
import logging as log

from api.dwarf_backup_fct import win_long_path

# Encoding changed to UTF-8
MTP_NAMESPACE_ID = 17
# CopyHere: no progress window, yes to all, no confirmation, no error window
COPY_SILENT = 4 | 16 | 512 | 1024
# Folders of the Astronomy folder that hold sessions themselves
SESSION_FOLDERS = ("RESTACKED", "STARTRAILS")
STALLED_AFTER = 60   # seconds without receiving anything

class MTPCopyError(Exception):
    """reason: unavailable, device, space, disk_full or file."""
    def __init__(self, reason, copied=0, total=0, file="", needed=0, free=0):
        super().__init__(f"MTP copy failed: {reason} {file} ({copied}/{total})")
        self.reason, self.copied, self.total, self.file = reason, copied, total, file
        self.needed, self.free = needed, free

class MTPManager:
    def __init__(self):
        self.platform = platform.system()
        self.mtp_namespace = None
        self.shell = None
        self.ensure_pywin32()

    def ensure_pywin32(self):
        if platform.system() == "Windows":
            try:
                import win32com.client
                self.init_windows_mtp()
            except ImportError:
                log.error("pywin32 is not correcly installed.")
                log.error("use: python -m pip install -r requirements-windows.txt")

    def init_windows_mtp(self):
        try:
            import win32com.client
            self.shell = win32com.client.Dispatch("Shell.Application")
            self.mtp_namespace = self.shell.NameSpace(MTP_NAMESPACE_ID)  # MTP Namespace ID
            if self.mtp_namespace is None:
                log.error("MTP namespace could not be initialized.")
        except ImportError as e:
            log.error(f"Windows MTP initialization failed: {e}")

    def is_MTP_available(self):
        if self.platform == "Windows":
            return self.mtp_namespace is not None

        elif self.platform in ["Linux", "Darwin"]:
            try:
                subprocess.run(["mtp-detect"], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                return True
            except FileNotFoundError:
                log.error("MTP not available (libmtp not installed).")
                return False

        log.warning("Unsupported platform for MTP.")
        return False

    def list_mtp_devices(self):
        if not self.is_MTP_available():
            log.warning("MTP is not available on this system.")
            return []

        if self.platform == "Windows":
            devices = []

            for device in self.mtp_namespace.Items():
                if device.Name.startswith("DWARF"):
                    devices.append((device.Name, device.Path))
            return devices

        elif self.platform in ["Linux", "Darwin"]:
            result = subprocess.run(["mtp-detect"], capture_output=True, text=True)
            return result.stdout.splitlines()

        return []

    # List Subdirectories in Astronomy Folder
    def list_subdirectories(self, device_id):
        if not self.is_MTP_available():
            log.warning("MTP is not available on this system.")
            return []

        if platform.system() == "Windows":

            for device in self.mtp_namespace.Items():
                if device.Path == device_id:
                    astronomy_folder = device.GetFolder.ParseName("MTP\\sdcard\\DWARF_II\\Astronomy")
                    if not astronomy_folder:
                        return []
                    return self._list_sessions(astronomy_folder)
            return []

        elif platform.system() in ["Linux", "Darwin"]:
            return []

    @staticmethod
    def _list_sessions(astronomy_folder):
        """The folders, those of RESTACKED and STARTRAILS as "RESTACKED\\name"."""
        sessions, nested = [], []
        for item in astronomy_folder.GetFolder.Items():
            if item.IsFolder and item.Name in SESSION_FOLDERS:
                nested += [f"{item.Name}\\{sub.Name}" for sub in item.GetFolder.Items() if sub.IsFolder]
            elif item.IsFolder:
                sessions.append(item.Name)
        return sessions + nested

    @staticmethod
    def _find_session(shell, device_id, subdir_name):
        """The session's folder on the device, None when it can't be reached."""
        for device in shell.NameSpace(MTP_NAMESPACE_ID).Items():
            if device.Path == device_id:
                astronomy_folder = device.GetFolder.ParseName("MTP\\sdcard\\DWARF_II\\Astronomy")
                return astronomy_folder.GetFolder.ParseName(subdir_name) if astronomy_folder else None
        return None

    @staticmethod
    def _list_files(folder, parent=""):
        """[(item, relative path, size or None)] of the files, subfolders
        (a mosaic's panels) included."""
        files = []
        for item in list(folder.GetFolder.Items()):
            # Name has no extension when Explorer hides them
            name = item.ExtendedProperty("System.FileName") or item.Name
            path = os.path.join(parent, name)
            # Windows also shows a .zip as a folder
            if item.IsFolder and not name.lower().endswith(".zip"):
                files += MTPManager._list_files(item, path)
            else:
                files.append((item, path, item.ExtendedProperty("System.Size") or item.Size or None))
        return files

    def copy_session(self, device_id, subdir_name, destination, on_progress=None, should_stop=None):
        """Copies a session of the device (as listed by list_subdirectories)
        into its own folder, directly in destination. Raises
        MTPCopyError when a file doesn't arrive complete. Returns the number
        of files. Blocking: to be run in a worker thread, which needs its own
        Windows objects (those of the page belong to its thread)."""
        if platform.system() != "Windows":
            raise MTPCopyError("unavailable")
        import pythoncom
        import win32com.client

        pythoncom.CoInitialize()
        try:
            return self._copy_session(win32com.client.Dispatch("Shell.Application"), device_id, subdir_name,
                                      destination, on_progress or (lambda copied, total: None),
                                      should_stop or (lambda: False))
        except pythoncom.com_error as e:
            log.error(f"MTP copy: {e}")
            raise MTPCopyError("device") from e
        finally:
            pythoncom.CoUninitialize()

    def _copy_session(self, shell, device_id, subdir_name, destination, on_progress, should_stop):
        session = self._find_session(shell, device_id, subdir_name)
        if not session:
            raise MTPCopyError("device")
        files = self._list_files(session)
        total = len(files)
        target = os.path.join(os.path.abspath(destination), os.path.basename(subdir_name))

        # A FITS file of the same size was copied before: not copied again
        todo = []
        for item, path, size in files:
            dest_file = win_long_path(os.path.join(target, path))
            if not (size and path.lower().endswith(".fits")
                    and os.path.isfile(dest_file) and os.path.getsize(dest_file) == size):
                todo.append((item, path, size, dest_file))
        copied = total - len(todo)

        os.makedirs(destination, exist_ok=True)
        needed = sum(size or 0 for _, _, size, _ in todo)
        free = shutil.disk_usage(destination).free
        if needed > free:
            raise MTPCopyError("space", total=total, needed=needed, free=free)

        # Windows copies in the background and reports no failure: each file is
        # received alone in a temporary folder, and moved once complete
        temp_dir = tempfile.mkdtemp(prefix=".mtp_", dir=os.path.abspath(destination))
        try:
            temp_folder = shell.NameSpace(temp_dir)
            on_progress(copied, total)
            for item, path, size, dest_file in todo:
                os.makedirs(os.path.dirname(dest_file), exist_ok=True)
                temp_folder.CopyHere(item, COPY_SILENT)
                if not self._receive(temp_dir, size, dest_file, should_stop):
                    free = shutil.disk_usage(destination).free
                    raise MTPCopyError("disk_full" if free < (size or 1024 ** 2) else "file",
                                       copied=copied, total=total, file=os.path.basename(path))
                copied += 1
                on_progress(copied, total)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
        return total

    @staticmethod
    def _receive(temp_dir, size, dest_file, should_stop):
        """Waits for the file being copied into temp_dir and moves it to
        dest_file. False when it stops arriving (device unplugged, disk full)."""
        import pythoncom
        last_size, last_change = None, time.monotonic()
        while not should_stop():
            pythoncom.PumpWaitingMessages()   # the copy needs it to go on
            received = next((entry.path for entry in os.scandir(temp_dir)), None)
            current = os.path.getsize(received) if received else None
            idle = time.monotonic() - last_change
            if current != last_size:
                last_size, last_change = current, time.monotonic()
            elif received and (current == size if size else idle > 3):
                try:
                    os.replace(received, dest_file)
                    return True
                except PermissionError:
                    pass   # still being written
            # The full size may be reserved before the data arrives
            if idle > STALLED_AFTER + (current or 0) / 500_000:
                return False
            time.sleep(0.05)
        return False

    # Full Path Mtp Directory for MTP Device
    def getFullPathOfMtpDir(self, mtpDir):

        if not self.is_MTP_available():
            log.warning("MTP is not available on this system.")
            return ""

        if platform.system() == "Windows":

            fullDirPath = ""
            lastDirPath = ""
            directory = mtpDir.GetFolder
            while directory:
            
                print(f"ParentFolder: {directory.ParentFolder}")
                if directory.ParentFolder:
                    lastDirPath = fullDirPath
                    fullDirPath =  os.path.join(directory.Title, fullDirPath)
                directory = directory.ParentFolder;
            
            print(f"fullDirPath: {fullDirPath}")
            print(f"lastDirPath: {lastDirPath}")
            return lastDirPath

        elif platform.system() in ["Linux", "Darwin"]:
            return ""

    # Debug: List Files in Selected Subdirectory
    def list_files_in_subdirectory(self, device_id, subdir_name, notification_label):
        if not self.is_MTP_available():
            if notification_label:
                notification_label.set_text("MTP not available on this system.")
            log.warning("MTP is not available on this system.")
            return

        if platform.system() == "Windows":

            for device in self.mtp_namespace.Items():
                if device.Path == device_id:
                    astronomy_folder = device.GetFolder.ParseName("MTP\\sdcard\\DWARF_II\\Astronomy")
                    if astronomy_folder:
                        subfolder = astronomy_folder.GetFolder.ParseName(subdir_name)
                        if subfolder is not None:
                            file_list = []
                            for item in subfolder.GetFolder.Items():  # Ensure we are accessing GetFolder
                                file_list.append(item.Name)
                            if file_list:
                                if notification_label:
                                    notification_label.set_text(f"Files in {subdir_name}: {', '.join(file_list)}")
                                else:
                                    log.info(f"Files in {subdir_name}: {', '.join(file_list)}")
                            else:
                                if notification_label:
                                    notification_label.set_text(f"No files found in {subdir_name}.")
                                else:
                                    log.warning(f"No files found in {subdir_name}.")
                        else:
                            if notification_label:
                                notification_label.set_text("Subdirectory not found.")
                            else:
                                log.warning("Subdirectory not found.")
                    else:
                        if notification_label:
                            notification_label.set_text("Astronomy folder not found.")
                        else:
                            log.error("Astronomy folder not found.")

        elif platform.system() in ["Linux", "Darwin"]:
            return False

