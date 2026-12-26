"""python -m oykey            запустити програму (значок біля годинника)
python -m oykey ghbdsn     лише перевірити, що програма думає про слово
"""
from __future__ import annotations

import logging
import os
import sys

from . import __version__, settings
from .app import build_engine
from .platforms import NotSupportedYet, platform_class

REASONS = {
    "dictionary": "знайшов у словнику", "trigram": "схоже за літерами", "known": "звичайне слово",
    "ambiguous": "справжнє слово в обох мовах", "short": "закоротке", "digits": "є цифри",
    "unknown": "не впевнений", "exception": "у винятках",
}


def tell(text: str) -> None:
    """Повідомити людині. Без консолі (start.pyw) друкувати нікуди, тому показати віконце."""
    if tell.console:
        print(text)
    elif sys.platform == "win32":
        from .platforms.winapi import MessageBox
        MessageBox(None, text, "oykey", 0x40 | 0x10000)     # поверх інших вікон


tell.console = True


def start() -> int:
    """Запустити програму зі значком біля годинника."""
    try:
        path = settings.folder() / "oykey.log"
        # не logging.handlers: він тягне за собою мережеві модулі Python
        if path.exists() and path.stat().st_size > 200_000:
            path.replace(path.with_suffix(".log.1"))
        handler: logging.Handler = logging.FileHandler(path, encoding="utf-8", delay=True)
    except OSError:                             # немає куди писати — працюємо без логу
        handler = logging.NullHandler()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=[handler])
    try:
        platform = platform_class()(build_engine(auto=settings.load()["auto"]))
        if sys.platform == "win32" and not only_copy():
            tell("oykey уже працює: шукайте значок біля годинника.")
            return 1
        platform.setup()
        greet()
        print(f"oykey {__version__} працює. Значок біля годинника, вихід через його меню.")
        platform.run()
        print("oykey зупинено.")
    except (NotSupportedYet, ValueError, OSError) as e:
        tell(str(e))
        return 1
    return 0


def greet() -> None:
    """Перший запуск без консолі: Windows ховає нові значки, і здається, ніби нічого не сталося."""
    if tell.console or settings.load()["greeted"]:
        return
    try:
        settings.save(greeted=True)
    except OSError:                             # інакше віконце з'являлося б щоразу
        return
    tell("oykey працює. Його значок біля годинника, можливо, схований під стрілкою ^.\n\n"
         "Пробіл: виправляє слово, набране не в тій розкладці.\n"
         "Shift двічі: виправляє останнє слово або повертає його назад.\n\n"
         "Права кнопка на значку: вимкнути, запускати разом із Windows, вийти.")


def only_copy() -> bool:
    import ctypes
    from .platforms.winapi import CreateMutex
    only_copy.handle = CreateMutex(None, False, "Local\\oykey")
    return ctypes.get_last_error() != 183


def main(words: list[str]) -> int:
    if sys.stdout is None or getattr(sys, "frozen", False):     # pythonw або oykey.exe: консолі немає
        tell.console = False
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    elif hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if not words:
        return start()
    decider = build_engine().decider
    for word in words:
        for lang, layout in decider.layouts.items():
            try:
                keys = layout.keys_for(word)
            except KeyError:
                continue
            verdict = decider.judge([(k, lang) for k in keys])
            result = decider.layouts[verdict.lang or lang].read(keys)
            print(f"{word} -> {result}   ({REASONS[verdict.reason]})")
            break
        else:
            print(f"{word}: змішані літери, не читаю")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
