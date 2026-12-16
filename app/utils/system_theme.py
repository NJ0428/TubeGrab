"""
Windows system theme detection and real-time watcher for TubeGrab.

Detects the Windows Apps light/dark theme via the registry and emits a
signal whenever the user changes it in Windows Settings.
"""
from __future__ import annotations

import sys

from PySide6.QtCore import QObject, QTimer, Signal


def get_system_theme() -> str:
    """Return the current Windows system app theme: ``'dark'`` or ``'light'``.

    Falls back to ``'dark'`` on non-Windows platforms or if the registry key
    cannot be read.
    """
    if sys.platform != "win32":
        return "dark"
    try:
        import winreg  # noqa: PLC0415 — Windows-only import intentional
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        ) as key:
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return "light" if value == 1 else "dark"
    except Exception:
        return "dark"


class SystemThemeWatcher(QObject):
    """Polls the Windows registry every 2 s and emits :attr:`theme_changed` when
    the system app theme switches between light and dark."""

    theme_changed = Signal(str)  # emits "dark" or "light"

    _POLL_MS = 2000

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._current: str = get_system_theme()
        self._timer = QTimer(self)
        self._timer.setInterval(self._POLL_MS)
        self._timer.timeout.connect(self._poll)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @property
    def current_theme(self) -> str:
        """The last-detected system theme (``'dark'`` or ``'light'``)."""
        return self._current

    def start(self) -> None:
        """Begin polling the registry."""
        self._timer.start()

    def stop(self) -> None:
        """Stop polling the registry."""
        self._timer.stop()

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _poll(self) -> None:
        new_theme = get_system_theme()
        if new_theme != self._current:
            self._current = new_theme
            self.theme_changed.emit(new_theme)
