"""Network drives that don't answer (user-reported Dec 2026: "[ALL SESSIONS]"
froze Explore for 22 s, then "Connection lost" - Windows waits about 21 s for a
disconnected network drive before saying its folders don't exist)."""
from __future__ import annotations

import os
import sys
import threading
import time

CHECK_TIMEOUT_S = 1.0    # no answer by then: taken as offline
CACHE_S = 30.0           # then asked again (a drive reconnected meanwhile)
_DRIVE_REMOTE = 4

_lock = threading.Lock()
_state: dict[str, tuple[bool, float]] = {}    # root -> (online, when)
_pending: dict[str, threading.Event] = {}     # root -> set once it answered


def _network_root(path: str) -> str | None:
    r"""The root ("Q:\", "\\server\share\") of a path on a Windows network
    drive, else None."""
    if not path or not sys.platform.startswith("win"):
        return None
    drive = os.path.splitdrive(os.path.normpath(path))[0]
    if not drive:
        return None
    root = drive.upper() + "\\"
    if root.startswith("\\\\"):
        return root
    import ctypes
    return root if ctypes.windll.kernel32.GetDriveTypeW(root) == _DRIVE_REMOTE else None


def network_drive_offline(path: str) -> bool:
    """True when path is on a network drive that doesn't answer within
    CHECK_TIMEOUT_S. Always False for a local drive (a disk may be slow to
    wake up) and outside Windows."""
    root = _network_root(path)
    if root is None:
        return False
    with _lock:
        online, when = _state.get(root, (None, 0.0))
        if online is not None and time.monotonic() - when < CACHE_S:
            return not online
        done = _pending.get(root)
        if done is not None:
            return True     # asked already, still no answer
        done = _pending[root] = threading.Event()

    def _check():
        answer = False
        try:
            answer = os.path.isdir(root)
        finally:
            with _lock:
                _state[root] = (answer, time.monotonic())
                _pending.pop(root, None)
            done.set()

    threading.Thread(target=_check, daemon=True).start()
    if not done.wait(CHECK_TIMEOUT_S):
        return True
    with _lock:
        return not _state[root][0]


# os.path.exists / isdir / isfile, False at once (not after about 20 s) for a
# disconnected network drive
def path_exists(path: str) -> bool:
    return bool(path) and not network_drive_offline(path) and os.path.exists(path)


def path_isdir(path: str) -> bool:
    return bool(path) and not network_drive_offline(path) and os.path.isdir(path)


def path_isfile(path: str) -> bool:
    return bool(path) and not network_drive_offline(path) and os.path.isfile(path)
