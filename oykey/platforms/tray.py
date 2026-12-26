"""Значок біля годинника: показує мову, меню вмикає, вимикає й закриває програму."""
from __future__ import annotations

import ctypes as C
import signal
from ctypes import wintypes as W

from .. import __version__, settings
from ..core.layouts import DATA
from . import autostart
from . import winapi as api

WM_TRAY, WM_DESTROY, WM_CLOSE, WM_TIMER = 0x8010, 0x0002, 0x0010, 0x0113
WM_RBUTTONUP, WM_LBUTTONUP = 0x0205, 0x0202
ADD, MODIFY, DELETE = 0, 1, 2
ID_TOGGLE, ID_EXIT, ID_AUTO, ID_BOOT = 1, 2, 3, 4
NAMES = {"en": "англійська", "uk": "українська"}


class Tray:
    def __init__(self, platform):
        self.p, self.shown, self.added = platform, None, False
        self._wndproc = api.WNDPROC(self._message)
        inst = api.GetModuleHandle(None)
        cls = api.WNDCLASSW(lpfnWndProc=self._wndproc, hInstance=inst, lpszClassName="oykey.tray")
        api.RegisterClass(C.byref(cls))
        self.hwnd = api.CreateWindowEx(0, cls.lpszClassName, "oykey", 0, 0, 0, 0, 0, None, None, inst, None)
        self.taskbar_created = api.RegisterWindowMessage("TaskbarCreated")
        size = api.GetSystemMetrics(49)
        self.icons = {f.stem: api.LoadImage(None, str(f), 1, size, size, 0x10)
                      for f in (DATA / "icons").glob("*.ico")}

    def _state(self) -> tuple[str, str]:
        if not self.p.enabled:
            return "off", "вимкнено"
        if self.p.paused:
            return "off", "пауза: програма на весь екран"
        lang = self.p.current_lang()
        if lang in self.icons:
            return lang, f"{NAMES.get(lang, lang)}. Подвійний Shift виправляє слово"
        return self.shown[0] if self.shown else "off", "інша розкладка"

    def _update(self, force: bool = False) -> None:
        state = self._state()
        if state == self.shown and self.added and not force:
            return
        self.shown = state
        nid = api.NOTIFYICONDATAW(cbSize=C.sizeof(api.NOTIFYICONDATAW), hWnd=self.hwnd, uID=1, uFlags=7,
                                  uCallbackMessage=WM_TRAY, hIcon=self.icons.get(state[0]),
                                  szTip=f"oykey: {state[1]}")
        self.added = bool(api.NotifyIcon(MODIFY if self.added and not force else ADD, C.byref(nid)))

    def _menu(self) -> None:
        menu, pos = api.CreatePopupMenu(), W.POINT()
        api.AppendMenu(menu, 0x1, 0, f"oykey {__version__}")
        api.AppendMenu(menu, 0x800, 0, None)
        api.AppendMenu(menu, 0x8 if self.p.enabled else 0, ID_TOGGLE, "Увімкнено\tShift Shift")
        api.AppendMenu(menu, 0x8 if self.p.auto else 0, ID_AUTO, "Виправляти автоматично")
        boot = autostart.is_enabled()
        api.AppendMenu(menu, 0x8 if boot else 0, ID_BOOT, "Запускати разом із Windows")
        api.AppendMenu(menu, 0x800, 0, None)
        api.AppendMenu(menu, 0, ID_EXIT, "Вийти")
        api.GetCursorPos(C.byref(pos))
        api.SetForegroundWindow(self.hwnd)      # інакше меню не закриється від кліку повз нього
        choice = api.TrackPopupMenu(menu, 0x100 | 0x2, pos.x, pos.y, 0, self.hwnd, None)
        api.DestroyMenu(menu)
        if choice == ID_TOGGLE:
            self.p.enable(not self.p.enabled)
        elif choice == ID_AUTO:
            self.p.auto = not self.p.auto
            try:
                settings.save(auto=self.p.auto)
            except OSError as e:                # перемикач спрацює, просто не запам'ятається
                self.p._report(e)
        elif choice == ID_BOOT:
            autostart.set_enabled(not boot)
        elif choice == ID_EXIT:
            api.DestroyWindow(self.hwnd)

    def _message(self, hwnd, msg, wparam, lparam):
        try:
            if msg == WM_TRAY and lparam & 0xFFFF in (WM_RBUTTONUP, WM_LBUTTONUP):
                self._menu()
                return 0
            if msg == WM_TIMER:
                self._update()
                return 0
            if msg == getattr(self, "taskbar_created", None):
                self._update(force=True)        # Провідник перезапустився
                return 0
            if msg == WM_DESTROY:
                nid = api.NOTIFYICONDATAW(cbSize=C.sizeof(api.NOTIFYICONDATAW), hWnd=hwnd, uID=1)
                api.NotifyIcon(DELETE, C.byref(nid))
                api.PostQuitMessage(0)
                return 0
        except Exception as e:
            self.p._report(e)
        return api.DefWindowProc(hwnd, msg, wparam, lparam)

    def loop(self) -> None:
        # Ctrl+C у консолі — звичайний вихід: прибрати значок і хук, а не показувати помилку
        signal.signal(signal.SIGINT, lambda *_: api.PostMessage(self.hwnd, WM_CLOSE, 0, 0))
        self._update()
        api.SetTimer(self.hwnd, 1, 250, None)
        msg = W.MSG()
        while api.GetMessage(C.byref(msg), None, 0, 0) > 0:
            api.TranslateMessage(C.byref(msg))
            api.DispatchMessage(C.byref(msg))
