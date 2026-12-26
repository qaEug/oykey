"""Windows: хук клавіатури, заміна тексту, перемикання розкладки.

Три потоки. Потік хука робить лише швидке: Windows тихо вимикає хук, що відповідає
задовго. Заміну з паузами виконує потік injector. Трей живе в головному потоці.

Текст НЕ вставляємо символами (KEYEVENTF_UNICODE): новий Блокнот Windows 11 читає їх
із запізненням і замість слова пише останній символ кілька разів, тобто купу пробілів.
Натомість перемикаємо розкладку, перевіряємо це й натискаємо ті самі клавіші ще раз.
"""
from __future__ import annotations

import ctypes as C
import logging
import threading
import time
from ctypes import wintypes as W
from typing import NamedTuple

from ..core.engine import Engine, Replace
from ..core.injector import Injector
from ..core.layouts import Key, Layout
from ..core.router import Press, Router
from . import winapi as api
from .base import Platform

log = logging.getLogger("oykey")        # сюди НІКОЛИ не потрапляє набраний текст

MAGIC = 0x4F594B59                      # мітка натискань, які робимо ми: хук їх пропускає
REPLAY = MAGIC + 1                      # натискання людини, що чекали в черзі
NAMES = {"en": "англійська", "uk": "українська"}
LANGIDS = {0x09: "en", 0x22: "uk"}      # основна мова Windows -> наша; для нової мови додати рядок
WM_KEYDOWN, WM_SYSKEYDOWN, WM_TIMER, WM_QUIT = 0x100, 0x104, 0x113, 0x12
WM_INPUTLANGCHANGEREQUEST = 0x50
WM_GETTEXTLENGTH = 0x0E
MSG_ENABLE = 0x8002                     # власне повідомлення потоку хука
FULLSCREEN = (2, 3, 4)                  # QUNS_BUSY, D3D на весь екран, презентація
TICK_MS = 50

HOLD = 0.008            # с тримати клавішу: натиснуте й одразу відпущене Блокнот часом губить
PACE = 0.008            # с між нашими натисканнями
UNICODE_PACE = 0.030    # с між символами в запасному режимі
LAYOUT_WAIT = 0.15      # с чекати, поки вікно справді змінить розкладку (двічі)
SETTLE = 0.020          # с дати програмі домалювати
CONFIRM = 0.4           # с чекати, поки поле покаже, що стирання виконано
COOL = 0.15             # с перепочинку, якщо заміни йдуть одна за одною

# Тут автоматика мовчить (зіпсована команда чи пароль дорожчі), а подвійний Shift працює.
MANUAL_ONLY = {
    "windowsterminal.exe", "cmd.exe", "powershell.exe", "pwsh.exe", "conhost.exe", "openconsole.exe",
    "wezterm-gui.exe", "alacritty.exe", "mintty.exe", "putty.exe",
    "code.exe", "cursor.exe", "devenv.exe", "sublime_text.exe",
    "tabby.exe", "hyper.exe", "warp.exe", "ghostty.exe", "kitty.exe", "mobaxterm.exe", "securecrt.exe",
    "vscodium.exe", "windsurf.exe", "zed.exe", "gvim.exe",
    "keepass.exe", "keepassxc.exe", "1password.exe", "bitwarden.exe", "dashlane.exe", "protonpass.exe",
}

# Тут програма мовчить зовсім. JetBrains: подвійний Shift там уже відкриває пошук.
# Віддалені столи й віртуальні машини: розкладку міняє чужа система, а не це вікно.
SILENT = {
    "idea64.exe", "pycharm64.exe", "webstorm64.exe", "phpstorm64.exe", "rider64.exe", "clion64.exe",
    "goland64.exe", "rubymine64.exe", "datagrip64.exe", "rustrover64.exe", "studio64.exe",
    "mstsc.exe", "msrdc.exe", "vmconnect.exe", "vmware.exe", "vmware-view.exe", "virtualboxvm.exe",
    "anydesk.exe", "teamviewer.exe", "parsecd.exe", "wfica32.exe", "rustdesk.exe",
}

# Тут слово виправляється ще й перед Enter. Тільки тут: у браузері Enter часто завершує пароль,
# а поля пароля там не впізнати, і «виправлений» пароль не дав би увійти.
CHATS = {"telegram.exe", "ayugram.exe", "signal.exe", "viber.exe", "discord.exe", "slack.exe", "ms-teams.exe",
         "whatsapp.exe", "whatsapp.root.exe", "notepad.exe"}

# Тут діє спосіб BROWSER, а не USUAL.
BROWSERS = {"chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe", "vivaldi.exe"}

# Скан-код каже, ДЕ клавіша, незалежно від розкладки.
SCAN = {0x29: "Backquote", 0x0C: "Minus", 0x0D: "Equal", 0x1A: "BracketLeft", 0x1B: "BracketRight",
        0x27: "Semicolon", 0x28: "Quote", 0x2B: "Backslash", 0x33: "Comma", 0x34: "Period", 0x35: "Slash",
        0x56: "IntlBackslash"}
SCAN |= {0x02 + i: f"Digit{d}" for i, d in enumerate("1234567890")}
SCAN |= {0x10 + i: f"Key{c}" for i, c in enumerate("QWERTYUIOP")}
SCAN |= {0x1E + i: f"Key{c}" for i, c in enumerate("ASDFGHJKL")}
SCAN |= {0x2C + i: f"Key{c}" for i, c in enumerate("ZXCVBNM")}
SCAN_OF = {code: scan for scan, code in SCAN.items()} | {"Space": 0x39}
VK = {0x08: "Backspace", 0x0D: "Enter", 0x20: "Space", 0xA0: "ShiftLeft", 0xA1: "ShiftRight", 0x14: "CapsLock",
      0x90: "NumLock", 0xA2: "ControlLeft", 0xA3: "ControlRight", 0xA4: "AltLeft", 0xA5: "AltRight",
      0x5B: "MetaLeft", 0x5C: "MetaRight"}
VK_COMMAND = (0x11, 0x12, 0x5B, 0x5C)   # Ctrl, Alt, Win
VK_MOUSE = (0x01, 0x02, 0x04)
VK_PACKET = 0xE7
VK_ENTER = 0x0D
TOO_LATE = 3.0                          # с; запізніле натискання могло б потрапити вже в інше вікно


def key_name(vk: int, scan: int, extended: bool) -> str:
    if vk == VK_PACKET:                 # символ від іншої програми: у scan його код, а не клавіша
        return ""
    if vk in VK:
        return VK[vk]
    if vk == 0x10:                      # Shift без уточнення сторони
        return "ShiftRight" if scan == 0x36 else "ShiftLeft"
    return "" if extended else SCAN.get(scan, "")


def installed() -> dict[str, int]:
    """Наші мови серед установлених: {'en': HKL, 'uk': HKL}."""
    n = api.GetKeyboardLayoutList(0, None)
    buf = (W.HKL * n)()
    api.GetKeyboardLayoutList(n, buf)
    found: dict[str, int] = {}
    for hkl in buf:
        lang = lang_of(hkl)
        if lang:
            found.setdefault(lang, hkl)
    return found


def lang_of(hkl: int | None) -> str | None:
    return LANGIDS.get((hkl or 0) & 0x3FF)


def read_layout(lang: str, hkl: int) -> Layout:
    """Таблиця клавіш із самої Windows: звичайна й розширена українська різняться."""
    tables: list[dict[str, str]] = []
    for shift in (False, True):
        state = (C.c_ubyte * 256)()
        if shift:
            state[0x10] = state[0xA0] = 0x80
        table = {}
        for scan, code in SCAN.items():
            buf = C.create_unicode_buffer(8)
            vk = api.MapVirtualKeyEx(scan, 3, hkl)
            # 0x4: не змінювати стан клавіатури (Windows 10 1607+)
            if api.ToUnicodeEx(vk, scan, state, buf, 8, 0x4, hkl) == 1:
                table[code] = buf.value
        tables.append(table)
    return Layout(lang, lang, *tables)


def key_event(vk: int, scan: int, flags: int = 0, mark: int = MAGIC) -> api.INPUT:
    return api.INPUT(type=1, ki=api.KEYBDINPUT(vk, scan, flags, 0, mark))


def send(*events: api.INPUT) -> None:
    if api.SendInput(len(events), (api.INPUT * len(events))(*events), C.sizeof(api.INPUT)) != len(events):
        raise OSError("SendInput")


class Method(NamedTuple):
    """Як саме замінювати слово. Різним програмам підходить різне."""
    prelude: bool       # спершу поставити пробіл і стерти його (прибирає підказку адресного рядка)
    unicode: bool       # вставити символи замість натискання клавіш
    hold: float
    pace: float


USUAL = Method(prelude=False, unicode=False, hold=HOLD, pace=PACE)
# Без пробілу: поля з маскою («_____ ____») його ігнорують, і зайве стирання з'їдає сусідню літеру.
BROWSER = Method(prelude=False, unicode=False, hold=HOLD, pace=PACE)


class Held(NamedTuple):
    """Натискання людини, відкладене до кінця заміни."""
    vk: int
    scan: int
    extended: bool
    down: bool
    time: float


class Window(NamedTuple):
    """Що відомо про активне поле."""
    hwnd: int
    edit: bool          # класичне поле Windows, може бути полем пароля
    manual: bool        # лише подвійний Shift
    browser: bool
    silent: bool        # не працюємо зовсім
    chat: bool          # виправляти й перед Enter


class Job(NamedTuple):
    action: Replace
    hwnd: int
    trigger: Held


class Interrupted(Exception):
    """Посеред заміни активним стало інше поле."""


class WindowsPlatform(Platform):
    name = "Windows"

    def __init__(self, engine: Engine):
        super().__init__(engine)
        self.router = Router(engine)
        self.hkls: dict[str, int] = {}
        self.enabled = True             # перемикач у меню
        self.paused = False             # пауза через повноекранну програму
        self.error = ""
        self._hook = None
        self._proc = api.HOOKPROC(self._on_key)     # посилання тримаємо, щоб Python його не прибрав
        self._caps = False
        self.injector = Injector(self._perform, self._replay, self._report)
        self._replay_time = 0.0
        self._touched = False           # чи встигла поточна заміна щось стерти
        self._finished = 0.0            # коли закінчилася попередня заміна
        self._stale = False             # заміну перервано: рушієві треба все забути
        self._thread_id = 0
        self._ready = threading.Event()
        self._ticks = 0
        self._window: Window | None = None
        self.auto = engine.auto         # перемикач «Виправляти автоматично»

    # --- що зараз на екрані

    @staticmethod
    def focus() -> int:
        info = api.GUITHREADINFO(cbSize=C.sizeof(api.GUITHREADINFO))
        if api.GetGUIThreadInfo(0, C.byref(info)) and info.hwndFocus:
            return info.hwndFocus
        return api.GetForegroundWindow() or 0

    @staticmethod
    def lang_at(hwnd: int) -> str | None:
        return lang_of(api.GetKeyboardLayout(api.GetWindowThreadProcessId(hwnd, None)))

    def current_lang(self) -> str | None:
        return self.lang_at(self.focus())

    @staticmethod
    def exe_name(hwnd: int) -> str:
        """Назва програми, якій належить вікно; порожньо, якщо Windows не каже."""
        pid = W.DWORD()
        api.GetWindowThreadProcessId(hwnd, C.byref(pid))
        handle = api.OpenProcess(0x1000, False, pid.value)
        if not handle:
            return ""
        try:
            buf, size = C.create_unicode_buffer(1024), W.DWORD(1024)
            ok = api.QueryFullProcessImageName(handle, 0, buf, C.byref(size))
            return buf.value.rsplit("\\", 1)[-1].lower() if ok else ""
        finally:
            api.CloseHandle(handle)

    def _look(self, hwnd: int) -> Window:
        """Що це за поле. Питаємо Windows один раз на поле, а не на кожну клавішу."""
        window = self._window
        if not window or window.hwnd != hwnd:
            name = C.create_unicode_buffer(64)
            api.GetClassName(hwnd, name, 64)
            exe = self.exe_name(hwnd)
            window = self._window = Window(hwnd, "edit" in name.value.lower(), not exe or exe in MANUAL_ONLY,
                                           exe in BROWSERS, exe in SILENT, exe in CHATS)
        return window

    def _password(self, hwnd: int) -> bool:
        """Класичне поле пароля Windows. Поля в браузерах так не впізнати."""
        # Ознаку питаємо щоразу: поле стає парольним і навпаки, коли натиснути «показати пароль»
        return self._look(hwnd).edit and bool(api.GetWindowLong(hwnd, -16) & 0x20)

    def must_stay_silent(self) -> bool:
        state = C.c_int()
        full = api.QueryUserNotificationState(C.byref(state)) == 0 and state.value in FULLSCREEN
        hwnd = self.focus()
        return full or self._look(hwnd).silent or self._password(hwnd)

    # --- потік хука

    def _on_key(self, n, wparam, lparam):
        try:
            if n == 0:
                info = C.cast(lparam, C.POINTER(api.KBDLLHOOKSTRUCT)).contents
                if info.dwExtraInfo != MAGIC:
                    replayed = info.dwExtraInfo == REPLAY
                    press = Held(info.vkCode, info.scanCode, bool(info.flags & 1),
                                 wparam in (WM_KEYDOWN, WM_SYSKEYDOWN),
                                 self._replay_time if replayed else time.monotonic())
                    if (not replayed and self.injector.hold(press)) or self._handle(press):
                        return 1
        except Exception as e:          # помилка тут не має блокувати клавіатуру
            self._report(e)
            self.router.forget()
        return api.CallNextHookEx(None, n, wparam, lparam)

    @staticmethod
    def _report(e: BaseException) -> None:
        """Лише тип і рядок коду: у тексті помилки могла б опинитися набрана літера."""
        tb = e.__traceback__
        while tb and tb.tb_next:
            tb = tb.tb_next
        log.error("%s, %s:%s", type(e).__name__, tb and tb.tb_frame.f_code.co_name, tb and tb.tb_lineno)

    def _handle(self, press: Held) -> bool:
        """True — не пропускати клавішу до програми."""
        code = key_name(press.vk, press.scan, press.extended)
        if code == "CapsLock" and press.down and not api.GetAsyncKeyState(0x14) & 0x8000:
            self._caps = not self._caps
        hwnd = self.focus()
        window = self._look(hwnd)
        if window.silent or self._password(hwnd):
            self.router.forget()
            return False
        if self._clicked() or self._stale:
            self._stale = False
            self.engine.reset()
        self.engine.auto = self.auto and not window.manual
        swallow, action = self.router.feed(Press(
            code, press.down, press.time, self.lang_at(hwnd), hwnd,
            shift=bool(api.GetAsyncKeyState(0x10) & 0x8000), caps=self._caps,
            command=any(api.GetAsyncKeyState(vk) & 0x8000 for vk in VK_COMMAND),
            altgr=bool(api.GetAsyncKeyState(0xA5) & 0x8000), chat=window.chat))
        if action:                      # замінює інший потік, а цю клавішу він натисне сам
            self.injector.submit(Job(action, hwnd, press))
            return True
        return swallow

    @staticmethod
    def _clicked() -> bool:
        """Миша могла переставити курсор: старе слово вже не біля нього."""
        return any([api.GetAsyncKeyState(vk) for vk in VK_MOUSE])

    # --- потік injector: тут можна чекати

    def _replay(self, press: Held) -> None:
        if press.down and time.monotonic() - press.time > TOO_LATE:
            return                      # відпускання пропускаємо завжди, щоб клавіша не «залипла»
        self._replay_time = press.time
        flags = 0 if press.down else 2
        if press.vk == VK_PACKET:
            send(key_event(0, press.scan, flags | 4, REPLAY))
        else:
            send(key_event(press.vk, press.scan, flags | (1 if press.extended else 0), REPLAY))
        time.sleep(PACE)                # без паузи програма губить літери або не помічає Shift

    def _perform(self, job: Job) -> None:
        action, trigger = job.action, job.trigger
        if not trigger.down:            # відпускання Shift, яке ми притримали
            send(key_event(trigger.vk, trigger.scan, (1 if trigger.extended else 0) | 2))
        shifts = [(vk, scan) for vk, scan in ((0xA0, 0x2A), (0xA1, 0x36)) if api.GetAsyncKeyState(vk) & 0x8000]
        for vk, scan in shifts:         # затиснутий Shift зіпсував би наші натискання
            send(key_event(vk, scan, 2))
        self._touched = done = False
        try:
            if self.focus() == job.hwnd:
                self._type(action, job.hwnd, BROWSER if self._look(job.hwnd).browser else USUAL)
                done = True
                if trigger.vk == VK_ENTER:
                    self._again(trigger, job.hwnd)
            else:
                self._stale = True
        except Interrupted:
            self._stale = True
        finally:
            if not done and not self._touched and trigger.down:
                self._stale = True      # заміна не почалася: повернути людині хоча б її пробіл чи Enter
                self._again(trigger, job.hwnd)
            for vk, scan in shifts:
                send(key_event(vk, scan))

    def _again(self, trigger: Held, hwnd: int) -> None:
        """Натиснути клавішу, яку ми притримали. Enter — лише в те саме вікно: у чужому він міг би щось підтвердити."""
        if trigger.vk == VK_ENTER and self.focus() != hwnd:
            return
        flags = 1 if trigger.extended else 0
        send(key_event(trigger.vk, trigger.scan, flags))
        time.sleep(HOLD)
        send(key_event(trigger.vk, trigger.scan, flags | 2))

    @staticmethod
    def _length(hwnd: int) -> int | None:
        """Скільки символів у полі. Самого тексту не читаємо. None — поле не відповідає."""
        size = api.ULONG_PTR()
        ok = api.SendMessageTimeout(hwnd, WM_GETTEXTLENGTH, 0, 0, 2, 200, C.byref(size))
        return size.value if ok else None

    def _settled_length(self, hwnd: int) -> int | None:
        """Довжина, що перестала змінюватися: програма вже виконала всі натискання."""
        size, same, end = self._length(hwnd), 0, time.monotonic() + CONFIRM
        while size is not None and same < 3 and time.monotonic() < end:
            time.sleep(0.01)
            now = self._length(hwnd)
            same = same + 1 if now == size else 0
            size = now
        return size

    def _missing(self, hwnd: int, want: int) -> int:
        """Скільки стирань програма загубила."""
        end = time.monotonic() + CONFIRM
        while time.monotonic() < end:
            size = self._length(hwnd)
            if size is None or size <= want:
                return 0
            time.sleep(0.01)
        return (self._settled_length(hwnd) or want) - want

    def apply(self, action: Replace) -> None:
        self._type(action, self.focus(), USUAL)

    def _type(self, action: Replace, hwnd: int, how: Method) -> None:
        def step(*events: api.INPUT, pause: float = how.pace) -> None:
            if self.focus() != hwnd:
                raise Interrupted
            send(*events)
            time.sleep(pause)

        def tap(vk: int, scan: int) -> None:
            step(key_event(vk, scan), pause=how.hold)
            step(key_event(vk, scan, 2))

        # Розкладку міняємо ДО стирання: зміна розкладки скасовує стирання, яке програма
        # ще не встигла виконати, і від слова лишається перша літера.
        time.sleep(COOL if time.monotonic() - self._finished < 2 * COOL else SETTLE)
        # Класичні поля Windows можуть сказати свою довжину: так видно, чи всі стирання виконано
        before = self._settled_length(hwnd) if self._look(hwnd).edit and not how.prelude else None
        switched = self._switch(action.lang, hwnd)
        if how.prelude:
            tap(0x20, 0x39)
        self._touched = True
        for _ in range(action.delete + how.prelude):
            tap(0x08, 0x0E)
        if before is not None and before >= action.delete:
            for _ in range(4):
                missing = self._missing(hwnd, before - action.delete)
                if not 0 < missing <= action.delete:
                    break
                for _ in range(missing):
                    tap(0x08, 0x0E)
        layout = self.engine.decider.layouts[action.lang]
        if how.unicode:
            for ch in action.insert:
                step(key_event(0, ord(ch), 4), key_event(0, ord(ch), 6))
        elif switched:
            for key in action.keys:
                vk, scan, shift = self._stroke(key, layout, self.hkls[action.lang])
                if shift:
                    step(key_event(0xA0, 0x2A))
                tap(vk, scan)
                if shift:
                    step(key_event(0xA0, 0x2A, 2))
        else:
            log.warning("Розкладка не перемкнулася: %s", self.exe_name(hwnd))
            for ch in action.insert:
                step(key_event(0, ord(ch), 4), key_event(0, ord(ch), 6), pause=UNICODE_PACE)
        time.sleep(SETTLE)
        self._finished = time.monotonic()

    def _stroke(self, key: Key, layout: Layout, hkl: int) -> tuple[int, int, bool]:
        scan = SCAN_OF[key.code]
        shift = key.shift
        if key.caps != self._caps and layout.base.get(key.code, "").isalpha():
            shift = not shift           # Caps Lock перемкнули вже після набору
        return api.MapVirtualKeyEx(scan, 3, hkl), scan, shift

    def _switch(self, lang: str, hwnd: int) -> bool:
        """Попросити вікно змінити розкладку й дочекатися, поки воно це зробить."""
        hkl = C.c_ssize_t(self.hkls[lang]).value
        for target in (hwnd, api.GetForegroundWindow()):
            if self.lang_at(hwnd) == lang:
                break
            api.PostMessage(target, WM_INPUTLANGCHANGEREQUEST, 0, hkl)
            end = time.monotonic() + LAYOUT_WAIT
            while self.lang_at(hwnd) != lang and time.monotonic() < end:
                time.sleep(0.002)
        else:
            if self.lang_at(hwnd) != lang:
                return False
        time.sleep(SETTLE)
        return True

    # --- потік хука: обслуговування

    def _set_hook(self, on: bool) -> None:
        if self._hook:
            api.UnhookWindowsHookEx(self._hook)
            self._hook = None
        if on:
            self._hook = api.SetWindowsHookEx(13, self._proc, api.GetModuleHandle(None), 0)
            if not self._hook:
                log.error("SetWindowsHookEx: код %s", C.get_last_error())
        else:
            self.router.forget()

    def _tick(self) -> None:
        if self._clicked():
            self.engine.reset()
        self._ticks += 1
        if self._ticks % (1000 // TICK_MS) == 0:
            state = C.c_int()
            full = api.QueryUserNotificationState(C.byref(state)) == 0 and state.value in FULLSCREEN
            if full != self.paused:
                self.paused = full
                self._set_hook(self.enabled and not full)
            elif self._ticks % (60_000 // TICK_MS) == 0 and self.enabled and not full:
                self._set_hook(True)    # якщо Windows тихо зняла хук — поставити знову

    def _hook_thread(self) -> None:
        try:
            msg = W.MSG()
            api.PeekMessage(C.byref(msg), None, 0, 0, 0)    # створює чергу повідомлень
            self._thread_id = api.GetCurrentThreadId()
            self._caps = bool(api.GetKeyState(0x14) & 1)
            self._set_hook(True)
            if not self._hook:
                self.error = "Windows не дозволила слухати клавіатуру."
                return
            api.SetTimer(None, 0, TICK_MS, None)
        finally:
            self._ready.set()
        while api.GetMessage(C.byref(msg), None, 0, 0) > 0:
            try:
                if msg.message == WM_TIMER:
                    self._tick()
                elif msg.message == MSG_ENABLE:
                    self.enabled = bool(msg.wParam)
                    self._set_hook(self.enabled and not self.paused)
            except Exception as e:
                self._report(e)
        self._set_hook(False)

    # --- керування з головного потоку

    def setup(self) -> None:
        """Прочитати розкладки з Windows. ValueError, якщо бракує мови."""
        self.hkls = installed()
        layouts = self.engine.decider.layouts
        missing = [x for x in layouts if x not in self.hkls]
        if missing:
            names = ", ".join(NAMES.get(x, x) for x in missing)
            raise ValueError(f"oykey потрібні дві розкладки, а у Windows бракує такої: {names}. "
                             "Додайте її в параметрах мови Windows і запустіть oykey ще раз.")
        for lang in layouts:
            layouts[lang] = read_layout(lang, self.hkls[lang])

    def start(self) -> None:
        self._thread = threading.Thread(target=self._hook_thread, name="hook", daemon=True)
        self._thread.start()
        self.injector.start()
        self._ready.wait()
        if self.error:
            raise OSError(self.error)

    def enable(self, on: bool) -> None:
        api.PostThreadMessage(self._thread_id, MSG_ENABLE, int(on), 0)

    def stop(self) -> None:
        end = time.monotonic() + 1.5
        while self.injector.active and time.monotonic() < end:
            time.sleep(0.01)            # дати завершити заміну, щоб не загубити клавіші з черги
        api.PostThreadMessage(self._thread_id, WM_QUIT, 0, 0)
        self._thread.join(2)

    def run(self) -> None:
        from .tray import Tray
        self.start()
        try:
            Tray(self).loop()
        finally:
            self.stop()
