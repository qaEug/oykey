"""Самоперевірка на справжній Windows.

python tools/selftest.py          Блокнот
python tools/selftest.py brave    браузер (також chrome, msedge) у чистому тимчасовому профілі

Сама відкриває Блокнот, друкує там тестові слова й дивиться, що вийшло.
Друкує лише у вікно зі словом oykey-test чи oykey-browser у заголовку: якщо активним стане інше, зупиниться.
Результат: selftest-*.txt поруч із README. Там тільки тестові слова й версії програм.
"""
from __future__ import annotations

import ctypes as C
import os
import platform as pyplatform
import random
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes as W
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from oykey import __version__  # noqa: E402
from oykey.__main__ import only_copy  # noqa: E402
from oykey.app import build_engine  # noqa: E402
from oykey.platforms import winapi as api  # noqa: E402
from oykey.platforms import windows as win  # noqa: E402

MARK = "oykey-test"             # у заголовку Блокнота
BROWSER_MARK = "oykey-browser"  # у заголовку сторінки: різні, щоб не сплутати вікна
SMTO_ABORT = 2
GetWindowText = api._sig(api.user32, "GetWindowTextW", C.c_int, W.HWND, W.LPWSTR, C.c_int)
IsWindowVisible = api._sig(api.user32, "IsWindowVisible", W.BOOL, W.HWND)
SendTimeout = api._sig(api.user32, "SendMessageTimeoutW", api.LRESULT, W.HWND, W.UINT, api.WPARAM, W.LPWSTR,
                       W.UINT, W.UINT, C.POINTER(C.c_size_t))
ENUM = C.WINFUNCTYPE(W.BOOL, W.HWND, api.LPARAM)
FindWindow = api._sig(api.user32, "FindWindowW", W.HWND, W.LPCWSTR, W.LPCWSTR)
EnumWindows = api._sig(api.user32, "EnumWindows", W.BOOL, ENUM, api.LPARAM)
lines: list[str] = []


class Stop(Exception):
    pass


def say(text: str) -> None:
    print(text, flush=True)
    lines.append(text)


def title(hwnd: int) -> str:
    buf = C.create_unicode_buffer(4096)
    GetWindowText(hwnd, buf, 4096)
    return buf.value


def test_window(mark: str = MARK) -> int:
    found: list[int] = []

    def look(hwnd, _):
        if IsWindowVisible(hwnd) and mark in title(hwnd):
            found.append(hwnd)
        return True
    EnumWindows(ENUM(look), 0)
    return found[0] if found else 0


class Hand:
    """Друкує, як людина: звичайні натискання, які бачить наш хук."""

    mark = MARK

    def __init__(self, p: win.WindowsPlatform, read):
        self.p, self.read_raw = p, read

    def guard(self) -> None:
        hwnd = api.GetForegroundWindow() or 0
        if self.mark not in title(hwnd):
            raise Stop(f"активним стало інше вікно ({self.p.exe_name(hwnd) or 'невідоме'})")

    def event(self, vk: int, scan: int, up: bool, mark: int = 0) -> None:
        self.guard()
        win.send(win.key_event(vk, scan, 2 if up else 0, mark))

    def tap(self, vk: int, scan: int, gap: float, mark: int = 0) -> None:
        self.event(vk, scan, False, mark)
        time.sleep(gap * 0.6)
        self.event(vk, scan, True, mark)
        time.sleep(gap * 0.4)

    def write(self, text: str, gap: float, lang: str = "uk") -> None:
        """Натискає клавіші, якими цей текст набирають мовою lang, хоч би яка розкладка ввімкнена."""
        for key in [win.Key("Space") if c == " " else self.p.engine.decider.layouts[lang].keys_for(c)[0]
                    for c in text]:
            scan = win.SCAN_OF[key.code]
            vk = 0x20 if key.code == "Space" else api.MapVirtualKeyEx(scan, 3, self.p.hkls["en"])
            if key.shift:
                self.event(0xA0, 0x2A, False)
            self.tap(vk, scan, gap * random.uniform(0.7, 1.3))
            if key.shift:
                self.event(0xA0, 0x2A, True)

    def shift2(self, gap: float = 0.05) -> None:
        self.tap(0xA0, 0x2A, gap)
        self.tap(0xA0, 0x2A, gap)

    def settle(self, pause: float = 0.5) -> None:
        end = time.time() + 5
        while self.p.injector.active and time.time() < end:
            time.sleep(0.01)
        time.sleep(pause)

    def clear(self) -> None:
        self.settle(0.2)
        self.event(0xA2, 0x1D, False, win.MAGIC)
        self.tap(0x41, 0x1E, 0.03, win.MAGIC)
        self.event(0xA2, 0x1D, True, win.MAGIC)
        self.tap(0x08, 0x0E, 0.03, win.MAGIC)
        self.p._switch("en", self.p.focus())
        self.p._stale = True                    # рушій почне з чистого аркуша
        self.p.engine.decider.exceptions.clear()
        time.sleep(0.2)

    def read(self) -> str:
        return self.read_raw().replace("\r", "").replace("\n", "")


def notepad_text(p: win.WindowsPlatform) -> str:
    buf, done = C.create_unicode_buffer(4096), C.c_size_t()
    SendTimeout(p.focus(), 0x0D, 4096, buf, SMTO_ABORT, 2000, C.byref(done))
    return buf.value


def suite(name: str, hand: Hand) -> int:
    ok = total = 0

    def attempt(action) -> str:
        """Якщо щось перехопило фокус, повернути вікно й повторити."""
        for left in (2, 1, 0):
            try:
                hand.clear()
                action()
                hand.settle()
                return hand.read()
            except Stop as e:
                if not left:
                    raise
                say(f"       {e}, повертаю вікно й повторюю")
                hand.settle(1)
                bring_front()
        return ""

    def case(what: str, want: tuple[str, ...], action) -> None:
        nonlocal ok, total
        got = attempt(action)
        good, total = got in want, total + 1
        ok += good
        say(f"{'ОК   ' if good else 'ЗБІЙ '} {what}: {got!r}" + ("" if good else f", мало бути {want[0]!r}"))

    def pause_shift(times: int) -> None:
        for _ in range(times):
            hand.settle(0.3)
            hand.shift2()

    say(f"\n== {name}")
    case("одне слово", ("привіт ",), lambda: hand.write("привіт ", 0.08))
    case("тричі, спокійно", ("привіт привіт привіт ",), lambda: hand.write("привіт привіт привіт ", 0.11))
    case("тричі, швидко", ("привіт привіт привіт ",), lambda: hand.write("привіт привіт привіт ", 0.05))
    case("назад через Shift", ("ghbdsn ",), lambda: (hand.write("привіт ", 0.08), pause_shift(1)))
    case("туди-сюди тричі", ("ghbdsn ",), lambda: (hand.write("привіт ", 0.08), pause_shift(3)))
    case("Shift швидко 4 рази", ("ghbdsn", "привіт"),
         lambda: (hand.write("привіт", 0.08), [hand.shift2(0.03) for _ in range(4)]))
    phrase = "пишу на англійській розкладці і воно не конвертує само "
    case("ціла фраза", (phrase,), lambda: hand.write(phrase, 0.07))
    case("великі літери й знаки", ("Привіт, Юджине. Як справи? ",),
         lambda: hand.write("Привіт, Юджине. Як справи? ", 0.08))
    english = "local area network "
    case("англійською в українській розкладці", (english,), lambda: (
        hand.p._switch("uk", hand.p.focus()), time.sleep(0.2), hand.write(english, 0.07, "en")))
    for word in ("м'ята ", "ґанок "):
        try:
            hand.p.engine.decider.layouts["uk"].keys_for(word.strip())
        except KeyError:
            say(f"       {word!r}: літери немає на звичайній клавіші")
            continue
        case("апостроф і ґ", (word,), lambda word=word: hand.write(word, 0.08))
    # Беремо лише слова, які словник справді вирішує виправляти: тоді кожен збій — це збій заміни.
    decider, words = hand.p.engine.decider, []
    for w in [w for w in decider.lexicons["uk"].rank if 4 <= len(w) <= 9 and "ґ" not in w][:2000]:
        if decider.judge([(k, "en") for k in decider.layouts["uk"].keys_for(w)]).lang == "uk":
            words.append(w)
    good = 0
    for _ in range(15):
        text = " ".join(random.choice(words) for _ in range(2)) + " "
        got = attempt(lambda text=text: hand.write(text, 0.06))
        good += got == text
        if got != text:
            say(f"         вийшло {got!r}, мало бути {text!r}")
    say(f"       випадкові фрази: {good} з 15")
    good = 0
    for i in range(20):
        times, gap = 2 + i % 5, (0.02, 0.03, 0.05)[i % 3]
        got = attempt(lambda: (hand.write("привіт", 0.06), [hand.shift2(gap) for _ in range(times)]))
        good += got in ("ghbdsn", "привіт")
        if got not in ("ghbdsn", "привіт"):
            say(f"         {times} рази по {gap * 1000:.0f} мс: {got!r}")
    say(f"       швидкі подвійні Shift поспіль: {good} з 20")
    ok, total = ok + (good == 20), total + 1
    say(f"{name}: {ok} з {total}")
    return total - ok


def bring_front(ready: str = MARK, seconds: float = 40) -> None:
    """Дочекатися тестового вікна й зробити його активним."""
    end = time.time() + seconds
    while time.time() < end:
        front = api.GetForegroundWindow() or 0
        if ready in title(front):
            time.sleep(1)
            if ready in title(api.GetForegroundWindow() or 0):
                return
        hwnd = test_window(ready)
        if hwnd:                                # порожній рух миші дозволяє нам змінити активне вікно
            win.send(api.INPUT(type=0, mi=api.MOUSEINPUT(0, 0, 0, 1, 0, win.MAGIC)))
            api.SetForegroundWindow(hwnd)
        time.sleep(0.4)
    raise Stop("тестове вікно не відкрилося або не стало активним")


# --- браузер

def browser_path(name: str) -> str | None:
    import winreg
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            path = winreg.QueryValue(hive, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{name}.exe")
        except OSError:
            continue
        if Path(path.strip('"')).is_file():
            return path.strip('"')
    return None


class BrowserHand(Hand):
    mark = BROWSER_MARK

    def __init__(self, p: win.WindowsPlatform, lab):
        super().__init__(p, lambda: lab.state["text"] or "")
        self.lab = lab

    def clear(self) -> None:
        self.settle(0.1)
        self.guard()
        if not self.lab.clear() or not self.lab.state["focus"]:
            raise Stop("тестове поле не у фокусі")
        self.p._switch("en", self.p.focus())
        self.p._stale = True
        self.p.engine.decider.exceptions.clear()
        time.sleep(0.15)

    def address(self, text: str) -> str:
        """Набрати слова в адресному рядку й подивитися, яку адресу отримав наш сервер."""
        self.clear()
        self.lab.address = None
        self.event(0xA2, 0x1D, False, win.MAGIC)
        self.tap(0x4C, 0x26, 0.04, win.MAGIC)
        self.event(0xA2, 0x1D, True, win.MAGIC)
        time.sleep(0.2)
        for ch in f"127.0.0.1:{self.lab.port}/a?":
            self.guard()
            win.send(win.key_event(0, ord(ch), 4), win.key_event(0, ord(ch), 6))
            time.sleep(0.03)
        self.p._stale = True
        self.write(text, 0.07)
        self.settle(0.3)
        self.tap(0x0D, 0x1C, 0.04, win.MAGIC)
        self.lab.wait(lambda: self.lab.address is not None, 4)
        got = self.lab.address
        time.sleep(0.5)
        return "(адреса не відкрилася)" if got is None else got


def browser_suite(p: win.WindowsPlatform, name: str, exe: str) -> int:
    from browserlab import Lab
    m = win.Method
    methods = {
        "зараз: клавіші 8+8 мс": m(False, False, 0.008, 0.008),
        "символи без пауз": m(False, True, 0.0, 0.0),
    }
    texts = ("привіт ", "привіт привіт привіт ", "пишу на англійській розкладці ", "Привіт, Юджине. Як справи? ")
    lab, usual, best = Lab(exe, ("--new-window",)), win.BROWSER, 0
    win.BROWSERS.add(Path(exe).name.lower())
    hand = BrowserHand(p, lab)

    def attempt(action) -> str:
        for left in (3, 2, 1, 0):
            try:
                return action()
            except Stop as e:
                if not left:
                    raise
                say(f"       {e}, повертаю вікно й повторюю")
                lab.only_our_tab()
                hand.settle(1)
                bring_front(BROWSER_MARK)
        return ""

    def page(text: str) -> str:
        hand.clear()
        hand.write(text, 0.07)
        hand.settle(0.4)
        return hand.read()

    def english(mask: bool) -> str:
        """Англійські слова в українській розкладці, зокрема в полі «_____ ____ _______»."""
        lab.mask = mask
        try:
            hand.clear()
            p._switch("uk", p.focus())
            time.sleep(0.2)
            hand.write("local area network", 0.07, "en")
            hand.settle(0.3)
            hand.shift2() if p.current_lang() == "uk" else None
            hand.settle(0.4)
            return hand.read().strip()
        finally:
            lab.mask = False

    def toggle(times: int) -> str:
        hand.clear()
        hand.write("привіт", 0.07)
        for _ in range(times):
            hand.settle(0.25)
            hand.shift2()
        hand.settle(0.4)
        return hand.read()

    try:
        if not lab.wait(lambda: lab.state["text"] is not None, 30):
            raise Stop("сторінка не відкрилася")
        time.sleep(3)
        lab.only_our_tab()
        bring_front(BROWSER_MARK)
        if p.exe_name(p.focus()) != Path(exe).name.lower():
            raise Stop("активне вікно — не той браузер")
        version = subprocess.run(["powershell", "-NoProfile", "-Command",
                                  "(Get-Item -LiteralPath $env:OYKEY_EXE).VersionInfo.ProductVersion"],
                                 env={**os.environ, "OYKEY_EXE": exe},
                                 capture_output=True, text=True).stdout.strip()
        say(f"\n== {name} {version}, програма {p.exe_name(p.focus())}")
        for title_, method in methods.items():
            win.BROWSER, ok, total, shown = method, 0, 0, 0
            say(f"\n-- {title_}")
            jobs = [(f"поле {t!r}", (t,), lambda t=t: page(t)) for t in texts]
            jobs += [("Shift двічі", ("привіт",), lambda: toggle(1)),
                     ("туди-сюди", ("ghbdsn",), lambda: toggle(2))]
            jobs += [("англійською в українській розкладці", ("local area network",), lambda: english(False)),
                     ("те саме в полі з рисками", ("local area network",), lambda: english(True))]
            jobs += [(f"адресний рядок {t!r}", (t.strip(), t), lambda t=t: hand.address(t))
                     for t in ("привіт ", "привіт друже ")]
            for what, want, action in jobs:
                got = attempt(action)
                total += 1
                ok += got in want
                if got not in want:
                    say(f"ЗБІЙ   {what}: {got!r}")
                    if shown < 2 and lab.state["events"]:
                        shown += 1
                        say("       події: " + lab.trace()[:1500])
            say(f"{ok} з {total}")
            best = max(best, ok)
        return 0 if best == total else 1
    finally:
        win.BROWSER = usual
        lab.close()


def close_running() -> bool:
    """Закрити oykey, що працює у фоні, так само, як це робить «Вийти» в меню."""
    for attempt in range(40):
        if only_copy():
            return True
        api.CloseHandle(only_copy.handle)       # інакше наш власний дескриптор тримав би м'ютекс
        if attempt == 0:
            print("Закриваю oykey, що працює у фоні...", flush=True)
        hwnd = FindWindow("oykey.tray", None)
        if hwnd:
            api.PostMessage(hwnd, 0x0010, 0, 0)
        time.sleep(0.25)
    return False


def main(names: list[str]) -> int:
    if not close_running():
        print("Не вдалося закрити іншу копію. Виконайте: Get-Process python, pythonw")
        return 1
    random.seed(7)
    target = names[0].lower() if names else "notepad"
    exe = browser_path(target) if target != "notepad" else None
    if target != "notepad" and not exe:
        print(f"Не знайшов браузер {target}.")
        return 1
    p = win.WindowsPlatform(build_engine(auto=True))
    p.setup()
    v = sys.getwindowsversion()
    uk = p.engine.decider.layouts["uk"]
    say(f"oykey {__version__}, Windows {v.major}.{v.minor}.{v.build}, Python {pyplatform.python_version()}")
    say("Розкладки: " + ", ".join(f"{k}={h & 0xFFFFFFFF:08x}" for k, h in p.hkls.items()))
    say("Українські клавіші: " + ", ".join(f"{c}={uk.base.get(c)!r}" for c in
                                            ("Backquote", "Backslash", "Quote", "Slash", "KeyS", "BracketRight")))
    say("НЕ ТОРКАЙТЕСЯ клавіатури й миші 2–4 хвилини. Починаю за 3 секунди.")
    time.sleep(3)
    p.start()
    failed = 0
    try:
        if exe:
            failed += browser_suite(p, target, exe)
        else:
            path = Path(tempfile.gettempdir()) / f"{MARK}.txt"
            path.write_text("", encoding="utf-8")
            subprocess.Popen(["notepad.exe", str(path)])
            bring_front()
            cls = C.create_unicode_buffer(64)
            api.GetClassName(p.focus(), cls, 64)
            say(f"Блокнот: програма {p.exe_name(p.focus())}, поле {cls.value}")
            failed += suite("Блокнот", Hand(p, lambda: notepad_text(p)))
            Hand(p, lambda: "").clear()
    except Stop as e:
        failed += 1
        say(f"Зупинено: {e}")
    except KeyboardInterrupt:
        failed += 1
        say("Зупинено через Ctrl+C.")
    finally:
        p.stop()
        say(f"\nРАЗОМ збоїв: {failed}")
        result = ROOT / f"selftest-{target}.txt"
        result.write_text("\n".join(lines), encoding="utf-8")
        print(f"Готово. Результат: {result.name}. Щоб знову ввімкнути oykey, двічі клацніть start.pyw.")
    return min(failed, 1)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
