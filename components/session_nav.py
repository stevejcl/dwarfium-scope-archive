"""Previous / next session of the sessions list (Explore, Manual Explore),
without opening the list (user-requested Dec 2026).

The list is a ui.select; with several sessions its first option is the
"Select a session for ..." line, never reached by the buttons.

The mouse wheel does the same over the arrows and the image (user-requested
Dec 2026, like the galleries): a session per notch. The position follows the
wheel, the session is only opened once it stops (reading it can take a while:
folder sizes, network drive, FITS preview). Elsewhere, and with a single
session, the wheel scrolls the page; Ctrl + wheel stays the browser's zoom.
"""
from __future__ import annotations

import time

from nicegui import ui

from components.i18n import t

WHEEL_STEP_PX = 100     # a session per notch (100 px in Chrome / Edge)
WHEEL_SETTLE_S = 0.25   # the wheel stopped: the session is opened
WHEEL_CLASS = 'session-wheel'   # on the areas while there are several sessions

_WHEEL_JS = f"""(e) => {{
    if (e.ctrlKey || !e.deltaY || !e.currentTarget.classList.contains('{WHEEL_CLASS}')) return;
    e.preventDefault();
    emit(e.deltaMode === 1 ? e.deltaY * 33 : e.deltaY);
}}"""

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
        self._wheel_areas = []
        self._wheel_acc = 0.0
        self._wheel_last = 0.0
        self._wheel_target = None   # position reached by the wheel, not opened yet
        self._wheel_idle = ui.timer(0.1, self._wheel_settled, active=False, immediate=False)
        self.wheel_on(self.row)

    def wheel_on(self, element) -> None:
        """The wheel over this element goes through the sessions."""
        element.on('wheel', self._on_wheel, js_handler=_WHEEL_JS)
        self._wheel_areas.append(element)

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
        self._wheel_target = None
        index, count = self._state()
        self.row.visible = count > 1
        for area in self._wheel_areas:
            area.classes(add=WHEEL_CLASS) if count > 1 else area.classes(remove=WHEEL_CLASS)
        self._show_position(index, count)

    def _show_position(self, index: int, count: int) -> None:
        self.position.text = f"{index or '–'} / {count}"
        self.prev_btn.set_enabled(index > 1)
        self.next_btn.set_enabled(index < count)

    def _go(self, step: int) -> None:
        index, count = self._state()
        if 1 <= index + step <= count:
            self.select.set_value(self.select.options[index + step])

    def _on_wheel(self, e) -> None:
        now = time.monotonic()
        if now - self._wheel_last > 1:
            self._wheel_acc = 0.0   # a new gesture (touchpad: what was left of the last one)
        self._wheel_last = now
        self._wheel_acc += float(e.args or 0)
        steps = int(self._wheel_acc / WHEEL_STEP_PX)
        if not steps:
            return
        self._wheel_acc -= steps * WHEEL_STEP_PX
        index, count = self._state()
        if self._wheel_target is not None:
            index = self._wheel_target
        target = min(max(index + steps, min(index, 1)), count)
        if target == index:
            return
        self._wheel_target = target
        self._show_position(target, count)
        self._wheel_idle.active = True

    def _wheel_settled(self) -> None:
        if time.monotonic() - self._wheel_last < WHEEL_SETTLE_S:
            return
        self._wheel_idle.active = False
        target, self._wheel_target = self._wheel_target, None
        if target:
            self.select.set_value(self.select.options[target])
