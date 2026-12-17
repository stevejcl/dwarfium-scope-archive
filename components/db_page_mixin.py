# components/db_page_mixin.py
"""
Mixin for NiceGUI page classes that open a self.conn SQLite connection.
Automatically closes the connection when the page is gone for good (closed, or
not reconnected within NiceGUI's reconnect_timeout).

Usage:
    class MyApp(DbPageMixin):
        def build_ui(self):
            self.conn = connect_db(self.database)
            self.register_conn_close()  # call after self.conn is set
"""
from nicegui import ui
from api.dwarf_backup_db import close_db, connect_db


class DbPageMixin:
    """Mixin that closes self.conn when the client is deleted."""

    def register_conn_close(self):
        """Call once after self.conn is opened in build_ui.

        on_delete, not on_disconnect: NiceGUI calls the latter on a passing
        disconnect too (the page busy on a slow drive), the page then back
        with self.conn None - "'NoneType' object does not support the context
        manager protocol" at the next click (user-reported Dec 2026)."""
        try:
            ui.context.client.on_delete(self._close_conn)
        except Exception:
            pass  # no client context (e.g. background task)

    def _close_conn(self):
        conn = getattr(self, "conn", None)
        if conn is not None:
            try:
                close_db(conn)
            except Exception:
                pass
            self.conn = None

    def ensure_conn(self):
        """
        Make sure self.conn is usable: closed when the page was gone too long
        during a long-running operation (e.g. mosaic stitching). Call this
        before any DB access that may run after a long await.
        """
        if getattr(self, "conn", None) is None:
            self.conn = connect_db(self.database)
        return self.conn