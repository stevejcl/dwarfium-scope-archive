"""Previous / next session of the sessions list (Explore, Manual Explore),
without opening the list (user-requested Dec 2026).

The list is a ui.select; with several sessions its first option is the
"Select a session for ..." line, never reached by the buttons.
"""
from __future__ import annotations

from nicegui import ui

from components.i18n import t


class SessionNav:
    """◀ 3 / 12 ▶, hidden unless the list holds several sessions. Created
    where it is shown, then attached to the list."""

    def __init__(self) -> None:
        self.select = None
        with ui.row().classes('items-center gap-1 flex-nowrap') as self.row:
            self.prev_btn = ui.button(icon='chevron_left', on_click=lambda: self._go(-1)) \
                .props('flat round dense').tooltip(t('session_previous'))
            self.position = ui.label().classes('text-sm whitespace-nowrap')
            self.next_btn = ui.button(icon='chevron_right', on_click=lambda: self._go(1)) \
                .props('flat round dense').tooltip(t('session_next'))
        self.row.visible = False

    def attach(self, select) -> None:
        self.select = select
        set_options = select.set_options

        def _set_options(options, *args, **kwargs):
            set_options(options, *args, **kwargs)
            self._refresh()   # the same value can be at another place
        select.set_options = _set_options
        select.on_value_change(self._refresh)

    def _state(self) -> tuple[int, int]:
        """(position of the shown session, 0 when none is; number of sessions)"""
        options = list(self.select.options)
        value = self.select.value
        return (options.index(value) if value in options else 0), len(options) - 1

    def _refresh(self) -> None:
        index, count = self._state()
        self.row.visible = count > 1
        self.position.text = f"{index or '–'} / {count}"
        self.prev_btn.set_enabled(index > 1)
        self.next_btn.set_enabled(index < count)

    def _go(self, step: int) -> None:
        index, count = self._state()
        if 1 <= index + step <= count:
            self.select.set_value(self.select.options[index + step])
